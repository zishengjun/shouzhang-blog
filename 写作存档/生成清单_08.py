# -*- coding: utf-8 -*-
"""第八批：Node.js 专题（这个分类一直是 0 篇）。

时间线放在 2025-07 前后，和 FastAPI 同期 —— 前后端都用 JS 的那段。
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


加(
    "Node 的 fs 和 path：几行代码看懂",
    "nodejs",
    "2025-08-05",
    r"""
## 同步还是异步

```js
const fs = require('fs')

// 同步：阻塞，读完了才往下走
const 内容 = fs.readFileSync('商品.json', 'utf8')

// 异步回调
fs.readFile('商品.json', 'utf8', (错, 内容) => {
  if (错) throw 错
  console.log(内容)
})

// Promise 版（推荐）
const 内容2 = await fs.promises.readFile('商品.json', 'utf8')
```

`fs.promises` 在 Node 10+ 都有。新代码用它，别用回调版。

## 常用操作

```js
const fs = require('fs/promises')
const path = require('path')

// 读
const 数据 = await fs.readFile('商品.json', 'utf8')
const 商品们 = JSON.parse(数据)

// 写
await fs.writeFile('导出.json', JSON.stringify(商品们, null, 2), 'utf8')

// 追加
await fs.appendFile('日志.txt', '下单成功\n', 'utf8')

// 判断存在（不要用 existsSync 然后操作，中间有竞态）
try {
  await fs.access('配置.json')
} catch {
  // 不存在
}

// 目录
await fs.mkdir('导出', { recursive: true })     // recursive 相当于 mkdir -p
const 文件们 = await fs.readdir('上传')          // 返回名字数组，不含 . 和 ..

// 删除
await fs.rm('临时', { recursive: true, force: true })

// 改名
await fs.rename('旧.json', '新.json')

// 详情
const 信息 = await fs.stat('商品.json')
信息.size        // 字节
信息.isDirectory()
信息.mtime       // 修改时间 Date
```

## path 的用处

```js
const path = require('path')

path.join('上传', '封面', '图.png')        // 上传/封面/图.png（Windows 上用 \）
path.resolve('上传', '图.png')             // 绝对路径
path.basename('/a/b/图.png')               // 图.png
path.basename('/a/b/图.png', '.png')       // 图
path.extname('/a/b/图.png')                // .png
path.dirname('/a/b/图.png')                // /a/b

path.parse('/a/b/图.png')
// { root: '/', dir: '/a/b', base: '图.png', ext: '.png', name: '图' }
```

**别手拼路径**。Windows 是反斜杠，Linux 是正斜杠，`'上传/' + 名字` 在 Windows 上可能出错。

## __dirname 和 process.cwd()

```js
__dirname              // 当前文件所在目录
process.cwd()          // 启动 node 时的目录
```

差别很大：

```bash
cd /tmp
node /app/脚本.js
```

`__dirname` 是 `/app`，`process.cwd()` 是 `/tmp`。

用 `fs.readFileSync('配置.json')` 时，相对路径是相对 `process.cwd()` 的。所以脚本在别的目录启动就找不到文件。

**用 `path.join(__dirname, '配置.json')` 才稳。**

ESM（`import` 语法）里没有 `__dirname`：

```js
import { fileURLToPath } from 'url'
import path from 'path'

const __dirname = path.dirname(fileURLToPath(import.meta.url))
```

Node 20.11+ 有 `import.meta.dirname`：

```js
const 路径 = path.join(import.meta.dirname, '配置.json')
```

## 读大文件用流

```js
const fs = require('fs')

const 读 = fs.createReadStream('订单记录.log', { encoding: 'utf8' })
读.on('data', 块 => {
  // 每次给一块，不是整个文件
  console.log('收到', 块.length, '字符')
})
读.on('end', () => console.log('读完'))
读.on('error', 错 => console.error(错))
```

或者用 `readline` 按行读：

```js
const readline = require('readline')

const 行流 = readline.createInterface({
  input: fs.createReadStream('订单记录.log'),
  crlfDelay: Infinity
})

for await (const 行 of 行流) {
  if (行.includes('ERROR')) console.log(行)
}
```

`for await` 比事件回调好读。

## 监听文件变化

```js
fs.watch('配置.json', (事件, 文件名) => {
  console.log(`${文件名} 变了：${事件}`)
})
```

简单场景够用，但跨平台行为不一致（有的平台触发两次）。要求稳就用 `chokidar`。

## 一个实际的工具脚本

把上传目录里的图片批量改成小写名：

```js
const fs = require('fs/promises')
const path = require('path')

async function 批量改小写(目录) {
  const 名们 = await fs.readdir(目录)

  for (const 名 of 名们) {
    const 小写 = 名.toLowerCase()
    if (名 === 小写) continue

    const 原路径 = path.join(目录, 名)
    const 新路径 = path.join(目录, 小写)

    const 信息 = await fs.stat(原路径)
    if (信息.isDirectory()) continue

    await fs.rename(原路径, 新路径)
    console.log(`${名} -> ${小写}`)
  }
}

批量改小写('./上传')
```

## 几个坑

### 一、readFile 不给编码返回 Buffer

```js
const 数据 = await fs.readFile('商品.json')
JSON.parse(数据)      // 报错：Unexpected token   （因为 数据 是 Buffer）

const 数据2 = await fs.readFile('商品.json', 'utf8')
JSON.parse(数据2)     // 对
```

### 二、mkdir 不递归会报错

```js
await fs.mkdir('a/b/c')                    // 父目录不存在就报 ENOENT
await fs.mkdir('a/b/c', { recursive: true })   // 自动建父目录
```

### 三、writeFile 会覆盖

```js
await fs.writeFile('日志.txt', '第一行')   // 覆盖
await fs.appendFile('日志.txt', '第二行')  // 追加
```

写日志用 `appendFile`，不然每次只剩最后一条。

### 四、路径里有中文

Node 处理中文路径没问题，但 Windows 上某些终端输出中文会乱码。设置：

```js
process.stdout.write(Buffer.from(内容, 'utf8'))
```

或者启动时 `chcp 65001`。
""",
    标签=["Node.js", "fs", "文件"],
)

加(
    "Node 起一个 HTTP 服务，不用框架",
    "nodejs",
    "2025-08-12",
    r"""
## 最小服务

```js
const http = require('http')

const 服务 = http.createServer((请求, 响应) => {
  响应.writeHead(200, { 'Content-Type': 'application/json; charset=utf-8' })
  响应.end(JSON.stringify({ 状态: 'ok' }))
})

服务.listen(3000, () => {
  console.log('http://127.0.0.1:3000')
})
```

## 处理路由

`http` 模块本身没有路由，要自己判断：

```js
const http = require('http')
const fs = require('fs/promises')
const path = require('path')

const 商品文件 = path.join(__dirname, '商品.json')

const 服务 = http.createServer(async (请求, 响应) => {
  const 地址 = new URL(请求.url, 'http://localhost')
  const 路径 = 地址.pathname

  // GET /商品
  if (请求.method === 'GET' && 路径 === '/商品') {
    const 数据 = await fs.readFile(商品文件, 'utf8')
    响应.writeHead(200, { 'Content-Type': 'application/json; charset=utf-8' })
    响应.end(数据)
    return
  }

  // GET /商品/123
  const 详情 = 路径.match(/^\/商品\/(\d+)$/)
  if (请求.method === 'GET' && 详情) {
    const 编号 = Number(详情[1])
    const 商品们 = JSON.parse(await fs.readFile(商品文件, 'utf8'))
    const 商品 = 商品们.find(项 => 项.id === 编号)

    if (!商品) {
      响应.writeHead(404, { 'Content-Type': 'application/json' })
      响应.end(JSON.stringify({ 错误: '没有这个商品' }))
      return
    }

    响应.writeHead(200, { 'Content-Type': 'application/json; charset=utf-8' })
    响应.end(JSON.stringify(商品))
    return
  }

  // POST /购物车
  if (请求.method === 'POST' && 路径 === '/购物车') {
    const 正文 = await 读请求体(请求)
    // ...
    响应.writeHead(201, { 'Content-Type': 'application/json' })
    响应.end(JSON.stringify({ 成功: true }))
    return
  }

  响应.writeHead(404)
  响应.end('404')
})

async function 读请求体(请求) {
  const 块们 = []
  for await (const 块 of 请求) {
    块们.push(块)
  }
  return JSON.parse(Buffer.concat(块们).toString('utf8'))
}

服务.listen(3000)
```

## 静态文件

```js
const 类型表 = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'application/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.svg': 'image/svg+xml',
  '.ico': 'image/x-icon'
}

async function 发文件(响应, 文件路径) {
  try {
    const 内容 = await fs.readFile(文件路径)
    const 后缀 = path.extname(文件路径).toLowerCase()
    响应.writeHead(200, {
      'Content-Type': 类型表[后缀] || 'application/octet-stream',
      'Cache-Control': 'public, max-age=86400'
    })
    响应.end(内容)
  } catch {
    响应.writeHead(404)
    响应.end('404')
  }
}
```

## 一个必须注意的安全问题

```js
// 危险：可以读任意文件
const 文件 = path.join(__dirname, '公开', 地址.pathname)
```

请求 `/../../etc/passwd` 就跳出了 `公开/` 目录。

防护：

```js
const 公开目录 = path.join(__dirname, '公开')
const 目标 = path.normalize(path.join(公开目录, 地址.pathname))

// 确认最终路径还在公开目录里
if (!目标.startsWith(公开目录 + path.sep)) {
  响应.writeHead(403)
  响应.end('403')
  return
}
```

## 什么时候该上框架

手写路由的代码：

```js
if (请求.method === 'GET' && 路径 === '/商品') { ... }
if (请求.method === 'GET' && 路径 === '/商品/123') { ... }
if (请求.method === 'POST' && 路径 === '/购物车') { ... }
```

到十几个接口就难维护了。Express：

```js
const express = require('express')
const app = express()

app.use(express.json())

app.get('/商品', async (请求, 响应) => {
  响应.json(await 取商品们())
})

app.get('/商品/:编号', async (请求, 响应) => {
  const 商品 = await 取商品(Number(请求.params.编号))
  if (!商品) return 响应.status(404).json({ 错误: '没有这个商品' })
  响应.json(商品)
})

app.post('/购物车', async (请求, 响应) => {
  await 加入购物车(请求.body)
  响应.status(201).json({ 成功: true })
})

app.listen(3000)
```

省掉路由匹配、body 解析、错误处理。

## 一个完整的静态服务 + 反向代理

```js
const http = require('http')
const https = require('https')

const 服务 = http.createServer((请求, 响应) => {
  // 转发到后端
  if (请求.url.startsWith('/接口/')) {
    const 转发 = http.request({
      host: '127.0.0.1',
      port: 8000,
      path: 请求.url.replace('/接口', ''),
      method: 请求.method,
      headers: 请求.headers
    }, 后响应 => {
      响应.writeHead(后响应.statusCode, 后响应.headers)
      后响应.pipe(响应)
    })

    转发.on('error', () => {
      响应.writeHead(502)
      响应.end('后端没响应')
    })

    请求.pipe(转发)
    return
  }

  // 静态文件
  发文件(响应, path.join(__dirname, 'dist', 请求.url === '/' ? 'index.html' : 请求.url))
})
```

这就是 Nginx 的 `proxy_pass` 在 Node 里的手写版。

## 几个坑

### 一、响应头设了之后不能再改

```js
响应.writeHead(200, { 'Content-Type': 'application/json' })
响应.writeHead(500)      // 报错：Cannot set headers after they are sent
```

`writeHead` 只能调一次。

### 二、忘了处理请求体

```js
const 服务 = http.createServer((请求, 响应) => {
  请求.json()      // 不存在这个方法，这是 Express 的
})
```

原生 `http` 里请求体是流，要自己读。

### 三、大文件用 stream 不用 readFile

```js
// 慢且占内存
const 内容 = await fs.readFile('大文件.zip')
响应.end(内容)

// 好
const 流 = require('fs').createReadStream('大文件.zip')
流.pipe(响应)
```

## 一个判断

- 给前端提供几个接口、不需要框架 → 原生 `http` 够用
- 十几个接口、要中间件、要错误处理 → Express / Fastify
- 要 TypeScript、要装饰器、要模块化 → NestJS

Node 的原生能力足够做工具和简单服务，真做业务用框架更省事。
""",
    标签=["Node.js", "HTTP", "服务"],
)

加(
    "手写一个 Node 假接口，替代 json-server",
    "nodejs",
    "2025-08-20",
    r"""
前端开发需要接口。`json-server` 要装依赖、要配路由，还有时候行为不符合预期。自己写一个只要三十行。

## 需求

- 读目录里的 JSON 文件
- `/商品列表` 返回 `商品列表.json`
- `/商品-1` 返回 `商品-1.json`
- 支持 CORS（前端在别的端口）
- 支持延迟（模拟网络慢）

## 实现

```js
const http = require('http')
const fs = require('fs/promises')
const path = require('path')

const 端口 = 8000
const 数据目录 = path.join(__dirname, '数据')
const 延迟 = Number(process.env.延迟 || 0)

http.createServer(async (请求, 响应) => {
  // CORS：开发时前端在别的端口
  响应.setHeader('Access-Control-Allow-Origin', '*')
  响应.setHeader('Access-Control-Allow-Methods', 'GET, POST, PUT, DELETE, OPTIONS')
  响应.setHeader('Access-Control-Allow-Headers', 'Content-Type, Authorization')

  if (请求.method === 'OPTIONS') {
    响应.writeHead(204)
    响应.end()
    return
  }

  const 地址 = new URL(请求.url, `http://localhost:${端口}`)
  const 名字 = 地址.pathname.replace(/^\//, '').replace(/\//g, '-')

  if (!名字) {
    响应.writeHead(200, { 'Content-Type': 'application/json; charset=utf-8' })
    响应.end(JSON.stringify({ 提示: `把数据文件放进 ${数据目录}` }))
    return
  }

  const 文件 = path.join(数据目录, `${名字}.json`)

  try {
    const 内容 = await fs.readFile(文件, 'utf8')

    if (延迟) {
      await new Promise(r => setTimeout(r, 延迟))
    }

    响应.writeHead(200, {
      'Content-Type': 'application/json; charset=utf-8',
      'Cache-Control': 'no-store'      // 改 JSON 立刻生效，不缓存
    })
    响应.end(内容)
  } catch {
    响应.writeHead(404, { 'Content-Type': 'application/json; charset=utf-8' })
    响应.end(JSON.stringify({ 错误: `没有 ${名字}.json` }))
  }
}).listen(端口, () => {
  console.log(`假接口跑在 http://127.0.0.1:${端口}`)
  console.log(`数据目录：${数据目录}`)
  if (延迟) console.log(`模拟延迟：${延迟}ms`)
})
```

## 用法

数据目录：

```
数据/
├─ 商品列表.json
├─ 商品-1.json
├─ 商品-2.json
├─ 购物车.json
└─ 优惠券.json
```

请求：

```
GET http://127.0.0.1:8000/商品列表
GET http://127.0.0.1:8000/商品-1
GET http://127.0.0.1:8000/优惠券
```

启动：

```bash
node 假接口.js

# 模拟慢网络
延迟=300 node 假接口.js
```

## 支持写操作

前端的购物车要能改：

```js
if (请求.method === 'POST' || 请求.method === 'PUT') {
  const 块们 = []
  for await (const 块 of 请求) 块们.push(块)
  const 新内容 = Buffer.concat(块们).toString('utf8')

  // 校验是不是合法 JSON
  try {
    JSON.parse(新内容)
  } catch {
    响应.writeHead(400, { 'Content-Type': 'application/json' })
    响应.end(JSON.stringify({ 错误: '请求体不是合法 JSON' }))
    return
  }

  await fs.writeFile(文件, 新内容, 'utf8')
  响应.writeHead(200, { 'Content-Type': 'application/json' })
  响应.end('{"成功":true}')
  return
}
```

## 加一点真实感

### 随机失败

```js
if (process.env.随机失败 && Math.random() < Number(process.env.随机失败)) {
  响应.writeHead(500, { 'Content-Type': 'application/json' })
  响应.end(JSON.stringify({ 错误: '服务器开小差了' }))
  return
}
```

测前端的错误处理、重试逻辑很有用。

### 慢一点的接口

```js
const 慢接口 = {
  '商品列表': 800,
  '购物车': 300
}

const 这次延迟 = 慢接口[名字] || 延迟
if (这次延迟) await new Promise(r => setTimeout(r, 这次延迟))
```

## 为什么自己写

- `json-server` 的写操作会改你的源文件（容易不小心提交脏数据）
- 它的路由规则固定，想加自定义逻辑要写 middleware
- 三十行的事，装个依赖反而多了 `node_modules`

自己写的好处是**完全可控**：想加什么行为就加，行为不对可以直接改那一行。

## 和 Vite 代理配合

```js
// vite.config.js
export default defineConfig({
  server: {
    proxy: {
      '/数据': {
        target: 'http://127.0.0.1:8000',
        rewrite: 路径 => 路径.replace(/^\/数据/, '')
      }
    }
  }
})
```

前端请求 `/数据/商品列表`，实际到 `http://127.0.0.1:8000/商品列表`。同源，没有 CORS。

## 一个坑

Windows 上端口如果被占用：

```
Error: listen EADDRINUSE: address already in use :::8000
```

查占用：

```powershell
netstat -ano | findstr :8000
taskkill /PID 进程号 /F
```

或者启动时换端口：

```bash
端口=8001 node 假接口.js
```

代码里改成 `Number(process.env.端口 || 8000)`。
""",
    标签=["Node.js", "假接口", "联调"],
)

输出 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_清单_08.json")
with open(输出, "w", encoding="utf-8") as f:
    json.dump(清单, f, ensure_ascii=False, indent=2)

print(f"生成 {输出}  共 {len(清单)} 篇")
for 项 in 清单:
    字 = len(re.sub(r"\s", "", 项["正文"]))
    print(f"  {项['日期']}  {项['分类']:12} {字:5}字  {项['标题']}")
