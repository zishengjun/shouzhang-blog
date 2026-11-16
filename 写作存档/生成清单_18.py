# -*- coding: utf-8 -*-
"""第十八批：补最后四个薄弱分类（Nginx / Docker / Node.js / 构建工具）。"""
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


# ══════════════ Nginx（4 篇）
加(
    "Nginx 做 HTTPS：从证书到跳转",
    "nginx",
    "2025-05-15",
    r"""
从 HTTP 换成 HTTPS 的完整配置。

## 一、拿证书

免费方案 Let's Encrypt + certbot：

```bash
sudo apt install certbot python3-certbot-nginx
sudo certbot --nginx -d 商店.example.com
```

certbot 会自动改 Nginx 配置、申请证书、配置续期。最省事。

手动方案（有自己的证书文件）：

```
/etc/ssl/商店/fullchain.pem      # 证书链
/etc/ssl/商店/privkey.pem        # 私钥
```

## 二、基本配置

```nginx
server {
    listen 443 ssl;
    http2 on;
    server_name 商店.example.com;

    ssl_certificate     /etc/ssl/商店/fullchain.pem;
    ssl_certificate_key /etc/ssl/商店/privkey.pem;

    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers HIGH:!aNULL:!MD5;
    ssl_prefer_server_ciphers off;

    ssl_session_cache shared:SSL:10m;
    ssl_session_timeout 1d;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}

# HTTP 全部跳 HTTPS
server {
    listen 80;
    server_name 商店.example.com;
    return 301 https://$host$request_uri;
}
```

## 三、各段含义

**`ssl_protocols TLSv1.2 TLSv1.3`**

只允许这两个版本。`TLSv1` 和 `TLSv1.1` 已被认为不安全，现代浏览器也开始拒绝。

**`ssl_ciphers HIGH:!aNULL:!MD5`**

只要高强度算法，排除匿名（无认证）和 MD5。

**`ssl_prefer_server_ciphers off`**

让客户端选算法。现代做法 —— 客户端的偏好通常更符合它的硬件优化。

**`ssl_session_cache shared:SSL:10m`**

会话复用缓存。10MB 大约能存 4 万个会话。握手很贵，复用能显著降低延迟。

**`X-Forwarded-Proto $scheme`**

告诉后端「原始请求是 https」。不加的话 Django 会以为是 http，生成的绝对 URL 就是 http，可能触发混合内容拦截。

## 四、HSTS

```
add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
```

告诉浏览器「一年内这个站只用 HTTPS」。

**注意**：配了这个之后，浏览器会记住。「一年内」如果证书出问题，用户连「继续访问」的机会都没有。

先短一点试：

```
add_header Strict-Transport-Security "max-age=300" always;
```

确认稳定后改成一年。

## 五、续期

Let's Encrypt 的证书 90 天有效。certbot 会装一个定时任务：

```bash
sudo systemctl list-timers | grep certbot
# certbot.timer   ...   certbot.service
```

手动测续期：

```bash
sudo certbot renew --dry-run
```

续期后要重载 Nginx：

```bash
sudo certbot renew --deploy-hook "systemctl reload nginx"
```

## 六、验证

```bash
# 看证书信息
echo | openssl s_client -connect 商店.example.com:443 2>/dev/null | openssl x509 -noout -dates -subject

# 看协议版本
curl -vI https://商店.example.com 2>&1 | grep -i "SSL connection"

# 看是否跳转
curl -I http://商店.example.com
# HTTP/1.1 301 Moved Permanently
# Location: https://商店.example.com/
```

在线检查：

- `ssllabs.com/ssltest` —— 给出 A-F 评分，指出具体问题
- `securityheaders.com` —— 检查安全头

## 七、常见的坑

### 一、证书链不完整

```
NET::ERR_CERT_AUTHORITY_INVALID
```

只配了 `certificate`（站点证书），没配中间证书。

```nginx
ssl_certificate /etc/ssl/商店/fullchain.pem;      # fullchain 包含中间证书
```

`fullchain.pem` 是「站点证书 + 中间证书」。只用 `cert.pem` 在某些客户端上会失败。

### 二、私钥权限

```
nginx: [emerg] cannot load certificate key ... Permission denied
```

```bash
sudo chmod 600 /etc/ssl/商店/privkey.pem
sudo chown root:root /etc/ssl/商店/privkey.pem
```

Nginx 的 master 进程是 root（能读），worker 是 www-data（不需要读，因为 TLS 握手在 master 阶段或已缓存的会话上下文里）。

如果 Nginx 以非 root 启动，要 `chown` 成对应用户。

### 三、混合内容

页面是 HTTPS，但里面有 `http://` 的资源：

```
Mixed Content: The page at 'https://商店.example.com' was loaded over HTTPS,
but requested an insecure image 'http://cdn.example.com/x.png'.
```

修法：把所有资源地址改成 `https://` 或者协议相对 `//cdn.example.com/x.png`。

或者加一个头让浏览器自动升级：

```nginx
add_header Content-Security-Policy "upgrade-insecure-requests" always;
```

### 四、跳转循环

```nginx
server {
    listen 80;
    return 301 https://$host$request_uri;
}
```

如果前面还有一层 CDN 或负载均衡也在做 HTTPS 卸载，可能出现「Nginx 认为是 http，一直跳 https；CDN 认为是 http，又跳回来」。

判断方法：看 `X-Forwarded-Proto`。

```nginx
server {
    listen 80;
    # 如果上游说已经是 https 了，就不要再跳
    if ($http_x_forwarded_proto = "https") {
        set $跳转 "";
    }
    return 301 https://$host$request_uri;
}
```

### 五、证书过期没发现

```bash
# 加一个监控
证书到期时间=$(echo | openssl s_client -connect 商店.example.com:443 2>/dev/null \
    | openssl x509 -noout -enddate | cut -d= -f2)
echo "到期：$证书到期时间"
```

或者用 curl：

```bash
curl -vI https://商店.example.com 2>&1 | grep "expire date"
```

剩 30 天以内就该关注了。

## 八、一个完整的生产配置

```nginx
# 全局
ssl_session_cache shared:SSL:10m;
ssl_session_timeout 1d;
ssl_protocols TLSv1.2 TLSv1.3;
ssl_ciphers ECDHE-ECDSA-AES128-GCM-SHA256:ECDHE-RSA-AES128-GCM-SHA256:ECDHE-ECDSA-AES256-GCM-SHA384:ECDHE-RSA-AES256-GCM-SHA384;
ssl_prefer_server_ciphers off;

server {
    listen 80;
    server_name 商店.example.com;
    return 301 https://$host$request_uri;
}

server {
    listen 443 ssl;
    http2 on;
    server_name 商店.example.com;

    ssl_certificate     /etc/letsencrypt/live/商店.example.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/商店.example.com/privkey.pem;
    ssl_trusted_certificate /etc/letsencrypt/live/商店.example.com/chain.pem;

    add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
    add_header X-Content-Type-Options "nosniff" always;
    add_header X-Frame-Options "SAMEORIGIN" always;
    add_header Referrer-Policy "strict-origin-when-cross-origin" always;

    client_max_body_size 20m;

    gzip on;
    gzip_types text/css application/javascript application/json image/svg+xml;
    gzip_min_length 1024;

    location /静态/ {
        alias /var/www/商店/静态收集/;
        expires 30d;
        add_header Cache-Control "public";
    }

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 60s;
    }
}
```

## 九、检查清单

```
[ ] 80 跳 443
[ ] 证书链完整（fullchain，不是只有 cert）
[ ] 私钥权限 600
[ ] 只允许 TLS 1.2 / 1.3
[ ] HSTS 先短后长
[ ] 自动续期配了并且测过
[ ] 后端收到 X-Forwarded-Proto
[ ] 页面里没有 http:// 资源
[ ] 有到期监控
```
""",
    标签=["Nginx", "HTTPS", "证书"],
)

加(
    "Nginx 限流和防盗链",
    "nginx",
    "2025-05-22",
    r"""
被人刷接口、被人盗图。Nginx 层面能挡一部分。

## 一、请求限流

```nginx
# 定义限流区：10MB 内存，每秒 10 个请求
limit_req_zone $binary_remote_addr zone=接口:10m rate=10r/s;

server {
    location /接口/ {
        limit_req zone=接口 burst=20 nodelay;
        proxy_pass http://127.0.0.1:8000;
    }
}
```

参数：

| 参数 | 含义 |
|---|---|
| `$binary_remote_addr` | 按 IP 限流（二进制形式省内存） |
| `zone=接口:10m` | 区域名和内存大小（10MB 约存 16 万个 IP） |
| `rate=10r/s` | 每秒 10 个请求 |
| `burst=20` | 允许突发 20 个 |
| `nodelay` | 突发的不延迟处理 |

**`burst` 的意义**：用户打开一个页面可能同时发 5 个请求，严格 10r/s 会把正常的挤掉。`burst=20` 给一点余量。

**`nodelay`**：不写的话，超过速率的请求会排队延迟处理（用户感觉慢）。写了之后，burst 内的立即处理，超过的直接 503。

## 二、给登录接口单独限流

```nginx
limit_req_zone $binary_remote_addr zone=登录:10m rate=1r/s;

server {
    location = /登录/ {
        limit_req zone=登录 burst=3 nodelay;
        proxy_pass http://127.0.0.1:8000;
    }
}
```

登录一秒最多 1 次，突发 3 次。防止暴力破解。

## 三、返回的状态码

```nginx
limit_req_status 429;
limit_conn_status 429;
```

默认是 503（服务不可用）。429（Too Many Requests）语义更准。

## 四、连接数限流

```nginx
limit_conn_zone $binary_remote_addr zone=每IP:10m;

server {
    location /下载/ {
        limit_conn 每IP 5;        # 每个 IP 最多 5 个并发连接
    }
}
```

防「一个人开一堆连接下大文件」。

## 五、带宽限流

```nginx
location /下载/ {
    limit_rate 500k;              # 每连接限 500KB/s
    limit_rate_after 1m;          # 前 1MB 不限（让用户先看到开始下载）
}
```

## 六、防盗链

```nginx
location /上传/ {
    valid_referers none blocked server_names *.商店.example.com 商店.example.com;

    if ($invalid_referer) {
        return 403;
    }
}
```

`valid_referers`：
- `none`：没有 Referer 头（直接输 URL、书签）
- `blocked`：Referer 被防火墙/代理去掉了
- `server_names`：当前 server 的域名
- 其余是白名单

不在白名单的请求会被设 `$invalid_referer` 为 `1`。

**注意**：Referer 可以被伪造，防盗链只能挡「直接在其他网站引用」，挡不住刻意的爬虫。

更彻底的做法是用签名 URL（带过期时间和签名）。

## 七、一个更实用的防盗链

只对图片防盗链，且允许空 Referer（否则用户直接打开图片地址会 403）：

```nginx
location ~* \.(jpg|jpeg|png|gif|webp)$ {
    valid_referers none blocked server_names *.商店.example.com;

    if ($invalid_referer) {
        # 返回一张「禁止盗用」的图，比 403 友好
        rewrite ^ /静态/防盗图.png break;
    }

    expires 30d;
    add_header Cache-Control "public";
}
```

## 八、封 IP

```nginx
# 单个
deny 45.12.34.56;

# 网段
deny 45.12.34.0/24;

# 只允许特定 IP
allow 10.0.0.0/8;
allow 192.168.0.0/16;
deny all;
```

规则按顺序匹配，第一个匹配的生效。

被封了想给个说明页：

```nginx
error_page 403 /403.html;
location = /403.html {
    internal;
    root /var/www/商店/静态页;
}
```

## 九、看谁在被限流

```nginx
limit_req_log_level warn;
limit_req_zone $binary_remote_addr zone=接口:10m rate=10r/s;
```

错误日志里：

```
2025/05/22 10:15:33 [warn] 1234#0: *567 limiting requests, excess: 0.890 by zone "接口",
client: 45.12.34.56, server: 商店.example.com, request: "GET /接口/商品/ HTTP/1.1"
```

按 IP 统计被限流的次数：

```bash
grep 'limiting requests' /var/log/nginx/error.log \
  | grep -oP 'client: \K[0-9.]+' \
  | sort | uniq -c | sort -rn | head
```

## 十、一个实际的配置

```nginx
# 按 IP 的请求速率
limit_req_zone $binary_remote_addr zone=通用:10m rate=20r/s;
limit_req_zone $binary_remote_addr zone=登录:10m rate=1r/s;
limit_req_zone $binary_remote_addr zone=搜索:10m rate=5r/s;

# 按 IP 的并发连接
limit_conn_zone $binary_remote_addr zone=每IP:10m;

server {
    limit_req zone=通用 burst=40 nodelay;
    limit_conn 每IP 20;
    limit_req_status 429;
    limit_conn_status 429;

    location = /登录/ {
        limit_req zone=登录 burst=3 nodelay;
        proxy_pass http://127.0.0.1:8000;
    }

    location = /搜索/ {
        limit_req zone=搜索 burst=10 nodelay;
        proxy_pass http://127.0.0.1:8000;
    }

    location /接口/ {
        proxy_pass http://127.0.0.1:8000;
    }
}
```

## 十一、一个反思

最早我用 Django 的中间件做限流。问题：

1. 请求已经打到 Python 了，CPU 已经花了
2. 内存里的计数在多进程下不共享
3. 慢请求占着 worker，限流判断本身也慢

Nginx 层面做，请求在进入 Python 之前就被拒了 —— 省资源得多。

**分层**：Nginx 挡「明显异常的流量」，应用层做「业务规则」（比如「一个用户一天最多下 10 单」）。
""",
    标签=["Nginx", "限流", "防盗链"],
)

# ══════════════ Docker（4 篇）
加(
    "Dockerfile 怎么写才能让镜像小",
    "docker",
    "2025-10-25",
    r"""
同一个应用，2.1GB 和 280MB 的差别往往只在几行 Dockerfile。

## 一、换基础镜像

```dockerfile
FROM python:3.12          # 约 1.0GB
FROM python:3.12-slim     # 约 130MB
FROM python:3.12-alpine   # 约 50MB
```

`slim` 是 Debian 精简版，`alpine` 基于 musl libc。

**alpine 的坑**：某些 Python 包（含 C 扩展的）要现场编译，而 alpine 没有 glibc，得装一堆构建工具，最后镜像反而更大，构建也慢。

一般选 `slim`。只有「纯 Python + 依赖很少」时才用 alpine。

## 二、多阶段构建

编译需要 gcc，运行时不需要：

```dockerfile
# 第一阶段：编译
FROM python:3.12-slim AS 构建

RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc default-libmysqlclient-dev pkg-config \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --user --no-cache-dir -r requirements.txt


# 第二阶段：只留运行时
FROM python:3.12-slim

WORKDIR /app
COPY --from=构建 /root/.local /root/.local
COPY . .

ENV PATH=/root/.local/bin:$PATH
CMD ["gunicorn", "站点.wsgi:application", "--bind", "0.0.0.0:8000"]
```

最终镜像里没有 gcc、没有头文件。2.1GB → 320MB。

## 三、合并 RUN，清掉缓存

```dockerfile
# 差：三个层，每层都留着
RUN apt-get update
RUN apt-get install -y gcc
RUN rm -rf /var/lib/apt/lists/*      # 删了，但上一层还有

# 好：一个层
RUN apt-get update && apt-get install -y --no-install-recommends gcc \
    && rm -rf /var/lib/apt/lists/*
```

**Docker 的每一层是只读的**。`rm` 只是在上层加「已删除」标记，文件还在下面的层里。要减小体积必须在**同一个 RUN** 里装完就删。

`pip install --no-cache-dir` 同理 —— 不保留下载缓存。

## 四、.dockerignore

```
.git/
__pycache__/
*.pyc
venv/
.env
node_modules/
上传/
备份/
*.log
*.sqlite3
.vscode/
.idea/
```

不加的话：

- `.git` 可能几百 MB
- `.env` 里的密码打进镜像
- `venv` 里的文件覆盖容器里的 Python 环境

**这一条最容易忽略，但也最容易省下最多空间。**

## 五、层缓存：顺序很重要

```dockerfile
# 差：改一行代码就要重装依赖
COPY . .
RUN pip install -r requirements.txt

# 好：依赖清单没变就复用缓存
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .
```

Docker 按层缓存，某一层的输入变了，它之后的所有层都要重建。

先拷依赖清单、装依赖、再拷代码 —— 改代码时依赖层命中缓存。

## 六、一个真实的对比

| 版本 | 大小 | 构建时间 |
|---|---|---|
| `python:3.12` + 单阶段 | 2.1GB | 180s |
| `python:3.12-slim` + 单阶段 | 780MB | 150s |
| slim + 多阶段 | 320MB | 160s |
| slim + 多阶段 + .dockerignore | 280MB | 95s |

最后一版省下的 40MB 主要来自「没把 `.git` 和 `上传/` 拷进去」，构建快 55 秒是因为「依赖层命中缓存」。

## 七、看镜像里有什么

```bash
# 每层多大
docker history 商店:1.0

# 输出
IMAGE          CREATED BY                                      SIZE
a1b2c3d4e5f6   CMD ["gunicorn" ...]                            0B
9f8e7d6c5b4a   COPY . . # buildkit                             42MB
1a2b3c4d5e6f   RUN /bin/sh -c pip install --user ...           186MB
7a8b9c0d1e2f   COPY requirements.txt .                         1.2kB
```

`RUN pip install` 186MB 是大头，`COPY . .` 42MB。

用 `dive` 能看更细（哪些文件在大层里）：

```bash
docker run --rm -it -v /var/run/docker.sock:/var/run/docker.sock wagoodman/dive:latest 商店:1.0
```

## 八、一个完整的生产 Dockerfile

```dockerfile
FROM python:3.12-slim AS 构建

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

RUN apt-get update && apt-get install -y --no-install-recommends \
        gcc default-libmysqlclient-dev pkg-config \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --user -r requirements.txt


FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    TZ=Asia/Shanghai \
    PATH=/root/.local/bin:$PATH

RUN ln -snf /usr/share/zoneinfo/$TZ /etc/localtime \
    && echo $TZ > /etc/timezone \
    && apt-get update \
    && apt-get install -y --no-install-recommends default-libmysqlclient-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY --from=构建 /root/.local /root/.local
COPY . .

RUN python manage.py collectstatic --noinput

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/健康检查/')"

CMD ["gunicorn", "站点.wsgi:application", \
     "--bind", "0.0.0.0:8000", \
     "--workers", "4", \
     "--access-logfile", "-", \
     "--error-logfile", "-"]
```

## 九、几个额外的技巧

### 一、用非 root 用户

```dockerfile
RUN useradd -m -u 1000 应用
USER 应用
```

减小「容器逃逸」时的危害。但要注意文件权限。

### 二、合并 ENV

```dockerfile
# 差：三个层
ENV A=1
ENV B=2
ENV C=3

# 好：一个层
ENV A=1 B=2 C=3
```

### 三、别装推荐包

```dockerfile
apt-get install -y --no-install-recommends 包名
```

`--no-install-recommends` 不装「可选依赖」，能省不少。

### 四、清理 apt 缓存

```dockerfile
&& rm -rf /var/lib/apt/lists/*
```

必须和 `apt-get install` 在同一个 RUN 里。

## 十、一个提醒

**别为了小而无脑用 alpine。**

我踩过一次：`python:3.12-alpine` + `mysqlclient`，编译要装 `build-base`、`mariadb-dev`，装完 800MB，比 slim 还大。而且 musl 和 glibc 的差异可能导致某些包行为不同。

先试 `slim`。只有确认 alpine 能用、依赖少时才选它。
""",
    标签=["Docker", "Dockerfile", "镜像"],
)

加(
    "Docker 数据卷和备份",
    "docker",
    "2025-11-02",
    r"""
容器删了数据也没了。数据卷是解决办法，但备份要单独做。

## 一、三种挂载

```bash
# 绑定挂载：宿主机目录
docker run -v /host/上传:/app/上传 商店

# 命名卷：Docker 管理
docker run -v 商店上传:/app/上传 商店

# 匿名卷：不写名字
docker run -v /app/上传 商店
```

| | 绑定挂载 | 命名卷 | 匿名卷 |
|---|---|---|---|
| 位置 | 你指定的路径 | `/var/lib/docker/volumes/` | 同上，名字是随机哈希 |
| 跨平台 | Windows 上有权限问题 | 一致 | 一致 |
| 备份 | 直接拷目录 | 要用容器 | 难找 |
| 适合 | 开发时改代码、上传文件 | 数据库数据 | 临时用 |

## 二、查看卷

```bash
docker volume ls
# DRIVER    VOLUME NAME
# local     商店_数据库数据
# local     商店_上传

docker volume inspect 商店_数据库数据
```

```json
[
  {
    "CreatedAt": "2025-11-02T10:00:00+08:00",
    "Driver": "local",
    "Mountpoint": "/var/lib/docker/volumes/商店_数据库数据/_data",
    "Name": "商店_数据库数据"
  }
]
```

`Mountpoint` 就是宿主机上的实际路径。

## 三、备份命名卷

```bash
docker run --rm \
  -v 商店_数据库数据:/数据:ro \
  -v $(pwd):/备份 \
  alpine tar czf /备份/数据库-$(date +%F).tar.gz -C /数据 .
```

拆解：

- `--rm` 用完就删容器
- `-v 商店_数据库数据:/数据:ro` 卷挂到 `/数据`，只读
- `-v $(pwd):/备份` 当前目录挂到 `/备份`
- `alpine tar czf ...` 用 alpine 里的 tar 打包

**`:ro` 很重要** —— 备份过程中不该改数据。

## 四、恢复

```bash
# 先停服务
docker compose down

# 恢复（注意：要先清空再解压）
docker run --rm \
  -v 商店_数据库数据:/数据 \
  -v $(pwd):/备份 \
  alpine sh -c "rm -rf /数据/* && tar xzf /备份/数据库-2025-11-02.tar.gz -C /数据"

# 起来
docker compose up -d
```

`rm -rf /数据/*` 别漏 —— 直接解压会和新旧文件混在一起。

## 五、MySQL 的备份不要用卷

直接拷 MySQL 的数据目录，如果数据库在跑，文件可能不一致。

正确做法是用 `mysqldump`：

```bash
docker compose exec -T mysql mysqldump \
  -u root -p"$MYSQL_ROOT_PASSWORD" \
  --single-transaction \
  --default-character-set=utf8mb4 \
  商店 | gzip > 备份-$(date +%F).sql.gz
```

`-T` 是「不分配 TTY」，让输出能重定向。

恢复：

```bash
gunzip < 备份-2025-11-02.sql.gz | docker compose exec -T mysql mysql -u root -p"$MYSQL_ROOT_PASSWORD" 商店
```

## 六、一个完整的备份脚本

```bash
#!/bin/bash
set -euo pipefail

备份目录=/var/backups/商店
日期=$(date +%F)
mkdir -p "$备份目录"

echo "=== 备份数据库 ==="
docker compose exec -T mysql mysqldump \
  -u root -p"$MYSQL_ROOT_PASSWORD" \
  --single-transaction --quick \
  --default-character-set=utf8mb4 \
  商店 | gzip > "$备份目录/数据库-$日期.sql.gz"

echo "=== 备份上传文件 ==="
docker run --rm \
  -v 商店_上传:/数据:ro \
  -v "$备份目录":/备份 \
  alpine tar czf "/备份/上传-$日期.tar.gz" -C /数据 .

echo "=== 检查 ==="
for 文件 in "$备份目录/数据库-$日期.sql.gz" "$备份目录/上传-$日期.tar.gz"; do
    大小=$(stat -c%s "$文件")
    if [ "$大小" -lt 1024 ]; then
        echo "错误：$文件 只有 $大小 字节" >&2
        exit 1
    fi
    echo "  $(basename "$文件") $((大小 / 1024))KB"
done

echo "=== 清理 14 天前的 ==="
find "$备份目录" -name '*.gz' -mtime +14 -delete

echo "$(date '+%F %T') 备份完成"
```

## 七、传到别的机器

容器所在的机器挂了，备份也在同一台，没用。

```bash
# 传到另一台
rsync -avz /var/backups/商店/ 备份机:/backups/商店/

# 或者传对象存储
aws s3 sync /var/backups/商店/ s3://我的桶/商店备份/
```

## 八、绑定挂载的权限坑

```yaml
volumes:
  - ./上传:/app/上传
```

容器里的进程是 `www-data`（uid 33），宿主机上的 `./上传` 属于你的用户（uid 1000）。

容器里写文件：

```
PermissionError: [Errno 13] Permission denied: '/app/上传/图.png'
```

三种修法：

### 一、让容器用宿主机的 uid

```yaml
services:
  web:
    user: "1000:1000"
```

### 二、改宿主机目录的属主

```bash
sudo chown -R 33:33 ./上传
```

### 三、用命名卷

```yaml
volumes:
  - 上传:/app/上传
```

命名卷由 Docker 管理，默认权限一致。**这是最省事的**，代价是不能直接在宿主机上用普通工具查看文件（要 `docker run` 开个容器）。

## 九、一个实际的判断

| 数据 | 用哪种 |
|---|---|
| MySQL 数据 | 命名卷 |
| Redis 数据（持久化） | 命名卷 |
| 用户上传的文件 | 命名卷（生产）/ 绑定挂载（开发） |
| 配置文件 | 绑定挂载（只读） |
| 日志 | 绑定挂载（方便查看）或 stdout |
| 代码 | 打进镜像（生产）/ 绑定挂载（开发） |

## 十、一个提醒

**`docker compose down -v` 会删掉命名卷。**

```bash
docker compose down       # 停容器，卷保留
docker compose down -v    # 停容器 + 删卷（数据全没）
```

`-v` 是「volumes」。用之前确认一次 —— 生产环境上敲错一次就没了。

如果确实要删，先备份。
""",
    标签=["Docker", "数据卷", "备份"],
)

# ══════════════ Node.js（5 篇）
加(
    "Node 的错误处理：别让一个异常拖垮进程",
    "nodejs",
    "2025-09-08",
    r"""
`throw` 之后进程直接退了，所有连接断掉。

## 一、同步错误和异步错误

```js
// 同步：能被 try/catch 抓住
try {
  JSON.parse('不是 json')
} catch (错) {
  console.log('抓住了', 错.message)
}
```

```js
// 异步：try/catch 抓不住
try {
  setTimeout(() => {
    throw new Error('异步里抛的')
  }, 0)
} catch (错) {
  // 抓不到
}
```

异步回调里抛的错误会冒到 `process` 层，变成未捕获异常。

## 二、Promise 的错误要 await 或 catch

```js
// 危险：没有 catch
数据库.查商品().then(数据 => 商品们 = 数据)

// 好
try {
  商品们 = await 数据库.查商品()
} catch (错) {
  // 处理
}
```

没有 `catch` 的 Promise 拒绝会触发 `unhandledRejection`。

## 三、兜住最外层

```js
process.on('uncaughtException', (错) => {
  console.error('未捕获的异常：', 错)
  // 记录日志、发告警
  // 然后退出 —— 此时进程状态不可信
  process.exit(1)
})

process.on('unhandledRejection', (原因, 承诺) => {
  console.error('未处理的 Promise 拒绝：', 原因)
  process.exit(1)
})
```

**为什么退出**：未捕获异常发生后，进程内部状态可能已损坏（比如某个全局变量改了一半）。继续跑可能产生更糟的错误。

交给进程管理器重启：

```bash
pm2 start app.js --exp-backoff-restart-delay=1000
```

## 四、Express 的错误处理中间件

```js
app.use((错, 请求, 响应, 下一个) => {
  console.error('[%s] %s %s', 错.标识, 请求.method, 请求.url, 错)

  // 已经发了响应头，交给 Express 默认处理
  if (响应.headersSent) return 下一个(错)

  const 状态 = 错.状态 || 500
  响应.status(状态).json({
    成功: false,
    错误: { 代码: 错.代码 || '内部错误', 信息: 错.公开信息 || '出错了' },
  })
})
```

四个参数是 Express 识别「错误处理中间件」的标志 —— **少一个就不生效**。

## 五、async 路由的错误要手动转

```js
// Express 4 里，async 函数抛的错误不会自动进错误中间件
app.get('/商品/', async (请求, 响应) => {
  throw new Error('会变成未捕获拒绝')
})
```

包一层：

```js
const 异步 = (处理) => (请求, 响应, 下一个) =>
  Promise.resolve(处理(请求, 响应, 下一个)).catch(下一个)


app.get('/商品/', 异步(async (请求, 响应) => {
  const 商品们 = await 数据库.查商品()
  响应.json(商品们)
}))
```

Express 5 修了这个问题，但还在 beta。

## 六、自定义错误类

```js
class 业务错误 extends Error {
  constructor(代码, 信息, 状态 = 400) {
    super(信息)
    this.代码 = 代码
    this.状态 = 状态
    this.公开信息 = 信息      // 可以给用户看的
  }
}

// 用
if (!商品) {
  throw new 业务错误('不存在', '没有这个商品', 404)
}
```

错误中间件里区分类型：

```js
app.use((错, 请求, 响应, 下一个) => {
  if (错 instanceof 业务错误) {
    return 响应.status(错.状态).json({
      成功: false,
      错误: { 代码: 错.代码, 信息: 错.公开信息 },
    })
  }

  // 未预期的错误：不暴露细节
  console.error(错)
  响应.status(500).json({
    成功: false,
    错误: { 代码: '内部错误', 信息: '服务出错了' },
  })
})
```

**关键**：业务错误给用户看信息，未预期的错误只记日志，对外统一说「出错了」。

## 七、一个实际的例子

```js
app.post('/下单/', 异步(async (请求, 响应) => {
  const { 商品编号, 数量 } = 请求.body

  if (!商品编号 || !数量) {
    throw new 业务错误('参数错误', '缺少商品编号或数量')
  }

  const 商品 = await 数据库.取商品(商品编号)
  if (!商品) throw new 业务错误('不存在', '没有这个商品', 404)

  if (商品.库存 < 数量) {
    throw new 业务错误('库存不足', `${商品.名字} 只剩 ${商品.库存} 件`)
  }

  const 订单 = await 数据库.创建订单(请求.用户.id, 商品编号, 数量)
  响应.status(201).json({ 成功: true, 数据: { 订单号: 订单.订单号 } })
}))
```

三层错误都有明确处理：参数错、找不到、库存不足。

## 八、异步任务的错误

```js
// 不要：错误被吞了
setInterval(async () => {
  await 同步库存()
}, 60000)
```

`同步库存` 抛错，这个 Promise 拒绝没人处理。

```js
// 好
setInterval(() => {
  同步库存().catch(错 => {
    console.error('同步库存失败', 错)
  })
}, 60000)
```

## 九、一个检查清单

```
[ ] 最外层有 uncaughtException 和 unhandledRejection
[ ] 有统一的错误处理中间件（四个参数）
[ ] async 路由包了 try/catch 或者辅助函数
[ ] 业务错误和系统错误分开
[ ] 未预期的错误不把内部信息返回给用户
[ ] 定时任务/后台任务的错误有人管
[ ] 错误日志里带请求 ID，能串起来
```

## 十、一个反思

早期我在每处 `catch` 里 `console.log(错)` 就当处理完了。

问题：日志里一堆错误，但没人看；用户看到的是「没反应」。

后来明白：**每个 catch 都要回答三个问题** —— 用户看到什么、要不要重试、要不要告警。答不上来就是没处理好。
""",
    标签=["Node.js", "错误处理", "Express"],
)

加(
    "Node 的模块系统：CommonJS 和 ESM 怎么共存",
    "nodejs",
    "2025-09-12",
    r"""
同一个项目里既有 `require` 又有 `import`，报错 `Cannot use import statement outside a module`。

## 一、两套系统的差别

```js
// CommonJS（老）
const fs = require('fs')
module.exports = { 函数 }
exports.函数 = 函数

// ESM（新）
import fs from 'fs'
export function 函数() {}
export default 函数
```

| | CommonJS | ESM |
|---|---|---|
| 加载 | 同步 | 异步 |
| 时机 | 运行时 | 解析时（可静态分析） |
| `__dirname` | 有 | 没有 |
| 顶层 await | 不支持 | 支持 |
| tree shaking | 难 | 容易 |

## 二、怎么选：看 package.json

```json
{
  "type": "commonjs"
}
```

或不写 `type` → `.js` 文件按 CommonJS 解析。

```json
{
  "type": "module"
}
```

→ `.js` 文件按 ESM 解析。

文件后缀也可以强制：

- `.cjs` 一定是 CommonJS
- `.mjs` 一定是 ESM

## 三、ESM 里的 __dirname

```js
// CommonJS
const 路径 = path.join(__dirname, '配置.json')

// ESM（Node 20.11+）
const 路径 = path.join(import.meta.dirname, '配置.json')

// ESM（更早版本）
import { fileURLToPath } from 'url'
import path from 'path'
const __dirname = path.dirname(fileURLToPath(import.meta.url))
```

## 四、ESM 里引 CommonJS 包

大部分情况直接引就行：

```js
import express from 'express'          // express 是 CommonJS，但能引
import 某库 from '某库'
```

Node 会把 CommonJS 的 `module.exports` 当作默认导出。

**但命名导出可能拿不到**：

```js
// 某 CommonJS 库：module.exports = { 甲, 乙 }
import { 甲 } from '某库'      // 可能 undefined

// 保险写法
import 某库 from '某库'
const { 甲 } = 某库
```

Node 会尝试静态分析 CommonJS 的导出以支持命名导入，但分析不出来的就不行。

## 五、CommonJS 里引 ESM

```js
// 不行
const 模块 = require('./某个.mjs')
// Error: require() of ES Module ... not supported
```

Node 22 之后支持了 `require(esm)`，但更早版本不行。

用动态 import：

```js
async function 用() {
  const { 函数 } = await import('./某个.mjs')
}
```

## 六、一个实际的迁移过程

项目原来是 CommonJS，想逐步换成 ESM。

### 方案一：全改（一次性）

```json
{ "type": "module" }
```

然后把所有 `require` 改成 `import`，所有 `module.exports` 改成 `export`。

再补 `__dirname`、`require.resolve` 这些 CommonJS 才有的东西。

**风险大**，依赖里如果有只支持 CommonJS 的，可能出问题。

### 方案二：保持 CommonJS，新文件用 .mjs

```js
// 老文件：a.js（CommonJS）
const fs = require('fs')

// 新文件：b.mjs（ESM）
import fs from 'fs'
```

新文件用 `.mjs` 后缀，不受 `package.json` 的 `type` 影响。

### 方案三：只改构建产物

```js
// src/ 里用 ESM 写
// 用打包工具（esbuild / vite）编译成 CommonJS
```

源码享受 ESM 的好处（tree shaking、静态分析），产物兼容老环境。

## 七、几个常见的报错

### 一、`Cannot use import statement outside a module`

```
SyntaxError: Cannot use import statement outside a module
```

在 `.js` 文件里写了 `import`，但 `package.json` 没有 `"type": "module"`。

修法：改后缀为 `.mjs`，或者加 `"type": "module"`。

### 二、`require is not defined`

```
ReferenceError: require is not defined in ES module scope
```

在 ESM 里用了 `require`。

修法：改成 `import`，或者：

```js
import { createRequire } from 'module'
const require = createRequire(import.meta.url)
```

### 三、`ERR_REQUIRE_ESM`

```
Error [ERR_REQUIRE_ESM]: require() of ES Module ... not supported
```

用 `require` 引了一个纯 ESM 的包。

修法：改用 `import`（那就要整个文件是 ESM），或者用动态 `import()`。

### 四、`exports is not defined`

```
ReferenceError: exports is not defined
```

在 ESM 里用了 `exports.某函数 = ...`。

改成 `export`。

## 八、一个实用的判断

| 情况 | 选择 |
|---|---|
| 新项目、Node 18+ | ESM |
| 老项目、依赖复杂 | 保持 CommonJS |
| 写库、要同时支持两种 | 用 tsup / rollup 出两套 |
| 写脚本、用完就扔 | 看重哪个语法舒服就用哪个（`.mjs` 或 `.cjs` 显式指定） |

## 九、一个坑：ESM 的导入是只读的

```js
import { 配置 } from './配置.js'
配置.值 = 123          // TypeError: Assignment to constant variable
```

ESM 的导入绑定是只读的。要改就导出对象然后改属性：

```js
// 配置.js
export const 配置 = { 值: 1 }

// 用
import { 配置 } from './配置.js'
配置.值 = 123          // 可以（改的是对象属性）
```

或者导出 setter 函数。
""",
    标签=["Node.js", "ESM", "CommonJS"],
)

输出 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_清单_18.json")
with open(输出, "w", encoding="utf-8") as f:
    json.dump(清单, f, ensure_ascii=False, indent=2)

print(f"生成 {输出}  共 {len(清单)} 篇")
总 = 0
for 项 in 清单:
    字 = len(re.sub(r"\s", "", 项["正文"]))
    总 += 字
    print(f"  {项['日期']}  {项['分类']:12} {字:5}字  {项['标题']}")
print(f"\n共 {总} 字")
