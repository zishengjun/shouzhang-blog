# -*- coding: utf-8 -*-
"""第二十五批：补 Nginx / Docker / CI-CD / Git（各 6 篇）+ HTML-CSS / TypeScript / Python。"""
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


# ══════════════ Nginx（6 → 8）
加(
    "Nginx 的 upstream：负载均衡和健康检查",
    "nginx",
    "2025-05-30",
    r"""
一台机器跑不动了，加一台。Nginx 在中间分发。

## 一、最基本的配置

```nginx
upstream 商店 {
    server 127.0.0.1:8000;
    server 127.0.0.1:8001;
    server 127.0.0.1:8002;
}

server {
    location / {
        proxy_pass http://商店;
    }
}
```

默认**轮询**（round-robin）：依次分发。

## 二、四种分发策略

### 一、轮询（默认）

```nginx
upstream 商店 {
    server 127.0.0.1:8000;
    server 127.0.0.1:8001;
}
```

请求 1 → 8000，请求 2 → 8001，请求 3 → 8000 ...

**适合**：所有后端性能一样。

### 二、加权

```nginx
upstream 商店 {
    server 127.0.0.1:8000 weight=3;
    server 127.0.0.1:8001 weight=1;
}
```

8000 收到 3/4 的请求。

**适合**：机器配置不同（新机器给多点）。

### 三、ip_hash

```nginx
upstream 商店 {
    ip_hash;
    server 127.0.0.1:8000;
    server 127.0.0.1:8001;
}
```

同一个 IP 的请求总是打到同一台。

**适合**：会话存在本地（不用 Redis 共享）。

**缺点**：IP 分布不均时负载不平衡。用户在公司出口 IP 后面，全部到同一台。

### 四、least_conn

```nginx
upstream 商店 {
    least_conn;
    server 127.0.0.1:8000;
    server 127.0.0.1:8001;
}
```

发给「当前连接数最少」的那台。

**适合**：请求耗时差异大（有的 10ms，有的 2 秒）。

## 三、备用和下线

```nginx
upstream 商店 {
    server 127.0.0.1:8000;
    server 127.0.0.1:8001;
    server 127.0.0.1:8002 backup;        # 前面都挂了才用
    server 127.0.0.1:8003 down;          # 手动下线（保留配置）
}
```

`backup` 常用于「主备」——平时不用，主机全挂时接管。

`down` 用于「临时下线某台」（比如维护），改完 `nginx -s reload` 就生效。

## 四、失败重试

```nginx
upstream 商店 {
    server 127.0.0.1:8000 max_fails=3 fail_timeout=30s;
    server 127.0.0.1:8001 max_fails=3 fail_timeout=30s;
}
```

- `max_fails=3`：30 秒内失败 3 次就认为这台挂了
- `fail_timeout=30s`：标记为挂的时间，之后重新尝试

```nginx
location / {
    proxy_pass http://商店;
    proxy_next_upstream error timeout http_502 http_503;
    proxy_next_upstream_tries 2;        # 最多试 2 台
    proxy_next_upstream_timeout 10s;
}
```

`proxy_next_upstream` 决定「什么情况下换下一台」。

**注意**：`http_500` 不要加 —— 500 是应用自己的错误，换一台也是同样的错误，反而可能重复执行（比如重复下单）。

只换「连接失败、超时、502、503」这些基础设施问题。

## 五、健康检查

### 被动检查（开源版）

上面说的 `max_fails` 就是被动检查 —— 等真实请求失败了才标记。

### 主动检查（Nginx Plus / OpenResty）

```nginx
upstream 商店 {
    zone 商店 64k;
    server 127.0.0.1:8000;
    server 127.0.0.1:8001;
}

# 需要 nginx_upstream_check_module（第三方模块）
check interval=3000 rise=2 fall=3 timeout=1000 type=http;
check_http_send "GET /健康检查/ HTTP/1.0\r\n\r\n";
check_http_expect_alive http_2xx;
```

每 3 秒主动请求 `/健康检查/`，连续 2 次成功才上线，连续 3 次失败就下线。

开源 Nginx 没有内置主动检查，要编译第三方模块，或者用 OpenResty。

### 折中：用定时脚本改配置

```bash
#!/bin/bash
# 每 10 秒检查一次
for 端口 in 8000 8001 8002; do
    if ! curl -sf --max-time 2 "http://127.0.0.1:$端口/健康检查/" > /dev/null; then
        echo "端口 $端口 异常"
        # 标记 down（改配置文件 + reload）
    fi
done
```

麻烦但可行。

## 六、一个完整的配置

```nginx
upstream 商店 {
    least_conn;
    server 127.0.0.1:8000 max_fails=3 fail_timeout=30s weight=2;
    server 127.0.0.1:8001 max_fails=3 fail_timeout=30s;
    server 127.0.0.1:8002 backup;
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

        proxy_next_upstream error timeout http_502 http_503;
        proxy_next_upstream_tries 2;
    }
}
```

`keepalive 32` 很重要 —— 不加的话每次请求都新建 TCP 连接，开销大。

配合 `proxy_http_version 1.1` 和 `Connection ""` 才算配好。

## 七、几个坑

### 一、会话问题

用户登录后存在第一台的后端内存里，第二个请求打到第二台 —— 又不认登录了。

修法：

- 会话存 Redis（推荐）
- 用 `ip_hash`（有局限）
- Cookie 里存签名令牌（无状态）

### 二、上传文件

用户上传到第一台的 `上传/` 目录，第二个请求打到第二台 —— 图片 404。

修法：

- 上传目录共享（NFS 或对象存储）
- 或者上传单独走一个后端

### 三、`weight` 和 `least_conn` 一起用

```nginx
upstream 商店 {
    least_conn;
    server 127.0.0.1:8000 weight=3;
    server 127.0.0.1:8001 weight=1;
}
```

**能一起用，但效果不直观** —— 加权和最少连接同时考虑，实际行为难预测。选一个就好。

### 四、`backup` 不会自动接管

```nginx
server 127.0.0.1:8002 backup;
```

只在「所有非 backup 都不可用」时才启用。如果主服务器只是「响应慢」而没失败，backup 不会上。

## 八、压测验证

```bash
# 用 wrk 压测，看两台是否都有流量
wrk -t4 -c100 -d30s http://127.0.0.1/

# 后端日志里看请求分布
grep -c "GET /商品/" /var/log/商店/8000.log
grep -c "GET /商品/" /var/log/商店/8001.log
```

如果一台 9000 次一台 100 次，说明分发不均 —— 检查 `ip_hash` 或者连接数。

## 九、一个反思

最早我用 `ip_hash` 做负载均衡，因为「会话在本地，这样最省事」。

上线后发现：公司用户的出口 IP 相同，全部打到同一台 —— 另一台空闲。

改成会话存 Redis + 默认轮询，负载才真的分开了。

**负载均衡的前提是「后端无状态」。** 有状态的话，先解决状态共享，再谈均衡。
""",
    标签=["Nginx", "upstream", "负载均衡"],
)

加(
    "Nginx 的缓存：反向代理缓存配好能省一半请求",
    "nginx",
    "2025-06-05",
    r"""
后端渲染一次要 200ms。Nginx 缓存 60 秒，命中时直接返回。

## 一、基本配置

```nginx
# http 块里
proxy_cache_path /var/cache/nginx/商店
    levels=1:2
    keys_zone=商店缓存:10m
    max_size=1g
    inactive=60m
    use_temp_path=off;

server {
    location /商品/ {
        proxy_cache 商店缓存;
        proxy_cache_valid 200 60s;
        proxy_cache_key "$scheme$request_method$host$request_uri";

        proxy_pass http://127.0.0.1:8000;
        add_header X-缓存 $upstream_cache_status;
    }
}
```

## 二、参数含义

**`levels=1:2`**

缓存文件的目录层级。`1:2` 表示两级目录（第一级 1 个字符，第二级 2 个字符）。

一个缓存文件路径长这样：

```
/var/cache/nginx/商店/a/bc/a1b2c3d4...
```

分散到多级目录，避免「一个目录几万个文件」影响性能。

**`keys_zone=商店缓存:10m`**

共享内存的名字和大小。10MB 能存约 8 万个键。

**`max_size=1g`**

缓存文件的总大小上限，超了按 LRU 淘汰。

**`inactive=60m`**

60 分钟内没被访问的缓存自动删除（不管有没有过期）。

**`use_temp_path=off`**

临时文件直接写到缓存目录，避免跨文件系统移动（性能）。

## 三、`$upstream_cache_status` 的值

```
MISS      缓存没有，请求了后端
HIT       缓存命中
EXPIRED   缓存过期，请求了后端并更新
BYPASS     跳过缓存（proxy_cache_bypass 命中）
STALE      用了过期的缓存（proxy_cache_use_stale）
REVALIDATED  用后端 304 确认缓存有效
UPDATING   正在后台更新，先返回旧的
```

**加 `add_header X-缓存 $upstream_cache_status` 是调试的关键** —— 能看到到底命中没有。

```bash
curl -I http://商店.example.com/商品/
# X-缓存: HIT
```

## 四、只缓存 GET

```nginx
proxy_cache 商店缓存;
proxy_cache_methods GET HEAD;        # 默认就是 GET HEAD
```

POST 不缓存（有副作用）。

## 五、缓存键

```nginx
proxy_cache_key "$scheme$request_method$host$request_uri";
```

`$request_uri` 包含查询串，所以 `/商品/?页=1` 和 `/商品/?页=2` 是不同的键。

**如果不带查询串**（用 `$uri`），会串数据。

## 六、不缓存带登录的请求

```nginx
proxy_cache 商店缓存;

# 有 Cookie 就不缓存
proxy_cache_bypass $cookie_sessionid;
proxy_no_cache $cookie_sessionid;
```

- `proxy_cache_bypass`：条件为真时**不读**缓存
- `proxy_no_cache`：条件为真时**不写**缓存

两个都要，否则「读了别人的缓存」或者「把个人页面写进缓存」。

## 七、按状态码设过期

```nginx
proxy_cache_valid 200 302 60s;
proxy_cache_valid 404 1m;          # 404 也缓存（防穿透）
proxy_cache_valid any 1m;
```

**404 缓存 1 分钟**能挡掉「用不存在的 ID 刷接口」的攻击。

## 八、过期时用旧的（stale）

```nginx
proxy_cache_use_stale error timeout updating http_500 http_502 http_503 http_504;
proxy_cache_background_update on;
proxy_cache_lock on;
```

- `use_stale`：后端出错时返回过期缓存，而不是 502
- `background_update`：一个请求去更新缓存，其他先返回旧的
- `lock`：同一时间只有一个请求去后端重建缓存（其他等）

**这三个一起配，缓存过期瞬间不会有一堆请求同时打后端**（防击穿）。

## 九、主动清理

```nginx
# 用第三方模块 ngx_cache_purge
location ~ /purge(/.*) {
    allow 127.0.0.1;
    deny all;
    proxy_cache_purge 商店缓存 "$scheme$request_method$host$1";
}
```

```bash
curl -X PURGE http://127.0.0.1/purge/商品/
```

**需要编译 `ngx_cache_purge` 模块**，官方镜像没有。

替代方案：直接删缓存文件（麻烦），或者等它过期。

## 十、一个完整的实际配置

```nginx
proxy_cache_path /var/cache/nginx/商店
    levels=1:2
    keys_zone=商店缓存:20m
    max_size=2g
    inactive=2h
    use_temp_path=off;

server {
    location /商品/ {
        proxy_cache 商店缓存;
        proxy_cache_key "$scheme$request_method$host$request_uri";
        proxy_cache_valid 200 60s;
        proxy_cache_valid 404 30s;
        proxy_cache_bypass $cookie_sessionid $arg_不用缓存;
        proxy_no_cache $cookie_sessionid $arg_不用缓存;
        proxy_cache_use_stale error timeout updating http_500 http_502 http_503;
        proxy_cache_background_update on;
        proxy_cache_lock on;

        add_header X-缓存 $upstream_cache_status;

        proxy_pass http://127.0.0.1:8000;
    }

    # 后台接口不缓存
    location /接口/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_no_cache 1;
        proxy_cache_bypass 1;
    }
}
```

## 十一、效果对比

商品列表页，后端渲染 200ms：

| | 请求数 | 平均耗时 | 后端压力 |
|---|---|---|---|
| 不缓存 | 1000 | 200ms | 1000 次 |
| 缓存 60 秒（命中率 92%） | 1000 | 18ms | 80 次 |

## 十二、几个坑

### 一、忘了 `use_temp_path=off`

```nginx
proxy_cache_path ... use_temp_path=on;      # 默认
```

临时文件写在 `/var/lib/nginx/tmp`，缓存文件在 `/var/cache/nginx` —— 不同文件系统时要做一次拷贝。

`off` 能省这次拷贝。

### 二、`$request_uri` 里的参数顺序

```
/商品/?页=1&分类=生鲜
/商品/?分类=生鲜&页=1
```

两个不同的缓存键，内容一样。缓存命中率降低。

Nginx 不做参数归一化。要自己做的话得用 Lua。

### 三、清缓存后磁盘没释放

删了缓存文件，磁盘没变小 —— 因为还有进程持有文件句柄。重启 Nginx 或者等它关闭句柄。

### 四、缓存和 `Set-Cookie`

后端的响应带 `Set-Cookie` 时，Nginx 默认不缓存（这是对的，防止会话串）。

如果确认可缓存，要：

```nginx
proxy_ignore_headers Set-Cookie;
proxy_hide_header Set-Cookie;
```

**风险很高，除非确定这个 Cookie 对所有人一样。**

## 十三、什么时候不该用 Nginx 缓存

- 内容随时变（订单列表、实时库存）
- 每个用户不同（个人中心）
- 应用层已经缓存了（Redis）

Nginx 缓存适合「公开的、可缓存的、后端渲染成本高的」页面。
""",
    标签=["Nginx", "缓存", "性能"],
)

# ══════════════ Docker（6 → 8）
加(
    "Docker 的日志和监控",
    "docker",
    "2025-11-08",
    r"""
容器里 `print` 的东西去哪了？磁盘会不会被日志吃满？

## 一、默认行为

```dockerfile
CMD ["gunicorn", "站点.wsgi:application", "--access-logfile", "-"]
```

`-` 表示输出到 stdout。Docker 会把它收集到 JSON 文件：

```
/var/lib/docker/containers/<容器ID>/<容器ID>-json.log
```

```bash
docker logs 容器名                    # 全部
docker logs -f 容器名                 # 实时
docker logs --tail 100 容器名          # 最近 100 行
docker logs --since 10m 容器名         # 最近 10 分钟
```

## 二、日志会吃满磁盘

```bash
du -sh /var/lib/docker/containers/*/*-json.log | sort -h | tail -3
```

```
2.1G  .../a1b2c3d4-json.log
```

**默认没有大小限制。** 一个打印频繁的服务能一天写几个 GB。

修法一，全局限制：

```json
// /etc/docker/daemon.json
{
  "log-driver": "json-file",
  "log-opts": {
    "max-size": "50m",
    "max-file": "3"
  }
}
```

```bash
sudo systemctl restart docker
```

**只对新创建的容器生效** —— 已有容器要重建。

修法二，compose 里单独配：

```yaml
services:
  web:
    logging:
      driver: "json-file"
      options:
        max-size: "50m"
        max-file: "3"
```

这样每个容器最多 150MB（50×3）。

## 三、换日志驱动

```yaml
logging:
  driver: "syslog"
  options:
    syslog-address: "udp://127.0.0.1:514"
```

| 驱动 | 特点 |
|---|---|
| `json-file` | 默认，写本地文件 |
| `local` | 更省空间（压缩），但不支持 `docker logs` 之外的工具 |
| `syslog` | 发到 syslog |
| `journald` | 发到 systemd journal |
| `fluentd` / `awslogs` / `gcplogs` | 发到日志服务 |
| `none` | 不收集 |

生产环境用 `journald` 或日志服务，能配合 systemd 的日志管理。

## 四、看容器的资源占用

```bash
docker stats
```

```
CONTAINER   CPU %   MEM USAGE / LIMIT   MEM %   NET I/O
商店-web    12.5%   320MiB / 1.9GiB     16.4%   1.2MB / 3.4MB
商店-mysql   3.2%   480MiB / 1.9GiB     24.6%   800kB / 2.1MB
```

```bash
docker stats --no-stream        # 输出一次就退出
docker stats --format "table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}" 商店-web
```

## 五、限制资源

```yaml
services:
  web:
    deploy:
      resources:
        limits:
          cpus: '1.5'
          memory: 512M
        reservations:
          memory: 256M
```

超过 `memory` 限制 → 容器被 OOM kill：

```bash
docker inspect 商店-web | grep -i oom
```

```
"OOMKilled": true
```

**2G 内存的服务器上，给 MySQL 分 512M、web 分 512M、Redis 分 256M，留点给系统。**

## 六、健康检查

```dockerfile
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/健康检查/')"
```

```yaml
healthcheck:
  test: ["CMD", "curl", "-f", "http://127.0.0.1:8000/健康检查/"]
  interval: 30s
  timeout: 5s
  retries: 3
  start_period: 20s
```

- `start_period`：启动期间不算失败（应用启动要几秒）
- `retries`：连续失败几次才标记为 unhealthy

```bash
docker ps
# STATUS: Up 5 minutes (healthy) / (unhealthy)
```

## 七、一个监控脚本

```bash
#!/bin/bash
set -euo pipefail

告警=0

# 1. 容器状态
for 服务 in web mysql redis; do
    状态=$(docker inspect --format='{{.State.Status}}' "商店-$服务" 2>/dev/null || echo "缺失")
    if [ "$状态" != "running" ]; then
        echo "⚠️ $服务 状态异常：$状态"
        告警=1
    fi
done

# 2. 健康检查
for 服务 in web mysql redis; do
    健康=$(docker inspect --format='{{.State.Health.Status}}' "商店-$服务" 2>/dev/null || echo "无")
    if [ "$健康" = "unhealthy" ]; then
        echo "⚠️ $服务 不健康"
        告警=1
    fi
done

# 3. 重启次数
for 服务 in web mysql redis; do
    次数=$(docker inspect --format='{{.RestartCount}}' "商店-$服务" 2>/dev/null || echo 0)
    if [ "$次数" -gt 3 ]; then
        echo "⚠️ $服务 重启了 $次数 次"
        告警=1
    fi
done

# 4. 磁盘
磁盘用=$(df -h / | tail -1 | awk '{print $5}' | tr -d '%')
if [ "$磁盘用" -gt 85 ]; then
    echo "⚠️ 磁盘用了 $磁盘用%"
    告警=1
fi

# 5. 日志大小
日志总=$(du -sc /var/lib/docker/containers/*/*-json.log 2>/dev/null | tail -1 | awk '{print $1}')
if [ "${日志总:-0}" -gt 2097152 ]; then      # 2GB
    echo "⚠️ 日志总量 $((日志总 / 1024 / 1024))MB"
    告警=1
fi

if [ "$告警" -eq 0 ]; then
    echo "✅ 全部正常"
fi

exit $告警
```

放进 crontab 每 10 分钟跑一次，有告警就发通知。

## 八、几个坑

### 一、`docker logs` 看不到东西

```dockerfile
CMD ["gunicorn", "站点.wsgi:application", "--log-file", "/var/log/商店.log"]
```

日志写文件了，`docker logs` 什么都没有。

**应该输出到 stdout**：

```dockerfile
CMD ["gunicorn", "站点.wsgi:application", "--access-logfile", "-", "--error-logfile", "-"]
```

Python 还要注意缓冲：

```dockerfile
ENV PYTHONUNBUFFERED=1
```

不设的话 `print` 的内容会攒着不输出。

### 二、日志时间戳是 UTC

```bash
docker logs --timestamps 容器名
# 2025-11-08T02:30:00.123456789Z ...
```

`Z` 表示 UTC。要看本地时间：

```bash
docker logs -t 容器名 | sed 's/Z$/ +0000/' | while read 行; do
    echo "$行"
done
# 或者直接用 TZ
TZ=Asia/Shanghai docker logs -t 容器名
```

### 三、`docker stats` 的 CPU% 可能超过 100%

多核容器：4 核全满显示 400%。这是正常的（相当于「用了 4 个核」）。

## 九、一个反思

最早我不限制日志，觉得「磁盘 40G 够用」。

一个打印频繁的服务写了一个月，日志 38G，数据库写不进去了 —— 才发现。

**默认没有上限的东西都要显式设上限。** 日志、缓存、连接池、队列长度。
""",
    标签=["Docker", "日志", "监控"],
)

加(
    "Docker 镜像里跑数据库：能做但不推荐",
    "docker",
    "2025-11-15",
    r"""
用 `docker run mysql` 跑数据库很方便，但生产环境要谨慎。

## 一、为什么方便

```bash
docker run -d --name mysql \
  -e MYSQL_ROOT_PASSWORD=密码 \
  -e MYSQL_DATABASE=商店 \
  -p 3306:3306 \
  -v 数据库数据:/var/lib/mysql \
  mysql:8.0
```

一条命令，不用装 MySQL、不用配 my.cnf、不用管 systemd。

开发环境这样完全够。

## 二、生产环境的顾虑

### 一、性能损失

容器共享宿主机的内核，网络和文件系统经过一层抽象。

实测（同一台机器）：

| | 裸机 | 容器 |
|---|---|---|
| 简单查询 QPS | 12000 | 11800 |
| 写 QPS | 3200 | 3100 |
| 顺序读 | 850MB/s | 820MB/s |

**差 2-5%**，对多数项目可忽略。但高并发场景能感觉到。

### 二、数据在卷里，备份要额外做

```yaml
volumes:
  - 数据库数据:/var/lib/mysql
```

`docker compose down -v` 一敲，数据全没。

**备份必须单独做**（前面写过用 mysqldump）。

### 三、升级要小心

```bash
docker pull mysql:8.0
docker compose up -d mysql
```

MySQL 的**大版本升级不能直接换镜像** —— 数据文件格式不兼容。

```bash
# 8.0 → 8.4 需要先 dump 再恢复，或者用 mysqlsh 的升级工具
```

小版本（8.0.35 → 8.0.36）可以。

### 四、`my.cnf` 要挂进去

```yaml
volumes:
  - ./mysql.cnf:/etc/mysql/conf.d/自定义.cnf:ro
```

不挂的话，默认配置不适合生产（`innodb_buffer_pool_size` 只有 128M）。

```ini
[mysqld]
innodb_buffer_pool_size = 512M
max_connections = 200
character-set-server = utf8mb4
collation-server = utf8mb4_unicode_ci
slow_query_log = 1
long_query_time = 0.5
```

### 五、容器重建会丢配置

```bash
docker compose down
docker compose up -d
```

`my.cnf` 挂载的会保留（在宿主机上），但容器内的其他改动（比如手动建的库）如果不落卷就没了。

## 三、一个合适的配置

```yaml
services:
  mysql:
    image: mysql:8.0
    restart: always
    command:
      - --innodb-buffer-pool-size=512M
      - --max-connections=200
      - --character-set-server=utf8mb4
      - --collation-server=utf8mb4_unicode_ci
      - --slow-query-log=1
      - --long-query-time=0.5
    environment:
      MYSQL_ROOT_PASSWORD: ${MYSQL_ROOT_PASSWORD}
      MYSQL_DATABASE: 商店
      MYSQL_USER: 商店
      MYSQL_PASSWORD: ${MYSQL_PASSWORD}
      TZ: Asia/Shanghai
    volumes:
      - 数据库数据:/var/lib/mysql
      - ./备份:/备份
    healthcheck:
      test: ["CMD", "mysqladmin", "ping", "-h", "localhost", "-p${MYSQL_ROOT_PASSWORD}"]
      interval: 10s
      timeout: 5s
      retries: 10
      start_period: 30s
    ports:
      - "127.0.0.1:3306:3306"        # 只绑本地
    deploy:
      resources:
        limits:
          memory: 1G

volumes:
  数据库数据:
```

关键几点：

- `--innodb-buffer-pool-size=512M` —— 默认 128M 太小
- `ports: 127.0.0.1:3306:3306` —— 不暴露到公网
- `healthcheck` —— 让 web 等它真的就绪
- `resources.limits.memory` —— 防止它把整机内存吃光

## 四、备份

```bash
#!/bin/bash
set -euo pipefail

备份目录=/var/backups/商店
日期=$(date +%F)
mkdir -p "$备份目录"

docker compose exec -T mysql mysqldump \
  -u root -p"$MYSQL_ROOT_PASSWORD" \
  --single-transaction --quick \
  --default-character-set=utf8mb4 \
  商店 | gzip > "$备份目录/数据库-$日期.sql.gz"

# 检查
大小=$(stat -c%s "$备份目录/数据库-$日期.sql.gz")
[ "$大小" -lt 1024 ] && { echo "备份太小" >&2; exit 1; }

find "$备份目录" -name '数据库-*.sql.gz' -mtime +14 -delete
echo "备份完成 $((大小 / 1024))KB"
```

`exec -T` 的 `-T` 很重要 —— 不分配 TTY，输出能重定向。

## 五、什么时候不该用容器跑数据库

| 情况 | 用 |
|---|---|
| 个人项目、小流量 | 容器可以 |
| 数据量 > 10GB | 裸机 / 云数据库 |
| 要求高可用（主从） | 云数据库 |
| 有专门的 DBA | 裸机 |
| 需要严格备份策略 | 云数据库（自动备份） |

**云数据库**（RDS、云 MySQL）的价值不只是「省事」—— 自动备份、故障切换、监控、慢查询分析，自己搭要花很多时间。

## 六、一个折中：容器跑应用，数据库用云

```yaml
services:
  web:
    build: .
    environment:
      DATABASE_HOST: ${数据库地址}      # 云数据库的内网地址
      DATABASE_PASSWORD: ${数据库密码}
```

好处：

- 应用部署还是「一条命令」
- 数据库有托管的备份和监控

代价是「多一个外部依赖」，但对生产环境是值得的。

## 七、一个反思

早期我把所有东西都塞进 Docker Compose（web + mysql + redis + nginx），觉得「一键部署」很爽。

用了半年后觉得：

- 升级 MySQL 大版本很麻烦（要 dump + 恢复，停机时间长）
- 备份要自己写脚本
- 磁盘满了要手动处理

后来把数据库换成了云上的，Compose 里只剩应用 —— 运维负担小了很多。

**容器化解决的是「应用部署」，不解决「数据管理」。** 后者需要单独的方案。
""",
    标签=["Docker", "MySQL", "实践"],
)

输出 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_清单_25.json")
with open(输出, "w", encoding="utf-8") as f:
    json.dump(清单, f, ensure_ascii=False, indent=2)

print(f"生成 {输出}  共 {len(清单)} 篇")
总 = 0
for 项 in 清单:
    字 = len(re.sub(r"\s", "", 项["正文"]))
    总 += 字
    print(f"  {项['日期']}  {项['分类']:12} {字:5}字  {项['标题']}")
print(f"\n共 {总} 字")
