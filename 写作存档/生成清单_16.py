# -*- coding: utf-8 -*-
"""第十六批：补最薄的六个分类（Redis-Celery / Git / FastAPI / Linux / Docker / Nginx）。"""
import json
import os
import re

清单 = []


def 加(标题, 分类, 日期, 块, 标签=None):
    清单.append(
        {
            "标题": 标题,
            "分类": 分类,
            "日期": 日期,
            "标签": 标签 or [],
            "摘要": "",
            "正文": 块.strip("\n") + "\n",
        }
    )


# ══════════════ Redis / Celery（3 篇）
加(
    "Redis 的数据结构怎么选",
    "redis-celery",
    "2025-09-26",
    r"""
用 Redis 时第一个问题不是「怎么存」，是「用什么结构存」。

## 五种基本结构

| 结构 | 适合 | 例子 |
|---|---|---|
| String | 单值、计数、缓存整个对象 | 商品详情 JSON |
| Hash | 对象的多个字段单独读写 | 用户资料 |
| List | 有序、可两端操作 | 消息队列、最新 N 条 |
| Set | 去重、集合运算 | 已读用户、标签 |
| ZSet | 带分数的排序 | 排行榜、延时队列 |

## 一、String：缓存整个对象

```python
池.set(f'商品:{编号}', json.dumps(商品数据), ex=300)
商品 = json.loads(池.get(f'商品:{编号}'))
```

**适合**：「一次性读整个对象」。

**不适合**：只改一个字段 —— 要读出来、改、再写回去。

## 二、Hash：字段单独更新

```python
池.hset(f'商品:{编号}', mapping={
    '名字': '牛奶',
    '价格': '10.5',
    '库存': '20',
})

# 只改一个字段
池.hset(f'商品:{编号}', '库存', '18')

# 读一个字段
价格 = 池.hget(f'商品:{编号}', '价格')

# 读全部
全部 = 池.hgetall(f'商品:{编号}')
```

**适合**：字段多、经常只改其中一个。

**注意**：`hgetall` 在大 hash（几千个字段）上会阻塞。字段多的对象还是用 String。

## 三、List：队列和最新 N 条

```python
# 队列（左进右出）
池.lpush('待发短信', json.dumps({'手机号': '138...', '内容': '...'}))
任务 = 池.brpop('待发短信', timeout=5)

# 最新 10 条浏览记录
池.lpush(f'浏览记录:{用户id}', 商品编号)
池.ltrim(f'浏览记录:{用户id}', 0, 9)        # 只留 10 条
记录们 = 池.lrange(f'浏览记录:{用户id}', 0, -1)
```

**适合**：先进先出、最近 N 条。

**不适合**：随机访问中间的元素（List 是链表，`lindex` 是 O(n)）。

## 四、Set：去重和集合运算

```python
# 今日已推送的用户
池.sadd('今日已推送', 用户id)
if 池.sadd('今日已推送', 用户id) == 1:
    推送(用户id)      # 返回 1 表示之前没有

# 共同关注
池.sinter(f'关注:{甲}', f'关注:{乙}')

# 可能认识
池.sdiff(f'关注:{甲}的关注们', f'关注:{甲}')
```

**适合**：去重、交并差。

`SADD` 返回 1/0 表示「新增/已存在」，这个特性让「去重 + 判断」变成一次操作。

## 五、ZSet：排行榜和延时队列

```python
# 销量榜
池.zadd('销量榜', {'商品:1': 150, '商品:2': 89})

# 前 10（带分数）
前10 = 池.zrevrange('销量榜', 0, 9, withscores=True)

# 某商品的排名（从 0 开始）
排名 = 池.zrevrank('销量榜', '商品:1')

# 分数区间
池.zrangebyscore('销量榜', 100, 200)

# 加分（原子）
池.zincrby('销量榜', 1, '商品:1')
```

**延时队列**：把「到期时间戳」当分数：

```python
# 订单 30 分钟后超时
到期 = time.time() + 30 * 60
池.zadd('待超时订单', {订单号: 到期})

# 每 10 秒扫一次到期的
到期的 = 池.zrangebyscore('待超时订单', 0, time.time())
for 订单号 in 到期的:
    取消订单(订单号)
    池.zrem('待超时订单', 订单号)
```

比「轮询数据库找超时订单」省事得多。

## 一个实际的组合

购物车项目里用了四种：

```python
# 商品列表缓存 → String
池.setex(f'商品列表:{哈希}', 120, json.dumps(列表))

# 商品详情 → Hash（字段单独改）
池.hset(f'商品:{id}', mapping={'名字': 名, '价格': 价, '库存': 库})

# 浏览量 → String（INCR）
池.incr(f'浏览:{id}')

# 销量榜 → ZSet
池.zincrby('销量榜', 1, f'商品:{id}')

# 已读公告 → Set
池.sadd(f'已读公告:{用户id}', 公告id)
```

## 选择的判断

```
要存整个对象？
  是 → 只读 → String
       要改单个字段 → Hash

要存一组值？
  有序、可重复、要两端操作 → List
  要去重 → Set
  要排序 → ZSet

要计数 → String（INCR）
```

## 一个坑：别用 String 存大列表

```python
# 错：一万个商品塞一个 key
池.set('全部商品', json.dumps(一万个商品))      # 5MB
```

每次读都要反序列化 5MB，而且 Redis 单线程，这个大 key 的操作会阻塞其他请求。

应该：
- 拆成多个 key（按分类、分页）
- 或者干脆不缓存全量，只缓存热点

## 另一个坑：Hash 没法设单个字段的过期

```python
池.hset('商品:1', '价格', '10')
池.expire('商品:1', 300)        # 整个 key 的过期，不是字段
```

Redis 7.4 才有 `HEXPIRE`。之前的版本只能整个 hash 一起过期。

需要字段级过期就用多个 String key。
""",
    标签=["Redis", "数据结构"],
)

加(
    "Celery 的任务没执行，怎么排查",
    "redis-celery",
    "2025-09-30",
    r"""
`发短信.delay(...)` 调了，但短信没发出去。

## 排查顺序

### 一、worker 在跑吗

```bash
celery -A 商店.tasks inspect active
```

```
Error: No nodes replied within time constraint
```

worker 没跑或者连不上 broker。

```bash
ps aux | grep celery
# 或者
docker compose ps | grep worker
```

### 二、任务进队列了吗

```bash
redis-cli -n 0 llen celery
redis-cli -n 0 keys 'celery*'
```

如果队列里有积压，说明 worker 没消费：

```
(integer) 42        ← 42 个任务排队
```

如果队列是 0，任务可能根本没发出去（`delay` 抛异常被吞了）。

### 三、worker 消费的是同一个队列吗

```python
# 生产端
应用 = Celery('商店', broker='redis://127.0.0.1:6379/0')

# worker 启动
celery -A 商店.tasks worker -Q 默认
```

默认队列名叫 `celery`。如果生产端指定了 `queue='短信'`，worker 只监听 `默认` 就收不到。

```python
@应用.task(queue='短信')
def 发短信(...): ...
```

```bash
celery -A 商店.tasks worker -Q 短信,默认
```

### 四、任务名对得上吗

```python
@应用.task(name='我的任务名')
def 发短信(...): ...
```

worker 按**任务名**找函数。生产端发的是 `我的任务名`，worker 里得注册了同名任务。

不写 `name` 时，任务名是 `模块路径.函数名`，比如 `商店.tasks.发短信`。如果生产端和 worker 的模块路径不一致（比如一个用 `商店.tasks`，一个用 `tasks`），就找不到：

```
Received unregistered task of type '商店.tasks.发短信'.
The message has been ignored and discarded.
```

**这个错误日志里有，但要主动去看。**

### 五、任务函数有语法错误

worker 启动时如果 import 失败：

```bash
celery -A 商店.tasks worker --loglevel=info
```

```
ModuleNotFoundError: No module named '商店'
```

或者

```
ImportError: cannot import name 'xxx'
```

worker 起不来，任务自然不执行。

## 一个完整的检查脚本

```bash
#!/bin/bash

echo "=== 1. worker 进程 ==="
ps aux | grep '[c]elery' || echo "没有 celery 进程"

echo "=== 2. broker 连接 ==="
redis-cli -n 0 ping

echo "=== 3. 队列积压 ==="
redis-cli -n 0 llen celery

echo "=== 4. worker 状态 ==="
celery -A 商店.tasks inspect active 2>&1 | head -20

echo "=== 5. 已注册的任务 ==="
celery -A 商店.tasks inspect registered 2>&1 | head -20

echo "=== 6. worker 日志（最近 30 行）==="
tail -30 /var/log/celery/worker.log 2>/dev/null || journalctl -u celery -n 30 --no-pager
```

## 常见的四个原因

### 一、worker 没启动

最基础也最常见。部署时忘了起 worker：

```yaml
# docker-compose.yml 里要有 worker 服务
services:
  worker:
    build: .
    command: celery -A 商店.tasks worker --loglevel=info
```

### 二、连的是不同的 broker

```python
# 生产端
broker='redis://127.0.0.1:6379/0'

# worker 启动时用了环境变量覆盖
CELERY_BROKER_URL=redis://127.0.0.1:6379/1 celery -A 商店.tasks worker
```

两个不同的 db，任务互不可见。

**检查方法**：

```python
# 在两端各打印一次
from 商店.tasks import 应用
print(应用.conf.broker_url)
```

### 三、任务被拒绝

```python
@应用.task(acks_late=True)
def 发短信(...): ...
```

`acks_late` 是「任务执行完才确认」。执行中 worker 崩了，任务会被重新投递 —— 这是好事（不丢任务），但可能重复执行。

反过来 `acks_late=False`（默认）是「收到就确认」，worker 崩了任务就丢了。

### 四、任务超时被 kill

```bash
[ERROR] Task 商店.tasks.发短信[...] raised unexpected:
SoftTimeLimitExceeded()
```

任务超过 `soft_time_limit` 被中断。日志里能找到。

## 一个实际的排查

生产环境 `delay` 了但没执行。

```
1. ps aux | grep celery  → 没进程
2. journalctl -u celery  → 有 "ModuleNotFoundError: 商店"
3. 检查代码 → 新加的一个文件里有语法错误
4. 修掉 → 重启 → 正常
```

**worker 崩了但 systemd 显示 active** —— 因为它是在 import 阶段崩的，进程起来了又退出了，`Restart=always` 让它反复重启。

```bash
systemctl status celery
# Active: activating (auto-restart) (Result: exit-code)
```

状态是 `activating` 不是 `active`，说明在反复重启。

## 一个提醒

`delay()` 不抛异常不代表任务成功了 —— 它只保证「消息投进队列」。

```python
结果 = 发短信.delay('138...', '内容')
print(结果.id)          # 有 ID
print(结果.status)      # PENDING / SUCCESS / FAILURE
```

要确认结果得查 `status` 或者 `result.get()`。但 `get()` 会阻塞，别在 Web 请求里用。

真需要确认的任务，存数据库让前端轮询：

```python
记录 = 任务记录.objects.create(任务ID=结果.id, 状态='排队中')
```

回调里更新状态。
""",
    标签=["Celery", "排查", "队列"],
)

加(
    "Celery 的重试和幂等怎么做对",
    "redis-celery",
    "2025-10-05",
    r"""
短信接口偶尔超时。加重试之后，用户收到两条一样的短信。

## 一、重试的基本写法

```python
@应用.task(bind=True, max_retries=3, default_retry_delay=60)
def 发短信(self, 手机号, 内容):
    try:
        短信服务商.发送(手机号, 内容)
    except 服务商超时 as e:
        raise self.retry(exc=e, countdown=60)
```

`bind=True` 让函数能访问 `self`，`max_retries=3` 最多重试 3 次。

## 二、为什么会重复

时序：

```
第 1 次：请求发出去 → 服务商收到了 → 返回超时 → 我以为失败
第 2 次：重试 → 服务商又收到 → 发了两条
```

**「请求超时」不等于「服务端没处理」。**

这是分布式系统的本质问题 —— 网络不可靠，你无法知道「对方到底做了没有」。

## 三、幂等：让重复执行没副作用

### 方案一：业务去重键

```python
@应用.task(bind=True, max_retries=3)
def 发短信(self, 订单编号, 手机号, 内容):
    去重键 = f'已发短信:{订单编号}'
    if 池.set(去重键, '1', nx=True, ex=3600) is None:
        return '已经发过，跳过'

    try:
        短信服务商.发送(手机号, 内容)
    except 服务商超时 as e:
        池.delete(去重键)      # 失败就把标记删掉，允许重试
        raise self.retry(exc=e)
```

先占位（`nx=True` 只有不存在时才设成功），发成功才保留标记，失败就删掉。

### 方案二：用数据库唯一约束

```python
class 短信记录(models.Model):
    订单 = models.ForeignKey(订单, on_delete=models.CASCADE)
    类型 = models.CharField(max_length=10)      # '下单通知'

    class Meta:
        unique_together = [('订单', '类型')]


@应用.task(bind=True, max_retries=3)
def 发短信(self, 订单编号, 手机号, 内容):
    try:
        记录 = 短信记录.objects.create(订单_id=订单编号, 类型='下单通知')
    except IntegrityError:
        return '已经发过'

    try:
        短信服务商.发送(手机号, 内容)
    except 服务商超时:
        记录.delete()          # 允许重试
        raise
```

数据库的唯一约束是**最可靠的幂等保证** —— 比 Redis 更可靠（Redis 可能丢数据）。

### 方案三：用服务商提供的幂等键

有些短信服务商支持传一个 `request_id`，同 id 的请求只发一次：

```python
短信服务商.发送(手机号, 内容, request_id=f'订单{订单编号}')
```

这是最省事的 —— 把幂等责任交给对方。但不是所有服务商都支持。

## 四、哪些任务必须幂等

| 任务 | 重复执行的后果 |
|---|---|
| 发短信 / 发邮件 | 用户收到多条 |
| 扣库存 | 库存少扣 |
| 加积分 | 积分多给 |
| 生成报表 | 浪费资源，但结果没错 |
| 清理临时文件 | 幂等（删两次没事） |
| 发通知给运营 | 运营收到多条 |

**前三类必须有幂等保护。**

## 五、一个反模式：catch 所有异常就重试

```python
# 危险
@应用.task(bind=True, max_retries=3)
def 发短信(self, ...):
    try:
        ...
    except Exception:
        raise self.retry()
```

参数错、手机号格式不对这类「重试也不会成功」的错误，重试三次就是浪费。

只对「可能是临时故障」的异常重试：

```python
except (服务商超时, 连接错误) as e:
    raise self.retry(exc=e)
```

## 六、重试间隔要递增

```python
@应用.task(bind=True, max_retries=3, default_retry_delay=60)
def 发短信(self, ...):
    try:
        ...
    except 服务商超时 as e:
        # 60s, 120s, 240s
        raise self.retry(exc=e, countdown=60 * 2 ** self.request.retries)
```

固定 60 秒重试三次，服务商如果正在恢复，四次请求都撞上去。

指数退避给对面恢复时间。

## 七、一个完整的实现

```python
from celery import shared_task
from django.db import IntegrityError, transaction

@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def 发下单短信(self, 订单编号):
    from 商店.models import 订单, 短信记录

    try:
        订单对象 = 订单.objects.select_related('用户').get(pk=订单编号)
    except 订单.DoesNotExist:
        return '订单不存在，不重试'

    # 幂等：先占位
    try:
        with transaction.atomic():
            记录 = 短信记录.objects.create(订单=订单对象, 类型='下单通知')
    except IntegrityError:
        return '已经发过'

    try:
        结果 = 短信服务商.发送(
            订单对象.收货手机号,
            f'下单成功，订单号 {订单对象.订单号}',
        )
        记录.服务商返回 = str(结果)[:500]
        记录.save(update_fields=['服务商返回'])
        return '已发送'
    except (服务商超时, 连接错误) as e:
        记录.delete()          # 删掉占位，允许重试
        倒计时 = 60 * 2 ** self.request.retries
        raise self.retry(exc=e, countdown=倒计时)
    except Exception as e:
        记录.错误 = str(e)[:500]
        记录.save(update_fields=['错误'])
        raise          # 其他错误不重试，直接失败
```

关键四点：

1. **数据库唯一约束**做幂等
2. **失败时删掉占位**，允许重试
3. **只对临时性错误重试**
4. **记录失败原因**，便于排查

## 八、一个反思

最早我以为「重试三次」就是健壮了。

后来发现：重试解决了「偶发失败」，但引入了「重复执行」。**幂等和重试是配套的** —— 只加一个会出问题。

判断标准很简单：**这个任务执行两次，结果一样吗？** 不一样就必须做幂等。
""",
    标签=["Celery", "幂等", "重试"],
)

# ══════════════ Git（3 篇）
加(
    "git cherry-pick：把一个提交搬到另一个分支",
    "git",
    "2025-07-10",
    r"""
在开发分支修了个 bug，要把它搬到主分支，但不想带上其它改动。

## 基本用法

```bash
# 在开发分支
git log --oneline
# a1b2c3d 修正购物车合计没算折扣
# d4e5f6g 加了优惠券功能
# 789abcd 商品列表优化

# 切到主分支
git checkout main

# 只把那个提交搬过来
git cherry-pick a1b2c3d
```

主分支上多了一个新提交，内容一样但**哈希不同**。

## 多个提交

```bash
# 一个个列出来
git cherry-pick a1b2c3d 789abcd

# 连续范围（不含左边界）
git cherry-pick d4e5f6g..a1b2c3d
```

## 只要改动不提交

```bash
git cherry-pick -n a1b2c3d
```

`-n`（`--no-commit`）把改动应用到工作区，不自动提交。可以再改改再提交。

## 冲突怎么处理

```bash
$ git cherry-pick a1b2c3d
CONFLICT (content): Merge conflict in 购物车.vue
error: could not apply a1b2c3d... 修正购物车合计没算折扣
```

处理：

```bash
# 1. 解决冲突（编辑文件）
git status                    # 看哪些冲突

# 2. 标记已解决
git add 购物车.vue

# 3. 继续
git cherry-pick --continue

# 或者放弃
git cherry-pick --abort
```

`--abort` 回到 cherry-pick 之前的状态。

## 一个实际场景

紧急 bug 修复：

```bash
# 在开发分支发现 bug
git checkout 功能/优惠券
# ... 修好
git commit -m "修正合计没算折扣"
# a1b2c3d

# 这个 bug 主分支也有，立刻修
git checkout main
git cherry-pick a1b2c3d
git push                # 主分支热修

# 回到开发分支继续
git checkout 功能/优惠券
```

如果之后两条分支要合并，同一个改动会「合并两次」。Git 通常能识别（内容相同的改动不冲突），但可能在历史里看到重复。

另一种做法是**直接在主分支修，再合并回开发分支**：

```bash
git checkout main
git checkout -b 热修/合计
# ... 修
git commit
git checkout main && git merge 热修/合计
git push

git checkout 功能/优惠券
git merge main          # 把热修带进来
```

这样历史更清楚 —— 改动发生在主分支，开发分支从主分支拿。

## cherry-pick 和 rebase 的区别

| | cherry-pick | rebase |
|---|---|---|
| 搬什么 | 指定的几个提交 | 一整条分支的全部提交 |
| 结果 | 目标分支上加几个新提交 | 当前分支的提交接到新基底上 |
| 原分支 | 不变 | 改写到新基底 |

```bash
# cherry-pick：把 a1b2c3d 搬到当前分支
git cherry-pick a1b2c3d

# rebase：把当前分支的提交接到 main 上
git checkout 功能分支
git rebase main
```

## 坑一：cherry-pick 之后原提交还在

```bash
git cherry-pick a1b2c3d      # 主分支上多了一个提交
```

`a1b2c3d` 在开发分支上仍然存在。以后合并时，Git 会看到「同样的改动来自两个不同的提交」，可能不冲突但历史里有重复。

**能用 merge 就用 merge，cherry-pick 留给「只想要一部分」的场景。**

## 坑二：cherry-pick 会有新的哈希

```bash
git cherry-pick a1b2c3d
# 生成 9z8y7x6
```

如果别人已经基于 `a1b2c3d` 工作，两边就分叉了。

## 坑三：别 cherry-pick 一个 merge 提交

```bash
git cherry-pick 合并提交哈希
# error: commit ... is a merge but no -m option was given
```

要指定「保留哪个父」：

```bash
git cherry-pick -m 1 合并提交哈希
```

`-m 1` 是第一个父（通常是被合并进去的分支）。但结果往往不是你想要的 —— merge 提交的 diff 是「两组改动的合并」，挑出来通常没意义。

## 一个检查清单

```
[ ] 确认要搬的提交哈希（git log --oneline）
[ ] 确认目标分支干净（git status）
[ ] cherry-pick 后看 git log 确认
[ ] 跑一次测试（改动换了个基底，可能不兼容）
```

第三、四步别省 —— cherry-pick 成功不代表代码在新分支上能跑。
""",
    标签=["Git", "cherry-pick"],
)

加(
    "git bisect：二分找哪个提交引入了 bug",
    "git",
    "2025-07-18",
    r"""
某个功能昨天还好，今天坏了。中间有二十个提交，哪个坏的？

## 手动二分

```bash
git log --oneline -20
# 一个个 checkout 过去试
```

二十次，很慢。

## git bisect 自动二分

```bash
git bisect start
git bisect bad                 # 当前版本是坏的
git bisect good a1b2c3d        # 这个版本是好的
```

Git 会 checkout 到中间那个提交：

```
Bisecting: 9 revisions left to test after this (roughly 4 steps)
[def0123] 商品列表加筛选
```

然后测试，告诉 Git 结果：

```bash
# 手动测完
git bisect good      # 这个版本正常
# 或
git bisect bad       # 这个版本也坏了
```

Git 继续缩小范围。大约 `log2(20) ≈ 5` 步就找到。

结束后：

```bash
git bisect reset       # 回到原来的分支
```

## 全自动

```bash
git bisect start
git bisect bad HEAD
git bisect good a1b2c3d
git bisect run ./测试脚本.sh
```

`run` 会自动执行脚本，用**退出码**判断：

- `0` → good
- `1-127`（除 125）→ bad
- `125` → 跳过（这个提交没法测，比如编译不过）

## 写一个测试脚本

```bash
#!/bin/bash
# 测试脚本.sh

# 装依赖（每个提交可能有不同的依赖）
pip install -q -r requirements.txt

# 跑那个出问题的测试
python manage.py test 商店.tests.test_购物车.测合计
```

脚本要满足：

1. **不依赖交互**
2. **每次都能干净地跑**
3. **退出码准确**

## 一个实际的例子

「购物车合计少算了一件」。

```bash
git bisect start
git bisect bad HEAD
git bisect good 上周的标签
git bisect run python -m pytest 商店/test_购物车.py::test_合计
```

输出：

```
running python -m pytest ...
Bisecting: 9 revisions left to test after this
...
Bisecting: 0 revisions left to test after this
9f8e7d6 is the first bad commit
commit 9f8e7d6
Author: 我
Date: ...

    优化购物车合计计算
```

`9f8e7d6` 就是引入 bug 的提交。

```bash
git show 9f8e7d6
```

看到 `sum(项.价格 * 项.数量 for 项 in 项们 if 项.选中)` 里 `if 项.选中` 被删了 —— 所以没选中的也被排除，合计偏小。

## 什么时候用

- 一个可复现的 bug（能用脚本测）
- 线性历史（有合并提交时 bisect 也能用，但结果可能不够准）
- 提交数量多（十个以内手动更快）

## 一个坑：依赖变化

```bash
git bisect run ./测试.sh
```

早期提交的依赖和现在不同。测试脚本里要**每次都装依赖**：

```bash
#!/bin/bash
pip install -q -r requirements.txt || exit 125
python manage.py test xxx
```

`|| exit 125` 表示「装不上就跳过这个提交」，不要让 bisect 误判为 bad。

## 另一个坑：数据库状态

测试要干净的数据库。Django 的测试框架每次重建，没问题。但如果有依赖外部数据（比如手工插的数据），bisect 到早期提交时那部分数据可能不存在。

改成一个自包含的测试：

```python
def 测合计(TestCase):
    def setUp(self):
        # 测试自己造数据，不依赖已有的
        self.商品 = 商品.objects.create(名字='牛奶', 价格=10)
```

## 什么时候别用 bisect

- bug 只在生产环境出现（本地测不出来）
- 依赖外部服务（每个提交都调不通）
- 提交很少（五个以内手动看更快）

## 一个实际收益

那次 bisect 用了 6 步（20 个提交），大约 8 分钟。

手动一个个试的话，假设平均试到第 10 个才找到，每个 30 秒，是 5 分钟 —— 差不多。

但**提交多的时候差距就大了**：100 个提交，bisect 只要 7 步，手动平均 50 次。

## 一个替代：git log 的 -S

```bash
git log -S "if 项.选中" --oneline
```

`-S` 找「新增或删除某段字符串」的提交。知道是哪个字符串没了，能直接定位。

```bash
git log -L :合计:购物车.py
```

`-L` 追踪某个函数的历史。但慢，适合小范围。

先试 `-S`，找不到再用 bisect。
""",
    标签=["Git", "bisect", "排查"],
)

加(
    "git log 的几个实用参数",
    "git",
    "2025-08-02",
    r"""
`git log` 默认输出太多，几个参数能让它变得有用。

## 一、一行一个

```bash
git log --oneline
```

```
a1b2c3d 修正购物车合计没算折扣
d4e5f6g 加了优惠券功能
789abcd 商品列表优化
```

## 二、看分支图

```bash
git log --oneline --graph --all
```

```
* a1b2c3d (HEAD -> main) 修正购物车合计
*   d4e5f6g Merge branch '功能/优惠券'
|\
| * 9z8y7x6 加了优惠券功能
| * 1a2b3c4 优惠券表结构
|/
* 789abcd 商品列表优化
```

`--all` 显示所有分支，`--graph` 画图。

## 三、只看某人的提交

```bash
git log --author="张三"
git log --author="zhang"          # 模糊匹配
```

## 四、按时间

```bash
git log --since="2025-08-01"
git log --since="2 weeks ago"
git log --until="2025-07-31"
git log --after="2025-08-01" --before="2025-08-15"
```

`--since` / `--after` 是同义词。

## 五、按文件

```bash
git log -- 购物车.py              # 只这几个文件的历史（注意 --）
git log -- 商店/                  # 整个目录
git log --stat -- 购物车.py        # 带改动统计
```

`--` 后面是路径，前面是选项。不写 `--` 时 Git 可能把文件名当成分支名。

## 六、按内容

```bash
# 找「哪个提交加了/删了这段字符串」
git log -S "if 项.选中" --oneline

# 找「哪个提交改了包含这个正则的行」
git log -G "def 合计" --oneline

# 追踪某个函数的完整演变
git log -L :合计:购物车.py
```

`-S` 最好用 —— 记得某个标识符，能直接定位。

## 七、看某个提交

```bash
git show a1b2c3d                  # 完整改动
git show a1b2c3d --stat           # 只统计
git show a1b2c3d:购物车.py         # 那个版本的文件内容
git show a1b2c3d^:购物车.py        # 上一个版本的文件内容（^ 是父提交）
```

第四个特别有用 —— 对比两个版本的文件：

```bash
diff <(git show a1b2c3d^:购物车.py) <(git show a1b2c3d:购物车.py)
```

## 八、格式化输出

```bash
git log --pretty=format:"%h %ad %s" --date=short
```

```
a1b2c3d 2025-08-02 修正购物车合计
d4e5f6g 2025-08-01 加了优惠券功能
```

常用占位符：

| 占位符 | 含义 |
|---|---|
| `%h` | 短哈希 |
| `%H` | 完整哈希 |
| `%ad` | 作者时间 |
| `%cd` | 提交时间 |
| `%an` | 作者名 |
| `%s` | 标题 |
| `%b` | 正文 |

## 九、统计

```bash
# 每个人贡献了多少次提交
git shortlog -sn --all

# 某个文件被谁改得最多
git log --format='%an' -- 购物车.py | sort | uniq -c | sort -rn

# 某个时间段改了多少行
git log --since="2025-08-01" --stat --oneline | tail -1
```

## 十、搜索提交信息

```bash
git log --grep="优惠券"
git log --grep="优惠券" --grep="折扣" --all-match      # 两个词都要有
```

## 一个组合

「最近两周我改了什么」：

```bash
git log --author="我" --since="2 weeks ago" --oneline --stat
```

「哪个提交动过这个文件，带时间」：

```bash
git log --format="%h %ad %s" --date=short -- 购物车.py
```

「这个 bug 是什么时候引入的（按关键词）」：

```bash
git log -S "项.选中" --oneline --all
```

## 一个配置

```bash
git config --global alias.lg "log --oneline --graph --all --decorate"
```

之后 `git lg` 就是带图的日志。

再配几个：

```bash
git config --global alias.st "status -sb"
git config --global alias.undo "reset --soft HEAD~1"
git config --global alias.last "log -1 --stat"
```

`git undo` 撤销最近一次提交但保留改动 —— 比记 `reset --soft HEAD~1` 方便。

## 一个坑：log 默认分页

```bash
git log | grep "优惠券"
```

输出太多时进入 `less` 分页，`grep` 失效（被分页器接管）。

```bash
git log --no-pager | grep "优惠券"

# 或者设成自动
git config --global core.pager ""
```

`--no-pager` 更稳 —— 只在需要时关掉分页。
""",
    标签=["Git", "log", "排查"],
)

输出 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_清单_16.json")
with open(输出, "w", encoding="utf-8") as f:
    json.dump(清单, f, ensure_ascii=False, indent=2)

print(f"生成 {输出}  共 {len(清单)} 篇")
总 = 0
for 项 in 清单:
    字 = len(re.sub(r"\s", "", 项["正文"]))
    总 += 字
    print(f"  {项['日期']}  {项['分类']:12} {字:5}字  {项['标题']}")
print(f"\n共 {总} 字")
