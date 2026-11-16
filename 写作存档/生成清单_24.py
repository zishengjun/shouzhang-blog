# -*- coding: utf-8 -*-
"""第二十四批：补 Node.js / Redis-Celery / Nginx / Docker / CI-CD（都在 6-7 篇）。"""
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


# ══════════════ Node.js（7 → 10）
加(
    "Node 的 process 和子进程",
    "nodejs",
    "2025-09-18",
    r"""
`process` 是全局对象，装着当前进程的一切。

## 一、常用属性

```js
process.argv          // 命令行参数
process.env           // 环境变量
process.cwd()         // 当前工作目录
process.pid           // 进程号
process.platform      // 'linux' / 'win32' / 'darwin'
process.version       // 'v20.11.0'
process.uptime()      // 已运行秒数
process.memoryUsage() // { rss, heapTotal, heapUsed, external }
```

## 二、命令行参数

```js
// node 脚本.js 输入.txt --输出=结果.txt
console.log(process.argv)
// ['/usr/bin/node', '/path/脚本.js', '输入.txt', '--输出=结果.txt']
```

前两个是 node 路径和脚本路径，真正的参数从 `argv[2]` 开始。

自己解析：

```js
const 参数 = process.argv.slice(2)
const 位参数 = 参数.filter(项 => !项.startsWith('--'))
const 选项 = Object.fromEntries(
  参数
    .filter(项 => 项.startsWith('--'))
    .map(项 => 项.slice(2).split('='))
)

console.log(位参数[0])    // 输入.txt
console.log(选项.输出)    // 结果.txt
```

或者用 Node 18+ 自带的 `util.parseArgs`：

```js
const { parseArgs } = require('node:util')

const { values, positionals } = parseArgs({
  allowPositionals: true,
  options: {
    输出: { type: 'string' },
    详细: { type: 'boolean' },
  },
})

console.log(positionals[0])   // 输入.txt
console.log(values.输出)      // 结果.txt
```

## 三、环境变量

```js
process.env.NODE_ENV           // 'production'
process.env.DATABASE_URL

// 设置（只影响当前进程和子进程）
process.env.我的变量 = '值'
```

`.env` 文件不会自动加载，要装 `dotenv`：

```js
require('dotenv').config()
```

Node 20.6+ 自带：

```bash
node --env-file=.env 脚本.js
```

## 四、退出码

```js
process.exit(0)      // 正常
process.exit(1)      // 一般错误
process.exitCode = 1 // 设置但不立即退出（推荐）
```

**推荐 `process.exitCode`** —— 让进程自然结束，pending 的 IO 还能完成。

`process.exit()` 会立即终止，可能丢掉还没写完的日志。

## 五、优雅退出

```js
let 要退出 = false

async function 收尾(信号) {
  if (要退出) return
  要退出 = true
  console.log(`收到 ${信号}，正在收尾`)

  try {
    await 关闭服务器()      // 停止接受新连接，等现有请求完成
    await 关闭数据库()
    console.log('收尾完成')
    process.exit(0)
  } catch (错) {
    console.error('收尾失败', 错)
    process.exit(1)
  }
}

process.on('SIGTERM', () => 收尾('SIGTERM'))    // kill / systemd stop
process.on('SIGINT', () => 收尾('SIGINT'))      // Ctrl+C
```

```js
async function 关闭服务器() {
  return new Promise((解决, 拒绝) => {
    服务.close(错 => 错 ? 拒绝(错) : 解决())
    // 加个超时，别无限等
    setTimeout(() => 解决(), 10000)
  })
}
```

**必须实现**。不然部署时 `systemctl restart` 会硬杀，正在处理的请求全部失败。

## 六、子进程

```js
const { exec, execSync, spawn, spawnSync } = require('child_process')

// 简单命令（有 shell，能写管道）
exec('ls -la | head -5', (错, 标准输出, 标准错误) => {
  if (错) throw 错
  console.log(标准输出)
})

// 长输出（exec 有 1MB 缓冲上限）
const 子 = spawn('mysqldump', ['商店'])

子.stdout.on('data', 块 => process.stdout.write(块))
子.stderr.on('data', 块 => console.error(块.toString()))
子.on('close', 码 => console.log('退出码', 码))
```

| | exec | spawn |
|---|---|---|
| shell | 有 | 无（默认） |
| 输出 | 缓冲后一次给 | 流式 |
| 适合 | 短命令 | 长时间、大输出 |
| 缓冲上限 | 1MB（默认） | 无 |

**备份、导出这类大输出用 `spawn`** —— `exec` 超过 1MB 会被截断。

## 七、一个实际的用法

```js
const { spawn } = require('child_process')
const { createWriteStream } = require('fs')

function 备份数据库() {
  return new Promise((解决, 拒绝) => {
    const 输出 = createWriteStream(`备份-${new Date().toISOString().slice(0, 10)}.sql`)
    const 子 = spawn('mysqldump', [
      '--single-transaction', '--quick', '商店',
    ], {
      env: { ...process.env, MYSQL_PWD: process.env.数据库密码 },
    })

    子.stdout.pipe(输出)
    子.stderr.on('data', 块 => console.error(块.toString()))

    子.on('error', 拒绝)
    子.on('close', 码 => {
      输出.end()
      码 === 0 ? 解决() : 拒绝(new Error(`mysqldump 退出码 ${码}`))
    })
  })
}
```

## 八、`process.memoryUsage()`

```js
setInterval(() => {
  const 用 = process.memoryUsage()
  console.log(`RSS ${(用.rss / 1024 / 1024).toFixed(0)}MB  ` +
              `堆 ${(用.heapUsed / 1024 / 1024).toFixed(0)}/${(用.heapTotal / 1024 / 1024).toFixed(0)}MB`)
}, 60000)
```

`rss` 是进程实际占用，`heapUsed` 是 V8 堆用了多少。

**`heapUsed` 持续上涨说明有泄漏。**

## 九、一个实战：内存泄漏排查

```js
// 超过 400MB 就怀疑泄漏
const 上限 = 400 * 1024 * 1024

setInterval(() => {
  const { rss } = process.memoryUsage()
  if (rss > 上限) {
    console.error(`内存 ${(rss / 1024 / 1024).toFixed(0)}MB 超过上限`)

    // 不是立即退出，而是优雅重启（PM2 会拉起新进程）
    if (process.send) {
      process.send('ready')      // PM2 的 gracefulReload
    } else {
      process.exit(1)
    }
  }
}, 60000)
```

这是止血。真治要抓堆快照：

```bash
node --inspect app.js
# 然后 Chrome 打开 chrome://inspect
```

## 十、几个坑

### 一、`process.cwd()` 和 `__dirname` 不同

```js
// 启动：cd /tmp && node /app/脚本.js
process.cwd()   // '/tmp'
__dirname       // '/app'
```

`fs.readFileSync('./配置.json')` 用的是 `cwd`。脚本在别处启动就找不到文件。

用 `path.join(__dirname, '配置.json')`。

### 二、未捕获异常会让进程退出

```js
process.on('uncaughtException', 错 => {
  console.error('未捕获', 错)
  // 记录日志后退出 —— 状态可能已损坏
  process.exit(1)
})
```

不要在这里「继续运行」—— 内存、连接池、状态都可能不一致。

### 三、`process.exit()` 会截断输出

```js
console.log('很长的一行')
process.exit(0)
```

`console.log` 到 `stdout` 是异步的（管道时），`exit` 可能让它没写完。

用 `process.exitCode = 0` 让进程自然结束。
""",
    标签=["Node.js", "process", "子进程"],
)

加(
    "Node 连接 MySQL 和 Redis",
    "nodejs",
    "2025-09-26",
    r"""
Node 端的数据库连接，重点是连接池和正确的关闭。

## 一、MySQL

```bash
npm i mysql2
```

**用 `mysql2`，不用 `mysql`** —— 后者已停止维护，而且不支持 Promise。

```js
const mysql = require('mysql2/promise')

const 池 = mysql.createPool({
  host: '127.0.0.1',
  port: 3306,
  user: '商店',
  password: process.env.数据库密码,
  database: '商店',
  charset: 'utf8mb4',
  waitForConnections: true,
  connectionLimit: 10,     // 池里最多 10 个连接
  queueLimit: 0,           // 排队上限，0 = 不限
  timezone: '+08:00',
})
```

### 查询

```js
// 普通查询
const [行们] = await 池.query('SELECT * FROM 商店_商品 WHERE 上架 = ?', [1])

// 带命名参数（更可读）
const [行们2] = await 池.query(
  'SELECT * FROM 商店_商品 WHERE 上架 = :上架 LIMIT :限',
  { 上架: 1, 限: 20 }
)
```

`execute` 和 `query` 的区别：

| | query | execute |
|---|---|---|
| 预编译 | 否 | 是 |
| 占位符 | `?` 拼字符串 | `?` 真参数绑定 |
| 复用 | — | 有语句缓存 |
| 适合 | 一次性 | 反复执行同一句 |

```js
// 同一个 SQL 执行多次 → execute 更快
const [行们] = await 池.execute('SELECT * FROM 商店_商品 WHERE id = ?', [编号])
```

### 占位符不能用在标识符上

```js
// 错：表名不能用 ?
await 池.query('SELECT * FROM ?', ['商店_商品'])

// 对：拼接前白名单校验
const 允许的表 = ['商店_商品', '商店_订单']
if (!允许的表.includes(表名)) throw new Error('表名不合法')
await 池.query(`SELECT * FROM ${表名}`)
```

### 事务

```js
const 连接 = await 池.getConnection()
try {
  await 连接.beginTransaction()

  const [结果] = await 连接.execute(
    'UPDATE 商店_商品 SET 库存 = 库存 - ? WHERE id = ? AND 库存 >= ?',
    [数量, 商品编号, 数量]
  )

  if (结果.affectedRows === 0) {
    throw new Error('库存不足')
  }

  await 连接.execute(
    'INSERT INTO 商店_订单 (商品编号, 数量) VALUES (?, ?)',
    [商品编号, 数量]
  )

  await 连接.commit()
} catch (错) {
  await 连接.rollback()
  throw 错
} finally {
  连接.release()        // 必须还回池
}
```

**`release()` 不能忘** —— 不还的话池里的连接越来越少，最后全部卡死。

## 二、Redis

```bash
npm i redis
```

```js
const { createClient } = require('redis')

const 缓存 = createClient({
  url: 'redis://127.0.0.1:6379/1',
  socket: { reconnectStrategy: (次数) => Math.min(次数 * 100, 3000) },
})

缓存.on('error', 错 => console.error('Redis 错误', 错))

await 缓存.connect()
```

**必须显式 `connect()`**（v4 之后不自动连）。

```js
await 缓存.set('键', '值', { EX: 300 })
const 值 = await 缓存.get('键')

// 对象要序列化
await 缓存.set('商品:1', JSON.stringify(商品), { EX: 300 })
const 商品 = JSON.parse(await 缓存.get('商品:1'))

await 缓存.del('键')
await 缓存.incr('计数')
await 缓存.expire('计数', 86400)
```

## 三、缓存查询的完整封装

```js
async function 带缓存(键, 加载, 过期 = 300) {
  const 缓存值 = await 缓存.get(键)
  if (缓存值 === 'NULL') return null
  if (缓存值) return JSON.parse(缓存值)

  const 值 = await 加载()
  if (值 === null || 值 === undefined) {
    // 缓存空值，防穿透
    await 缓存.set(键, 'NULL', { EX: 60 })
    return null
  }

  await 缓存.set(键, JSON.stringify(值), { EX: 过期 + Math.floor(Math.random() * 60) })
  return 值
}

// 用
const 商品 = await 带缓存(`商品:${编号}`, async () => {
  const [行们] = await 池.query('SELECT * FROM 商店_商品 WHERE id = ?', [编号])
  return 行们[0] || null
})
```

## 四、关闭连接

```js
async function 收尾() {
  await 池.end()        // 关池，等现有查询完成
  await 缓存.quit()     // 发 QUIT，等确认
  // 或者 缓存.disconnect() —— 立即断开，不等
}

process.on('SIGTERM', async () => {
  await 收尾()
  process.exit(0)
})
```

不关的话，进程退出时可能丢掉正在执行的命令。

## 五、几个坑

### 一、连接池太小

```js
connectionLimit: 10
```

10 个并发查询就满了，第 11 个开始排队。

**经验值**：`connectionLimit × 实例数 ≤ MySQL 的 max_connections × 0.8`。

PM2 开 4 个进程 × 10 = 40 个连接，MySQL 默认 `max_connections` 是 151，够用。

### 二、忘了释放连接

```js
const 连接 = await 池.getConnection()
await 连接.query(...)
// 忘了 连接.release()
```

跑一会儿就卡住（池耗尽）。用 `try/finally` 保证释放。

或者干脆不手动拿连接：

```js
// 池自动管理
await 池.query(...)
```

只有事务才需要手动 `getConnection()`。

### 三、时区

```js
timezone: '+08:00'
```

不设的话，MySQL 返回的 `DATETIME` 会被当成 UTC 解析，显示的时间差 8 小时。

### 四、中文乱码

```js
charset: 'utf8mb4'
```

`utf8` 存不了 emoji（四字节字符）。统一用 `utf8mb4`。

### 五、`JSON.parse(null)`

```js
const 值 = await 缓存.get('键')      // null
JSON.parse(值)                       // 报错：Unexpected token o
```

先判断 `if (!值) return null`。

## 六、一个完整的工具模块

```js
// 数据库.js
const mysql = require('mysql2/promise')
const { createClient } = require('redis')

const 池 = mysql.createPool({ /* ... */ })
const 缓存 = createClient({ url: process.env.REDIS_URL })

async function 启动() {
  await 缓存.connect()
  const [行们] = await 池.query('SELECT 1 AS 活')
  console.log('数据库连接正常', 行们)
}

async function 收尾() {
  await 池.end()
  await 缓存.quit()
}

module.exports = { 池, 缓存, 启动, 收尾 }
```

```js
// app.js
const { 启动, 收尾 } = require('./数据库')

启动().then(() => {
  const 服务 = app.listen(3000, () => console.log('http://127.0.0.1:3000'))

  process.on('SIGTERM', async () => {
    服务.close(async () => {
      await 收尾()
      process.exit(0)
    })
  })
}).catch(错 => {
  console.error('启动失败', 错)
  process.exit(1)
})
```

## 七、一个反思

最早我用 `mysql`（不带 2）的回调式 API，写了一堆嵌套：

```js
池.query(sql1, (错1, 行1) => {
  池.query(sql2, (错2, 行2) => {
    // ...
  })
})
```

换成 `mysql2/promise` + `async/await` 之后，代码短了一半，而且 `try/catch` 能统一处理错误。
""",
    标签=["Node.js", "MySQL", "Redis"],
)

加(
    "Node 的定时任务和队列",
    "nodejs",
    "2025-10-02",
    r"""
不用 Celery，Node 自己也能做定时和队列。

## 一、最朴素的定时

```js
setInterval(async () => {
  try {
    await 清理过期数据()
  } catch (错) {
    console.error('清理失败', 错)
  }
}, 60 * 60 * 1000)
```

三个注意：

1. **必须 `try/catch`** —— 不 catch 的话未捕获拒绝会让进程退出
2. **`setInterval` 不保证准时** —— 上一个还没跑完，下一个可能已经触发
3. **进程重启就没了**

## 二、防止任务重叠

```js
let 正在跑 = false

setInterval(async () => {
  if (正在跑) {
    console.log('上一次还没跑完，跳过')
    return
  }
  正在跑 = true
  try {
    await 清理过期数据()
  } catch (错) {
    console.error(错)
  } finally {
    正在跑 = false
  }
}, 60 * 60 * 1000)
```

清理任务跑 90 分钟时，下一小时的触发会跳过 —— 而不是并发跑两份。

## 三、用 `setTimeout` 递归更稳

```js
async function 循环跑() {
  try {
    await 清理过期数据()
  } catch (错) {
    console.error(错)
  }
  // 跑完了再排下一次
  setTimeout(循环跑, 60 * 60 * 1000)
}

循环跑()
```

`setInterval` 是「每 60 分钟触发一次」，`setTimeout` 递归是「跑完后隔 60 分钟再跑」。

后者不会重叠，间隔更准确。

## 四、用 cron 表达式

```bash
npm i node-cron
```

```js
const cron = require('node-cron')

// 每天 3:00
cron.schedule('0 3 * * *', async () => {
  try {
    await 备份数据库()
  } catch (错) {
    console.error('备份失败', 错)
  }
}, {
  timezone: 'Asia/Shanghai',
})

// 每 10 分钟
cron.schedule('*/10 * * * *', () => 同步库存())
```

**别忘了 `timezone`** —— 不设的话用服务器时区（容器里通常是 UTC）。

## 五、一个任务队列

任务量不大时，一个内存队列就够：

```js
class 队列 {
  constructor(并发 = 3) {
    this.待办 = []
    this.正在跑 = 0
    this.并发 = 并发
  }

  加(任务) {
    this.待办.push(任务)
    this.下一个()
  }

  async 下一个() {
    if (this.正在跑 >= this.并发) return
    if (!this.待办.length) return

    this.正在跑++
    const 任务 = this.待办.shift()

    try {
      await 任务()
    } catch (错) {
      console.error('任务失败', 错)
    } finally {
      this.正在跑--
      this.下一个()
    }
  }

  get 剩余() {
    return this.待办.length + this.正在跑
  }
}

const 短信队列 = new 队列(3)

// 用
短信队列.加(() => 发短信('13800138000', '下单成功'))
```

**缺点**：进程重启任务就丢。真业务要用持久化队列。

## 六、持久化队列：用数据库

```js
// 表：任务队列（id, 类型, 参数, 状态, 尝试次数, 创建时间）

async function 取一个任务() {
  const [行们] = await 池.execute(`
    SELECT id, 类型, 参数, 尝试次数
    FROM 任务队列
    WHERE 状态 = '待处理' AND 计划时间 <= NOW()
    ORDER BY 计划时间
    LIMIT 1
    FOR UPDATE SKIP LOCKED
  `)
  return 行们[0] || null
}
```

`FOR UPDATE SKIP LOCKED` 是关键 —— 多个 worker 同时取任务时，各自拿到不同的行（不会重复，也不会互相等锁）。

MySQL 8.0+ 支持。

```js
async function 跑一次() {
  const 连接 = await 池.getConnection()
  try {
    await 连接.beginTransaction()
    const 任务 = await 取一个任务(连接)
    if (!任务) {
      await 连接.rollback()
      return false
    }

    await 连接.execute(
      "UPDATE 任务队列 SET 状态 = '处理中' WHERE id = ?",
      [任务.id]
    )
    await 连接.commit()

    // 事务外执行（耗时长，不要占着事务）
    try {
      await 执行任务(任务)
      await 池.execute("UPDATE 任务队列 SET 状态 = '完成' WHERE id = ?", [任务.id])
    } catch (错) {
      const 次数 = 任务.尝试次数 + 1
      await 池.execute(
        `UPDATE 任务队列
         SET 状态 = ?, 尝试次数 = ?, 计划时间 = DATE_ADD(NOW(), INTERVAL ? SECOND), 错误 = ?
         WHERE id = ?`,
        [
          次数 >= 3 ? '失败' : '待处理',
          次数,
          60 * Math.pow(2, 次数 - 1),      // 60, 120, 240 秒
          String(错).slice(0, 500),
          任务.id,
        ]
      )
    }
    return true
  } finally {
    连接.release()
  }
}

// 每 5 秒取一个
setInterval(async () => {
  while (await 跑一次()) {
    // 一直取，直到取不到
  }
}, 5000)
```

## 七、什么时候用真的队列

| 需求 | 方案 |
|---|---|
| 一个进程、任务量小 | `setInterval` + 内存队列 |
| 要重启不丢 | 数据库表 + `SKIP LOCKED` |
| 高吞吐、多语言 | Redis + BullMQ |
| 复杂调度、可视化 | 上专门的队列服务 |

BullMQ：

```js
const { Queue, Worker } = require('bullmq')

const 队列 = new Queue('短信', { connection: { host: '127.0.0.1' } })

await 队列.add('发短信', { 手机号: '138...' }, {
  attempts: 3,
  backoff: { type: 'exponential', delay: 60000 },
})

new Worker('短信', async 任务 => {
  await 发短信(任务.data.手机号)
}, { connection: { host: '127.0.0.1' } })
```

重试、退避、持久化、并发、可视化（Bull Board）都有了。

## 八、一个坑：定时任务和进程数

```bash
pm2 start app.js -i 4
```

4 个进程，每个都执行 `cron.schedule` —— **定时任务跑了 4 次**。

修法一，只在主进程跑：

```js
if (process.env.NODE_APP_INSTANCE === '0') {
  cron.schedule('0 3 * * *', 备份数据库)
}
```

PM2 的 cluster 模式会给每个进程设 `NODE_APP_INSTANCE`（0, 1, 2, 3）。

修法二，用 `pm2 start app.js -i 4` 加一个单独的脚本：

```bash
pm2 start app.js -i 4              # web
pm2 start 定时.js                   # 只有一份
```

**推荐第二种** —— 职责分离，定时任务不影响 web 进程。

## 九、一个反思

最早我把定时任务写在 `app.js` 里，本地开发时没问题。

上线用 PM2 开了 4 个进程，备份任务一天跑了 4 次，磁盘空间两天就满了。

**多进程环境下，「只该跑一次」的东西必须显式处理。**
""",
    标签=["Node.js", "定时任务", "队列"],
)

# ══════════════ Redis / Celery（6 → 9）
加(
    "Redis 的内存和持久化",
    "redis-celery",
    "2025-10-10",
    r"""
Redis 是内存数据库，内存满了会怎样？重启会不会丢数据？

## 一、看内存

```bash
redis-cli info memory
```

```
used_memory: 52428800               # 50MB（Redis 实际用的）
used_memory_human: 50.00M
used_memory_rss: 62914560           # 60MB（操作系统看到的，含碎片）
maxmemory: 0                        # 0 = 不限制
maxmemory_policy: noeviction
mem_fragmentation_ratio: 1.20       # 碎片率
```

`mem_fragmentation_ratio` 大于 1.5 说明碎片多，可以重启或者开 `activedefrag`。

## 二、设置内存上限

```conf
# redis.conf
maxmemory 256mb
maxmemory-policy allkeys-lru
```

**不设上限的话，Redis 会一直吃内存，直到系统 OOM 把整个进程杀掉。**

## 三、淘汰策略

| 策略 | 行为 |
|---|---|
| `noeviction` | 内存满了拒绝写入（默认） |
| `allkeys-lru` | 所有键里淘汰最久没用的 |
| `allkeys-lfu` | 淘汰访问频率最低的 |
| `allkeys-random` | 随机淘汰 |
| `volatile-lru` | 只淘汰「设了过期时间」的键 |
| `volatile-ttl` | 淘汰「最快过期」的 |
| `volatile-random` | 在设了过期时间的键里随机 |

**缓存用 `allkeys-lru`** —— 缓存的数据都能重建。

**混合用途（缓存 + 队列）**要小心：`allkeys-lru` 可能把队列消息淘汰掉。这时候用 `volatile-lru`（只淘汰缓存，队列消息不设过期时间）。

```conf
# 缓存和队列分开库
# 库 0：缓存          库 1：Celery 队列
maxmemory-policy volatile-lru
```

更好的是**分成两个 Redis 实例**，各自配策略。

## 四、持久化：RDB

```conf
save 900 1        # 900 秒内有 1 个键变化就存
save 300 10       # 300 秒内有 10 个变化
save 60 10000     # 60 秒内有 10000 个变化
dbfilename dump.rdb
dir /var/lib/redis
```

```bash
# 手动触发
redis-cli bgsave
```

RDB 是**快照** —— 每隔一段时间把内存 dump 到文件。

- **优点**：文件小、恢复快
- **缺点**：两次快照之间宕机，那段时间的数据丢了

## 五、持久化：AOF

```conf
appendonly yes
appendfsync everysec        # 每秒刷盘
```

- **优点**：最多丢 1 秒数据
- **缺点**：文件大、恢复慢

三种 `appendfsync`：

| 值 | 丢数据 | 性能 |
|---|---|---|
| `always` | 基本不丢 | 最慢（每次写都刷盘） |
| `everysec` | 最多 1 秒 | 平衡（推荐） |
| `no` | 交给操作系统（可能几十秒） | 最快 |

## 六、推荐配置

```conf
# 缓存 + 持久化都要
appendonly yes
appendfsync everysec
save 900 1
save 300 10

# 内存上限和淘汰
maxmemory 512mb
maxmemory-policy volatile-lru
```

`volatile-lru` 只淘汰设了 TTL 的键 —— 缓存设了 TTL，队列消息不设，不会被淘汰。

## 七、RDB 和 AOF 混用

Redis 4.0+ 支持混合持久化：

```conf
aof-use-rdb-preamble yes
```

AOF 文件开头是 RDB 格式（快速加载），后面追加命令（增量）。

恢复时先加载 RDB 部分，再重放 AOF 命令 —— 又快又能少丢数据。

## 八、一个实际的检查

```bash
redis-cli info persistence
```

```
rdb_last_bgsave_status: ok
rdb_last_bgsave_time_sec: 2
aof_enabled: 1
aof_last_write_status: ok
aof_rewrite_in_progress: 0
```

`ok` 表示上次持久化成功。`err` 就要查（磁盘满、权限）。

## 九、备份

```bash
# RDB 文件直接拷
cp /var/lib/redis/dump.rdb /backup/dump-$(date +%F).rdb

# 或者用 redis-cli
redis-cli --rdb /backup/dump-$(date +%F).rdb
```

AOF 是目录（`appendonlydir/`），整个目录拷。

```bash
tar czf /backup/aof-$(date +%F).tar.gz -C /var/lib/redis appendonlydir
```

## 十、一个坑：RDB 期间 fork 阻塞

```bash
redis-cli info stats | grep fork
```

```
latest_fork_usec: 15234
```

`bgsave` 会 fork 一个子进程。fork 期间主进程暂停（约 15ms）。

**内存越大，fork 越慢**。10GB 的实例 fork 可能要 100ms+，期间所有请求卡住。

缓解：

```conf
# 关掉透明大页（THP），它会让 fork 变慢
# Linux 上：
echo never > /sys/kernel/mm/transparent_hugepage/enabled
```

## 十一、什么时候不用 Redis 存重要数据

Redis 的持久化不是事务级的 —— 宕机可能丢最后几秒。

**订单、支付、用户余额这类不能丢的，必须落 MySQL。**

Redis 适合：

- 缓存（丢了能重建）
- 会话（丢了要重新登录，可接受）
- 计数器（丢了少几个浏览数）
- 队列（配合持久化 + 幂等，可接受）

## 十二、一个实际的配置

```conf
# /etc/redis/redis.conf

bind 127.0.0.1
port 6379
daemonize no
supervised systemd

# 内存
maxmemory 512mb
maxmemory-policy volatile-lru
maxmemory-samples 5

# 持久化
appendonly yes
appendfsync everysec
aof-use-rdb-preamble yes
save 900 1
save 300 10
save 60 10000

# 日志
loglevel notice
logfile /var/log/redis/redis.log

# 慢查询
slowlog-log-slower-than 10000     # 10ms
slowlog-max-len 128

# 安全
requirepass 密码
rename-command FLUSHALL ""        # 禁用清库命令
```

最后两行很重要 —— 生产环境禁用 `FLUSHALL`（防止误操作清空所有数据）。
""",
    标签=["Redis", "持久化", "内存"],
)

加(
    "Celery 的定时任务：beat 的坑",
    "redis-celery",
    "2025-10-15",
    r"""
`beat_schedule` 配好了，任务却没按时间跑。

## 一、基本配置

```python
# 商店/tasks.py
from celery import Celery
from celery.schedules import crontab

应用 = Celery('商店', broker='redis://127.0.0.1:6379/0')

应用.conf.beat_schedule = {
    '每天凌晨清理过期优惠券': {
        'task': '商店.tasks.清理优惠券',
        'schedule': crontab(hour=3, minute=0),
    },
    '每十分钟同步库存': {
        'task': '商店.tasks.同步库存',
        'schedule': 600.0,
    },
    '每周一早上发周报': {
        'task': '商店.tasks.发周报',
        'schedule': crontab(hour=9, minute=0, day_of_week=1),
    },
}

应用.conf.timezone = 'Asia/Shanghai'
应用.conf.enable_utc = False
```

## 二、beat 和 worker 是两个进程

```bash
celery -A 商店.tasks worker --loglevel=info      # 执行任务
celery -A 商店.tasks beat --loglevel=info        # 到点发任务
```

**只起 worker 不起 beat，定时任务永远不会触发。**

这是最常见的坑。检查：

```bash
ps aux | grep 'celery.*beat'
systemctl status celery-beat
```

## 三、beat 会把调度写进文件

```bash
celery -A 商店.tasks beat --loglevel=info
# celerybeat-schedule 文件在当前目录
```

指定路径：

```bash
celery -A 商店.tasks beat \
    --schedule=/var/lib/celery/beat-schedule \
    --loglevel=info
```

**这个文件记录了「上次跑是什么时候」** —— 删了之后，某些任务可能立即重跑。

## 四、一个实际的问题：容器里两个 beat

Docker Compose 里：

```yaml
services:
  worker:
    command: celery -A 商店.tasks worker --loglevel=info
  beat:
    command: celery -A 商店.tasks beat --loglevel=info
```

`beat` 只能有一个实例。如果部署时起了两份（比如滚动更新期间旧的还没停），任务会被发两次。

**用锁保证只有一个 beat 在跑**：

```yaml
services:
  beat:
    command: celery -A 商店.tasks beat --loglevel=info
    deploy:
      replicas: 1        # 明确只一份
```

单机部署时：

```bash
# 用 flock 防止启动两份
flock -n /var/lock/celery-beat.lock \
    celery -A 商店.tasks beat --loglevel=info
```

## 五、crontab 的时区

```python
应用.conf.timezone = 'Asia/Shanghai'
应用.conf.enable_utc = False
```

**两个都要设。**

- `enable_utc = True`（默认）+ `timezone = 'Asia/Shanghai'`：crontab 用上海时间，但内部按 UTC 换算
- `enable_utc = False` + `timezone = 'Asia/Shanghai'`：全用本地时间

容器里通常没有时区数据：

```dockerfile
ENV TZ=Asia/Shanghai
RUN ln -snf /usr/share/zoneinfo/$TZ /etc/localtime && echo $TZ > /etc/timezone
RUN pip install tzdata      # Python 需要时区数据库
```

不装 `tzdata` 会报：

```
ZoneInfoNotFoundError: 'No time zone found with key Asia/Shanghai'
```

## 六、动态调度

改 `beat_schedule` 要重启 beat。不想重启就用数据库调度：

```bash
pip install django-celery-beat
```

```python
INSTALLED_APPS += ['django_celery_beat']

CELERY_BEAT_SCHEDULER = 'django_celery_beat.schedulers:DatabaseScheduler'
```

```bash
python manage.py migrate
```

之后在 Django Admin 里能看到「周期性任务」，改时间不用重启。

`DatabaseScheduler` 每一分钟检查一次数据库有没有变化。

## 七、一个实际的坑：任务被跳过

```python
'每十分钟同步库存': {
    'task': '商店.tasks.同步库存',
    'schedule': 600.0,
},
```

如果「同步库存」跑了 15 分钟，第十一分钟的触发会怎样？

**取决于 `expires`**：

```python
{
    'task': '商店.tasks.同步库存',
    'schedule': 600.0,
    'options': {'expires': 300},      # 5 分钟没被处理就丢弃
}
```

不设 `expires` 时，任务会积压 —— 每十分钟进一个，处理得慢就越积越多。

**建议给所有定时任务都设 `expires`**（略小于间隔）：

```python
{
    'task': '商店.tasks.同步库存',
    'schedule': 600.0,
    'options': {'expires': 540},      # 9 分钟
},
```

## 八、监控

```bash
# 看 beat 有没有在发任务
celery -A 商店.tasks inspect scheduled
```

```
celery@主机: {
  '商店.tasks.同步库存': <Eta: 2025-10-15 10:10:00+08:00>,
  '商店.tasks.清理优惠券': <Eta: 2025-10-16 03:00:00+08:00>,
}
```

```bash
# 看 worker 收到了什么
celery -A 商店.tasks inspect active
```

Python 里检查：

```python
from celery.schedules import schedule

for 名, 配置 in 应用.conf.beat_schedule.items():
    间隔 = 配置['schedule']
    if isinstance(间隔, schedule):
        print(f'{名}: 每 {间隔.run_every.total_seconds():.0f} 秒')
```

## 九、一个完整的 systemd 配置

```ini
# /etc/systemd/system/celery-beat.service
[Unit]
Description=Celery Beat
After=network.target redis.service

[Service]
Type=simple
User=www-data
WorkingDirectory=/var/www/商店
EnvironmentFile=/var/www/商店/.env
ExecStart=/var/www/商店/venv/bin/celery -A 商店.tasks beat \
    --loglevel=info \
    --schedule=/var/lib/celery/beat-schedule
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

```bash
sudo mkdir -p /var/lib/celery
sudo chown www-data:www-data /var/lib/celery
sudo systemctl enable --now celery-beat
```

## 十、一个反思

最早我以为「配了 beat_schedule 就会跑」，结果 worker 在跑、beat 没起，等了三天发现优惠券没清理。

后来加了监控：

```python
# 每天检查「最近一次任务执行时间」
最近 = 任务记录.objects.filter(动作='清理优惠券').first()
if not 最近 or 最近.时间 < timezone.now() - timedelta(days=1, hours=2):
    发告警('清理优惠券任务可能没跑')
```

**定时任务的失败是静默的** —— 不会报错，只是不执行。必须有「它跑了吗」的检查。
""",
    标签=["Celery", "beat", "定时任务"],
)

输出 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_清单_24.json")
with open(输出, "w", encoding="utf-8") as f:
    json.dump(清单, f, ensure_ascii=False, indent=2)

print(f"生成 {输出}  共 {len(清单)} 篇")
总 = 0
for 项 in 清单:
    字 = len(re.sub(r"\s", "", 项["正文"]))
    总 += 字
    print(f"  {项['日期']}  {项['分类']:12} {字:5}字  {项['标题']}")
print(f"\n共 {总} 字")
