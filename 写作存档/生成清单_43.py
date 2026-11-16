# -*- coding: utf-8 -*-
"""第四十三批：补 Redis-Celery / 构建工具（各 12 篇）+ CI-CD / Git / TypeScript（各 13）。

正文里不出现三个连续引号。
"""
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


# ══════════════ Redis / Celery（12 → 14）
加(
    "Redis 的键设计：命名、过期、批量",
    "redis-celery",
    "2025-11-18",
    r"""
键名随手起，三个月后自己都不知道 `a1` 是什么。

## 一、命名规范

```
业务:实体:标识:字段
```

```python
池.setex('商品:123', 300, ...)                # 商品详情
池.setex('商品列表:生鲜:1:20', 60, ...)        # 列表（分类:页:每页）
池.hset('用户:1:资料', ...)                    # 用户资料
池.setex('浏览:商品:123', 86400, 计数)         # 浏览量
池.zadd('销量榜:2025-11', {...})              # 按月分榜
```

**几个原则**：

| 原则 | 反例 | 正例 |
|---|---|---|
| 分隔符一致 | `商品_123` / `商品-123` | 都用 `:` |
| 不用缩写 | `usr:1` | `用户:1` |
| 带上可变的维度 | `列表` | `列表:生鲜:1` |
| 全小写或全一致 | `Goods:1` | `商品:1` |

## 二、为什么要带「维度」

```python
# 差：不同分类的列表互相覆盖
池.setex('商品列表', 60, 数据)

# 好
池.setex(f'商品列表:{分类}:{页}:{每页}', 60, 数据)
```

不带维度的话，缓存会串数据（用户切分类看到上一类的内容）。

## 三、过期时间的策略

```python
# 固定
池.setex(键, 300, 值)

# 加随机（防雪崩）
池.setex(键, 300 + random.randint(0, 60), 值)

# 按「数据变化频率」定
过期秒数 = {
    '商品列表': 60,
    '商品详情': 300,
    '用户资料': 600,
    '首页推荐': 1800,
}
```

**不变的过期时间比「统一 300」好** —— 每个数据有自己的更新节奏。

## 四、键的批量操作

```python
# 一次取多个（MGET）
值们 = 池.mget(['商品:1', '商品:2', '商品:3'])

# 一次设多个（MSET，但不能设过期）
池.mset({'键1': '值1', '键2': '值2'})

# 管道（pipeline）：批量执行，减少往返
管道 = 池.pipeline()
for 编号 in 编号们:
    管道.get(f'商品:{编号}')
结果们 = 管道.execute()
```

**`pipeline` 是关键** —— 100 次 `get` 是 100 次往返，用管道是一次。

## 五、按前缀删除

```python
# 危险：KEYS 会阻塞
池.delete(*池.keys('商品列表:*'))
```

`KEYS` 是 O(n) 且阻塞整个 Redis。

```python
# 好：SCAN 分批
def 按前缀删(前缀):
    删除数 = 0
    游标 = 0
    while True:
        游标, 键们 = 池.scan(游标, match=f'{前缀}*', count=1000)
        if 键们:
            池.delete(*键们)
            删除数 += len(键们)
        if 游标 == 0:
            break
    return 删除数
```

**更好的做法：用版本号**（不用删）。

```python
def 取版本(前缀):
    return 池.get(f'版本:{前缀}') or '1'

def 升版本(前缀):
    池.incr(f'版本:{前缀}')

# 缓存键带版本
键 = f'商品列表:v{取版本("商品列表")}:{分类}:{页}'
```

改了商品 → `升版本('商品列表')` → 旧键自动不再被访问（等它过期）。

## 六、键的数量控制

```bash
redis-cli dbsize
# (integer) 128473
```

十万个键占内存，也拖慢 `SCAN`。

**控制方法**：

- 过期时间不要设太长
- 不要为「每个用户 × 每个商品」建键（用 Hash 合并）
- 定期清理（`SCAN` + 判断 TTL）

```bash
# 看哪些键没有 TTL
redis-cli --scan --pattern '*' | head -1000 | while read 键; do
    ttl=$(redis-cli ttl "$键")
    if [ "$ttl" = "-1" ]; then
        echo "没有过期时间: $ 键"
    fi
done
```

## 七、一个实际的键规划

```
商品:123                       Hash     商品详情（字段单独改）
商品列表:v3:生鲜:1:20           String   列表页（带版本号）
商品列表:v3:全部:1:20           String
库存:123                       String   库存（不缓存，但用于秒杀）
浏览:商品:123                  String   浏览量计数
销量榜:2025-11                 ZSet     月度销量榜
限流:下单:用户1:29487300        String   限流窗口
锁:库存同步                     String   分布式锁
```

**每种数据类型配一种结构** —— 上面用了 String、Hash、ZSet。

## 八、几个坑

### 一、键名里带用户输入

```python
池.setex(f'搜索:{关键词}', 60, 结果)
```

用户搜 `a`、`ab`、`abc`... 会生成大量键。而且关键词里有特殊字符（空格、冒号）会让键难以分析。

```python
import hashlib
哈希 = hashlib.md5(关键词.encode()).hexdigest()[:16]
池.setex(f'搜索:{哈希}', 60, 结果)
```

### 二、键太长

```python
池.setex(f'商品列表:{json.dumps(完整筛选条件)}:{页}', ...)
```

键几十到几百字节 —— 内存里存键本身也占空间。

用哈希：

```python
条件哈希 = hashlib.md5(json.dumps(条件, sort_keys=True).encode()).hexdigest()[:12]
键 = f'商品列表:{条件哈希}'
```

### 三、`KEYS` 用在生产

```python
池.keys('*')      # 阻塞整个 Redis
```

**任何时候都别在生产用 `KEYS`。** 用 `SCAN`。

### 四、`dbsize` 很大但内存不高

十万个小键 —— 每个键的元数据（dict 项、过期表项）也占内存。

Redis 每个键的额外开销约 50-100 字节。十万个键 = 5-10MB 纯元数据。

## 九、一个反思

最早我的键都是 `a1`、`b2`、`list1` 这种 —— 「反正是临时的」。

三个月后排查问题时，`redis-cli --scan` 出来一堆看不懂的键，不知道哪个对应什么业务。

改成 `业务:实体:标识` 之后，`--scan --pattern '商品*'` 就能定位。

**键名就是「数据结构的一部分」** —— 起名时多花十秒，以后省很多时间。
""",
    标签=["Redis", "键设计", "规范"],
)

加(
    "Celery 的任务拆分：一个任务别做太多事",
    "redis-celery",
    "2025-11-24",
    r"""
一个「下单后处理」的任务里做了发短信、写日志、更新推荐、生成优惠券 —— 中间一步失败，前面都白做。

## 一、反例

```python
@应用.task(bind=True, max_retries=3)
def 下单后处理(self, 订单编号):
    单 = 订单.objects.get(pk=订单编号)

    发短信(单.收货手机号, f'下单成功 {单.订单号}')      # ①
    写审计日志(单)                                     # ②
    更新推荐模型(单)                                   # ③
    生成优惠券(单)                                     # ④
    通知仓库(单)                                       # ⑤
```

**问题**：

1. ③ 失败了，①② 已经执行 —— 重试时 ①② 又执行一遍
2. ③ 很慢（跑 30 秒），①②④⑤ 都等它
3. 想「只重试 ④」做不到

## 二、拆成多个任务

```python
@应用.task
def 下单后处理(订单编号):
    发短信任务.delay(订单编号)
    写审计日志任务.delay(订单编号)
    更新推荐任务.delay(订单编号)
    生成优惠券任务.delay(订单编号)
    通知仓库任务.delay(订单编号)
```

每个都独立：

- ③ 失败了不影响 ①②
- ③ 慢不阻塞别的
- 每个可以有自己的重试策略

## 三、但要注意「没有依赖」

```python
@应用.task
def 生成优惠券任务(订单编号):
    单 = 订单.objects.get(pk=订单编号)
    券 = 建券(单)
    发短信任务.delay(单.收货手机号, f'送你一张 {券.金额} 元券')
```

「发券 + 发短信」有依赖 —— 要么合成一个任务，要么用链（`chain`）。

```python
from celery import chain

chain(
    生成优惠券任务.s(订单编号),
    发短信任务.s(),
).apply_async()
```

`chain` 把前一个的返回值传给后一个。

## 四、`group`：并行

```python
from celery import group

group(
    发短信任务.s(订单编号),
    写审计日志任务.s(订单编号),
    通知仓库任务.s(订单编号),
).apply_async()
```

三个并行跑（有几个 worker 就几个并发）。

## 五、`chord`：并行后汇总

```python
from celery import chord

chord(
    group(
        处理明细.s(项编号) for 项编号 in 项编号们
    ),
    汇总.s(订单编号),
).apply_async()
```

所有明细处理完后，执行汇总（`chord` 的第一个参数是并行组，第二个是回调）。

## 六、一个实际的拆分

```python
@应用.task
def 处理订单(订单编号):
    # 只做「必须立即做」的
    with transaction.atomic():
        单 = 订单.objects.select_for_update().get(pk=订单编号)
        if 单.状态 != '待付款':
            return '状态已变化'
        扣库存(单)
        单.状态 = '待发货'
        单.save(update_fields=['状态'])

    # 其余都是「可以异步」的
    发短信任务.delay(订单编号, '下单成功')
    写审计日志任务.delay(订单编号, '下单')
    更新推荐任务.delay(订单编号)
    通知仓库任务.delay(订单编号)

    return 'ok'
```

**关键区分**：

- 「必须原子完成」的（扣库存 + 改状态）→ 放在一个事务里
- 「副作用」（发短信、日志、通知）→ 各自独立任务

## 七、任务的粒度

| 太粗 | 太细 |
|---|---|
| 一个任务做五件事 | 拆成「查订单」「改状态」「发短信」三个任务 |
| 一处失败全白做 | 任务数量爆炸，调度开销大 |
| 无法单独重试 | 每个任务的参数序列化都要花钱 |

**合适的粒度**：一个任务 = 一个「业务步骤」。

```python
# 好
@应用.task
def 发下单短信(订单编号): ...

@应用.task
def 生成订单报表(日期): ...

# 太粗
@应用.task
def 处理订单(订单编号):
    发短信()
    写日志()
    更新推荐()
    ...
```

## 八、几个坑

### 一、`delay` 在事务里

```python
with transaction.atomic():
    单 = 订单.objects.create(...)
    发短信任务.delay(单.id)      # 事务还没提交
```

worker 拿到任务时，数据库里还没有那行 → `DoesNotExist`。

```python
with transaction.atomic():
    单 = 订单.objects.create(...)
    transaction.on_commit(lambda: 发短信任务.delay(单.id))
```

`on_commit` 让任务在事务提交后才发出。

### 二、任务数量爆炸

```python
for 项 in 一万条:
    处理一条.delay(项.id)      # 一万个任务
```

队列积压，worker 处理不过来，而且每个任务的序列化/调度都有开销。

**批量处理**：

```python
处理一批.delay([项.id for 项 in 一万条[i:i+100]])
```

### 三、拆得太细导致「顺序丢失」

```python
写日志任务.delay(订单编号)
改状态任务.delay(订单编号)
```

两个任务并行跑 —— 日志可能记的是「改状态前」的状态。

**有顺序要求的用 `chain`，或者合并成一个任务。**

## 九、一个反思

最早我把「下单后所有事」写在一个任务里 —— 觉得「一个任务好管理」。

结果一次「更新推荐模型」的超时（跑 40 秒）导致后面「通知仓库」全没执行 —— 仓库不知道要发货。

拆开之后，推荐模型挂了不影响仓库通知。

**任务拆分的标准是「失败的影响范围」** —— 一件事失败不该拖累别的事。
""",
    标签=["Celery", "任务拆分", "chain"],
)

# ══════════════ 构建与包管理（12 → 14）
加(
    "构建产物的 hash 和缓存策略",
    "构建工具",
    "2026-01-05",
    r"""
`index-a1b2c3.js` 里的 `a1b2c3` 是怎么来的？为什么改代码后它会变？

## 一、文件指纹（content hash）

```js
// vite.config.js
export default defineConfig({
  build: {
    rollupOptions: {
      output: {
        entryFileNames: 'assets/[name]-[hash].js',
        chunkFileNames: 'assets/[name]-[hash].js',
        assetFileNames: 'assets/[name]-[hash].[ext]',
      },
    },
  },
})
```

`[hash]` 是「文件内容的哈希」—— 内容变一个字节，hash 就变。

```
index-a1b2c3d4.js      180KB
vendor-e5f6g7h8.js      98KB
```

## 二、为什么要 hash

**为了「长期缓存」**：

```nginx
location /assets/ {
    expires 1y;
    add_header Cache-Control "public, immutable";
}
```

文件名带 hash，可以设 1 年缓存。改了代码 → 文件名变 → 浏览器当成新文件下载。

**不带 hash 的话**只能设短期缓存（几小时），否则用户看不到更新。

## 三、三种缓存策略

| 文件 | 缓存 | 理由 |
|---|---|---|
| `index-a1b2c3.js` | 1 年 + `immutable` | 内容变了名字就变 |
| `logo.png`（不带 hash） | 7 天 | 可能替换但名字不变 |
| `index.html` | **不缓存** | 要拿到最新的资源引用 |

```nginx
location ~* \.html$ {
    add_header Cache-Control "no-cache";
}
```

`no-cache` 是「每次都向服务器确认」（用 304 省流量），不是「不缓存」。

## 四、`immutable` 的作用

```
Cache-Control: public, max-age=31536000, immutable
```

`immutable` 告诉浏览器：**在有效期内，不要因为用户按 F5 就重新请求。**

不加的话，用户按 F5 时浏览器会「重新验证」（发一个条件请求）—— 虽然返回 304，但多一次往返。

**只对带 hash 的文件加 `immutable`。**

## 五、hash 的三种类型（webpack）

| 类型 | 含义 | 长度 |
|---|---|---|
| `[hash]` | 整个构建的哈希 | 20 |
| `[chunkhash]` | 单个 chunk 的哈希 | 20 |
| `[contenthash]` | 单个文件内容的哈希 | 20 |

**用 `[contenthash]`** —— 只有内容真变了才改。

`[hash]` 的问题是：改任何一个文件，所有文件的 hash 都变 → 全部缓存失效。

Vite 的 `[hash]` 等价于 contenthash。

## 六、一个实际的配置

```js
export default defineConfig({
  build: {
    rollupOptions: {
      output: {
        // 入口和 chunk 带 hash
        entryFileNames: 'assets/[name]-[hash].js',
        chunkFileNames: 'assets/[name]-[hash].js',
        assetFileNames: 'assets/[name]-[hash].[ext]',
        // 第三方库单独拆（长期缓存）
        manualChunks: {
          vue: ['vue', 'vue-router', 'pinia'],
        },
      },
    },
  },
})
```

产物：

```
dist/
├─ index.html                            ← 引用下面的文件
└─ assets/
   ├─ index-a1b2c3d4.js        60KB      ← 自己的代码
   ├─ vue-e5f6g7h8.js          98KB      ← 很少变
   └─ index-i9j0k1l2.css       42KB
```

## 七、发布时的原子性

**问题**：新版本部署时，旧的 `index.html` 还指向旧 JS。如果旧 JS 已经被删了 → 用户白屏。

```
用户 A 加载了旧 index.html（引用 index-旧.js）
我们部署新版本，删了 index-旧.js
用户 A 点链接 → 请求 index-旧.js → 404
```

**修法一，保留旧文件一段时间**：

```bash
# 部署时不清空 dist，保留最近 3 个版本
```

**修法二，先传资源再换 HTML**：

```bash
# 1. 上传新 JS/CSS（文件名带 hash，不会冲突）
rsync dist/assets/ 生产:/var/www/商店/dist/assets/

# 2. 最后替换 index.html
cp dist/index.html 生产:/var/www/商店/dist/index.html
```

**修法三，用软链接原子切换**（前面部署那篇写过）。

## 八、几个坑

### 一、`index.html` 被缓存了

```nginx
expires 1y;      # 给所有文件设了长缓存
```

`index.html` 也缓存了 → 用户拿到旧 HTML → 引用已经删掉的旧 JS → 白屏。

**HTML 必须单独配 `no-cache`。**

### 二、`[hash]` 和 `[contenthash]` 混用

webpack 里 `output.filename: '[name].[hash].js'` 会导致「改一个文件全部失效」。

用 `[contenthash]`。

### 三、`immutable` 加在 HTML 上

```
Cache-Control: public, max-age=31536000, immutable
```

用户一年内看不到新版本 —— 灾难。

### 四、CDN 缓存不刷新

```bash
# 部署后要刷新 CDN 缓存
```

```bash
# Cloudflare
curl -X POST "https://api.cloudflare.com/client/v4/zones/$ZONE/purge_cache" \
  -H "Authorization: Bearer $令牌" \
  -d '{"files":["https://商店.example.com/"]}'
```

或者用版本化的 URL（每次部署换路径）。

## 九、一个检查清单

```
[ ] JS/CSS 文件名带 contenthash
[ ] HTML 不缓存（no-cache）
[ ] 静态资源 1 年 + immutable
[ ] 第三方库单独拆（manualChunks）
[ ] 部署时先传资源、后换 HTML
[ ] 保留至少上一个版本的文件
[ ] CDN 缓存有刷新机制
```

## 十、一个反思

最早我没配 hash，所有文件都叫 `index.js` —— 每次部署都要让用户「强制刷新」。

加了 hash 之后能设 1 年缓存，**用户第二次访问几乎瞬间加载**。

但踩了「HTML 也被缓存」的坑：用户拿到旧 HTML，引用的 JS 已经删了，白屏。

**「资源长缓存 + HTML 不缓存」是一对，缺一个就出问题。**
""",
    标签=["构建", "缓存", "hash"],
)

加(
    "monorepo：什么时候该用、怎么管",
    "构建工具",
    "2026-01-12",
    r"""
前端和后端共用类型定义、共用工具函数 —— 两个仓库来回改很烦。

## 一、两种结构

### 一、多仓库（polyrepo）

```
商店-前端/      （独立 git）
商店-后端/      （独立 git）
商店-共享/      （独立 git，被前两个引用）
```

**优点**：各自独立、权限能分开、CI 独立。

**缺点**：改一个共享类型要动三个仓库、三个 PR。

### 二、单仓库（monorepo）

```
商店/
├─ 前端/        packages/前端
├─ 后端/        （不在同一构建体系里）
└─ 共享/        packages/共享
```

**优点**：一次 PR 改三处、类型天然同步。

**缺点**：仓库变大、CI 要配「只跑改动的部分」、权限难分。

## 二、pnpm workspace

```yaml
# pnpm-workspace.yaml
packages:
  - '应用/*'
  - '包/*'
```

```
商店/
├─ pnpm-workspace.yaml
├─ package.json
├─ 应用/
│  ├─ 商店前台/
│  │  └─ package.json
│  └─ 商店后台/
│     └─ package.json
└─ 包/
   ├─ 类型/
   │  └─ package.json
   └─ 工具/
      └─ package.json
```

```json
// 应用/商店前台/package.json
{
  "dependencies": {
    "@商店/类型": "workspace:*",
    "@商店/工具": "workspace:*"
  }
}
```

`workspace:*` 表示「用本地的包，不要从 npm 下载」。

改 `包/类型` 之后，`应用/商店前台` 立刻能用（符号链接）。

## 三、一个共享包的写法

```json
// 包/类型/package.json
{
  "name": "@商店/类型",
  "version": "1.0.0",
  "type": "module",
  "main": "./src/index.ts",
  "types": "./src/index.ts",
  "exports": {
    ".": "./src/index.ts"
  }
}
```

```ts
// 包/类型/src/index.ts
export interface 商品 {
  id: number
  名字: string
  价格分: number
}

export interface 订单 {
  id: number
  状态: '待付款' | '待发货' | '已完成'
}
```

**直接暴露 `.ts` 源码** —— 由使用方的构建工具编译（Vite 能处理）。

如果要用方是 Node 脚本（不能编译 TS），就要先构建成 `.js` + `.d.ts`。

## 四、CI 里只跑改动的部分

```yaml
- uses: dorny/paths-filter@v3
  id: 改动
  with:
    filters: |
      前台:
        - '应用/商店前台/**'
        - '包/**'
      后台:
        - '应用/商店后台/**'
        - '包/**'

- if: steps.改动.outputs.前台 == 'true'
  run: pnpm --filter 商店前台 build
```

`--filter 商店前台` 只构建那个包。

**`包/**` 变了两个应用都要构建** —— 共享包影响所有依赖它的。

## 五、Turborepo / Nx

```bash
pnpm add -D turbo
```

```json
// turbo.json
{
  "pipeline": {
    "build": {
      "dependsOn": ["^build"],
      "outputs": ["dist/**"]
    },
    "test": {
      "dependsOn": ["build"]
    }
  }
}
```

```bash
turbo build
```

**价值**：

- 按依赖顺序构建（先构建被依赖的包）
- 缓存（输入没变就跳过）
- 并行

PNPM 的 `--filter` 已经能做「只跑某个包」，`turbo` 多了「缓存」和「依赖拓扑」。

## 六、后端在同一个仓库

```
商店/
├─ 前端/          （pnpm workspace）
├─ 包/            （pnpm workspace）
└─ 服务端/         （Python，不在 pnpm 里）
```

**这是「混合 monorepo」** —— 前端用 pnpm 管，后端用 pip。

好处：一个 PR 能同时改前端和后端。

代价：CI 要同时装 Python 和 Node、缓存两个依赖目录。

## 七、几个坑

### 一、共享包没构建就引用

```json
{ "main": "./dist/index.js" }
```

但 `dist/` 没进 git —— 第一次克隆时 `import '@商店/类型'` 报「找不到模块」。

**方案一**：`main` 指向 `.ts` 源码（推荐，Vite 能处理）。

**方案二**：加 `prepare` 脚本：

```json
{
  "scripts": {
    "prepare": "tsc"
  }
}
```

`pnpm install` 时会自动跑 `prepare`。

### 二、依赖被提升到根

```
node_modules/
├─ @商店/类型 -> ../包/类型
├─ vue
└─ ...
```

所有包的依赖提升到根 `node_modules` —— 好处是共享，坏处是「应用 A 能用应用 B 的依赖」（幽灵依赖）。

pnpm 默认会挡住这种情况（只有声明在 `package.json` 里的才能 import）。

### 三、CI 缓存

```yaml
- uses: actions/cache@v4
  with:
    path: ~/.local/share/pnpm/store
    key: pnpm-${{ hashFiles('pnpm-lock.yaml') }}
```

monorepo 的 lock 文件在根目录 —— 所有包共用一个。

## 八、什么时候该用

| 情况 | 用 monorepo？ |
|---|---|
| 前端 + 后端 + 共享类型 | 可以考虑 |
| 多个前端应用共用组件库 | 是 |
| 完全独立的两三个项目 | 不用 |
| 团队只有一两个人 | 看情况（多仓库更简单） |
| 权限需要严格隔离 | 不用 |

**「共享代码多不多」是判断标准** —— 如果只是偶尔同步一两个类型，复制过去更简单。

## 九、一个反思

最早我把「类型定义」放在两个仓库里，靠一个脚本 `diff` 两边是否一致。

后来改成 monorepo：一次 PR 改三处，类型天然同步。

代价是仓库从 200MB 变成 400MB，CI 配置复杂了一些。

**monorepo 不是「更高级」，是「共享代码多的时候更省事」。** 共享少的话，多仓库更好维护。
""",
    标签=["monorepo", "pnpm", "构建"],
)

输出 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_清单_43.json")
with open(输出, "w", encoding="utf-8") as f:
    json.dump(清单, f, ensure_ascii=False, indent=2)

print(f"生成 {输出}  共 {len(清单)} 篇")
总 = 0
for 项 in 清单:
    字 = len(re.sub(r"\s", "", 项["正文"]))
    总 += 字
    print(f"  {项['日期']}  {项['分类']:12} {字:5}字  {项['标题']}")
print(f"\n共 {总} 字")
