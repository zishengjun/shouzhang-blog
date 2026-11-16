# -*- coding: utf-8 -*-
"""第七批（续）：2025-09 ~ 2025-11，Redis + Celery + Docker + CI/CD。"""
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


加(
    "Redis 缓存：为什么缓存了反而更慢",
    "redis-celery",
    "2025-09-03",
    r"""
给商品详情加了 Redis 缓存，接口从 80ms 变成 120ms。加了缓存反而慢。

## 第一版：缓存整个结果

```python
import json
import redis

池 = redis.Redis(host='127.0.0.1', port=6379, decode_responses=True)

async def 取商品(编号):
    缓存 = 池.get(f'商品:{编号}')
    if 缓存:
        return json.loads(缓存)

    商品 = await 数据库.取商品(编号)
    池.setex(f'商品:{编号}', 300, json.dumps(商品, default=str))
    return 商品
```

## 问题一：数据库本身很快

单条商品查询走主键索引，只要 3ms。而 Redis 往返 0.5ms 加上 `json.loads` 反序列化，大对象可能要 5-10ms。

缓存不是免费的。查询本身很快的时候，加缓存是纯亏损。

## 问题二：JSON 序列化开销

商品对象有 30 个字段，序列化 + 反序列化约 1-2ms。如果每次都做一遍，成本超过省下的 2ms。

## 什么该缓存

- 昂贵的查询：多表 JOIN、聚合统计、全表扫描
- 被频繁请求的数据：首页、热门商品
- 计算密集的结果：推荐列表、排行榜

不应该缓存：

- 单条主键查询（本来就快）
- 数据变动频繁的（缓存一直在失效）
- 强一致性要求的（比如库存）

## 一个正确的例子

商品列表页要 JOIN 分类、统计评论数、算销量排名：

```python
async def 取商品列表(分类, 页, 每页):
    键 = f'商品列表:{分类}:{页}:{每页}'
    缓存 = 池.get(键)
    if 缓存:
        return json.loads(缓存)

    # 这个查询要 200ms
    商品们 = await 数据库.聚合查商品列表(分类, 页, 每页)
    池.setex(键, 60, json.dumps(商品们, default=str))
    return 商品们
```

200ms 变成 5ms。这才有意义。

## 缓存穿透：查不存在的数据

```python
取商品(99999999)   # 数据库没有，缓存也没有
```

每次都没命中，全部打到数据库。

**修法一：缓存空值**

```python
商品 = await 数据库.取商品(编号)
if 商品 is None:
    池.setex(f'商品:{编号}', 60, 'NULL')     # 短一点
    return None
```

**修法二：布隆过滤器**

把所有存在的编号放进过滤器，查询前先判断：

```python
from pybloom_live import BloomFilter

过滤器 = BloomFilter(capacity=1000000, error_rate=0.001)

if 编号 not in 过滤器:
    return None     # 一定不存在，不查库
```

布隆过滤器说「不存在」就一定不存在，说「存在」可能误判。

## 缓存击穿：热点 key 过期瞬间

首页的 key 刚好过期，一万个请求同时发现缓存没了，同时查库。

**修法一：互斥锁**

```python
import time

def 取或回填(键, 加载函数, 过期=300):
    值 = 池.get(键)
    if 值:
        return json.loads(值)

    锁键 = f'锁:{键}'
    if 池.set(锁键, '1', nx=True, ex=5):     # 抢锁，5 秒过期防死锁
        try:
            值 = 加载函数()
            池.setex(键, 过期, json.dumps(值, default=str))
            return 值
        finally:
            池.delete(锁键)
    else:
        # 没抢到锁，等一下再读缓存
        for _ in range(50):
            time.sleep(0.1)
            值 = 池.get(键)
            if 值:
                return json.loads(值)
        return 加载函数()      # 兜底，直接查库
```

只有一个请求查库，其它等它回填。

**修法二：逻辑过期**

缓存里存一个「逻辑过期时间」，不设 Redis 的实际 TTL。读到过期数据时先返回旧的，同时异步刷新。

```python
def 取(键):
    值 = 池.get(键)
    if not 值:
        return None
    数据 = json.loads(值)
    if 数据['过期时间'] < time.time():
        后台刷新(键)      # 异步刷新，当前请求还返回旧数据
    return 数据['内容']
```

用户体验上「永远命中」，代价是可能返回几秒前的数据。

## 缓存雪崩：大批 key 同时过期

统一设置 300 秒过期，到点全部失效。

**修法：过期时间加随机**

```python
import random

池.setex(键, 300 + random.randint(0, 60), 值)
```

## 与数据库的一致性

改了商品价格，缓存里还是旧的。

### 一、先更库再删缓存（推荐）

```python
async def 改价格(编号, 新价):
    await 数据库.更新(编号, 价格=新价)
    池.delete(f'商品:{编号}')
```

为什么是删而不是更新：并发下两个请求都改价格，更新缓存可能后写的先执行，留下错的值。删掉让下次读时重建，虽然多一次查询，但不会错。

### 二、延迟双删

```python
async def 改价格(编号, 新价):
    池.delete(f'商品:{编号}')          # 先删
    await 数据库.更新(编号, 价格=新价)
    await asyncio.sleep(0.5)          # 等主从同步
    池.delete(f'商品:{编号}')          # 再删
```

防「更新期间有请求把旧值又写回缓存」。

### 三、接受短暂不一致

商品价格、浏览量这类，几秒延迟用户感觉不到。不要为此上复杂方案。

## 一个实际的取舍

| 数据 | 缓存吗 | TTL |
|---|---|---|
| 商品详情 | 是 | 5 分钟 |
| 商品列表 | 是 | 1 分钟 |
| 库存 | 否 | 直接查库，要准 |
| 订单状态 | 是 | 10 秒 |
| 用户信息 | 是 | 10 分钟 |
| 浏览量 | 是 | 永久 + 定时落库 |

## 加缓存前的三个问题

1. 这个查询真的慢吗？（先测，别猜）
2. 数据多久变一次？（秒级变的不适合缓存）
3. 不一致能不能接受？（库存不能，商品描述能）

三个都过关再上。
""",
    标签=["Redis", "缓存"],
)

加(
    "Celery：把慢任务从请求里踢出去",
    "redis-celery",
    "2025-09-10",
    r"""
下单后要发短信、写审计日志、更新推荐模型。这些加起来 1.5 秒，用户等不了。

## 问题

```python
@app.post('/下单/')
async def 下单(数据: 订单入参):
    订单 = await 创建订单(数据)
    发短信(订单.手机号, f'下单成功，订单号{订单.id}')     # 0.8s
    写审计日志(订单)                                      # 0.3s
    更新推荐模型(订单)                                    # 0.4s
    return {'订单号': 订单.id}
```

接口响应 1.5 秒，其中 1.4 秒用户根本不关心。

## 拆成异步任务

**tasks.py**

```python
from celery import Celery

应用 = Celery(
    '商店',
    broker='redis://127.0.0.1:6379/0',
    backend='redis://127.0.0.1:6379/1',
)

应用.conf.update(
    task_serializer='json',
    result_serializer='json',
    accept_content=['json'],
    timezone='Asia/Shanghai',
    enable_utc=False,
)


@应用.task
def 发短信(手机号, 内容):
    # 实际调短信服务商
    ...

@应用.task
def 写审计日志(订单编号, 内容):
    ...

@应用.task
def 更新推荐模型(订单编号):
    ...
```

**接口**

```python
@app.post('/下单/')
async def 下单(数据: 订单入参):
    订单 = await 创建订单(数据)
    发短信.delay(订单.手机号, f'下单成功，订单号{订单.id}')
    写审计日志.delay(订单.id, '下单')
    更新推荐模型.delay(订单.id)
    return {'订单号': 订单.id}
```

响应从 1500ms 降到 60ms。

## 启动 worker

```bash
celery -A tasks worker --loglevel=info --concurrency=4
```

Windows 上要加：

```bash
celery -A tasks worker --loglevel=info --pool=solo
```

Windows 不支持 Celery 默认的 prefork 模型，要换 `solo`（单进程）或 `threads`。

## 任务状态

`backend` 配了之后能查结果：

```python
结果 = 发短信.delay('13800138000', '测试')
结果.id          # 任务 ID
结果.status      # PENDING / STARTED / SUCCESS / FAILURE
结果.get(timeout=10)   # 阻塞等结果
```

`result.get()` 会阻塞，Web 请求里别用。任务状态应该存到数据库让前端轮询。

## 重试

```python
@应用.task(bind=True, max_retries=3, default_retry_delay=60)
def 发短信(self, 手机号, 内容):
    try:
        短信服务商.发送(手机号, 内容)
    except 服务商超时 as e:
        raise self.retry(exc=e, countdown=60)
```

失败后 60 秒重试，最多 3 次。`bind=True` 让函数能访问 `self`。

## 定时任务

```python
from celery.schedules import crontab

应用.conf.beat_schedule = {
    '每天清理过期优惠券': {
        'task': 'tasks.清理优惠券',
        'schedule': crontab(hour=3, minute=0),      # 每天 3:00
    },
    '每十分钟同步库存': {
        'task': 'tasks.同步库存',
        'schedule': 600.0,                          # 秒
    },
}
```

要单独起一个 beat 进程：

```bash
celery -A tasks beat --loglevel=info
```

beat 负责「到点发任务」，worker 负责「执行任务」，两个都要跑。

## 几个坑

### 一、任务里查数据库要用同步 ORM

Celery worker 不是 async 环境。用 Django ORM 直接查：

```python
@应用.task
def 更新推荐模型(订单编号):
    from 商店.models import 订单
    订单对象 = 订单.objects.get(pk=订单编号)     # 同步查询
    ...
```

不要 `await`。任务里真要调异步代码，用 `asyncio.run()` 包一下。

### 二、任务参数要能 JSON 序列化

```python
# 错
发短信.delay(订单对象, '内容')     # 不能传 ORM 对象

# 对
发短信.delay(订单.id, '内容')
```

传 ID，任务里再查。也避免了「传的数据已经过期」的问题。

### 三、任务可能重复执行

worker 崩了重启，同一个任务可能被执行两次。所以任务要幂等：

```python
@应用.task
def 发短信(订单编号, 内容):
    if 已发过(订单编号):
        return '已经发过，跳过'
    真的发短信(订单编号, 内容)
    标记已发(订单编号)
```

### 四、别在任务里等太久

Celery 默认没有超时。任务卡住了会一直占着 worker：

```python
@应用.task(time_limit=300, soft_time_limit=240)
def 导出报表(条件):
    ...
```

`soft_time_limit` 抛 `SoftTimeLimitExceeded` 让任务自己处理，`time_limit` 是硬杀。

## 职责划分

```
Web 进程：处理请求，60ms 内返回
Celery worker：做慢活（发短信、导出、图片处理、爬数据）
Celery beat：定时触发
Redis：消息队列（broker）+ 结果存储（backend）
```

## 什么时候不该用 Celery

- 任务很简单、量很小（用 `threading` 或者 FastAPI 的 `BackgroundTasks` 就够）
- 没有 Redis/RabbitMQ（要额外维护一个服务）
- 任务必须同步完成才能返回（比如支付回调要先扣库存）

FastAPI 自带的方案：

```python
from fastapi import BackgroundTasks

@app.post('/下单/')
async def 下单(数据: 订单入参, 后台: BackgroundTasks):
    订单 = await 创建订单(数据)
    后台.add_task(发短信, 订单.手机号, '下单成功')
    return {'订单号': 订单.id}
```

简单够用，但没有重试、没有持久化、进程重启任务就丢。真业务还是 Celery。
""",
    标签=["Celery", "异步任务", "Redis"],
)

加(
    "Docker 从 Dockerfile 到跑起来",
    "docker",
    "2025-10-08",
    r"""
## 为什么需要

本地跑得好好的，换台机器就报 `ModuleNotFoundError`、Python 版本不对、MySQL 连不上。

Docker 把「应用 + 依赖 + 运行时」打成一个包，到哪都一样。

## 一个 Django 的 Dockerfile

```dockerfile
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    TZ=Asia/Shanghai

WORKDIR /app

# 先只拷依赖清单，这样改代码不会让依赖层失效
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 再拷代码
COPY . .

EXPOSE 8000

CMD ["gunicorn", "商店.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "4"]
```

## 构建和运行

```bash
docker build -t 商店:1.0 .
docker run -d --name 商店 -p 8000:8000 商店:1.0
docker logs -f 商店
docker exec -it 商店 bash
```

## 每行的意思

**FROM python:3.12-slim**

`slime` 是精简版（约 130MB），`alpine` 更小（约 50MB）但 pip 装某些包要编译，反而慢。

**ENV PYTHONDONTWRITEBYTECODE=1**

不生成 `.pyc` 文件，镜像干净点。

**ENV PYTHONUNBUFFERED=1**

Python 输出不缓冲，`docker logs` 能实时看到 print。

**WORKDIR /app**

之后所有相对路径都相对它。

**先 COPY requirements.txt 再 COPY . .**

Docker 按层缓存。依赖清单没变时，`pip install` 那层直接用缓存。如果先 `COPY . .`，改一行代码就会让依赖重装一遍。

**--no-cache-dir**

不保留 pip 的下载缓存，镜像小一些。

## .dockerignore

```
__pycache__/
*.pyc
.git/
.env
venv/
node_modules/
上传/
备份/
*.log
```

不加的话：
- `.git` 可能几百 MB
- `.env` 里有密钥，会打进镜像
- `venv` 和容器里的 Python 环境冲突

## 环境变量

```bash
docker run -d \
  -e DATABASE_HOST=mysql \
  --env-file .env \
  商店:1.0
```

不要把密码写在 Dockerfile 里。`docker history` 能看到每一层的命令，等于公开。

## 端口映射

```bash
-p 8000:8000                    # 宿主 8000 → 容器 8000
-p 127.0.0.1:8000:8000          # 只绑本地，外网访问不到
```

## 卷挂载

容器删了，里面的数据也没了。要持久化：

```bash
docker run -v 商店上传:/app/上传 商店:1.0        # 命名卷
docker run -v /host/上传:/app/上传 商店:1.0     # 绑定挂载
```

命名卷由 Docker 管理，位置在 `/var/lib/docker/volumes/`。
绑定挂载直接映射宿主机路径，开发时改代码立刻生效。

## 多阶段构建

编译依赖（比如装 `mysqlclient` 要 gcc）但运行时不需要：

```dockerfile
FROM python:3.12-slim AS 构建

RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc default-libmysqlclient-dev pkg-config

WORKDIR /app
COPY requirements.txt .
RUN pip install --user --no-cache-dir -r requirements.txt


FROM python:3.12-slim

WORKDIR /app
COPY --from=构建 /root/.local /root/.local
COPY . .

ENV PATH=/root/.local/bin:$PATH
EXPOSE 8000
CMD ["gunicorn", "商店.wsgi:application", "--bind", "0.0.0.0:8000"]
```

最终镜像里没有 gcc、没有编译头文件。体积能从 600MB 降到 200MB。

## 常用命令

```bash
docker ps                      # 运行中的容器
docker ps -a                   # 包括已停止的
docker images                  # 本地镜像
docker logs 容器名 -f --tail 100
docker exec -it 容器名 bash
docker stop 容器名 && docker rm 容器名
docker rmi 镜像名
docker system prune -a         # 清理没用的东西（慎用）
```

## 几个坑

### 一、容器里连不上 localhost 的 MySQL

容器有自己的网络命名空间。`127.0.0.1` 在容器里指容器自己。

```python
# 错
数据库主机 = '127.0.0.1'

# 对
数据库主机 = 'host.docker.internal'      # Docker Desktop
数据库主机 = '172.17.0.1'                # Linux 默认网桥
数据库主机 = 'mysql'                     # docker compose 里用服务名
```

### 二、镜像越来越大

```bash
docker images
```

一个 Django 镜像 1.2GB。原因通常是：

- 用了 `python:3.12` 而不是 `slim`
- `COPY . .` 把 `.git`、`venv`、上传的文件都拷进去了
- 没有 `--no-cache-dir`
- 单阶段构建，编译工具留下来了

### 三、改了代码镜像没变

Docker 按层缓存。改代码后要重建：

```bash
docker build -t 商店:1.0 .
```

### 四、容器启动就退出

```bash
docker ps -a
# 状态 Exited (1)
docker logs 容器名
```

常见原因：`CMD` 路径不对、数据库连不上、权限问题。

## 和虚拟环境的区别

| | venv | Docker |
|---|---|---|
| 隔离 | 只隔离 Python 包 | 隔离整个系统 |
| 系统依赖 | 共享宿主机 | 独立 |
| 可移植 | 换机器可能要重装 | 到处都能跑 |
| 体积 | 几十 MB | 几百 MB |
| 启动速度 | 立即 | 1-5 秒 |

venv 解决「包版本冲突」，Docker 解决「环境完全一致」。两个都用才对。
""",
    标签=["Docker", "镜像", "部署"],
)

加(
    "Docker Compose：一次起三个服务",
    "docker",
    "2025-10-15",
    r"""
单个 `docker run` 参数一多就记不住，而且 Web、数据库、Redis 要互相能访问。用 Compose。

## docker-compose.yml

```yaml
services:
  mysql:
    image: mysql:8.0
    environment:
      MYSQL_ROOT_PASSWORD: 根密码
      MYSQL_DATABASE: 商店
      MYSQL_USER: 商店
      MYSQL_PASSWORD: 数据库密码
    volumes:
      - 数据库数据:/var/lib/mysql
    healthcheck:
      test: ["CMD", "mysqladmin", "ping", "-h", "localhost"]
      interval: 5s
      timeout: 3s
      retries: 10

  redis:
    image: redis:7-alpine
    volumes:
      - 缓存数据:/data
    command: redis-server --appendonly yes

  web:
    build: .
    ports:
      - "8000:8000"
    environment:
      DATABASE_HOST: mysql
      DATABASE_NAME: 商店
      DATABASE_USER: 商店
      DATABASE_PASSWORD: 数据库密码
      REDIS_HOST: redis
    volumes:
      - ./上传:/app/上传
      - ./静态收集:/app/静态收集
    depends_on:
      mysql:
        condition: service_healthy
      redis:
        condition: service_started
    command: >
      sh -c "python manage.py migrate --noinput &&
             python manage.py collectstatic --noinput &&
             gunicorn 商店.wsgi:application --bind 0.0.0.0:8000 --workers 4"

  worker:
    build: .
    environment:
      DATABASE_HOST: mysql
      REDIS_HOST: redis
    depends_on:
      mysql:
        condition: service_healthy
      redis:
        condition: service_started
    command: celery -A 商店.tasks worker --loglevel=info --concurrency=4

volumes:
  数据库数据:
  缓存数据:
```

## 关键几点

### 一、服务名就是主机名

`DATABASE_HOST: mysql` —— `mysql` 是上面那个服务的名字。Compose 会自动建一个网络，服务之间用服务名互相访问。

不用写 IP，不用管容器 IP 变化。

### 二、healthcheck + condition

```yaml
depends_on:
  mysql:
    condition: service_healthy
```

只写 `depends_on: [mysql]` 只保证启动顺序，不保证 MySQL 已经能接受连接。MySQL 启动要几秒，web 先起来就会报连接失败。

`healthcheck` + `service_healthy` 保证真的就绪了。

### 三、两种卷

```yaml
volumes:
  - 数据库数据:/var/lib/mysql      # 命名卷，down 不会删
  - ./上传:/app/上传               # 绑定挂载，改文件立刻生效
```

命名卷要 `docker compose down -v` 才删。

## 常用命令

```bash
docker compose up -d              # 后台启动
docker compose up -d --build      # 重新构建再启动
docker compose ps                 # 状态
docker compose logs -f web        # 看日志
docker compose exec web bash      # 进容器
docker compose down               # 停止并删除容器（保留卷）
docker compose down -v            # 连卷一起删（数据全没了）
docker compose restart web        # 重启单个服务
```

## 开发用和部署用分开

`docker-compose.override.yml` 会自动和主文件合并，适合放开发配置：

```yaml
services:
  web:
    volumes:
      - .:/app                                        # 代码挂进去
    command: python manage.py runserver 0.0.0.0:8000   # 用开发服务器
```

部署时明确指定，不加载 override：

```bash
docker compose -f docker-compose.yml up -d
```

## 几个坑

### 一、代码改了容器里没变

如果是 `COPY . .` 打进镜像的，必须重建：

```bash
docker compose up -d --build
```

开发时用绑定挂载 `- .:/app` 就不用重建。

### 二、数据库连不上

```
django.db.utils.OperationalError: (2002, "Can't connect to MySQL server on 'mysql' (111)")
```

排查：

```bash
docker compose ps                     # mysql 是不是 healthy
docker compose logs mysql             # 看错误
docker compose exec web ping mysql    # 网络能不能通
```

通常是 MySQL 还没初始化完。

### 三、改了环境变量没生效

`docker compose up -d` 不会重建容器，环境变量不会更新：

```bash
docker compose up -d --force-recreate
```

### 四、Windows 上文件权限

容器里跑 Linux 用户，挂载 Windows 目录时权限可能对不上：

```
PermissionError: [Errno 13] Permission denied: '/app/上传'
```

用命名卷代替绑定挂载，或者在 Dockerfile 里 `chown` 好目录。

### 五、镜像构建很慢

每次都重新 `pip install`。原因是 `COPY . .` 在 `pip install` 之前：

```dockerfile
# 错
COPY . .
RUN pip install -r requirements.txt

# 对
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .
```

## 一个实际的部署流程

```bash
git pull
docker compose up -d --build
docker compose logs -f web
```

`command` 里带了 `migrate`，启动时自动执行。

## 什么时候不用 Compose

- 只有一个服务，`docker run` 就够
- 已经在用 Kubernetes（Compose 只是本地开发用）
- 生产环境有别的编排工具

本地开发 + 小项目部署，Compose 是最省事的方案。一个 yml 描述整个系统，换机器 `git clone` + `docker compose up` 就能跑。
""",
    标签=["Docker", "Compose", "部署"],
)

加(
    "GitHub Actions：每次推送自动跑测试",
    "ci-cd",
    "2025-11-05",
    r"""
手动跑测试总会漏。推到远端自动跑。

## 一个最小的 workflow

`.github/workflows/测试.yml`：

```yaml
name: 测试

on:
  push:
    branches: [main]
  pull_request:
    branches: [main]

jobs:
  测试:
    runs-on: ubuntu-latest

    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-python@v5
        with:
          python-version: '3.12'
          cache: 'pip'

      - name: 装依赖
        run: |
          python -m pip install --upgrade pip
          pip install -r requirements.txt

      - name: 跑测试
        run: python manage.py test
```

推送后 GitHub 自动跑，结果在仓库的 Actions 标签页。

## 各段的意思

**on:** 触发条件

```yaml
on:
  push:
    branches: [main, 开发]
    paths-ignore: ['**.md']        # 只改文档不跑
  pull_request:
    branches: [main]
  schedule:
    - cron: '0 3 * * *'            # 每天 3 点
  workflow_dispatch:                # 手动触发
```

**runs-on:** 运行环境

```yaml
runs-on: ubuntu-latest      # 最常用
runs-on: windows-latest
runs-on: macos-latest
```

**steps:** 按顺序执行的步骤。任一 step 失败整体就失败。

## 带数据库的测试

Django 测试要连数据库：

```yaml
jobs:
  测试:
    runs-on: ubuntu-latest

    services:
      mysql:
        image: mysql:8.0
        env:
          MYSQL_ROOT_PASSWORD: root
          MYSQL_DATABASE: 商店测试
          MYSQL_USER: 商店
          MYSQL_PASSWORD: 密码
        ports:
          - 3306:3306
        options: >-
          --health-cmd="mysqladmin ping -h localhost"
          --health-interval=5s
          --health-timeout=3s
          --health-retries=10

    env:
      DATABASE_HOST: 127.0.0.1
      DATABASE_NAME: 商店测试
      DATABASE_USER: 商店
      DATABASE_PASSWORD: 密码

    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.12'
      - run: pip install -r requirements.txt
      - run: python manage.py test
```

`services` 会在 job 运行时启动一个 MySQL 容器，测试完销毁。`options` 里的健康检查保证 MySQL 真的就绪了才跑测试。

## 缓存加速

```yaml
- uses: actions/setup-python@v5
  with:
    python-version: '3.12'
    cache: 'pip'
```

Node 项目：

```yaml
- uses: actions/setup-node@v4
  with:
    node-version: '20'
    cache: 'npm'
```

缓存之后依赖安装从 60 秒降到 5 秒。

## 多版本测试矩阵

```yaml
jobs:
  测试:
    runs-on: ubuntu-latest
    strategy:
      matrix:
        python-version: ['3.10', '3.11', '3.12']
      fail-fast: false

    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: ${{ matrix.python-version }}
      - run: pip install -r requirements.txt
      - run: python manage.py test
```

三个版本并行跑，每个都是独立任务。

## 代码检查

```yaml
  格式检查:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.12'

      - run: pip install ruff
      - run: ruff check .
      - run: ruff format --check .
```

`ruff` 比 `flake8` + `black` + `isort` 快一个数量级。

## 自动部署

推 main 后自动部署：

```yaml
  部署:
    needs: 测试              # 测试通过才部署
    if: github.ref == 'refs/heads/main'
    runs-on: ubuntu-latest

    steps:
      - name: SSH 部署
        uses: appleboy/ssh-action@v1
        with:
          host: ${{ secrets.主机 }}
          username: ${{ secrets.用户名 }}
          key: ${{ secrets.私钥 }}
          script: |
            cd /var/www/商店
            git pull
            docker compose up -d --build
```

`secrets` 在仓库 Settings → Secrets and variables → Actions 里配，不会出现在日志里。

## 几个坑

### 一、密钥不能写进 yml

```yaml
# 错
password: 数据库密码

# 对
password: ${{ secrets.数据库密码 }}
```

### 二、needs 才能保证顺序

不写 `needs`，两个 job 并行跑，部署可能在测试失败时也执行。

### 三、workflow 文件缩进错

YAML 对缩进敏感。两个空格，不能用 Tab。本地验证：

```bash
pip install yamllint
yamllint .github/workflows/
```

### 四、忘了 actions/checkout

```yaml
steps:
  - run: python manage.py test     # 报错：找不到 manage.py
```

没有 checkout，工作目录是空的。第一步永远是 `- uses: actions/checkout@v4`。

## 一个精简但够用的完整版

```yaml
name: 检查与测试

on:
  push:
    branches: [main]
  pull_request:

jobs:
  检查:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.12'
          cache: 'pip'
      - run: pip install ruff
      - run: ruff check .
      - run: ruff format --check .

  测试:
    runs-on: ubuntu-latest
    needs: 检查
    services:
      mysql:
        image: mysql:8.0
        env:
          MYSQL_ROOT_PASSWORD: root
          MYSQL_DATABASE: 商店测试
        ports: ['3306:3306']
        options: --health-cmd="mysqladmin ping -h localhost" --health-interval=5s --health-retries=10
    env:
      DATABASE_HOST: 127.0.0.1
      DATABASE_NAME: 商店测试
      DATABASE_USER: root
      DATABASE_PASSWORD: root
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.12'
          cache: 'pip'
      - run: pip install -r requirements.txt
      - run: python manage.py test
```

先检查格式，过了再跑测试，省下测试环境的时间。
""",
    标签=["CI/CD", "GitHub Actions", "自动化"],
)

输出 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_清单_07b.json")
with open(输出, "w", encoding="utf-8") as f:
    json.dump(清单, f, ensure_ascii=False, indent=2)

print(f"生成 {输出}  共 {len(清单)} 篇")
for 项 in 清单:
    字 = len(re.sub(r"\s", "", 项["正文"]))
    print(f"  {项['日期']}  {项['分类']:12} {字:5}字  {项['标题']}")
