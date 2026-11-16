# -*- coding: utf-8 -*-
"""第三十六批：补 Node.js / Python / Redis-Celery / TypeScript / CI-CD（10-11 篇）。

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


# ══════════════ Node.js（10 → 12）
加(
    "Node 的日志：从 console.log 到结构化日志",
    "nodejs",
    "2025-10-08",
    r"""
上线后出问题，日志里全是 `console.log('进来1')`、`console.log('进来2')`。

## 一、`console.log` 的问题

```js
console.log('用户', 用户id, '下单', 商品编号)
console.log('订单创建成功', 订单号)
```

三个问题：

1. **没有级别** —— 分不清 info / warn / error
2. **没有时间** —— 不知道什么时候
3. **不是结构化** —— 没法按字段筛

## 二、结构化日志

```js
const 日志 = {
  写(级别, 消息, 字段 = {}) {
    console.log(JSON.stringify({
      时间: new Date().toISOString(),
      级别,
      消息,
      ...字段,
    }))
  },

  info(消息, 字段) { this.写('info', 消息, 字段) },
  warn(消息, 字段) { this.写('warn', 消息, 字段) },
  error(消息, 字段) { this.写('error', 消息, 字段) },
}
```

```js
日志.info('下单开始', { 用户id: 1, 商品编号: 5, 数量: 2 })

// 输出
// {"时间":"2025-10-08T02:30:00.000Z","级别":"info","消息":"下单开始","用户id":1,"商品编号":5,"数量":2}
```

**每行一个 JSON** —— 可以用 `jq` 或日志服务按字段筛。

```bash
# 找某个用户的操作
docker logs 商店-web | jq 'select(.用户id == 1)'

# 找所有错误
docker logs 商店-web | jq 'select(.级别 == "error")'
```

## 三、用 pino

```bash
npm i pino pino-pretty
```

```js
const pino = require('pino')

const 日志 = pino({
  level: process.env.日志级别 || 'info',
  base: { 服务: '商店' },
  timestamp: pino.stdTimeFunctions.isoTime,
  // 开发时美化
  transport: process.env.NODE_ENV !== 'production'
    ? { target: 'pino-pretty', options: { colorize: true } }
    : undefined,
})

日志.info({ 用户id: 1 }, '下单开始')
日志.error({ err: 错 }, '下单失败')
```

pino 比手写快 5-10 倍（它用异步写 + 极简序列化）。

## 四、请求 ID

```js
const { randomUUID } = require('crypto')

app.use((请求, 响应, 下一个) => {
  请求.标识 = 请求.headers['x-request-id'] || randomUUID().slice(0, 8)
  响应.setHeader('X-Request-ID', 请求.标识)

  // 给这个请求一个带标识的子 logger
  请求.日志 = 日志.child({ 请求: 请求.标识 })

  请求.日志.info({ 方法: 请求.method, 路径: 请求.path }, '收到请求')
  下一个()
})
```

```js
app.post('/下单/', async (请求, 响应) => {
  请求.日志.info({ 用户id: 请求.用户.id }, '下单')
  // ...
  请求.日志.info({ 订单号: 单.id }, '下单成功')
})
```

用户报错时，让他看响应头里的 `X-Request-ID`，一条命令筛出这个请求的所有日志：

```bash
grep '"请求":"a1b2c3d4"' 应用.log
```

## 五、错误日志要带栈

```js
日志.error({
  err: {
    message: 错.message,
    stack: 错.stack,
  },
  用户id: 请求.用户?.id,
  路径: 请求.path,
}, '未捕获异常')
```

pino 的 `{ err: 错 }` 会自动序列化成 `{ type, message, stack }`。

## 六、别记的东西

```js
// 不要
日志.info({ 密码: 请求.body.密码 }, '登录')
日志.info({ headers: 请求.headers }, '请求头')      // 含 Cookie
日志.info({ 身份证: 用户.身份证 }, '实名')
```

pino 有 `redact` 配置：

```js
const 日志 = pino({
  redact: {
    paths: ['密码', '令牌', 'req.headers.authorization', 'req.headers.cookie'],
    censor: '[已隐藏]',
  },
})
```

## 七、日志级别

| 级别 | 什么时候用 |
|---|---|
| `trace` | 极详细（只在排查时开） |
| `debug` | 调试信息 |
| `info` | 正常业务事件 |
| `warn` | 可恢复的问题（重试、降级） |
| `error` | 需要人看的问题 |
| `fatal` | 进程要退出 |

```js
日志.level = process.env.日志级别 || 'info'
```

生产用 `info`，排查时临时改成 `debug`。

## 八、一个完整的封装

```js
// 日志.js
const pino = require('pino')

const 级别 = process.env.日志级别 || (process.env.NODE_ENV === 'production' ? 'info' : 'debug')

const 日志 = pino({
  level: 级别,
  base: { 服务: '商店', 环境: process.env.NODE_ENV },
  timestamp: pino.stdTimeFunctions.isoTime,
  redact: {
    paths: ['密码', '令牌', 'authorization', 'cookie', '*.密码', '*.令牌'],
    censor: '[已隐藏]',
  },
})

module.exports = 日志
```

## 九、几个坑

### 一、日志写太多

```js
app.use((请求, 响应, 下一个) => {
  请求.日志.debug({ 请求体: 请求.body }, '收到')      // 每个请求一行
  下一个()
})
```

一天几十万行 —— 磁盘涨得快，而且真正的问题淹没在里面。

**高频日志用 `debug` 级别**，生产默认 `info` 就跳过了。

### 二、`console.log` 混着用

```js
console.log('调试')
日志.info('正式')
```

两套格式混在一起，`jq` 解析会失败（`console.log` 输出不是 JSON）。

**统一走 logger。**

### 三、同步写日志阻塞

```js
fs.appendFileSync('应用.log', 行)      // 每行都同步写磁盘
```

高并发时明显拖慢。用流或者交给 stdout（Docker/systemd 收集）。

### 四、日志输出到 stdout 但被 Nginx 截断

容器里往 `/dev/stdout` 写，但 Nginx 的 `access_log` 又写一份 —— 两套日志格式不一致，排查时对不上。

**明确分工**：应用日志走 stdout，Nginx 日志自己管。

## 十、一个反思

最早我用 `console.log('进来1')` 这类调试输出，上线后忘了删。

出问题时看日志：几百行「进来1」「进来2」，不知道哪行对应哪个请求、哪个用户。

改成结构化 + 请求 ID 之后，`grep` 一下就定位了。**日志的价值是「能筛」，不是「有输出」。**
""",
    标签=["Node.js", "日志", "排查"],
)

加(
    "Node 的 WebSocket 服务",
    "nodejs",
    "2025-10-14",
    r"""
商品详情页要实时显示库存。轮询太浪费，用 WebSocket。

## 一、用 ws

```bash
npm i ws
```

```js
const { WebSocketServer } = require('ws')
const http = require('http')

const 服务 = http.createServer((请求, 响应) => {
  响应.end('ok')
})

const 推送 = new WebSocketServer({ server: 服务, path: '/库存' })

// 按商品编号分组
const 订阅者 = new Map()

推送.on('connection', (连接, 请求) => {
  const 地址 = new URL(请求.url, 'http://localhost')
  const 商品编号 = Number(地址.searchParams.get('商品编号'))

  if (!商品编号) {
    连接.close(4000, '缺少商品编号')
    return
  }

  if (!订阅者.has(商品编号)) 订阅者.set(商品编号, new Set())
  订阅者.get(商品编号).add(连接)
  console.log(`商品 ${商品编号} 新增订阅，共 ${订阅者.get(商品编号).size} 个`)

  连接.on('close', () => {
    订阅者.get(商品编号)?.delete(连接)
    if (订阅者.get(商品编号)?.size === 0) 订阅者.delete(商品编号)
  })

  连接.on('error', () => {})

  // 先推一次当前库存
  取库存(商品编号).then(库存 => {
    if (连接.readyState === 连接.OPEN) {
      连接.send(JSON.stringify({ 商品编号, 库存 }))
    }
  })
})

async function 广播库存(商品编号, 库存) {
  const 连接们 = 订阅者.get(商品编号)
  if (!连接们) return

  const 消息 = JSON.stringify({ 商品编号, 库存 })
  for (const 连接 of 连接们) {
    if (连接.readyState === 连接.OPEN) {
      连接.send(消息)
    }
  }
}

服务.listen(3000)
```

## 二、客户端

```js
function 订阅库存(商品编号, 回调) {
  const 协议 = location.protocol === 'https:' ? 'wss:' : 'ws:'
  const 连接 = new WebSocket(`${协议}//${location.host}/库存?商品编号=${商品编号}`)

  let 心跳定时 = null

  连接.onopen = () => {
    心跳定时 = setInterval(() => {
      if (连接.readyState === WebSocket.OPEN) 连接.send('心跳')
    }, 30000)
  }

  连接.onmessage = (事) => {
    try {
      回调(JSON.parse(事.data))
    } catch {
      // 心跳回应，忽略
    }
  }

  连接.onclose = () => {
    clearInterval(心跳定时)
    // 5 秒后重连
    setTimeout(() => 订阅库存(商品编号, 回调), 5000)
  }

  连接.onerror = () => {
    连接.close()
  }

  return 连接
}
```

## 三、心跳为什么必要

中间设备（Nginx、负载均衡）会关掉长时间没数据的连接：

```nginx
proxy_read_timeout 60s;
```

60 秒没数据就断。客户端每 30 秒发一次心跳，连接一直活着。

服务端也可以主动 ping：

```js
const 清理 = setInterval(() => {
  for (const [编号, 连接们] of 订阅者) {
    for (const 连接 of 连接们) {
      if (连接.readyState !== 连接.OPEN) {
        连接们.delete(连接)
      } else {
        连接.ping()
      }
    }
  }
}, 30000)

推送.on('close', () => clearInterval(清理))
```

## 四、Nginx 配置

```nginx
location /库存 {
    proxy_pass http://127.0.0.1:3000;
    proxy_http_version 1.1;

    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection "upgrade";
    proxy_set_header Host $host;

    proxy_read_timeout 3600s;      # 长连接不要 60 秒就断
    proxy_send_timeout 3600s;
}
```

**`Upgrade` 和 `Connection` 头必须传** —— 不加的话 Nginx 不会「升级」成 WebSocket，握手失败。

## 五、多进程的问题

```bash
pm2 start app.js -i 4
```

4 个进程，每个有自己的 `订阅者` Map。

用户 A 连到进程 1，用户 B 连到进程 2 —— A 下单时进程 1 广播，只有连在进程 1 上的收到。

**修法：消息经外部通道中转**

每个进程订阅同一个通道，任何进程发的消息所有进程都能收到：

```js
const 中转 = require('./中转')      // Redis pub/sub、数据库轮询、或者别的

中转.订阅('库存变化', (数据) => {
  本地广播(数据.商品编号, 数据.库存)
})

async function 广播库存(商品编号, 库存) {
  await 中转.发布('库存变化', { 商品编号, 库存 })      // 所有进程都会收到
}
```

**核心原则：多进程下的状态不能放在进程内存里。**

## 六、认证

WebSocket 握手时不能设自定义头（浏览器的 `WebSocket` 构造函数只接受 URL 和协议）。

三种做法：

### 一、Cookie（推荐）

```js
推送.on('connection', (连接, 请求) => {
  const 会话 = 请求.headers.cookie
    ?.split(';').find(项 => 项.trim().startsWith('sessionid='))
    ?.split('=')[1]

  if (!会话) {
    连接.close(4001, '未登录')
    return
  }
  // 校验会话
})
```

### 二、查询参数

```
wss://商店.com/库存?商品编号=1&令牌=xxx
```

**缺点**：令牌会出现在 Nginx 的 access_log 里。

### 三、先连再验

```js
连接.on('message', (原始) => {
  if (!连接.已认证) {
    const 数据 = JSON.parse(原始)
    if (数据.类型 === '认证' && 校验(数据.令牌)) {
      连接.已认证 = true
      连接.send(JSON.stringify({ 类型: '认证成功' }))
    } else {
      连接.close(4001, '认证失败')
    }
    return
  }
  // 正常消息
})
```

**要在超时后断开未认证的连接**，否则会被占用。

## 七、什么时候用 WebSocket

| 场景 | 用 WebSocket？ |
|---|---|
| 实时库存、在线人数 | 是 |
| 聊天、协作编辑 | 是 |
| 订单状态推送 | 是 |
| 每 5 分钟刷新 | 不用，轮询更简单 |
| 一次性加载 | 不用 |

**只在「数据变化频率不确定、且希望立刻知道」时才用。**

## 八、一个替代：SSE

只需要服务端推、不需要客户端发：

```js
app.get('/库存流/:编号', (请求, 响应) => {
  响应.writeHead(200, {
    'Content-Type': 'text/event-stream',
    'Cache-Control': 'no-cache',
    'Connection': 'keep-alive',
  })

  const 编号 = Number(请求.params.编号)
  const 定时 = setInterval(async () => {
    const 库存 = await 取库存(编号)
    响应.write(`data: ${JSON.stringify({ 库存 })}\n\n`)
  }, 5000)

  请求.on('close', () => clearInterval(定时))
})
```

```js
const 源 = new EventSource('/库存流/1')
源.onmessage = (事) => {
  const 数据 = JSON.parse(事.data)
}
```

SSE 是普通 HTTP —— 能过代理、自动重连、不用处理握手。缺点是单向。

## 九、几个坑

### 一、忘了处理 `close`

```js
连接.on('close', ...)
```

不处理的话，订阅者集合里的失效连接越积越多，广播时遍历一堆死连接。

### 二、`readyState` 检查

```js
连接.send(消息)      // 连接已断时会抛错
```

```js
if (连接.readyState === 连接.OPEN) 连接.send(消息)
```

### 三、Nginx 的 `proxy_read_timeout`

默认 60 秒 —— 长连接会被切断。WebSocket 的 location 要单独配大。

### 四、客户端不重连

`onclose` 里不重连的话，网络抖一下连接就永久断了。

**必须有重连**（带退避）。

## 十、一个反思

最早我给每个商品开一个 WebSocket 连接 —— 用户浏览十个商品就开十个连接。

浏览器对同域名的 WebSocket 连接数有限制（通常 200 个左右），而且每个连接都占服务端内存。

改成「一个连接订阅多个商品」之后好了很多。**连接是稀缺资源，要复用。**
""",
    标签=["Node.js", "WebSocket", "实时"],
)

# ══════════════ Python（10 → 12）
加(
    "Python 的并发：线程、进程、协程怎么选",
    "python",
    "2025-02-24",
    r"""
`threading` 跑不满 CPU，`multiprocessing` 太重，`asyncio` 又改不动老代码。

## 一、先看瓶颈在哪

| 瓶颈 | 例子 | 适合 |
|---|---|---|
| IO 等待 | 网络请求、数据库、文件读写 | 线程 / 协程 |
| CPU 计算 | 图像处理、加密、大量循环 | 多进程 |

**Python 有 GIL** —— 同一时刻只有一个线程执行 Python 字节码。

所以「多线程不能并行计算」，但「多线程能重叠 IO 等待」（等待时释放 GIL）。

## 二、一个实测

任务：100 个 `time.sleep(0.1)`（模拟 IO）。

| 方式 | 耗时 |
|---|---|
| 串行 | 10.0s |
| 多线程（10 个） | 1.0s |
| 协程 | 1.0s |

任务：100 次 `sum(range(10**6))`（CPU 计算）。

| 方式 | 耗时 |
|---|---|
| 串行 | 8.2s |
| 多线程（10 个） | 8.5s（更慢，切换开销） |
| 多进程（10 个） | 1.1s |

**结论：IO 用线程/协程，CPU 用多进程。**

## 三、多线程

```python
from concurrent.futures import ThreadPoolExecutor
import requests

def 取一个(地址):
    return requests.get(地址, timeout=5).status_code

地址们 = [f'https://api.example.com/商品/{i}' for i in range(100)]

with ThreadPoolExecutor(max_workers=10) as 池:
    结果们 = list(池.map(取一个, 地址们))
```

`max_workers=10` —— 同时最多 10 个线程。

**适合**：批量请求、批量读文件。

**不适合**：大量计算。

## 四、多进程

```python
from concurrent.futures import ProcessPoolExecutor

def 算重东西(n):
    总和 = 0
    for i in range(n):
        总和 += i * i
    return 总和

with ProcessPoolExecutor(max_workers=4) as 池:
    结果们 = list(池.map(算重东西, [10**7] * 8))
```

**代价**：进程创建慢（几十毫秒）、参数和返回值要能 pickle。

```python
# 错：不能传 lambda（不可 pickle）
池.map(lambda x: x * 2, 数据们)

# 错：不能传打开的数据库连接
池.map(处理, [连接] * 8)
```

## 五、协程

```python
import asyncio
import aiohttp

async def 取一个(会话, 地址):
    async with 会话.get(地址) as 回:
        return 回.status

async def 主():
    async with aiohttp.ClientSession() as 会话:
        结果们 = await asyncio.gather(*[
            取一个(会话, f'https://api.example.com/商品/{i}')
            for i in range(100)
        ])
    return 结果们

结果们 = asyncio.run(主())
```

**协程的优势**：单线程，没有线程切换开销，能开几千个并发。

**限制**：所有依赖都要支持异步（`aiohttp`、`aiomysql`、`httpx.AsyncClient`）。

## 六、混合：协程里调阻塞函数

```python
async def 主():
    # 这个是阻塞的，会卡住事件循环
    结果 = 阻塞函数()
```

```python
import asyncio

async def 主():
    # 放到线程池里跑
    结果 = await asyncio.to_thread(阻塞函数)      # Python 3.9+
    # 或者
    循环 = asyncio.get_running_loop()
    结果 = await 循环.run_in_executor(None, 阻塞函数)
```

## 七、限制并发数

```python
import asyncio

信号 = asyncio.Semaphore(10)

async def 取一个(会话, 地址):
    async with 信号:          # 同时最多 10 个
        async with 会话.get(地址) as 回:
            return 回.status
```

不限制的话，一千个并发请求可能把对方服务器打垮（或者被限流）。

## 八、一个实际的例子：批量下载图片

```python
import asyncio
import aiohttp
import aiofiles

async def 下载(会话, 地址, 路径, 信号):
    async with 信号:
        async with 会话.get(地址, timeout=aiohttp.ClientTimeout(total=30)) as 回:
            if 回.status != 200:
                return f'{地址} 状态 {回.status}'
            async with aiofiles.open(路径, 'wb') as f:
                async for 块 in 回.content.iter_chunked(8192):
                    await f.write(块)
    return None

async def 主(地址们, 目录):
    信号 = asyncio.Semaphore(10)
    连接器 = aiohttp.TCPConnector(limit=10)
    async with aiohttp.ClientSession(connector=连接器) as 会话:
        任务们 = [
            下载(会话, 地址, f'{目录}/{i}.jpg', 信号)
            for i, 地址 in enumerate(地址们)
        ]
        结果们 = await asyncio.gather(*任务们, return_exceptions=True)

    for 地址, 结果 in zip(地址们, 结果们):
        if 结果:
            print(f'失败 {地址}：{结果}')
```

`iter_chunked(8192)` + `aiofiles` —— 流式写，不把整个图片放内存。

## 九、什么时候用哪个

```
任务是 IO 等待？
  依赖库有异步版 → 协程（性能最好）
  只有同步库   → 线程池

任务是 CPU 计算？
  → 多进程

任务量很小（<10 个）？
  → 串行，最简单

不确定？
  → 先量（time.perf_counter），再选
```

## 十、几个坑

### 一、`asyncio.run` 嵌套

```python
async def 甲():
    asyncio.run(乙())      # 报错：asyncio.run() cannot be called from a running event loop
```

已经在一个事件循环里，改用 `await 乙()`。

### 二、`requests` 在协程里

```python
async def 取(地址):
    return requests.get(地址)      # 阻塞！卡住整个事件循环
```

改成 `aiohttp` 或 `httpx.AsyncClient`，或者 `await asyncio.to_thread(requests.get, 地址)`。

### 三、多进程里的全局变量

```python
计数器 = 0

def 加():
    global 计数器
    计数器 += 1      # 子进程里改的是自己的副本
```

多进程之间不共享内存。要共享用 `multiprocessing.Value` 或者外部存储（数据库、Redis）。

### 四、线程不安全

```python
总 = 0

def 加():
    global 总
    for _ in range(10000):
        总 += 1      # 不是原子操作
```

多线程下 `+=` 会丢更新（读-改-写三步可能被打断）。

用 `threading.Lock` 或者 `queue.Queue` 传递结果。

## 十一、一个反思

最早我一遇到慢就用多线程 —— 「并行总比串行快」。

一次给 CPU 密集的任务加了 10 个线程，结果更慢了（GIL + 切换开销）。

**先判断瓶颈是 IO 还是 CPU，再选并发模型。** 判断方法就是 `time.perf_counter` 量一下。
""",
    标签=["Python", "并发", "asyncio"],
)

加(
    "Python 的模块和包：从脚本到可安装的包",
    "python",
    "2025-03-04",
    r"""
几个脚本互相 import，一改路径就报 `ModuleNotFoundError`。

## 一、为什么报「找不到模块」

```bash
python 脚本/处理.py
```

`sys.path[0]` 是 `脚本/`（脚本所在目录），不是项目根目录。

```python
import 工具      # 在 项目/工具.py，找不到
```

三种修法：

```python
# 一、改 sys.path（不推荐，丑）
import sys
sys.path.insert(0, '..')

# 二、用相对导入（要求是包）
from .. import 工具      # 只在包内有效

# 三、用 -m 运行（推荐）
python -m 脚本.处理
```

`-m` 时 `sys.path[0]` 是当前目录（项目根目录）。

## 二、包的结构

```
商店/
├─ pyproject.toml
├─ 商店/
│  ├─ __init__.py
│  ├─ 商品/
│  │  ├─ __init__.py
│  │  ├─ 模型.py
│  │  └─ 路由.py
│  ├─ 订单/
│  │  ├─ __init__.py
│  │  └─ 模型.py
│  └─ 公共/
│     ├─ __init__.py
│     └─ 响应.py
└─ 测试/
   └─ 测商品.py
```

`__init__.py` 存在 → 目录是包。

**`__init__.py` 可以为空**（Python 3.3 之后有「命名空间包」，但显式放空文件更清楚）。

## 三、导入的三种写法

```python
# 绝对导入（推荐）
from 商店.商品.模型 import 商品表
from 商店.公共.响应 import 成功

# 相对导入（只在包内）
from .模型 import 商品表          # 同级
from ..公共.响应 import 成功      # 上一级

# 星号（不推荐）
from 商店.公共.响应 import *
```

**统一用绝对导入** —— 移动文件时不用改所有相对路径。

## 四、`pyproject.toml`

```toml
[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[project]
name = "商店"
version = "1.0.0"
description = "超市购物 APP 后端"
requires-python = ">=3.11"
dependencies = [
    "fastapi>=0.115",
    "sqlalchemy[asyncio]>=2.0",
    "aiomysql>=0.2",
    "pydantic-settings>=2.0",
]

[project.optional-dependencies]
开发 = [
    "pytest>=8.0",
    "ruff>=0.5",
]

[project.scripts]
商店 = "商店.主:运行"

[tool.setuptools.packages.find]
include = ["商店*"]
```

`[project.scripts]` 让 `pip install -e .` 之后能直接用 `商店` 命令。

## 五、开发时安装

```bash
pip install -e ".[开发]"
```

`-e` 是「可编辑安装」—— 源码改了立刻生效，不用重装。

`.[开发]` 表示「装本体 + 开发依赖」。

**好处**：任何目录下都能 `import 商店`，不用操心 `sys.path`。

## 六、`__init__.py` 里放什么

**放最少的东西。**

```python
# 商店/__init__.py
__version__ = '1.0.0'
```

```python
# 商店/商品/__init__.py
from .模型 import 商品表
from .路由 import 路由

__all__ = ['商品表', '路由']
```

**不要**在 `__init__.py` 里做「重活」（连数据库、读配置）—— 一 `import` 就执行，测试时会意外触发。

## 七、一个实际的坑

```python
# 商店/商品/模型.py
from 商店.订单.模型 import 订单表      # 订单又 import 商品
```

循环导入：

```
ImportError: cannot import name '订单表' from partially initialized module
```

**修法一，延迟导入**：

```python
def 算订单数(商品):
    from 商店.订单.模型 import 订单表      # 函数内导入
    return 订单表.objects.filter(商品=商品).count()
```

**修法二，用字符串引用**（ORM 常见）：

```python
# SQLAlchemy
关系 = relationship('订单表', back_populates='商品')
```

**修法三，抽出公共部分**：

```
商店/公共/类型.py      ← 两边都需要的东西
```

## 八、`if __name__ == '__main__'`

```python
# 脚本.py
def 主():
    ...

if __name__ == '__main__':
    主()
```

`python 脚本.py` 直接运行时 `__name__` 是 `'__main__'`，会执行 `主()`。

被 `import` 时 `__name__` 是 `'脚本'`，不执行。

**所有「入口代码」都放这个判断里** —— 否则一 import 就跑起来了。

## 九、几个坑

### 一、文件名和标准库重名

```
项目/
├─ json.py          ← 危险
└─ 主.py
```

`import json` 会导入你写的那个，标准库的 `json` 用不了。

**别用标准库的名字命名文件**（`json.py`、`random.py`、`types.py`、`test.py`）。

### 二、`sys.path` 的顺序

```bash
python 脚本.py
```

`sys.path[0]` 是脚本所在目录 —— **会遮住同名的标准库模块**。

```python
import json      # 如果 脚本/json.py 存在，导入它
```

### 三、`__pycache__` 里的旧字节码

```
ModuleNotFoundError: No module named '商店.商品'
```

但文件明明在。可能是 `__pycache__` 里的旧缓存。

```bash
find . -name __pycache__ -type d -exec rm -rf {} +
```

### 四、`pip install -e .` 之后改了包名

```bash
pip install -e .
# 改了 pyproject.toml 里的 name
pip install -e .      # 要重新装
```

不然 `*.egg-info` / `*.dist-info` 里的元信息是旧的。

## 十、一个反思

最早我把所有 `.py` 文件放在一个目录，靠「当前目录」找模块。

搬到服务器上换了个工作目录，全部 `ModuleNotFoundError`。

改成「正规的包结构 + `pip install -e .`」之后，**在哪个目录运行都能导入** —— 这是最实在的好处。
""",
    标签=["Python", "模块", "包"],
)

# ══════════════ Redis / Celery（10 → 12）
加(
    "Redis 的会话和登录状态",
    "redis-celery",
    "2025-11-05",
    r"""
多台服务器时，用户在第一台登录，第二个请求打到第二台又不认了。

## 一、问题

Django 默认把 session 存在数据库（`django_session` 表）—— 多台共享，没问题。

但 Flask / 自定义会话常存在「进程内存」或「签名 cookie」里：

```python
# 存在进程内存
会话表 = {}      # 每台服务器一份
```

用户A在服务器1登录 → 会话表在服务器1的内存里 → 下一个请求到服务器2 → 不认。

## 二、Redis 存会话

```python
import json
import uuid
import redis

池 = redis.Redis(host='127.0.0.1', port=6379, db=2, decode_responses=True)

会话有效期 = 7 * 24 * 3600      # 7 天


def 建会话(用户id, 附加=None):
    标识 = uuid.uuid4().hex
    数据 = {'用户id': 用户id, **(附加 or {})}
    池.setex(f'会话:{标识}', 会话有效期, json.dumps(数据))
    return 标识


def 读会话(标识):
    if not 标识:
        return None
    原始 = 池.get(f'会话:{标识}')
    if not 原始:
        return None
    # 滑动续期：每次访问延长
    池.expire(f'会话:{标识}', 会话有效期)
    return json.loads(原始)


def 删会话(标识):
    if 标识:
        池.delete(f'会话:{标识}')
```

「滑动续期」—— 活跃用户不会掉线，不活跃的 7 天后自动清。

## 三、接进 Web 框架

```python
from fastapi import Request, HTTPException

async def 当前用户(request: Request):
    标识 = request.cookies.get('会话')
    数据 = 读会话(标识)
    if not 数据:
        raise HTTPException(401, '请先登录')
    return 数据


@app.post('/登录')
async def 登录(请求: 登录入参, response: Response):
    用户 = 校验账号密码(请求.账号, 请求.密码)
    if not 用户:
        raise HTTPException(401, '账号或密码不对')

    标识 = 建会话(用户.id, {'名字': 用户.名字})
    response.set_cookie(
        '会话', 标识,
        max_age=会话有效期,
        httponly=True,        # JS 读不到
        secure=True,          # 只走 HTTPS
        samesite='lax',
    )
    return 成功({'名字': 用户.名字})
```

## 四、`httponly` 和 `secure` 为什么必须

| 属性 | 作用 |
|---|---|
| `httponly` | JS 读不到（防 XSS 偷会话） |
| `secure` | 只走 HTTPS（防中间人） |
| `samesite=lax` | 跨站请求不带（防 CSRF） |

**三个都要。** 少任何一个都有对应的攻击。

## 五、登出

```python
@app.post('/登出')
async def 登出(request: Request, response: Response):
    标识 = request.cookies.get('会话')
    删会话(标识)
    response.delete_cookie('会话')
    return 成功()
```

**必须删服务端的记录** —— 只清 cookie 的话，那个会话标识在 Redis 里还有效（被人拿到就能用）。

## 六、强制下线

```python
def 踢下线(用户id):
    # 删掉这个用户的所有会话
    for 键 in 池.scan_iter('会话:*', count=1000):
        原始 = 池.get(键)
        if not 原始:
            continue
        数据 = json.loads(原始)
        if 数据.get('用户id') == 用户id:
            池.delete(键)
```

`scan_iter` 比 `keys` 安全 —— `keys` 会阻塞整个 Redis。

**更好的做法**：维护一个「用户 → 会话列表」的索引。

```python
def 建会话(用户id):
    标识 = uuid.uuid4().hex
    池.setex(f'会话:{标识}', 会话有效期, json.dumps({'用户id': 用户id}))
    池.sadd(f'用户会话:{用户id}', 标识)
    池.expire(f'用户会话:{用户id}', 会话有效期)
    return 标识


def 踢下线(用户id):
    for 标识 in 池.smembers(f'用户会话:{用户id}'):
        池.delete(f'会话:{标识}')
    池.delete(f'用户会话:{用户id}')
```

O(1) 而不是 O(n)。

## 七、记住我

```python
@app.post('/登录')
async def 登录(请求: 登录入参, response: Response):
    记住 = 请求.记住
    时长 = 30 * 24 * 3600 if 记住 else 2 * 3600      # 30 天 / 2 小时

    标识 = uuid.uuid4().hex
    池.setex(f'会话:{标识}', 时长, json.dumps({'用户id': 用户.id}))

    response.set_cookie(
        '会话', 标识,
        max_age=时长 if 记住 else None,      # 不记住就是会话 cookie（关浏览器就没）
        httponly=True, secure=True, samesite='lax',
    )
```

## 八、会话数据放多少

```python
池.setex(f'会话:{标识}', 时长, json.dumps({
    '用户id': 1,
    '名字': '张三',
    '角色': '运营',
    '权限们': ['商品.编辑', '订单.查看'],    # 几十个
}))
```

会话数据每次请求都读 —— 越大越慢。

**只放「每个请求都要用」的东西**：

- 用户 ID、名字、角色（判定权限用）
- **不要放**完整用户对象、购物车内容、订单列表

需要更多数据时按 ID 再查（有缓存的话很快）。

## 九、几个坑

### 一、Redis 挂了会怎样

```python
def 读会话(标识):
    return json.loads(池.get(f'会话:{标识}'))
```

Redis 挂 → 抛异常 → 所有请求 500。

**要降级**：

```python
def 读会话(标识):
    try:
        return json.loads(池.get(f'会话:{标识}') or 'null')
    except Exception:
        日志.warning('Redis 不可用，降级为「未登录」')
        return None
```

降级成「未登录」比「全部 500」好（用户重新登录就能用）。

### 二、会话标识可预测

```python
标识 = str(用户id)      # 危险：能猜
```

用 `uuid4` 或 `secrets.token_urlsafe(32)`。

### 三、没有 `httponly`

```python
response.set_cookie('会话', 标识)      # 默认没有 httponly
```

XSS 时攻击者能 `document.cookie` 读走。

### 四、Cookie 太多

浏览器对单个域名的 cookie 有数量限制（约 50 个）。

会话只用一个 cookie —— 其它数据放服务端。

## 十、一个反思

最早我用「签名 cookie」存会话 —— 用户信息编码进 cookie，服务端不存任何东西。

好处是无状态（不用 Redis），坏处是「没法强制下线」—— 除非换密钥（所有人掉线）。

改了 Redis 会话之后，「踢某个用户下线」变成一次 `delete`。

**「无状态」和「可控制」要权衡。** 需要「能踢人」就得有状态。
""",
    标签=["Redis", "会话", "登录"],
)

加(
    "Celery 的任务结果和状态跟踪",
    "redis-celery",
    "2025-11-12",
    r"""
`delay()` 之后任务跑没跑完、成功没成功？

## 一、`AsyncResult`

```python
结果 = 生成报表.delay(用户id, 条件)

print(结果.id)          # 'a1b2c3d4-...'
print(结果.status)      # 'PENDING' / 'STARTED' / 'SUCCESS' / 'FAILURE'
```

## 二、六种状态

| 状态 | 含义 |
|---|---|
| `PENDING` | 还没开始（或者未知） |
| `STARTED` | 正在执行（要开 `task_track_started`） |
| `SUCCESS` | 成功 |
| `FAILURE` | 失败 |
| `RETRY` | 正在重试 |
| `REVOKED` | 被撤销 |

**`PENDING` 有歧义** —— 「还没开始」和「任务 ID 不存在」都是 `PENDING`。

```python
应用.conf.task_track_started = True
```

开了之后能区分「排队中」和「正在跑」。

## 三、取结果

```python
from celery.result import AsyncResult

结果 = AsyncResult('任务ID', app=应用)

if 结果.state == 'SUCCESS':
    数据 = 结果.result          # 就是任务的返回值
elif 结果.state == 'FAILURE':
    错误 = 结果.info            # 异常对象或字符串
```

**`result.get()` 会阻塞**：

```python
数据 = 结果.get(timeout=10)      # 等 10 秒
```

**别在 Web 请求里用** —— 一个请求等 10 秒，worker 被占着。

## 四、`backend` 要配

```python
应用 = Celery(
    '商店',
    broker='redis://127.0.0.1:6379/0',
    backend='redis://127.0.0.1:6379/1',      # 结果存在这里
)
```

不配 `backend` 的话，`结果.state` 永远是 `PENDING`。

## 五、结果会过期

```python
应用.conf.result_expires = 3600        # 1 小时后清掉
```

默认 1 天。过期后查状态又变回 `PENDING`。

**长任务（比如导出报表）要把过期时间设长**：

```python
@应用.task(result_expires=7 * 24 * 3600)
def 生成报表(...): ...
```

## 六、一个完整的「导出」流程

### 一、发起

```python
@app.post('/导出')
async def 发起导出(请求):
    任务编号 = uuid.uuid4().hex[:12]

    任务 = 生成报表.apply_async(
        args=[请求.user.id, 请求.GET.dict(), 任务编号],
        task_id=任务编号,          # 自己指定 ID
    )

    任务记录.objects.create(
        编号=任务编号,
        用户=请求.user,
        状态='排队中',
    )

    return 成功({'任务编号': 任务编号})
```

### 二、任务

```python
@应用.task(bind=True, max_retries=2)
def 生成报表(self, 用户id, 条件, 任务编号):
    记录 = 任务记录.objects.get(编号=任务编号)
    记录.状态 = '生成中'
    记录.save(update_fields=['状态'])

    try:
        路径 = 真的生成报表(用户id, 条件, 任务编号)
        记录.状态 = '完成'
        记录.文件路径 = 路径
        记录.完成时间 = timezone.now()
        记录.save(update_fields=['状态', '文件路径', '完成时间'])
        return 路径
    except Exception as 错:
        记录.状态 = '失败'
        记录.错误 = str(错)[:500]
        记录.save(update_fields=['状态', '错误'])
        raise
```

### 三、轮询

```python
@app.get('/导出/{任务编号}')
async def 查导出(请求, 任务编号: str):
    记录 = 任务记录.objects.filter(编号=任务编号, 用户=请求.user).first()
    if not 记录:
        raise HTTPException(404, '没有这个任务')

    return 成功({
        '状态': 记录.状态,
        '地址': f'/导出文件/{任务编号}' if 记录.状态 == '完成' else None,
        '错误': 记录.错误 if 记录.状态 == '失败' else None,
    })
```

**用数据库表记录状态，而不是只靠 Celery 的 backend。**

原因：

- 数据库能长期保存（backend 会过期）
- 能列出「我的所有导出任务」
- 能加业务字段（文件路径、错误信息）

**Celery 的 backend 只是「临时结果存储」，业务状态要自己管。**

## 七、撤销任务

```python
应用.control.revoke('任务ID', terminate=True, signal='SIGTERM')
```

`terminate=True` 会杀掉正在执行的 worker 进程 —— 要小心（可能留下半成品）。

**撤销要自己检查**：

```python
@应用.task(bind=True)
def 长任务(self, 任务编号):
    for i, 项 in enumerate(大列表):
        # 每轮检查一下是否被撤销
        if self.is_revoked():
            return '已撤销'
        处理(项)
```

`is_revoked()` 需要 `task_track_started` 和 backend。

## 八、一个坑：`result.get()` 的异常

```python
try:
    数据 = 结果.get(timeout=10)
except Exception as 错:
    # 这里抓到的是「任务里抛的原始异常」
    print(type(错))      # 比如 ValueError
```

它会把任务里抛的异常重新抛出来 —— 要区分「任务失败」和「超时」：

```python
from celery.exceptions import TimeoutError as CeleryTimeout

try:
    数据 = 结果.get(timeout=10)
except CeleryTimeout:
    return '还在跑'
except Exception as 错:
    return f'任务失败：{错}'
```

## 九、监控：Flower

```bash
pip install flower
celery -A 商店.tasks flower --port=5555
```

打开 `http://127.0.0.1:5555` 能看到：

- 各队列的任务量和积压
- 正在执行的任务
- 成功/失败的历史
- worker 列表和资源占用
- 某个任务的参数和结果

**生产环境要加认证**：

```bash
celery -A 商店.tasks flower --port=5555 --basic_auth=用户名:密码
```

## 十、一个反思

最早我用 `结果.get()` 在 Web 请求里等 —— 「反正几秒就好」。

一次导出任务跑了 40 秒，请求超时，用户重试又发起一个新的 —— 最后排了五个任务。

改成「立即返回任务编号 + 前端轮询状态」之后，用户体验好了，服务端也不会被重复任务压垮。

**「等待」要么让用户等（同步），要么让用户查（异步）。** 中间状态最糟。
""",
    标签=["Celery", "任务状态", "Flower"],
)

输出 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_清单_36.json")
with open(输出, "w", encoding="utf-8") as f:
    json.dump(清单, f, ensure_ascii=False, indent=2)

print(f"生成 {输出}  共 {len(清单)} 篇")
总 = 0
for 项 in 清单:
    字 = len(re.sub(r"\s", "", 项["正文"]))
    总 += 字
    print(f"  {项['日期']}  {项['分类']:12} {字:5}字  {项['标题']}")
print(f"\n共 {总} 字")
