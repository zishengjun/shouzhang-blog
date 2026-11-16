# -*- coding: utf-8 -*-
"""第十七批：补最后六个薄弱分类（FastAPI / Node.js / Linux / Nginx / Docker / 构建工具）。"""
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


# ══════════════ FastAPI（4 篇）
加(
    "FastAPI 的中间件和依赖，什么时候用哪个",
    "fastapi",
    "2025-08-14",
    r"""
两个都能「在每个请求上做点事」，但作用的位置不同。

## 依赖（Depends）：和路由绑定

```python
from fastapi import Depends, HTTPException, Header

async def 当前用户(authorization: str = Header(None)):
    if not authorization:
        raise HTTPException(401, '请先登录')
    用户 = await 从令牌取用户(authorization[7:])
    if not 用户:
        raise HTTPException(401, '登录已过期')
    return 用户


@app.get('/购物车/')
async def 看购物车(用户 = Depends(当前用户)):
    return await 数据库.取购物车(用户.id)
```

特点：

- **只对声明了它的路由生效**
- 能拿到返回值（用户对象）
- 能拿到 `Request` 对象
- 执行在路由函数之前

## 中间件（Middleware）：对所有请求生效

```python
@app.middleware('http')
async def 计时(请求: Request, 调用下一个):
    起 = time.perf_counter()
    响应 = await 调用下一个(请求)
    耗时 = (time.perf_counter() - 起) * 1000
    响应.headers['X-耗时'] = f'{耗时:.0f}ms'
    return 响应
```

特点：

- **所有请求都经过**
- 能改请求和响应
- 拿不到「当前用户」（要自己解析）
- 没法「拒绝请求而不执行路由」以外的细粒度控制

## 核心区别

| | 依赖 | 中间件 |
|---|---|---|
| 范围 | 声明的路由 | 全部请求 |
| 能拿路由参数 | 能 | 不能 |
| 能拿返回值 | 能 | 不能 |
| 能改响应 | 能（构造新响应） | 能 |
| 执行顺序 | 路由前 | 包裹整个请求 |
| 测试时能替换 | 能（`dependency_overrides`） | 不能 |

## 什么时候用依赖

### 一、需要「当前用户」的地方

```python
@app.get('/订单/')
async def 我的订单(用户 = Depends(当前用户)):
    return await 数据库.取订单(用户.id)
```

中间件里拿不到路由需要的用户对象，而且没法把它传给路由。

### 二、需要路由参数时的校验

```python
async def 有效商品(编号: int):
    商品 = await 数据库.取商品(编号)
    if not 商品:
        raise HTTPException(404, '没有这个商品')
    return 商品


@app.get('/商品/{编号}/')
async def 商品详情(商品 = Depends(有效商品)):
    return 商品
```

`编号` 是路由参数，中间件看不到。

### 三、需要组合的权限

```python
async def 管理员(用户 = Depends(当前用户)):
    if not 用户.是管理员:
        raise HTTPException(403, '需要管理员权限')
    return 用户


@app.delete('/商品/{编号}/')
async def 删商品(编号: int, 用户 = Depends(管理员)):
    ...
```

依赖可以套依赖，这是中间件做不到的。

## 什么时候用中间件

### 一、所有请求都要做的事

```python
@app.middleware('http')
async def 安全头(请求: Request, 调用下一个):
    响应 = await 调用下一个(请求)
    响应.headers['X-Content-Type-Options'] = 'nosniff'
    响应.headers['X-Frame-Options'] = 'DENY'
    return 响应
```

用依赖的话，每个路由都要写一遍。

### 二、全局异常处理

```python
@app.middleware('http')
async def 兜底异常(请求: Request, 调用下一个):
    try:
        return await 调用下一个(请求)
    except Exception as e:
        日志.exception('未捕获异常 %s %s', 请求.method, 请求.url.path)
        return JSONResponse(
            {'成功': False, '错误': {'代码': '内部错误', '信息': '服务出错了'}},
            status_code=500,
        )
```

### 三、请求 ID

```python
import uuid

@app.middleware('http')
async def 请求标识(请求: Request, 调用下一个):
    标识 = 请求.headers.get('X-Request-ID') or uuid.uuid4().hex[:12]
    请求.state.请求标识 = 标识
    响应 = await 调用下一个(请求)
    响应.headers['X-Request-ID'] = 标识
    return 响应
```

之后日志里带上这个 ID，一次请求的所有日志能串起来。

### 四、CORS 也是中间件

```python
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=['https://商店.example.com'],
    allow_credentials=True,
    allow_methods=['*'],
    allow_headers=['*'],
)
```

## 一个实际的组合

```python
# 中间件：所有请求都做的
@app.middleware('http')
async def 全局(请求, 调用下一个):
    标识 = uuid.uuid4().hex[:12]
    请求.state.标识 = 标识
    起 = time.perf_counter()

    try:
        响应 = await 调用下一个(请求)
    except Exception:
        日志.exception('[%s] %s %s', 标识, 请求.method, 请求.url.path)
        return JSONResponse({'成功': False, '错误': {'信息': '出错了'}}, 500)

    耗时 = (time.perf_counter() - 起) * 1000
    日志.info('[%s] %s %s %d %.0fms', 标识, 请求.method, 请求.url.path, 响应.status_code, 耗时)
    响应.headers['X-Request-ID'] = 标识
    return 响应


# 依赖：需要用户的路由
@app.get('/订单/')
async def 我的订单(用户 = Depends(当前用户)):
    ...
```

## 一个坑：中间件里的异常不会自动转 422

```python
@app.middleware('http')
async def 某中间件(请求, 调用下一个):
    # 这里抛的 HTTPException 不会被 FastAPI 的异常处理器接住
    raise HTTPException(400, '不对')
```

要返回错误就构造 `JSONResponse`：

```python
return JSONResponse({'成功': False, '错误': {'信息': '不对'}}, status_code=400)
```

依赖里抛的 `HTTPException` 是正常的（框架会处理）。

## 一个判断

```
所有请求都要做的 → 中间件
和具体路由/用户有关的 → 依赖
```

两者可以并用，各管一摊。
""",
    标签=["FastAPI", "中间件", "依赖注入"],
)

加(
    "FastAPI 的 WebSocket：一个实时库存推送",
    "fastapi",
    "2025-08-22",
    r"""
商品详情页要实时显示库存。轮询太浪费，用 WebSocket。

## 服务端

```python
from fastapi import FastAPI, WebSocket, WebSocketDisconnect

app = FastAPI()

# 按商品分组：{商品编号: [连接们]}
订阅者: dict[int, list[WebSocket]] = {}


@app.websocket('/库存推送/{商品编号}')
async def 库存推送(ws: WebSocket, 商品编号: int):
    await ws.accept()

    订阅者.setdefault(商品编号, []).append(ws)

    try:
        # 先推一次当前库存
        库存 = await 数据库.取库存(商品编号)
        await ws.send_json({'商品编号': 商品编号, '库存': 库存})

        # 之后保持连接，等客户端消息（心跳）
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        订阅者[商品编号].remove(ws)
        if not 订阅者[商品编号]:
            del 订阅者[商品编号]


async def 广播库存(商品编号: int, 库存: int):
    # 库存在别处变了，通知所有订阅者。
    for ws in 订阅者.get(商品编号, [])[:]:      # 复制一份，可能在循环中被删
        try:
            await ws.send_json({'商品编号': 商品编号, '库存': 库存})
        except Exception:
            # 连接可能已经断了
            订阅者.get(商品编号, []).remove(ws)
```

下单时广播：

```python
@app.post('/下单/')
async def 下单(数据: 订单入参):
    ...
    await 扣库存(数据.商品编号, 数据.数量)
    新库存 = await 数据库.取库存(数据.商品编号)
    await 广播库存(数据.商品编号, 新库存)
    return {'成功': True}
```

## 客户端

```ts
function 订阅库存(商品编号: number, 回调: (库存: number) => void) {
  const 协议 = location.protocol === 'https:' ? 'wss:' : 'ws:'
  const 地址 = `${协议}//${location.host}/库存推送/${商品编号}`
  const 连接 = new WebSocket(地址)

  连接.onopen = () => {
    // 每 30 秒发一次心跳，防中间设备断连
    连接.定时器 = setInterval(() => 连接.send('心跳'), 30000)
  }

  连接.onmessage = (事) => {
    const 数据 = JSON.parse(事.data)
    回调(数据.库存)
  }

  连接.onerror = () => {
    // 断线，3 秒后重连
    setTimeout(() => 订阅库存(商品编号, 回调), 3000)
  }

  连接.onclose = () => {
    clearInterval(连接.定时器)
  }

  return 连接
}
```

## 一个重要的限制：多进程广播不通

```bash
uvicorn main:app --workers 4
```

4 个进程，每个进程有自己的 `订阅者` 字典。

用户 A 连到进程 1，用户 B 连到进程 2。A 下单后进程 1 广播，只有连在进程 1 上的用户收到。

**修法：用 Redis 的发布订阅**

```python
import asyncio
import json
import redis.asyncio as 异步redis

池 = 异步redis.Redis(host='127.0.0.1', port=6379, decode_responses=True)


async def 订阅广播():
    # 每个进程启动时跑一个，收到消息就本地广播。
    订阅 = 池.pubsub()
    await 订阅.subscribe('库存变化')

    async for 消息 in 订阅.listen():
        if 消息['type'] != 'message':
            continue
        数据 = json.loads(消息['data'])
        await 本地广播(数据['商品编号'], 数据['库存'])


@app.on_event('startup')
async def 启动():
    asyncio.create_task(订阅广播())


async def 广播库存(商品编号: int, 库存: int):
    # 发到 Redis，所有进程都会收到。
    await 池.publish('库存变化', json.dumps({'商品编号': 商品编号, '库存': 库存}))
```

每个进程一个订阅者，收到 Redis 消息后推给自己本地连接的客户端。所有进程都能收到。

## 认证

WebSocket 不能用普通的 HTTP 中间件读 `Authorization`（有些浏览器不支持在握手时设自定义头）。

三种做法：

### 一、用 cookie（推荐）

```python
@app.websocket('/库存推送/{商品编号}')
async def 库存推送(ws: WebSocket, 商品编号: int):
    # cookie 在握手时自动带上
    会话 = ws.cookies.get('sessionid')
    if not 会话:
        await ws.close(code=4001)
        return
    # 校验会话
    ...
```

### 二、用查询参数

```ts
new WebSocket(`wss://商店.com/库存推送/1?令牌=${令牌}`)
```

缺点：token 会出现在服务器日志里。

### 三、先发一条认证消息

```python
@socket.on('连接')
async def 连接(ws: WebSocket):
    await ws.accept()
    数据 = await ws.receive_json()
    if 数据.get('令牌') != 正确令牌:
        await ws.close(code=4001)
```

最灵活，但多一次往返。

## 心跳为什么必要

中间设备（负载均衡、代理）通常会关掉「长时间没数据」的连接。

```nginx
proxy_read_timeout 60s;
```

60 秒没数据就断。客户端每 30 秒发一次心跳，连接一直活着。

服务端也可以主动发 ping：

```python
while True:
    await asyncio.sleep(30)
    await ws.send_json({'类型': 'ping'})
```

## 什么时候该用 WebSocket

| 场景 | 用 WebSocket？ |
|---|---|
| 实时库存、在线人数 | 是 |
| 聊天、协作编辑 | 是 |
| 订单状态推送 | 是 |
| 定时刷新（每 5 分钟） | 不用，轮询更简单 |
| 一次性的数据加载 | 不用 |

**只在「数据变化频率不确定、且希望立刻知道」时才用。**

## 一个替代：SSE（Server-Sent Events）

只需要服务端推送、不需要客户端发消息时，SSE 更简单：

```python
from fastapi.responses import StreamingResponse
import asyncio

@app.get('/库存流/{商品编号}')
async def 库存流(商品编号: int):
    async def 生成():
        while True:
            库存 = await 数据库.取库存(商品编号)
            yield f'data: {json.dumps({"库存": 库存})}\n\n'
            await asyncio.sleep(5)

    return StreamingResponse(生成(), media_type='text/event-stream')
```

```ts
const 源 = new EventSource('/库存流/1')
源.onmessage = (事) => {
  const 数据 = JSON.parse(事.data)
}
```

SSE 是普通 HTTP，能过代理、能自动重连，不用处理握手。缺点是单向。
""",
    标签=["FastAPI", "WebSocket", "实时"],
)

# ══════════════ Linux / SSH（4 篇）
加(
    "SSH 的常用操作和免密登录",
    "linux-ssh",
    "2025-04-22",
    r"""
每天都要连服务器，把常用的记住能省不少时间。

## 一、基本连接

```bash
ssh 用户@服务器地址
ssh 用户@服务器地址 -p 2222       # 非默认端口
ssh 用户@服务器地址 -i 密钥文件    # 指定私钥
```

## 二、免密登录

```bash
# 1. 本地生成密钥对（如果还没有）
ssh-keygen -t ed25519 -C "我的笔记本"
# 一路回车，默认存到 ~/.ssh/id_ed25519

# 2. 把公钥传上去
ssh-copy-id 用户@服务器

# 3. 之后直接 ssh，不用输密码
ssh 用户@服务器
```

`ssh-copy-id` 会把公钥追加到服务器的 `~/.ssh/authorized_keys`。

没有 `ssh-copy-id`（Windows）时手动：

```bash
cat ~/.ssh/id_ed25519.pub | ssh 用户@服务器 "mkdir -p ~/.ssh && cat >> ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys"
```

## 三、配置文件：不用记长命令

`~/.ssh/config`：

```
Host 商店
    HostName 123.45.67.89
    User www-data
    Port 2222
    IdentityFile ~/.ssh/id_ed25519

Host 测试机
    HostName 10.0.0.5
    User 开发
```

之后：

```bash
ssh 商店
ssh 测试机
```

还能配跳板机：

```
Host 内网服务器
    HostName 192.168.1.10
    User 开发
    ProxyJump 跳板机
```

## 四、传文件

```bash
# 上传
scp 本地文件.txt 用户@服务器:/var/www/
scp -r 本地目录 用户@服务器:/var/www/

# 下载
scp 用户@服务器:/var/log/nginx/error.log ./

# 用 ssh 配置里的别名
scp 文件.txt 商店:/var/www/
```

`scp` 一次性传输。要同步大量文件用 `rsync`：

```bash
rsync -avz --progress 本地目录/ 用户@服务器:/var/www/目录/

# -a 保留权限和时间
# -v 显示详情
# -z 压缩
# --progress 进度
# 结尾的 / 表示「目录里的内容」，不写表示「目录本身」
```

**`rsync` 的增量传输** —— 只传变化的文件，第二次同步很快。

## 五、端口转发

### 把服务器的端口映射到本地

```bash
ssh -L 3307:127.0.0.1:3306 用户@服务器
```

之后本地连 `127.0.0.1:3307` 就是服务器的 MySQL。

用于：本地开发连远程数据库（不暴露 3306 到公网）。

### 把本地的端口暴露到服务器

```bash
ssh -R 8080:127.0.0.1:3000 用户@服务器
```

服务器上访问 `127.0.0.1:8080` 就是本地 3000。

用于：本地调试时让别人访问。

## 六、保持连接

长时间不操作会被断开：

```
Write failed: Broken pipe
```

修法一，客户端发心跳：

```bash
ssh -o ServerAliveInterval=60 用户@服务器
```

或者写进 `~/.ssh/config`：

```
Host *
    ServerAliveInterval 60
    ServerAliveCountMax 3
```

修法二，服务端配置：

```
# /etc/ssh/sshd_config
ClientAliveInterval 60
ClientAliveCountMax 3
```

## 七、一个重要的安全设置

```
# /etc/ssh/sshd_config

# 禁用密码登录（只用密钥）
PasswordAuthentication no

# 禁用 root 直接登录
PermitRootLogin no

# 改端口（减少扫描）
Port 2222

# 只允许特定用户
AllowUsers 开发 部署
```

改完：

```bash
sudo sshd -t            # 先检查语法
sudo systemctl reload sshd
```

**改端口或禁用密码前，先开另一个终端确认新配置能连上** —— 配错了就锁在外面了。

## 八、看谁登录过

```bash
# 当前登录的
w
who

# 最近登录记录
last | head -20

# 失败的登录尝试
sudo lastb | head -20

# 实时看认证日志
sudo tail -f /var/log/auth.log
```

## 九、一个实操：限制部署密钥

前面说过，CI 用的密钥要限制：

```
# ~/.ssh/authorized_keys 里，在公钥前面加
command="/var/www/商店/部署.sh",no-port-forwarding,no-agent-forwarding,no-X11-forwarding ssh-ed25519 AAAA...
```

这样这把密钥只能执行部署脚本，不能开 shell。

## 十、常见错误

| 错误 | 原因 |
|---|---|
| `Permission denied (publickey)` | 公钥没传上去，或者权限不对 |
| `Connection refused` | 端口不对、sshd 没跑、防火墙 |
| `Host key verification failed` | 服务器换了密钥（重装过） |
| `Too many authentication failures` | 本地密钥太多，逐个试被服务端拒 |

第三个的修法：

```bash
ssh-keygen -R 服务器地址      # 删掉旧记录
ssh 用户@服务器                # 重新接受
```

第四个：

```bash
ssh -o IdentitiesOnly=yes -i ~/.ssh/指定密钥 用户@服务器
```

`IdentitiesOnly=yes` 表示「只用指定的这把」，不逐个试 `~/.ssh/` 里的全部密钥。

## 十一、权限检查

`~/.ssh` 的权限不对，免密登录会失败（而且报错不明确）：

```bash
chmod 700 ~/.ssh
chmod 600 ~/.ssh/authorized_keys
chmod 600 ~/.ssh/id_ed25519
chmod 644 ~/.ssh/id_ed25519.pub
```

`authorized_keys` 如果是 644（其他用户可读），sshd 会拒绝 —— 因为它可能被篡改。
""",
    标签=["SSH", "Linux", "运维"],
)

加(
    "systemd：把服务管起来",
    "linux-ssh",
    "2025-04-28",
    r"""
手动 `python manage.py runserver` 登出就停。用 systemd 让它常驻。

## 一个最小的服务文件

`/etc/systemd/system/商店.service`：

```ini
[Unit]
Description=超市购物 APP 后端
After=network.target mysql.service

[Service]
Type=simple
User=www-data
WorkingDirectory=/var/www/商店
Environment="DJANGO_SETTINGS_MODULE=站点.settings"
ExecStart=/var/www/商店/venv/bin/gunicorn 站点.wsgi:application \
    --bind 127.0.0.1:8000 \
    --workers 4 \
    --access-logfile - \
    --error-logfile -
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload        # 改了配置文件要重载
sudo systemctl enable 商店           # 开机自启
sudo systemctl start 商店
sudo systemctl status 商店
```

## 各段的含义

**`After=network.target mysql.service`**

等网络和 MySQL 就绪再启动。

注意：`After` 只保证**启动顺序**，不保证 MySQL 真的能接受连接。真要等就加健康检查，或者在应用里加重试。

**`Type=simple`**

`ExecStart` 启动的进程就是主进程，systemd 盯着它。

如果程序会 fork（比如 `celery --detach`），要用 `Type=forking` 加 `PIDFile`。

**`User=www-data`**

用非 root 用户跑。root 跑服务是安全风险。

**`Environment=`**

环境变量。多个用多行：

```ini
Environment="DJANGO_DEBUG=0"
Environment="DATABASE_HOST=127.0.0.1"
```

或者从文件读：

```ini
EnvironmentFile=/var/www/商店/.env
```

`.env` 里写 `KEY=值`，不用引号。

**`Restart=always`**

挂了自动重启。

| 值 | 行为 |
|---|---|
| `no` | 不重启（默认） |
| `always` | 任何情况都重启 |
| `on-failure` | 非正常退出才重启 |
| `on-abnormal` | 被信号杀死或超时才重启 |

配合 `RestartSec=5`，5 秒后重启。

**`WantedBy=multi-user.target`**

`enable` 时创建软链接到这个 target，表示「正常启动时也启动它」。（现在多用 `default.target`，两者等效。）

## 看日志

```bash
sudo journalctl -u 商店 -f                 # 实时
sudo journalctl -u 商店 -n 100 --no-pager  # 最近 100 行
sudo journalctl -u 商店 --since "10 min ago"
sudo journalctl -u 商店 --since today | grep ERROR
```

`--no-pager` 很重要 —— 不然会用 `less` 分页。

## 日志大小控制

```ini
[Service]
StandardOutput=journal
StandardError=journal
```

`journald` 会自动轮转，但要限制总量：

```ini
# /etc/systemd/journald.conf
SystemMaxUse=500M
SystemMaxFileSize=50M
MaxRetentionSec=2week
```

```bash
sudo systemctl restart systemd-journald
```

不清的话，日志能吃掉整个磁盘。

## 一个完整的配置

gunicorn 和 celery 是两个服务：

```ini
# /etc/systemd/system/商店.service
[Unit]
Description=商店 Web
After=network.target mysql.service redis.service
Wants=mysql.service redis.service

[Service]
Type=simple
User=www-data
WorkingDirectory=/var/www/商店
EnvironmentFile=/var/www/商店/.env
ExecStart=/var/www/商店/venv/bin/gunicorn 站点.wsgi:application \
    --bind 127.0.0.1:8000 \
    --workers 4 \
    --threads 2 \
    --worker-class gthread \
    --timeout 60 \
    --access-logfile - \
    --error-logfile -
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

```ini
# /etc/systemd/system/商店-worker.service
[Unit]
Description=商店 Celery Worker
After=network.target redis.service

[Service]
Type=simple
User=www-data
WorkingDirectory=/var/www/商店
EnvironmentFile=/var/www/商店/.env
ExecStart=/var/www/商店/venv/bin/celery -A 站点.tasks worker \
    --loglevel=info \
    --concurrency=4
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl enable --now 商店 商店-worker
```

`--now` = `enable` + `start` 一步完成。

## 一个坑：路径要写绝对路径

```ini
ExecStart=python manage.py runserver      # 错，找不到 python
```

systemd 不读用户的 PATH。全用绝对路径：

```ini
ExecStart=/var/www/商店/venv/bin/python /var/www/商店/manage.py runserver
```

## 另一个坑：改了代码需要重启

```bash
sudo systemctl restart 商店
```

`reload` 只重新加载配置，不会重启进程（gunicorn 支持 `reload` 发 HUP 信号，但 systemd 的 `reload` 默认没配）。

想用 `reload`：

```ini
[Service]
ExecReload=/bin/kill -HUP $MAINPID
```

## 一个排查顺序

```
1. systemctl status 商店        看 Active 那行
   · active (running)          正常
   · activating (auto-restart) 反复重启，多半是启动就崩
   · failed                    起不来
2. journalctl -u 商店 -n 50     看具体错误
3. 手动跑 ExecStart 那条命令     排除 systemd 的问题
4. 检查权限、路径、环境变量
```

第 3 步很有用 —— 手动跑成功说明配置有问题，手动跑也失败说明代码有问题。
""",
    标签=["systemd", "Linux", "部署"],
)

加(
    "crontab 和定时任务",
    "linux-ssh",
    "2025-05-08",
    r"""
每天备份、每小时清理——用 `crontab`。

## 基本用法

```bash
crontab -e        # 编辑当前用户的
crontab -l        # 列出
crontab -r        # 删除全部（危险）
```

## 时间格式

```
* * * * * 命令
│ │ │ │ │
│ │ │ │ └─ 星期（0-7，0 和 7 都是周日）
│ │ │ └─── 月（1-12）
│ │ └───── 日（1-31）
│ └─────── 小时（0-23）
└───────── 分钟（0-59）
```

几个例子：

```bash
# 每天凌晨 3 点
0 3 * * * /脚本/备份.sh

# 每 10 分钟
*/10 * * * * /脚本/检查.sh

# 每小时的第 5 分钟
5 * * * * /脚本/清理.sh

# 周一到周五的 9 点
0 9 * * 1-5 /脚本/上班.sh

# 每月的 1 号和 15 号
0 0 1,15 * * /脚本/月报.sh

# 每天 3 点和 15 点
0 3,15 * * * /脚本/两次.sh
```

## 几个特殊写法

```bash
@reboot     /脚本/开机.sh          # 开机时
@daily      /脚本/每天.sh          # 等于 0 0 * * *
@hourly     /脚本/每小时.sh        # 等于 0 * * * *
@weekly     /脚本/每周.sh
@monthly    /脚本/每月.sh
```

## 第一个坑：PATH 很干净

```bash
0 3 * * * python /脚本/备份.py
```

`python: command not found` —— cron 的 PATH 只有 `/usr/bin:/bin`。

三种修法：

```bash
# 一、用绝对路径
0 3 * * * /usr/bin/python3 /脚本/备份.py

# 二、在顶部设 PATH
PATH=/usr/local/bin:/usr/bin:/bin
0 3 * * * python3 /脚本/备份.py

# 三、用 venv 里的 python
0 3 * * * /var/www/商店/venv/bin/python /脚本/备份.py
```

## 第二个坑：看不到输出

```bash
0 3 * * * /脚本/备份.sh
```

脚本报错了，但收不到任何提示。

修法一，重定向到文件：

```bash
0 3 * * * /脚本/备份.sh >> /var/log/备份.log 2>&1
```

修法二，只记错误：

```bash
0 3 * * * /脚本/备份.sh > /dev/null 2>> /var/log/备份错误.log
```

修法三，邮件（要配 MTA，麻烦）：

```bash
MAILTO=我的邮箱
0 3 * * * /脚本/备份.sh
```

**至少要重定向到文件** —— 不然出问题完全不知道。

## 第三个坑：脚本里的相对路径

```bash
0 3 * * * /脚本/备份.sh
```

```bash
#!/bin/bash
mysqldump 商店 > 备份.sql      # 备份到哪了？
```

cron 的工作目录是用户的家目录。`备份.sql` 落在 `~/`。

脚本里要写绝对路径：

```bash
#!/bin/bash
set -e
备份目录=/var/backups/商店
mkdir -p "$备份目录"
mysqldump 商店 > "$备份目录/备份-$(date +%F).sql"
```

## 第四个坑：脚本没有执行权限

```bash
chmod +x /脚本/备份.sh
```

或者用解释器显式调用：

```bash
0 3 * * * /bin/bash /脚本/备份.sh
```

## 第五个坑：环境变量

```bash
0 3 * * * /脚本/备份.sh
```

脚本里用了 `$数据库密码`，但 cron 环境里没有。

修法一，脚本里写死（不推荐，密码会进文件）。

修法二，从文件读：

```bash
#!/bin/bash
set -e
source /var/www/商店/.env
mysqldump -p"$DATABASE_PASSWORD" 商店 > ...
```

修法三，`/etc/environment` 或者 cron 里设：

```bash
DATABASE_PASSWORD=xxx
0 3 * * * /脚本/备份.sh
```

**注意 cron 文件里的变量不会自动 export**。要在脚本里用，得：

```bash
export DATABASE_PASSWORD=xxx
```

## 一个完整的备份任务

```bash
# crontab -e
PATH=/usr/local/bin:/usr/bin:/bin
MAILTO=""

# 每天 3:17 备份数据库
17 3 * * * /var/www/商店/脚本/备份.sh >> /var/log/商店备份.log 2>&1

# 每小时清理过期会话
5 * * * * /var/www/商店/venv/bin/python /var/www/商店/manage.py clearsessions >> /var/log/清理.log 2>&1

# 每周一 4 点清理 30 天前的日志
0 4 * * 1 find /var/log/商店 -name '*.log' -mtime +30 -delete
```

## 备份脚本

```bash
#!/bin/bash
set -euo pipefail

备份目录=/var/backups/商店
日期=$(date +%F)
mkdir -p "$备份目录"

# 备份
mysqldump --single-transaction --quick \
    --default-character-set=utf8mb4 \
    商店 | gzip > "$备份目录/数据库-$日期.sql.gz"

# 检查文件大小（防止备份失败但生成空文件）
大小=$(stat -c%s "$备份目录/数据库-$日期.sql.gz")
if [ "$大小" -lt 1024 ]; then
    echo "备份文件太小（$大小 字节），可能失败" >&2
    exit 1
fi

# 只留 14 天
find "$备份目录" -name '数据库-*.sql.gz' -mtime +14 -delete

echo "$(date '+%F %T') 备份完成 $大小 字节"
```

`set -euo pipefail` 三个含义：

- `-e` 任何命令失败就退出
- `-u` 用了未定义变量就报错
- `-o pipefail` 管道中任何一个失败都算失败（默认只看最后一个）

## 什么时候别用 cron

- 任务之间有依赖（A 完成才跑 B）→ 用 Celery 或干脆串在一个脚本里
- 要重试 → Celery
- 要记录执行历史、能在界面上看 → Celery + 一个管理界面
- 精度要求秒级 → cron 最小粒度是分钟

## 一个提醒

**cron 任务和 Celery 定时任务可能重复。**

如果 Celery beat 里有 `清理过期优惠券`，crontab 里又有一个，两个都会跑。

配置时统一在一处管。我的选择：

- 「和 Django 数据相关的定时任务」→ Celery beat（能用 ORM、能重试）
- 「系统级的」（备份、清日志）→ crontab
""",
    标签=["Linux", "crontab", "定时任务"],
)

输出 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_清单_17.json")
with open(输出, "w", encoding="utf-8") as f:
    json.dump(清单, f, ensure_ascii=False, indent=2)

print(f"生成 {输出}  共 {len(清单)} 篇")
总 = 0
for 项 in 清单:
    字 = len(re.sub(r"\s", "", 项["正文"]))
    总 += 字
    print(f"  {项['日期']}  {项['分类']:12} {字:5}字  {项['标题']}")
print(f"\n共 {总} 字")
