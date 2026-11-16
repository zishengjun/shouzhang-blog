# -*- coding: utf-8 -*-
"""第四十一批：补 Nginx / Node.js / Python / React-Next / Redis-Celery（各 12 篇）。"""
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


# ══════════════ Nginx（12 → 14）
加(
    "Nginx 和 gunicorn 的分工",
    "nginx",
    "2025-07-30",
    r"""
一个请求从浏览器到 Django 视图，中间经过两层。

## 一、职责划分

| | Nginx | gunicorn |
|---|---|---|
| 静态文件 | 直接发 | 不擅长（每个请求占一个 worker） |
| TLS | 处理 | 不处理 |
| 限流/防盗链 | 有内置模块 | 只能应用层做 |
| 慢连接 | 能缓冲 | 会被占住 |
| 应用逻辑 | 没有 | 全部 |

**Nginx 管「网络和静态」，gunicorn 管「跑 Python」。**

## 二、一个请求的完整路径

```
浏览器
  │  HTTPS
  ▼
Nginx（443）
  ├─ 静态文件？→ 直接返回（不进应用）
  ├─ 限流命中？→ 429
  └─ 转发 → gunicorn（127.0.0.1:8000）
                │
                ▼
             worker 进程
                │  WSGI
                ▼
             Django 视图
```

## 三、`--workers` 怎么定

```bash
gunicorn 站点.wsgi:application --workers 4 --threads 2 --worker-class gthread
```

| 场景 | 配置 |
|---|---|
| 纯 IO（查数据库、调接口） | `--workers 4 --threads 4`（gthread） |
| 纯 CPU（图片处理、加密） | `--workers 核数`（sync worker） |
| 混合 | `--workers 核数×2 --threads 2` |

**核心公式**：`workers × (1 或 threads) ≈ 并发能力`。

但受限于：

- 内存（每个 worker 占几十到几百 MB）
- 数据库连接数（`pool_size × workers ≤ max_connections × 0.8`）

## 四、为什么要用 gthread

```bash
# sync worker（默认）
gunicorn 站点.wsgi:application --workers 4
```

每个 worker 一次只处理一个请求。4 个 worker = 最多 4 个并发。

```bash
# gthread
gunicorn 站点.wsgi:application --workers 4 --threads 4 --worker-class gthread
```

每个 worker 有 4 个线程 = 16 个并发。

**适合**：请求大部分时间在等数据库（IO）。等待时线程让出去，能处理别的请求。

**不适合**：纯 CPU 计算（GIL 限制，多线程没用）。

## 五、Nginx 侧的配置

```nginx
upstream 商店 {
    server 127.0.0.1:8000;
    keepalive 32;                    # 与后端保持 32 个空闲长连接
}

server {
    location / {
        proxy_pass http://商店;
        proxy_http_version 1.1;
        proxy_set_header Connection "";      # 配合 keepalive
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_connect_timeout 5s;
        proxy_send_timeout 60s;
        proxy_read_timeout 60s;
    }
}
```

**`keepalive 32` + `proxy_http_version 1.1` + `Connection ""`** 三个一起才生效 —— 不加的话每次请求都新建 TCP 连接。

## 六、超时的配合

```nginx
proxy_read_timeout 60s;      # Nginx 等后端 60 秒
```
```bash
gunicorn ... --timeout 30     # gunicorn 30 秒杀掉 worker
```

**gunicorn 的超时要小于 Nginx 的** —— 不然 worker 还在跑，Nginx 已经返回 504。

| gunicorn | Nginx | 结果 |
|---|---|---|
| 30s | 60s | worker 30 秒被杀，Nginx 收到连接断开 → 502 |
| 60s | 30s | Nginx 30 秒返回 504，worker 还在跑（浪费） |
| 30s | 35s | 合理（Nginx 多等 5 秒处理错误响应） |

## 七、静态文件为什么不给 gunicorn

```python
# Django 的 runserver 会发静态文件
# 但生产环境不该这么做
```

一个 1MB 的图片，gunicorn 要：

1. 占一个 worker
2. 从磁盘读进内存
3. 通过 WSGI 传给 Nginx
4. Nginx 再发给客户端

Nginx 直接发：内核零拷贝，不占 Python worker。

**差 10 倍以上。**

## 八、日志的配合

```nginx
# Nginx：访问日志（含耗时）
log_format 详细 '$remote_addr "$request" $status rt=$request_time urt=$upstream_response_time';
access_log /var/log/nginx/access.log 详细;
```
```bash
# gunicorn：应用日志到 stdout
gunicorn ... --access-logfile - --error-logfile -
```

| | Nginx 日志 | 应用日志 |
|---|---|---|
| 有什么 | IP、路径、状态码、耗时 | 业务逻辑、异常栈 |
| 什么时候看 | 「慢不慢」「有没有 5xx」 | 「为什么 500」 |

**两边都有 `X-Request-ID` 才能串起来**：

```python
# 中间件里读 Nginx 传的，或者自己生成
标识 = 请求.headers.get('X-Request-ID') or uuid.uuid4().hex[:12]
```

## 九、部署时的进程管理

```ini
# /etc/systemd/system/商店.service
[Service]
ExecStart=/var/www/商店/venv/bin/gunicorn 站点.wsgi:application \
    --bind 127.0.0.1:8000 \
    --workers 4 \
    --threads 2 \
    --worker-class gthread \
    --timeout 30 \
    --access-logfile - \
    --error-logfile - \
    --max-requests 1000 \
    --max-requests-jitter 100
Restart=always
RestartSec=5
```

**`--max-requests 1000`** —— 每个 worker 处理 1000 个请求后重启（防内存泄漏累积）。

`--max-requests-jitter 100` 加随机抖动 —— 避免 4 个 worker 同时重启。

## 十、几个坑

### 一、`--workers` 开太多

```bash
--workers 16        # 2 核机器上
```

16 个进程抢 2 个核 —— 上下文切换开销大，吞吐反而下降。

**经验值**：`核数 × 1~2`。

### 二、内存不够

```bash
ps aux | grep gunicorn
# www-data 1234  ... 2.1  380000 ... 
```

每个 worker 占 380MB，4 个就 1.5GB。

**设 `--max-requests` 让 worker 定期重启**，内存不会一直涨。

### 三、`keepalive` 配了没生效

```nginx
upstream 商店 {
    server 127.0.0.1:8000;
    keepalive 32;
}
```

光这一条不够 —— 还要：

```nginx
proxy_http_version 1.1;
proxy_set_header Connection "";
```

三个缺一不可。

### 四、Nginx 的 `worker_connections`

```nginx
events {
    worker_connections 1024;      # 每个 Nginx worker 最多 1024 个连接
}
```

每个「客户端连接 + 后端连接」算两个 —— 实际能服务的客户端约 512。

高并发时要调大：

```nginx
events {
    worker_connections 4096;
}
```

## 十一、一个反思

最早我以为「Nginx 只是转发，性能瓶颈肯定在 Python」。

一次静态图片拖慢了整个站 —— 因为我把 `/上传/` 也 `proxy_pass` 给 gunicorn 了。4 个 worker 被图片请求占满，接口全部排队。

改成 Nginx 直接 `alias` 之后，接口恢复正常。

**「Nginx 发静态文件、gunicorn 跑逻辑」这条分工要认真执行**，不是配了 Nginx 就自动这样。
""",
    标签=["Nginx", "gunicorn", "部署"],
)

加(
    "Nginx 的 HTTPS 证书自动续期",
    "nginx",
    "2025-08-06",
    r"""
Let's Encrypt 的证书 90 天有效。忘了续期就是全站证书过期。

## 一、certbot 装好之后

```bash
sudo certbot --nginx -d 商店.example.com
```

certbot 会：

1. 申请证书
2. 改 Nginx 配置（加 `ssl_certificate` 等）
3. 装一个定时任务

检查定时任务：

```bash
sudo systemctl list-timers | grep certbot
```

```
NEXT                        LEFT     UNIT            ACTIVATES
Sun 2025-08-10 03:00:00 CST 4 days   certbot.timer   certbot.service
```

**有这个 timer 就会自动续期** —— 每天跑两次，证书剩 30 天时才会真的续。

## 二、手动测续期

```bash
sudo certbot renew --dry-run
```

```
Congratulations, all simulated renewals succeeded:
  /etc/letsencrypt/live/商店.example.com/fullchain.pem (success)
```

**这一步必须做一次** —— 确认续期真的能成功（而不是等 90 天后才发现失败）。

## 三、续期后要重载 Nginx

certbot 默认会尝试重载，但有时候不生效（取决于怎么装的）。

显式配：

```bash
sudo certbot renew --deploy-hook "systemctl reload nginx"
```

或者在 `/etc/letsencrypt/cli.ini` 里写：

```ini
deploy-hook = systemctl reload nginx
```

## 四、不装 timer 的话自己配 cron

```bash
# /etc/cron.d/certbot
0 3,15 * * * root certbot renew --quiet --deploy-hook "systemctl reload nginx"
```

每天 3 点和 15 点检查。

## 五、监控到期时间

```bash
echo | openssl s_client -connect 商店.example.com:443 2>/dev/null \
    | openssl x509 -noout -enddate
```

```
notAfter=Nov  8 12:00:00 2025 GMT
```

算剩余天数：

```bash
到期=$(echo | openssl s_client -connect 商店.example.com:443 2>/dev/null \
    | openssl x509 -noout -enddate | cut -d= -f2)
剩余=$(( ($(date -d "$到期" +%s) - $(date +%s)) / 86400 ))
echo "证书还剩 $剩余 天"

if [ "$剩余" -lt 14 ]; then
    echo "证书即将过期" | mail -s "证书告警" 我的邮箱
fi
```

## 六、一个完整的监控脚本

```bash
#!/bin/bash
set -euo pipefail

域名=商店.example.com
阈值=14

到期=$(echo | openssl s_client -connect "$域名:443" -servername "$域名" 2>/dev/null \
    | openssl x509 -noout -enddate | cut -d= -f2)

if [ -z "$到期" ]; then
    echo "无法获取证书信息"
    exit 1
fi

剩余=$(( ($(date -d "$到期" +%s) - $(date +%s)) / 86400 ))

echo "$域名 证书剩余 $剩余 天（到期：$到期）"

if [ "$剩余" -lt "$阈值" ]; then
    echo "⚠️ 证书将在 $剩余 天后过期"
    # 尝试续期
    sudo certbot renew --force-renewal --deploy-hook "systemctl reload nginx"
    exit 1
fi
```

## 七、几个坑

### 一、80 端口不开放导致验证失败

certbot 的 HTTP-01 验证要访问 `http://域名/.well-known/acme-challenge/...`。

```nginx
# 80 跳 443 时要注意
server {
    listen 80;
    server_name 商店.example.com;

    # 验证路径不跳转
    location /.well-known/acme-challenge/ {
        root /var/www/certbot;
    }

    # 其它路径跳 HTTPS
    location / {
        return 301 https://$host$request_uri;
    }
}
```

**不这么配的话，验证请求被 301 到 HTTPS，但 HTTPS 的证书还没签下来 → 死循环。**

### 二、`--dry-run` 之后忘删测试证书

`--dry-run` 不会真的改证书，但如果用了 `--test-cert`，会生成一张不算数的证书。

```bash
sudo certbot certificates      # 看现有证书
```

### 三、多域名一个证书

```bash
sudo certbot --nginx -d 商店.example.com -d www.商店.example.com
```

一个证书包含两个域名。续期时一起续。

要加新域名：

```bash
sudo certbot --nginx -d 商店.example.com -d 新域名.com
```

certbot 会提示「扩展现有证书」。

### 四、`reload` 还是 `restart`

```bash
systemctl reload nginx
```

`reload` 平滑（不断连接），`restart` 会中断。**续期用 `reload`。**

但如果新证书的路径变了（很少见），`reload` 可能不生效 —— 要 `restart`。

### 五、容器里跑 certbot

certbot 在容器里跑时，证书文件在卷里，Nginx 容器要能读到。

```yaml
volumes:
  - ./证书:/etc/letsencrypt:ro
```

**`reload` 要进 Nginx 容器执行**：

```bash
docker compose exec nginx nginx -s reload
```

## 八、其它方案

| 方案 | 特点 |
|---|---|
| Let's Encrypt + certbot | 免费、90 天、自动续 |
| 云厂商的免费证书 | 一般 1 年，但要手动续 |
| 商业证书 | 有赔付、有技术支持 |
| Cloudflare 代理 | 边缘证书，源站可以用自签 |

**个人项目用 Let's Encrypt + 自动续期** 就够。

## 九、一个反思

最早我装了 certbot、签了证书，以为「搞定」。

三个月后收到用户投诉「你的网站提示不安全」—— 证书过期了，因为 `certbot.timer` 没启用（`certbot --nginx` 在某些系统上只装服务不启用 timer）。

**「装了自动续期」和「自动续期真的在跑」是两件事。** 必须 `--dry-run` 验证一次。
""",
    标签=["Nginx", "HTTPS", "证书"],
)

# ══════════════ Node.js（12 → 14）
加(
    "Node 的测试：用 node:test 还是 vitest",
    "nodejs",
    "2025-10-20",
    r"""
Node 18 之后自带测试运行器 —— 小项目不用装东西。

## 一、`node:test`

```js
// 测试/算价.test.js
const { test, describe } = require('node:test')
const assert = require('node:assert')

const { 算合计 } = require('../算价')

describe('算合计', () => {
  test('单件', () => {
    const 结果 = 算合计([{ 价格分: 1050, 数量: 1 }])
    assert.equal(结果, 1050)
  })

  test('多件', () => {
    const 结果 = 算合计([
      { 价格分: 1050, 数量: 2 },
      { 价格分: 800, 数量: 1 },
    ])
    assert.equal(结果, 2900)
  })

  test('空数组', () => {
    assert.equal(算合计([]), 0)
  })

  test('数量为 0 时抛错', () => {
    assert.throws(
      () => 算合计([{ 价格分: 1050, 数量: 0 }]),
      /数量必须是正整数/,
    )
  })
})
```

```bash
node --test 测试/
```

```
✔ 算合计 > 单件 (0.8ms)
✔ 算合计 > 多件 (0.2ms)
✔ 算合计 > 空数组 (0.1ms)
✔ 算合计 > 数量为 0 时抛错 (0.3ms)
ℹ pass 4
ℹ fail 0
```

**零依赖** —— 不用装 jest / vitest。

## 二、异步测试

```js
test('取商品', async () => {
  const 商品 = await 取商品(1)
  assert.equal(商品.名字, '牛奶')
})

test('请求超时', async () => {
  await assert.rejects(
    () => 带超时(() => new Promise(() => {}), 100),
    /超时/,
  )
})
```

`assert.rejects` 断言「Promise 会拒绝」，第二参数可以是正则或错误类。

## 三、测试钩子

```js
const { test, before, after, beforeEach, afterEach } = require('node:test')

let 数据库

before(async () => {
  数据库 = await 连数据库()
})

after(async () => {
  await 数据库.close()
})

beforeEach(async () => {
  await 数据库.query('DELETE FROM 商品')
})

test('...', async () => { ... })
```

## 四、只跑某些测试

```js
test.only('只跑这个', () => { ... })      // 其它跳过
test.skip('暂时跳过', () => { ... })
test.todo('还没写', () => {})
```

```bash
node --test --test-name-pattern="算合计"
```

## 五、`node:test` 的局限

| 功能 | `node:test` | vitest |
|---|---|---|
| 快照测试 | 无 | 有 |
| 覆盖率 | 实验性（`--experimental-test-coverage`） | 完整 |
| mock / spy | 有限（`mock` 模块） | 完整 |
| UI | 无 | 有（`--ui`） |
| 浏览器环境 | 无 | 有（jsdom / happy-dom） |
| 监听模式 | `--watch` | 更好 |
| 生态（插件） | 少 | 多 |

**小脚本、纯逻辑用 `node:test`；前端组件、需要 mock 的用 vitest。**

## 六、`mock`

```js
const { test, mock } = require('node:test')
const assert = require('node:assert')

test('发短信失败时重试', async () => {
  const 发送 = mock.fn(async () => {
    throw new Error('服务商超时')
  })

  const { 带重试发短信 } = require('../短信')

  await assert.rejects(
    () => 带重试发短信(发送, '13800138000', '内容', 2),
  )

  // 调用了 2 次
  assert.equal(发送.mock.callCount(), 2)
})
```

`mock.fn(实现)` 创建假函数，`mock.callCount()` 看调用次数，`mock.calls[0].arguments` 看参数。

## 七、vitest 的配置

```bash
npm i -D vitest
```

```json
{
  "scripts": {
    "test": "vitest run",
    "test:watch": "vitest"
  }
}
```

```js
// vitest.config.js
import { defineConfig } from 'vitest/config'

export default defineConfig({
  test: {
    environment: 'node',        // 或 'jsdom'
    coverage: {
      provider: 'v8',
      include: ['src/**'],
      exclude: ['**/*.test.js'],
    },
  },
})
```

## 八、几个坑

### 一、`node --test` 找文件的规则

默认找：

- `**/*.test.{js,mjs,cjs}`
- `**/test/**/*.{js,mjs,cjs}`
- `**/__tests__/**/*.{js,mjs,cjs}`

放在 `测试/` 目录下但文件名是 `算价.js`（不带 `.test`）的话找不到。

### 二、`assert.equal` 和 `assert.strictEqual`

```js
assert.equal(1, '1')          // 通过（== 比较）
assert.strictEqual(1, '1')    // 失败（=== 比较）
```

**用 `strictEqual`** —— `equal` 会做类型转换，容易放过 bug。

### 三、异步测试忘了 `await`

```js
test('...', () => {
  取商品(1).then(商品 => {
    assert.equal(商品.名字, '牛奶')      // 断言在测试结束后才执行
  })
})
```

测试「通过」了，但断言可能没跑。

**用 `async` + `await`**：

```js
test('...', async () => {
  const 商品 = await 取商品(1)
  assert.equal(商品.名字, '牛奶')
})
```

### 四、测试之间共享状态

```js
let 计数 = 0

test('加一', () => {
  计数++
  assert.equal(计数, 1)
})

test('再加一', () => {
  计数++
  assert.equal(计数, 2)      // 依赖上一个测试
})
```

单独跑第二个就失败。

**每个测试自己造数据**，用 `beforeEach` 重置。

## 九、一个实际的判断

```
纯逻辑（算价、格式化、校验）？
  → node:test（零依赖）

要测前端组件（Vue / React）？
  → vitest

要 mock 很多东西（网络、数据库）？
  → vitest（mock 更完整）

只是给脚本写几个断言？
  → node:test
```

## 十、一个反思

最早我给 Node 项目装 jest —— 一堆依赖、配置复杂、启动慢。

Node 18 自带 `node:test` 之后，纯逻辑测试不再需要任何依赖：

```bash
node --test
```

40 个测试跑 0.8 秒。

**「装最新的工具」不如「用平台自带的」** —— 少一层依赖、少一个升级负担。
""",
    标签=["Node.js", "测试", "node:test"],
)

加(
    "Node 的缓存和限流：多进程下怎么做",
    "nodejs",
    "2025-10-26",
    r"""
内存里的缓存和计数，开了 4 个进程就各算各的。

## 一、问题

```js
const 计数 = new Map()

app.use((请求, 响应, 下一个) => {
  const ip = 请求.ip
  const 次 = (计数.get(ip) || 0) + 1
  计数.set(ip, 次)
  if (次 > 60) return 响应.status(429).end('太频繁')
  下一个()
})
```

```bash
pm2 start app.js -i 4
```

4 个进程各有一个 `计数` —— 每个 IP 实际能发 240 次。

## 二、用外部存储

```js
const { createClient } = require('redis')

const 缓存 = createClient({ url: process.env.REDIS_URL })
await 缓存.connect()

async function 限流(键, 上限, 窗口秒) {
  const 窗口键 = `${键}:${Math.floor(Date.now() / (窗口秒 * 1000))}`

  const 次 = await 缓存.incr(窗口键)
  if (次 === 1) await 缓存.expire(窗口键, 窗口秒)

  return 次 <= 上限
}

app.use(async (请求, 响应, 下一个) => {
  const 可以 = await 限流(`限流:${请求.ip}`, 60, 60)
  if (!可以) return 响应.status(429).json({ 错误: '请求太频繁' })
  下一个()
})
```

**`INCR` 是原子的** —— 4 个进程并发 `INCR` 也不会丢。

## 三、缓存也一样

```js
async function 带缓存(键, 加载, 过期 = 300) {
  const 缓存值 = await 缓存.get(键)
  if (缓存值 === 'NULL') return null
  if (缓存值) return JSON.parse(缓存值)

  const 值 = await 加载()
  if (值 == null) {
    await 缓存.set(键, 'NULL', { EX: 60 })
    return null
  }

  await 缓存.set(键, JSON.stringify(值), { EX: 过期 + Math.floor(Math.random() * 60) })
  return 值
}
```

**过期时间加随机** —— 防止大批键同时过期。

## 四、如果不想引入 Redis

### 一、只跑一个进程

```bash
pm2 start app.js -i 1
```

单进程就没有「多份状态」的问题。代价是用不上多核。

**适合**：流量不大（几百 QPS 以内）。

### 二、交给 Nginx

```nginx
limit_req_zone $binary_remote_addr zone=接口:10m rate=20r/s;

location /接口/ {
    limit_req zone=接口 burst=40 nodelay;
    proxy_pass http://127.0.0.1:3000;
}
```

**在请求进入 Node 之前就限流** —— 省 CPU，而且 Nginx 本身能处理很高并发。

**这是最推荐的做法** —— 限流本来就该在网络层做。

### 三、用 node:cluster 的主进程

```js
const cluster = require('cluster')

if (cluster.isPrimary) {
  const 计数 = new Map()

  // worker 通过 IPC 询问主进程
  cluster.on('message', (worker, 消息) => {
    if (消息.类型 === '限流') {
      const 次 = (计数.get(消息.键) || 0) + 1
      计数.set(消息.键, 次)
      worker.send({ 类型: '限流结果', 允许: 次 <= 60 })
    }
  })
} else {
  // worker 里
  const 允许 = await new Promise(解决 => {
    process.once('message', 消息 => {
      if (消息.类型 === '限流结果') 解决(消息.允许)
    })
    process.send({ 类型: '限流', 键: ip })
  })
}
```

**可行但麻烦**，而且主进程成了单点。不推荐。

## 五、一个实际的组合

```js
// 第一层：Nginx（粗粒度，挡明显异常）
// limit_req zone=通用 burst=40 nodelay;

// 第二层：应用层（业务规则）
app.use(async (请求, 响应, 下一个) => {
  // 登录接口更严格
  if (请求.path === '/登录' && 请求.method === 'POST') {
    const 可以 = await 限流(`登录:${请求.ip}`, 5, 300)
    if (!可以) return 响应.status(429).json({ 错误: '尝试太频繁，请 5 分钟后再试' })
  }

  // 下单：按用户
  if (请求.path === '/下单' && 请求.用户) {
    const 可以 = await 限流(`下单:${请求.用户.id}`, 10, 60)
    if (!可以) return 响应.status(429).json({ 错误: '下单太频繁' })
  }

  下一个()
})
```

**Nginx 挡「脚本刷」，应用层判「业务规则」。**

## 六、限流的几种算法

### 一、固定窗口（上面的写法）

```js
const 窗口键 = `${键}:${Math.floor(Date.now() / (窗口秒 * 1000))}`
```

**问题**：窗口边界能过双倍。60 秒窗口、上限 60 次 —— 在第 59 秒发 60 次，第 61 秒（新窗口）再发 60 次，2 秒内 120 次。

### 二、滑动窗口（Redis ZSET）

```lua
-- 用 ZSET 存每次请求的时间戳
local 键 = KEYS[1]
local 上限 = tonumber(ARGV[1])
local 窗口 = tonumber(ARGV[2])
local 现在 = tonumber(ARGV[3])

redis.call('ZREMRANGEBYSCORE', 键, 0, 现在 - 窗口 * 1000)
local 次 = redis.call('ZCARD', 键)
if 次 >= 上限 then
    return 0
end
redis.call('ZADD', 键, 现在, 现在 .. ':' .. math.random())
redis.call('PEXPIRE', 键, 窗口 * 1000)
return 1
```

准确，但每个请求要 3-4 次 Redis 操作。

### 三、令牌桶

按固定速率往桶里加令牌，请求取令牌。

```js
async function 取令牌(键, 速率每秒, 桶大小) {
  const 现在 = Date.now()
  const 脚本 = `
    local 键 = KEYS[1]
    local 速率 = tonumber(ARGV[1])
    local 桶大小 = tonumber(ARGV[2])
    local 现在 = tonumber(ARGV[3])

    local 数据 = redis.call('HMGET', 键, '令牌', '上次')
    local 令牌 = tonumber(数据[1]) or 桶大小
    local 上次 = tonumber(数据[2]) or 现在

    -- 按时间补充
    local 补充 = (现在 - 上次) / 1000 * 速率
    令牌 = math.min(桶大小, 令牌 + 补充)

    local 允许 = 0
    if 令牌 >= 1 then
        令牌 = 令牌 - 1
        允许 = 1
    end

    redis.call('HMSET', 键, '令牌', 令牌, '上次', 现在)
    redis.call('PEXPIRE', 键, 60000)
    return 允许
  `
  return (await 缓存.eval(脚本, {
    keys: [键],
    arguments: [String(速率每秒), String(桶大小), String(现在)],
  })) === 1
}
```

**令牌桶允许突发**（桶满时有 桶大小 的余量），业务上更友好。

## 七、几个坑

### 一、`请求.ip` 在 Nginx 后面全是 `127.0.0.1`

```js
请求.ip      // 都是 127.0.0.1
```

要读 `X-Forwarded-For`：

```js
const ip = 请求.headers['x-real-ip']
  || 请求.headers['x-forwarded-for']?.split(',')[0].trim()
  || 请求.ip
```

并配 `app.set('trust proxy', 1)`。

**注意**：`X-Forwarded-For` 可以被客户端伪造 —— 只信任「最后一跳的代理」加的那个值。

### 二、限流键没带用户 ID

```js
限流(`下单:${请求.ip}`, 10, 60)
```

同一个办公室的人共享 IP —— 一个人下十单，其他人被限。

**按用户限流**（需要先认证）：

```js
限流(`下单:用户${请求.用户.id}`, 10, 60)
```

### 三、429 没有 `Retry-After`

```js
响应.status(429).json({ 错误: '太频繁' })
```

客户端不知道怎么等。

```js
响应.status(429)
  .set('Retry-After', '60')
  .json({ 错误: '太频繁，请 60 秒后再试' })
```

### 四、窗口键不清理

```js
缓存.set(窗口键, 次)      // 没有 EXPIRE
```

键永远不删 —— Redis 内存涨。

用 `INCR` + `EXPIRE`（第一次时设）。

## 八、一个反思

最早我在应用层做限流 —— 觉得「在代码里控制更灵活」。

问题：请求已经打到 Node 了，CPU 已经花了，而且多进程下计数不准。

改成「Nginx 限流 + 应用层只处理业务规则」之后，挡掉的异常请求根本不占 Node 的资源。

**限流要放在「最早能拦的位置」** —— 省下的不只是 CPU，还有排队时间。
""",
    标签=["Node.js", "限流", "缓存"],
)

输出 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_清单_41.json")
with open(输出, "w", encoding="utf-8") as f:
    json.dump(清单, f, ensure_ascii=False, indent=2)

print(f"生成 {输出}  共 {len(清单)} 篇")
总 = 0
for 项 in 清单:
    字 = len(re.sub(r"\s", "", 项["正文"]))
    总 += 字
    print(f"  {项['日期']}  {项['分类']:12} {字:5}字  {项['标题']}")
print(f"\n共 {总} 字")
