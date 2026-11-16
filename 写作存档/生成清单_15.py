# -*- coding: utf-8 -*-
"""第十五批：补最薄的分类（Node.js / Redis-Celery / CI-CD / Nginx / Git / 构建工具）。"""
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


# ══════════════ Node.js（3 篇）
加(
    "Node 的流和背压：读大文件不炸内存",
    "nodejs",
    "2025-08-26",
    r"""
一百万个订单记录要处理，`readFile` 直接 OOM。

## 先看问题

```js
const fs = require('fs')

const 数据 = fs.readFileSync('订单.log', 'utf8')     // 500MB 进内存
const 行们 = 数据.split('\n')                        // 再来一份
行们.forEach(行 => 处理(行))
```

`readFile` 一次读完，`split` 又建一个数组。500MB 的文件实际占用 1GB 以上。

## 用流

```js
const fs = require('fs')
const readline = require('readline')

const 流 = fs.createReadStream('订单.log', { encoding: 'utf8' })
const 行流 = readline.createInterface({ input: 流, crlfDelay: Infinity })

for await (const 行 of 行流) {
  处理(行)
}
```

内存里只有当前这一块（默认 64KB）。

## 输出也要用流

```js
const 读 = fs.createReadStream('订单.log')
const 写 = fs.createWriteStream('处理结果.log')

读.pipe(转大写).pipe(写)
```

`pipe` 自动处理背压。

## 什么是背压

```js
读.on('data', 块 => {
  写.write(转换(块))       // 磁盘慢的时候，write 返回 false
})
```

如果写入速度跟不上读取速度，缓冲区会越积越多 —— 内存涨。

`write()` 返回 `false` 表示「缓冲区满了，别再写了」。

## 手动处理背压

```js
const 读 = fs.createReadStream('大文件')
const 写 = fs.createWriteStream('输出')

读.on('data', 块 => {
  const 还写得动 = 写.write(转换(块))
  if (!还写得动) {
    读.pause()                                   // 暂停读
    写.once('drain', () => 读.resume())          // 写完了继续
  }
})

读.on('end', () => 写.end())
```

`pipe` 帮你做了这件事，手写 `on('data')` 就要自己处理。

## 一个实际的处理流程

```js
const fs = require('fs')
const readline = require('readline')

async function 统计(文件路径) {
  const 行流 = readline.createInterface({
    input: fs.createReadStream(文件路径, { encoding: 'utf8' }),
    crlfDelay: Infinity,
  })

  let 总数 = 0
  let 总额 = 0

  for await (const 行 of 行流) {
    if (!行.trim()) continue
    const 字段 = 行.split('\t')
    if (字段.length < 3) continue

    总数 += 1
    总额 += Number(字段[2]) || 0
  }

  return { 总数, 总额 }
}

统计('订单.log').then(console.log)
```

## 转换流

```js
const { Transform } = require('stream')

const 转大写 = new Transform({
  transform(块, 编码, 回调) {
    回调(null, 块.toString().toUpperCase())
  },
})

fs.createReadStream('a.txt')
  .pipe(转大写)
  .pipe(fs.createWriteStream('b.txt'))
```

要异步转换时，`回调` 里传结果而不是 return。

## pipeline 比 pipe 好

```js
const { pipeline } = require('stream/promises')

await pipeline(
  fs.createReadStream('输入.log'),
  转大写,
  压缩,
  fs.createWriteStream('输出.log.gz'),
)
```

`pipeline` 会：

- 自动处理背压
- 任何一环出错都清理所有流
- 返回 Promise

`pipe` 出错时不会自动关掉其它流，会泄漏文件句柄。

## 对象模式

```js
const { Readable, Writable } = require('stream')

const 商品流 = Readable.from([
  { id: 1, 名字: '牛奶' },
  { id: 2, 名字: '面包' },
])

const 写入流 = new Writable({
  objectMode: true,
  write(商品, 编码, 回调) {
    数据库.插入(商品).then(() => 回调(), 回调)
  },
})

await pipeline(商品流, 写入流)
```

`objectMode: true` 后能传对象，不用序列化。

## 一个实际的坑：readline 的 crlfDelay

```js
readline.createInterface({ input: 流 })
```

Windows 的换行是 `\r\n`，Linux 是 `\n`。不设 `crlfDelay` 时，`\r` 和 `\n` 可能被当成两次换行，产生空行。

```js
readline.createInterface({ input: 流, crlfDelay: Infinity })
```

`Infinity` 表示「把 `\r\n` 当作单个换行」，跨平台一致。

## 一个实测

处理 500MB 的订单日志：

| 方式 | 内存峰值 | 耗时 |
|---|---|---|
| `readFileSync` + `split` | 1.2GB（OOM） | — |
| `readline` | 90MB | 42s |
| `readline` + 批量处理 | 120MB | 38s |

批量处理：

```js
let 批 = []
for await (const 行 of 行流) {
  批.push(解析(行))
  if (批.length >= 1000) {
    await 数据库.批量插入(批)
    批 = []
  }
}
if (批.length) await 数据库.批量插入(批)
```

逐条插入慢，批量快，但批太大又占内存。1000 条是个平衡点。

## 一个提醒

流不会让「处理」变快 —— 它只是让「读」不占内存。

真正的瓶颈往往是下游（数据库写入、网络请求）。流配合批量和限流用：

```js
const 限流 = new (require('stream').Writable)({
  objectMode: true,
  highWaterMark: 10,        // 缓冲 10 条就暂停上游
  async write(项, 编码, 回调) {
    await 处理(项)
    回调()
  },
})
```
""",
    标签=["Node.js", "流", "内存"],
)

加(
    "Node 的 cluster 和 PM2：单核跑满怎么办",
    "nodejs",
    "2025-09-02",
    r"""
Node 单线程，一个核跑满其他核闲着。

## 先确认是 CPU 瓶颈还是 IO

```bash
top -b -n1 | head -10
#   PID USER      PR  NI    VIRT    RES  %CPU  %MEM
#  1234 www-data  20   0  800000 120000  380.0   6.0
```

`%CPU` 380% 说明用了近 4 个核（Node 自己 + 线程池）。

如果 `%CPU` 只有 100%、响应还慢，那是 IO 瓶颈（数据库、网络），加进程也没用。

## cluster：多进程共享端口

```js
const cluster = require('cluster')
const os = require('os')
const http = require('http')

if (cluster.isPrimary) {
  const 核数 = os.cpus().length
  console.log(`主进程 ${process.pid}，启动 ${核数} 个 worker`)

  for (let i = 0; i < 核数; i++) cluster.fork()

  // worker 挂了自动重启
  cluster.on('exit', (worker, 代码, 信号) => {
    console.log(`worker ${worker.process.pid} 退出（${代码}），重启`)
    cluster.fork()
  })
} else {
  http.createServer((请求, 响应) => {
    响应.end(`worker ${process.pid}`)
  }).listen(3000)

  console.log(`worker ${process.pid} 起来了`)
}
```

多个 worker 监听同一个端口，由操作系统分配连接（Linux 上是内核的 SO_REUSEPORT 或者主进程分发）。

## 一个问题：有状态的东西不能跨 worker 共享

```js
let 请求计数 = 0        // 每个 worker 自己一份
```

内存里的限流、会话、缓存都不共享。要改用 Redis。

## PM2：更省事的方案

```bash
npm i -g pm2

pm2 start app.js -i max        # max = CPU 核数
pm2 list
pm2 logs
pm2 restart all
pm2 stop all
pm2 delete all
```

`-i max` 自动按核数起进程。

## 同一个端口被占的坑

```bash
$ node app.js
Error: listen EADDRINUSE: address already in use :::3000
```

```bash
# 找谁占着
ss -tulpn | grep 3000
# 或
lsof -i :3000

kill -9 进程号
```

Windows：

```powershell
netstat -ano | findstr :3000
taskkill /PID 进程号 /F
```

## PM2 的配置文件

```js
// ecosystem.config.js
module.exports = {
  apps: [{
    name: '商店',
    script: 'app.js',
    instances: 'max',
    exec_mode: 'cluster',
    watch: false,
    max_memory_restart: '400M',      // 超过 400M 重启（防内存泄漏）
    env: {
      NODE_ENV: 'production',
      PORT: 3000,
    },
    error_file: '/var/log/商店/error.log',
    out_file: '/var/log/商店/out.log',
    merge_logs: true,
  }],
}
```

```bash
pm2 start ecosystem.config.js
pm2 save                    # 保存当前进程列表
pm2 startup                 # 生成开机自启脚本
```

`pm2 startup` 会打印一条命令，要复制执行一次才生效。

## 内存泄漏

```bash
pm2 list
# 名称     版本  模式     pid   内存    重启次数
# 商店     1.0   cluster  1234  380mb   12
```

内存一直涨、重启次数增加 —— 有泄漏。

`max_memory_restart` 是止血，不是治本：

```bash
node --inspect app.js
# 然后用 Chrome 的 chrome://inspect 连上去看堆快照
```

## 什么时候不用 cluster

- 服务主要是查数据库（IO 密集）：单进程就能处理很多并发
- 服务器只有 1 核：cluster 反而多了进程切换
- 用了 Docker：`docker compose up --scale web=4` 也能多实例

用 Docker 的话：

```yaml
services:
  web:
    build: .
    deploy:
      replicas: 4
```

不过这需要前面有 Nginx 做负载均衡（Docker 的 replicas 不共享端口）。

## 一个实际的配置

4 核 8G 的服务器：

| 方案 | 进程数 | 内存支配 | 备注 |
|---|---|---|---|
| 单进程 | 1 | 8G | 一个核跑满 |
| PM2 `-i 4` | 4 | 每进程约 500MB | 保留一些给系统 |
| PM2 `-i 4` + Docker | 4 容器 | 同上 | 更好管理 |

**别开满核数** —— 留一个核给系统、数据库、日志处理。

`-i max-1` 或直接写具体数字。

## 一个反思

早期我以为「Node 单线程 = 只能用一个核」，一遇到 CPU 高就去优化代码。

其实先用 `top` 看是真的 CPU 瓶颈还是 IO 等待，再决定要不要 cluster。很多「慢」不是 CPU 的错。
""",
    标签=["Node.js", "cluster", "PM2"],
)

加(
    "npm scripts：比想象中有用",
    "构建工具",
    "2025-08-30",
    r"""
一直把 `package.json` 的 `scripts` 当「放 start 和 build 的地方」，后来发现能省很多事。

## 基本用法

```json
{
  "scripts": {
    "dev": "vite",
    "build": "vite build",
    "preview": "vite preview",
    "test": "vitest run",
    "lint": "eslint ."
  }
}
```

```bash
npm run dev
npm run build
```

## 不只是命令别名

### 一、串联

```json
{
  "scripts": {
    "检查并构建": "npm run lint && npm run test && npm run build"
  }
}
```

`&&` 表示「前一个成功才执行后一个」。

`;` 是不管成功失败都执行（Windows 上要用 `&`，跨平台容易出问题，建议用 `npm-run-all`）。

### 二、并行

```bash
npm i -D npm-run-all
```

```json
{
  "scripts": {
    "dev": "run-p dev:前端 dev:后端",
    "dev:前端": "vite",
    "dev:后端": "python manage.py runserver"
  }
}
```

`run-p` 并行，`run-s` 串行。

### 三、传参数

```bash
npm run dev -- --port 3000
```

`--` 之后的参数会传给脚本里的命令。

```json
{
  "scripts": {
    "dev": "vite"
  }
}
```

上面的命令等价于 `vite --port 3000`。

### 四、环境变量

```json
{
  "scripts": {
    "build:测试": "跨平台设置 NODE_ENV=production vite build"
  }
}
```

Windows 上 `NODE_ENV=production vite build` 不生效（那是 shell 语法）。要装 `cross-env`：

```bash
npm i -D cross-env
```

```json
{
  "scripts": {
    "build": "cross-env NODE_ENV=production vite build"
  }
}
```

### 五、pre 和 post 钩子

```json
{
  "scripts": {
    "prebuild": "node 检查配置.js",
    "build": "vite build",
    "postbuild": "node 压缩产物.js"
  }
}
```

`npm run build` 会自动执行：

1. `prebuild`
2. `build`
3. `postbuild`

任何一步失败就中断。

**这个特性可以做「构建前检查配置」**，比如确认 `.env.production` 存在：

```js
// 检查配置.js
const fs = require('fs')

if (!fs.existsSync('.env.production')) {
  console.error('缺少 .env.production')
  process.exit(1)
}
```

### 六、npm 内置的生命周期（容易被忽略）

```json
{
  "scripts": {
    "prepare": "husky install",
    "postinstall": "node 下载字体.js"
  }
}
```

| 时机 | 什么时候跑 |
|---|---|
| `preinstall` | `npm install` 之前 |
| `install` | 装完之后 |
| `postinstall` | `install` 之后 |
| `prepare` | `npm install`（不带参数）和 `npm publish` 之前 |

`postinstall` 常被拿来下载额外的东西（字体、二进制）。**但也是个安全风险** —— 恶意的包靠它执行代码。

## 一个实际的项目配置

```json
{
  "scripts": {
    "dev": "vite",
    "build": "npm run type-check && vite build",
    "type-check": "vue-tsc --noEmit",
    "preview": "vite preview",
    "test": "vitest run",
    "test:watch": "vitest",
    "test:ui": "vitest --ui",
    "lint": "eslint . --fix",
    "format": "prettier --write .",
    "检查全部": "run-s type-check lint test",
    "准备发布": "run-s 检查全部 build"
  }
}
```

`build` 之前先跑 `type-check` —— 类型错误不该进入打包环节。

## 一个坑：`npm run` 的输出会吞掉颜色

```bash
npm run lint
# 输出没有颜色，很难看
```

`npm` 默认不传 `--color`，工具就认为不支持颜色。

修法：

```json
{
  "scripts": {
    "lint": "eslint . --color"
  }
}
```

或者设环境变量 `FORCE_COLOR=1`。

## 另一个坑：Windows 上路径分隔符

```json
{
  "scripts": {
    "clean": "rm -rf dist"        // Windows 上 rm 不存在
  }
}
```

修法一，装 `rimraf`：

```json
{
  "scripts": {
    "clean": "rimraf dist"
  }
}
```

修法二，用 Node 自己的：

```json
{
  "scripts": {
    "clean": "node -e \"require('fs').rmSync('dist',{recursive:true,force:true})\""
  }
}
```

## 什么时候该写脚本文件

`scripts` 里的命令超过两行、或者带复杂的引号，就该抽成 `.js`：

```json
{
  "scripts": {
    "生成图标": "node 脚本/生成图标.js"
  }
}
```

## 一个反思

早期我把这些命令都记在笔记里，每次手动敲。后来发现写进 `scripts` 更好：

1. 别人 `npm run xxx` 就能跑，不用看笔记
2. CI 里直接复用，不用重写
3. 命令改了只改一处

`package.json` 的 `scripts` 其实就是项目的「操作手册」，比文档更不容易过期 —— 因为 CI 会用到它，一改错就能发现。
""",
    标签=["npm", "scripts", "工具"],
)

# ══════════════ CI/CD（3 篇）
加(
    "CI 里该跑什么，不该跑什么",
    "ci-cd",
    "2025-11-20",
    r"""
一开始我把所有检查都塞进 CI，一次跑 20 分钟。后来砍到 4 分钟。

## 该跑的

### 一、类型检查

```yaml
- run: npm run type-check          # vue-tsc / tsc --noEmit
```

类型错误是最容易「编译过、运行时崩」的问题，必须有。

### 二、单元测试

```yaml
- run: npm run test
```

但要控制规模。测试跑超过 5 分钟就该拆：

```bash
# 按文件并行
vitest run --reporter=verbose --pool=threads
```

### 三、Lint（只对改动文件）

```yaml
- run: npx eslint --max-warnings 0 $(git diff --name-only origin/main...HEAD -- '*.ts' '*.vue')
```

全量 lint 在大项目上要几分钟。只查改动的文件更快，但要注意：**主分支上的问题会漏**，所以每周跑一次全量。

### 四、构建

```yaml
- run: npm run build
```

构建失败说明代码有问题（比如引用了不存在的文件）。而且能验证产物大小有没有暴涨。

### 五、后端测试

```yaml
- run: python manage.py test
```

## 不该跑的（或不该每次都跑）

### 一、端到端测试（E2E）

Playwright / Cypress 一次跑十几分钟，而且容易因环境不稳定挂。

**放在「合并到主分支后」或者「每天定时」**，不放在每次 PR。

```yaml
on:
  schedule:
    - cron: '0 2 * * *'        # 每天凌晨 2 点
```

### 二、全量 lint

只在定时任务或者主分支推送上跑。

### 三、部署

部署只在主分支：

```yaml
if: github.ref == 'refs/heads/main'
```

PR 上跑部署是灾难。

### 四、依赖审计（npm audit）

`npm audit` 会报告一堆「低危但没法修」的问题，每次都挂会让人麻木。

改成定时跑 + 只在高危时失败：

```yaml
- run: npm audit --audit-level=high
```

## 分层

```
PR 上跑（目标 < 5 分钟）
  · 类型检查
  · 单元测试
  · 改动文件的 lint
  · 构建

合并到主分支后（目标 < 15 分钟）
  · 全量 lint
  · 全部测试
  · 部署到测试环境
  · E2E

定时（每天）
  · 依赖审计
  · 全量 E2E
  · 性能基准
```

## 一个实际的优化

原本的 workflow：

```yaml
- run: npm ci                    # 90 秒
- run: npm run lint              # 60 秒（全量）
- run: npm run type-check        # 40 秒
- run: npm run test              # 180 秒
- run: npm run build             # 60 秒
```

总共 430 秒。

优化后：

```yaml
- uses: actions/setup-node@v4
  with:
    node-version: '20'
    cache: 'npm'                # 90 秒 → 8 秒

- run: npm ci

- run: npm run type-check      # 保留
- run: npm run test            # 拆成并行
- run: npm run build
```

并行：

```yaml
jobs:
  类型检查:
    runs-on: ubuntu-latest
    steps: [...]
  测试:
    runs-on: ubuntu-latest
    steps: [...]
  构建:
    runs-on: ubuntu-latest
    needs: [类型检查, 测试]
    steps: [...]
```

三个 job 并行跑，总耗时约 180 秒（最慢的那个）。

## 一个反直觉的点

**别把「部署」和「测试」串在同一个 job 里。**

```yaml
# 不好
- run: npm run test
- run: npm run build
- run: 部署
```

测试挂了就都不跑，看起来合理。但部署脚本里的步骤（比如 `migrate`）可能失败，而那个失败和测试无关。

分开：

```yaml
jobs:
  测试:
    ...
  部署:
    needs: 测试
    ...
```

## 一个坑：浮动的依赖版本

```yaml
- run: npm install           # 用 ^ 版本，可能装到不同版本
```

今天过明天挂 —— 因为上游发了个带 bug 的次版本。

```yaml
- run: npm ci                # 严格按 lock 文件装
```

`npm ci` 要求有 `package-lock.json`，装出来的版本完全固定。

## 另一个坑：CI 的时区

```yaml
- run: echo ${{ github.event.head_commit.timestamp }}
```

GitHub Actions 的 runner 是 UTC。测试里如果用了本地时间比较，会挂。

```ts
// 测试里别用 now()
const 时间 = new Date('2026-01-01T00:00:00+08:00')
```

固定时间，别依赖「现在几点」。

## 一个实际效果

| | 之前 | 之后 |
|---|---|---|
| PR 反馈时间 | 7 分钟 | 3 分钟 |
| 部署频率 | 每周 1 次 | 每天 3-5 次 |
| 因 CI 挂而阻塞 | 经常 | 很少 |

**反馈越快，改动的勇气越大。** 等 7 分钟和等 3 分钟，对「顺手改个小地方」的心理成本差很多。
""",
    标签=["CI/CD", "流程", "优化"],
)

加(
    "部署脚本该怎么做才能回滚",
    "ci-cd",
    "2025-11-28",
    r"""
部署上去发现问题，要能五分钟内回退。

## 一、先有个能回滚的方案

### 方案一：软链接切换（最经典）

```
/var/www/商店/
├─ releases/
│  ├─ 20260901-1200/
│  ├─ 20260908-1500/
│  └─ 20260910-0900/       ← 当前
└─ current -> releases/20260910-0900
```

部署脚本：

```bash
#!/bin/bash
set -e

时间戳=$(date +%Y%m%d-%H%M)
新目录=/var/www/商店/releases/$时间戳

mkdir -p "$新目录"
cd "$新目录"
git clone --depth 1 git@github.com:我/商店.git .
pip install -r requirements.txt --target ./依赖

# 迁移数据库（这一步不可回滚！）
python manage.py migrate

# 切换
ln -sfn "$新目录" /var/www/商店/current
sudo systemctl reload 商店
```

回滚：

```bash
ls /var/www/商店/releases/
ln -sfn /var/www/商店/releases/20260908-1500 /var/www/商店/current
sudo systemctl reload 商店
```

一条命令回退，秒级生效。

### 方案二：Docker 镜像 tagged

```bash
# 部署
docker build -t 商店:20260910-0900 .
docker tag 商店:20260910-0900 商店:latest
docker compose up -d

# 回滚
docker compose down
docker run -d --name web -p 8000:8000 商店:20260908-1500
```

或者用 compose 的 `image` 字段指定版本：

```yaml
services:
  web:
    image: 商店:20260908-1500
```

改 `docker-compose.yml` 里的 tag 再 `docker compose up -d`。

### 方案三：蓝绿部署

```
     ┌──────────┐
Nginx│  负载均衡 │
     └────┬─────┘
      ┌───┴────┐
      ▼        ▼
    蓝环境   绿环境
   (在线)   (待切换)
```

部署到绿环境，验证 OK 后 Nginx 切换 upstream。

```nginx
upstream 商店 {
    server 127.0.0.1:8000;      # 蓝
    # server 127.0.0.1:8001;   # 绿
}
```

切换就是改注释 + `nginx -s reload`。

## 二、最难回滚的是数据库

代码能回退，数据库改了表结构就麻烦。

### 原则一：迁移要向前兼容

```python
# 加字段：安全（有默认值）
新字段 = models.CharField(max_length=20, default='')

# 删字段：危险
# 旧字段 = models.CharField(...)   ← 删了代码回滚就崩

# 改类型：危险
# 长度 50 → 100 相对安全，反过来危险
```

**删字段分两步**：

1. 版本 A：代码不再用这个字段（字段还在数据库里）
2. 等一周，确认稳定
3. 版本 B：删字段

这样版本 A 出问题回滚到之前，字段还在，不会崩。

### 原则二：迁移拆开

```python
# 不要一个迁移里既加字段又删字段
class Migration(migrations.Migration):
    operations = [
        migrations.AddField(...),      # 加
        migrations.RemoveField(...),   # 删
    ]
```

拆成两个迁移文件，可以只回滚后一个。

### 原则三：备份在部署前

```bash
#!/bin/bash
set -e

# 备份
mysqldump ... | gzip > /backup/部署前-$(date +%F-%H%M).sql.gz

# 然后才部署
```

回滚代码 + 恢复数据库，两件事都要做。

## 三、健康检查：怎么确认「部署成功」

```bash
# 部署完立刻测
for i in {1..10}; do
  if curl -sf http://127.0.0.1:8000/健康检查/ > /dev/null; then
    echo "服务就绪"
    exit 0
  fi
  sleep 2
done
echo "服务未就绪，自动回滚"
回滚
exit 1
```

健康检查接口要真的检查依赖：

```python
def 健康检查(请求):
    try:
        数据库连接.cursor().execute('SELECT 1')
        缓存.ping()
    except Exception as e:
        return JsonResponse({'状态': '异常', '错误': str(e)}, status=503)
    return JsonResponse({'状态': 'ok'})
```

只返回 `{"ok": true}` 的接口没用 —— 数据库挂了它照样返回 ok。

## 四、一个完整的部署脚本

```bash
#!/bin/bash
set -euo pipefail        # 出错即停、未定义变量报错、管道错误也停

上一版本=$(readlink -f /var/www/商店/current)
时间戳=$(date +%Y%m%d-%H%M)
新目录=/var/www/商店/releases/$时间戳

echo "=== 1. 备份 ==="
python 备份.py 数据库

echo "=== 2. 拉代码 ==="
mkdir -p "$新目录"
git -C "$新目录" clone --depth 1 git@github.com:我/商店.git .

echo "=== 3. 装依赖 ==="
cd "$新目录"
python -m venv venv
./venv/bin/pip install -q -r requirements.txt

echo "=== 4. 迁移 ==="
./venv/bin/python manage.py migrate --noinput

echo "=== 5. 收集静态 ==="
./venv/bin/python manage.py collectstatic --noinput

echo "=== 6. 切换 ==="
ln -sfn "$新目录" /var/www/商店/current
sudo systemctl restart 商店

echo "=== 7. 健康检查 ==="
for i in {1..10}; do
  if curl -sf http://127.0.0.1:8000/健康检查/ > /dev/null 2>&1; then
    echo "部署成功：$时间戳"
    # 只留最近 5 个版本
    ls -t /var/www/商店/releases/ | tail -n +6 | xargs -I{} rm -rf /var/www/商店/releases/{}
    exit 0
  fi
  sleep 2
done

echo "=== 健康检查失败，回滚 ==="
ln -sfn "$上一版本" /var/www/商店/current
sudo systemctl restart 商店
echo "已回滚到 $上一版本"
exit 1
```

关键几点：

- `set -euo pipefail` —— 任何一步失败立刻停
- 记录上一版本 —— 用于回滚
- 健康检查失败自动回滚
- 只留最近 5 个版本，别把磁盘占满

## 五、回滚也要演练

```bash
# 故意部署一个坏版本
git commit --allow-empty -m "测试回滚"
# 部署，确认健康检查失败、自动回滚生效
```

**没演练过的回滚方案，等于没有。** 真出事时才发现脚本有问题，就来不及了。

## 六、一个实际的数字

| 方案 | 部署耗时 | 回滚耗时 |
|---|---|---|
| 手动 scp + 重启 | 5-10 分钟 | 10-20 分钟（靠记忆） |
| 软链接 + 脚本 | 90 秒 | 15 秒 |
| Docker tagged | 3 分钟（构建） | 30 秒 |

回滚速度是关键 —— 出问题时，每多等一分钟都是损失。
""",
    标签=["部署", "回滚", "CI/CD"],
)

加(
    "用 GitHub Actions 自动部署：密钥怎么管",
    "ci-cd",
    "2025-12-05",
    r"""
CI 里要连服务器、连数据库，密钥不能写进仓库。

## 一、GitHub Secrets

仓库 → Settings → Secrets and variables → Actions → New repository secret。

```yaml
- name: 部署
  uses: appleboy/ssh-action@v1
  with:
    host: ${{ secrets.主机 }}
    username: ${{ secrets.用户名 }}
    key: ${{ secrets.私钥 }}
    script: cd /var/www/商店 && ./部署.sh
```

**规则**：

- 名字用大写加下划线（约定，不是强制）
- 值不能在日志里打印出来（GitHub 会自动打码）
- 不能在 PR 里访问（PR 来自 fork 时 Secrets 不传递，这是设计）

## 二、SSH 密钥怎么配

### 一、生成专用密钥对

```bash
ssh-keygen -t ed25519 -C "github-actions-部署" -f ~/.ssh/部署密钥 -N ""
```

**不要用自己登录用的密钥** —— CI 用的密钥泄露了，只影响部署，不影响你本人登录。

### 二、公钥加到服务器

```bash
cat ~/.ssh/部署密钥.pub | ssh 用户@服务器 "mkdir -p ~/.ssh && cat >> ~/.ssh/authorized_keys"
```

### 三、私钥放进 Secrets

```bash
cat ~/.ssh/部署密钥
# -----BEGIN OPENSSH PRIVATE KEY-----
# ...
# -----END OPENSSH PRIVATE KEY-----
```

整段（含首尾行）复制进 `SECRETS.私钥`。

### 四、限制这把密钥能做什么

`~/.ssh/authorized_keys` 前面加限制：

```
command="/var/www/商店/部署.sh",no-port-forwarding,no-agent-forwarding,no-X11-forwarding ssh-ed25519 AAAA...
```

这样这把密钥只能执行部署脚本，不能开 shell。泄露了危害也小。

## 三、环境变量 vs Secrets

```yaml
env:
  公开配置: 值                          # 明文，所有人能看到
  DATABASE_URL: ${{ secrets.数据库地址 }}  # 加密
```

判断标准：**能不能被公开？** API 地址、日志级别可以公开；密码、密钥不行。

## 四、不同环境的密钥

```yaml
jobs:
  部署测试:
    if: github.ref == 'refs/heads/开发'
    env:
      主机: ${{ secrets.测试主机 }}

  部署生产:
    if: github.ref == 'refs/heads/main'
    environment: 生产                     # ← 环境级 Secrets
    env:
      主机: ${{ secrets.生产主机 }}
```

GitHub 的 Environment 可以给生产单独配 Secrets，还能加「需要审批」。

```yaml
environment:
  name: 生产
  url: https://商店.example.com
```

配置了审批后，部署生产要人点一下。

## 五、一个实际的坑：多行密钥

```yaml
- run: echo "${{ secrets.私钥 }}" > key.pem
```

如果密钥里有多行，YAML 里会被压成一行或者报错。

修法：

```yaml
- name: 写密钥
  run: |
    mkdir -p ~/.ssh
    echo "${{ secrets.私钥 }}" > ~/.ssh/id_ed25519
    chmod 600 ~/.ssh/id_ed25519
```

用 `|` 块，`echo` 会自动处理多行。

## 六、别做的三件事

### 一、别 echo 出来

```yaml
- run: echo "密钥是 ${{ secrets.私钥 }}"      # 会打码，但没必要
- run: env                                   # 打码，但会暴露变量名
```

### 二、别存到产物里

```yaml
- run: docker build --build-arg 密码=${{ secrets.密码 }} .
```

`--build-arg` 的值会留在镜像历史里：

```bash
docker history 镜像名
# 能看到 --build-arg 密码=xxxx
```

要用 `--secret`（BuildKit）：

```dockerfile
RUN --mount=type=secret,id=密码 cat /run/secrets/密码
```

```bash
docker build --secret id=密码,env=密码 .
```

### 三、别在 PR 里跑

```yaml
on: pull_request
```

PR 来自 fork 时 Secrets 是空的（安全设计）。如果你的 workflow 依赖 Secrets，PR 上的 CI 会失败。

## 七、密钥轮换

```markdown
## 轮换记录
| 密钥 | 上次轮换 | 下次 |
|---|---|---|
| 部署私钥 | 2025-12-05 | 2026-06-05 |
| 数据库密码 | 2025-10-01 | 2026-04-01 |
```

轮换步骤：

1. 生成新的（服务器上两个公钥并存）
2. 更新 GitHub Secrets
3. 跑一次部署确认能通
4. 删掉旧公钥

第 1 步并存很重要 —— 直接换掉，中间会有一段时间部署失败。

## 八、一个检查清单

```
[ ] 部署用的密钥是专用的，不是个人密钥
[ ] 服务器上限制了这把密钥只能跑部署脚本
[ ] Secrets 里没有多余的东西（删掉的配置要及时清理）
[ ] 生产环境的 Secret 配了审批
[ ] 没把密钥写进 Dockerfile 或 build-arg
[ ] 部署日志里没有明文密钥
[ ] 有轮换计划
```

## 九、一个反思

早期图省事，把数据库密码直接写在 workflow 文件里。仓库是私有的，觉得没问题。

后来要给别人看代码（面试、协作），才发现要么删历史，要么整份配置重写。

**「现在没人看」不等于「以后没人看」。** 从第一次提交就把密钥放进 Secrets，成本几乎为零。
""",
    标签=["CI/CD", "密钥", "部署"],
)

# ══════════════ Nginx（3 篇）
加(
    "Nginx 的日志能看出什么",
    "nginx",
    "2025-07-08",
    r"""
`access.log` 不只是「谁访问了什么」，能看出很多问题。

## 一、默认格式

```nginx
log_format 默认 '$remote_addr - $remote_user [$time_local] "$request" '
                 '$status $body_bytes_sent "$http_referer" '
                 '"$http_user_agent"';

access_log /var/log/nginx/access.log 默认;
```

一行：

```
127.0.0.1 - - [08/Jul/2025:10:15:33 +0800] "GET /商品/ HTTP/1.1" 200 4521 "-" "Mozilla/5.0..."
```

## 二、加耗时

```nginx
log_format 详细 '$remote_addr - $remote_user [$time_local] "$request" '
                 '$status $body_bytes_sent '
                 'rt=$request_time uct=$upstream_connect_time '
                 'uht=$upstream_header_time urt=$upstream_response_time';

access_log /var/log/nginx/access.log 详细;
```

四个时间：

| 字段 | 含义 |
|---|---|
| `$request_time` | 从收到请求到发完响应（总耗时） |
| `$upstream_connect_time` | 连后端用了多久 |
| `$upstream_header_time` | 后端返回第一个字节用了多久 |
| `$upstream_response_time` | 后端整个响应用了多久 |

**关键判断**：

- `rt` 大但 `urt` 小 → 慢在 Nginx 或网络
- `urt` 大 → 慢在后端

## 三、几个能直接用的命令

### 看 5xx 有多少

```bash
grep -c ' 5[0-9][0-9] ' /var/log/nginx/access.log
```

### 哪些路径 5xx 最多

```bash
grep ' 5[0-9][0-9] ' /var/log/nginx/access.log \
  | awk '{print $7}' \
  | sort | uniq -c | sort -rn | head -10
```

```
   42 /订单/提交/
    8 /商品/
    3 /上传/
```

### 哪些 IP 请求最多

```bash
awk '{print $1}' /var/log/nginx/access.log \
  | sort | uniq -c | sort -rn | head -10
```

```
  8420 45.12.34.56         ← 可疑，可能是爬虫
  1230 127.0.0.1
   890 66.77.88.99
```

### 慢请求

```bash
awk -F'rt=' '{split($2,a," "); if (a[1] > 3) print}' /var/log/nginx/access.log | head
```

`rt` 大于 3 秒的。

### 按状态码统计

```bash
awk '{print $9}' /var/log/nginx/access.log | sort | uniq -c | sort -rn
```

```
  8420 200
   120 404
    42 500
    15 502
```

### 每小时请求量

```bash
awk '{print substr($4, 2, 14)}' /var/log/nginx/access.log \
  | sort | uniq -c
```

```
  120 [08/Jul/2025:09
  890 [08/Jul/2025:10
  430 [08/Jul/2025:11
```

能看出流量高峰在什么时候。

## 四、一个实际的排查

用户反馈「下单偶尔失败」。

```bash
# 1. 看有多少 5xx
grep -c ' 5[0-9][0-9] ' /var/log/nginx/access.log
# 42

# 2. 是哪个路径
grep ' 5[0-9][0-9] ' /var/log/nginx/access.log | awk '{print $7}' | sort | uniq -c | sort -rn
#   42 /订单/提交/

# 3. 是哪种状态码
grep ' /订单/提交/ ' /var/log/nginx/access.log | awk '{print $9}' | sort | uniq -c
#   42 504

# 4. 504 意味着后端超时，看耗时
grep ' /订单/提交/ ' /var/log/nginx/access.log | grep 504 | head -3
# ... rt=60.001 uct=0.001 uht=60.000 urt=60.000

# 5. urt=60 说明后端 60 秒没返回，被 Nginx 的超时切断
```

根因：某个下单流程里有慢查询，超过 `proxy_read_timeout 60s`。

## 五、日志分割

```nginx
# 按天分割
access_log /var/log/nginx/access.log 详细;
```

用 logrotate：

```
/var/log/nginx/*.log {
    daily
    missingok
    rotate 30
    compress
    delaycompress
    notifempty
    create 0640 www-data adm
    sharedscripts
    postrotate
        [ -f /var/run/nginx.pid ] && kill -USR1 $(cat /var/run/nginx.pid)
    endscript
}
```

`kill -USR1` 让 Nginx 重新打开日志文件 —— 不然它还往旧文件写。

## 六、别把日志塞满磁盘

```bash
du -sh /var/log/nginx/
# 12G /var/log/nginx/
```

一天 12G 说明请求太多或者有人刷。

```nginx
# 排除健康检查（最容易被刷）
map $request_uri $要不要记 {
    default     1;
    /健康检查   0;
}

access_log /var/log/nginx/access.log 详细 if=$要不要记;
```

或者只记非 200 的：

```nginx
map $status $要不要记 {
    200     0;
    default 1;
}

access_log /var/log/nginx/access.log 详细 if=$要不要记;
```

## 七、一个安全建议

日志里有 IP、User-Agent、请求路径 —— 可能含敏感信息（比如 URL 里的 token）。

```nginx
# URL 里带 token 的，日志里打码
map $request_uri $安全路径 {
    ~^(.*token=)[^&]*(.*)$  "$1***$2";
    default                  $request_uri;
}
```

```nginx
log_format 安全 '$remote_addr [$time_local] "$request_method $安全路径 $server_protocol" $status';
```

## 八、一个实际效果

加上耗时字段之后，排查方式变了：

**之前**：用户说慢 → 我本地试 → 不慢 → 猜

**之后**：查日志里 `rt > 3` 的记录 → 看到具体哪个路径、多慢 → 定位到接口 → 查那段代码

有数据和不靠猜，差别很大。
""",
    标签=["Nginx", "日志", "排查"],
)

输出 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_清单_15.json")
with open(输出, "w", encoding="utf-8") as f:
    json.dump(清单, f, ensure_ascii=False, indent=2)

print(f"生成 {输出}  共 {len(清单)} 篇")
总 = 0
for 项 in 清单:
    字 = len(re.sub(r"\s", "", 项["正文"]))
    总 += 字
    print(f"  {项['日期']}  {项['分类']:12} {字:5}字  {项['标题']}")
print(f"\n共 {总} 字")
