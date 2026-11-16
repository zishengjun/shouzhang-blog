# -*- coding: utf-8 -*-
"""第三十一批：补 Nginx / Redis-Celery / CI-CD / Git（各 8-9 篇）。"""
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


# ══════════════ Nginx（8 → 10）
加(
    "Nginx 重写和跳转：一张规则表",
    "nginx",
    "2025-06-12",
    r"""
改域名、加 www、规范化 URL —— 都靠 `rewrite` 和 `return`。

## 一、`return` 比 `rewrite` 优先

```nginx
server {
    listen 80;
    server_name 旧域名.com;
    return 301 https://新域名.com$request_uri;
}
```

`return` 在 rewrite 阶段执行，性能最好，**能用 `return` 就别用 `rewrite`**。

## 二、常见跳转

### 一、HTTP → HTTPS

```nginx
server {
    listen 80;
    server_name 商店.example.com;
    return 301 https://$host$request_uri;
}
```

### 二、加 www

```nginx
server {
    listen 443 ssl;
    server_name example.com;
    return 301 https://www.example.com$request_uri;
}

server {
    listen 443 ssl;
    server_name www.example.com;
    # 正常配置
}
```

### 三、去 www

```nginx
server {
    listen 443 ssl;
    server_name www.example.com;
    return 301 https://example.com$request_uri;
}
```

### 四、旧域名整体迁移

```nginx
server {
    listen 443 ssl;
    server_name 旧域名.com www.旧域名.com;
    return 301 https://新域名.com$request_uri;
}
```

`$request_uri` 包含路径和查询串，所以 `/商品/?页=2` 会跳到 `https://新域名.com/商品/?页=2`。

## 三、路径重写

```nginx
location /旧路径/ {
    rewrite ^/旧路径/(.*)$ /新路径/$1 permanent;
}
```

`permanent` = 301（永久），`redirect` = 302（临时）。

**301 会被浏览器缓存** —— 调试时用 302，确认后再改 301。

## 四、去掉末尾斜杠

```nginx
# 有斜杠的去掉
rewrite ^/(.*)/$ /$1 permanent;

# 或者反过来：没斜杠的加上
rewrite ^([^.]*[^/])$ $1/ permanent;
```

第二个的正则要排除「有扩展名的」（`图.png` 不该变成 `图.png/`）。

## 五、`rewrite` 的 `last` 和 `break`

```nginx
# last：重写后重新匹配 location
location /接口/ {
    rewrite ^/接口/(.*)$ /$1 last;
}

# break：重写后在当前 location 继续
location /接口/ {
    rewrite ^/接口/(.*)$ /$1 break;
    proxy_pass http://127.0.0.1:8000;
}
```

`last` 可能导致循环重定向：

```
rewrite or internal redirection cycle while processing "/接口/接口/接口/..."
```

Nginx 最多 10 次内部重定向，超了报 500。

**用 `break` 更安全**（当你能确定不想到别的 location）。

## 六、子路径部署

项目部署在 `/商店/` 下：

```nginx
location /商店/ {
    proxy_pass http://127.0.0.1:8000/;      # 末尾斜杠：剥掉 /商店
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;
}
```

后端收到的路径是 `/商品/`（没有 `/商店`）。

但后端生成的链接（比如静态文件地址）会是 `/静态/xxx.css` —— 少了前缀。

修法：后端要配前缀。

```python
# Django
FORCE_SCRIPT_NAME = '/商店'
STATIC_URL = '/商店/静态/'
```

FastAPI：

```python
app = FastAPI(root_path='/商店')
```

这样模板里的 `{% url %}` 和 `{% static %}` 会带上前缀。

## 七、查询串的处理

```nginx
rewrite ^/商品$ /商品/ permanent;
```

**默认会丢掉查询串。** 要保留：

```nginx
rewrite ^/商品$ /商品/ permanent;
# 会自动保留（rewrite 默认带原查询串）

# 如果要丢掉
rewrite ^/商品$ /商品/? permanent;
```

末尾加 `?` 表示「不要查询串」。

## 八、一个完整的配置

```nginx
# 旧域名全部跳到新域名
server {
    listen 80;
    listen 443 ssl;
    server_name 旧域名.com www.旧域名.com;
    ssl_certificate     /etc/ssl/旧域名/fullchain.pem;
    ssl_certificate_key /etc/ssl/旧域名/privkey.pem;
    return 301 https://新域名.com$request_uri;
}

# 强制 HTTPS
server {
    listen 80;
    server_name 新域名.com;
    return 301 https://$host$request_uri;
}

# 主站
server {
    listen 443 ssl;
    http2 on;
    server_name 新域名.com;

    ssl_certificate     /etc/ssl/新域名/fullchain.pem;
    ssl_certificate_key /etc/ssl/新域名/privkey.pem;

    add_header Strict-Transport-Security "max-age=31536000" always;

    # 旧的接口路径
    location /api/ {
        rewrite ^/api/(.*)$ /接口/$1 break;
        proxy_pass http://127.0.0.1:8000;
    }

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

## 九、几个坑

### 一、`return` 在 `location` 里不走后续阶段

```nginx
location /旧/ {
    return 301 /新/;
}
```

`return` 直接结束处理，后面的 `proxy_pass`、`try_files` 都不执行。

### 二、`rewrite` 的匹配是「URI 不含查询串」

```nginx
rewrite ^/商品\?页=2$ /商品/永久;      # 不工作
```

`rewrite` 只匹配 URI 部分，查询串要用 `if` 或者 `$arg_`：

```nginx
if ($arg_页 = "2") {
    return 301 /商品/;
}
```

### 三、`if` 里的 `rewrite` 有陷阱

```nginx
# 可能不按预期工作
if ($host = "旧域名.com") {
    rewrite ^ https://新域名.com$request_uri permanent;
}
```

`if` 在 Nginx 里是「rewrite 模块的一部分」，行为和预期常不一致（社区说法「If is Evil」）。

**用 `server_name` + `return` 更可靠。**

### 四、301 缓存了改不回来

```nginx
return 301 /新地址;
```

用户访问后浏览器记住了。改回 302 之后，已经访问过的用户还是被跳到旧目标（直到清缓存）。

**调试期用 302。**

## 十、验证

```bash
# 看状态码和 Location
curl -I http://商店.example.com/商品/
# HTTP/1.1 301 Moved Permanently
# Location: https://商店.example.com/商品/

# 跟随跳转看最终结果
curl -IL http://商店.example.com/商品/
```

## 十一、一个反思

最早我把所有跳转都写成 `rewrite ... permanent`。

后来发现 `return 301` 更简单直接 —— 不需要写正则，而且性能更好（`rewrite` 要编译正则）。

**能用 `return` 就不用 `rewrite`。** 只有「按模式改路径」时才用 `rewrite`。
""",
    标签=["Nginx", "rewrite", "跳转"],
)

加(
    "Nginx 的 location 匹配规则",
    "nginx",
    "2025-06-20",
    r"""
`location /接口/` 和 `location ~ \.js$` 谁优先？配错了会拦到不该拦的。

## 一、五种匹配

```nginx
location = /健康检查 { }        # 1. 精确
location ^~ /静态/ { }          # 2. 前缀优先（不再看正则）
location ~ \.php$ { }           # 3. 正则（区分大小写）
location ~* \.js$ { }           # 4. 正则（不区分大小写）
location /接口/ { }             # 5. 普通前缀
```

**优先级顺序**：

```
1. =  精确匹配    （命中就结束）
2. ^~ 前缀匹配    （命中就不再检查正则）
3. ~ / ~* 正则    （按配置顺序，第一个命中就结束）
4. 普通前缀        （最长匹配优先）
```

## 二、`=`：精确

```nginx
location = /健康检查 {
    return 200 'ok';
}
```

只匹配 `/健康检查`，不匹配 `/健康检查/` 或 `/健康检查?x=1`（查询串不算）。

**用于高频的固定路径** —— 精确匹配最快。

## 三、`^~`：前缀优先

```nginx
location ^~ /静态/ {
    alias /var/www/商店/静态/;
}
```

匹配 `/静态/...` 且**不再检查正则**。

**为什么需要它**：

```nginx
location ^~ /静态/ { ... }
location ~ \.js$ { ... }        # 如果没有 ^~
```

`/静态/脚本.js` 会被正则 `.js$` 抢走。加了 `^~` 就优先匹配 `/静态/`。

## 四、`~` 和 `~*`：正则

```nginx
location ~ \.php$ { }           # 区分大小写
location ~* \.(jpg|png|gif)$ { }   # 不区分
```

**按配置顺序匹配，第一个命中就结束。**

```nginx
location ~ \.js$ { return 200 'JS'; }
location ~ \.min\.js$ { return 200 'MIN'; }
```

`/a.min.js` 匹配第一个（`.js$`），返回 `JS` —— 第二个永远不生效。

**具体的正则要放前面。**

## 五、普通前缀：最长匹配

```nginx
location /接口/ { }
location /接口/特殊/ { }
```

`/接口/特殊/abc` 匹配第二个（更长）。

**注意**：如果命中的是普通前缀，Nginx 还会再检查一遍正则 —— 正则命中就覆盖了。

```nginx
location /接口/ { return 200 '前缀'; }
location ~ /接口/特殊 { return 200 '正则'; }
```

`/接口/特殊/abc` → 前缀匹配到 `/接口/`，然后检查正则，`~/接口/特殊` 命中 → 返回「正则」。

## 六、一个实际的配置

```nginx
server {
    # 1. 健康检查：精确，不加日志
    location = /健康检查 {
        access_log off;
        return 200 'ok';
    }

    # 2. 静态文件：^~ 优先，不进正则
    location ^~ /静态/ {
        alias /var/www/商店/静态收集/;
        expires 30d;
        add_header Cache-Control "public";
    }

    # 3. 上传的文件：^~
    location ^~ /上传/ {
        alias /var/www/商店/上传/;
        expires 7d;
    }

    # 4. 带 hash 的构建产物：长期缓存
    location ~* \.(js|css|woff2)$ {
        root /var/www/商店/前端/dist;
        expires 1y;
        add_header Cache-Control "public, immutable";
    }

    # 5. 后端接口
    location /接口/ {
        proxy_pass http://127.0.0.1:8000/;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    # 6. 兜底
    location / {
        try_files $uri $uri/ /index.html;
    }
}
```

请求 `/静态/样式/主.js` → 命中 `^~ /静态/`（不会跑到正则）。

请求 `/dist/index-a1b2c3.js` → 前缀 `/` 匹配，然后正则 `.js$` 命中，长期缓存。

## 七、几个坑

### 一、忘了 `^~` 导致静态文件被正则抢走

```nginx
location /静态/ { alias ...; }
location ~ \.css$ { expires 1y; }
```

`/静态/样式.css` 跑到正则那边去了 —— 正则里没有 `alias`，会去 `root` 下找，404。

### 二、`~` 匹配到 API

```nginx
location ~ \.json$ { }
```

`/接口/数据.json` 被它拦走，不走 `proxy_pass`。

加个排除：

```nginx
location ~ ^/(?!接口/).*\.json$ { }
```

或者调整顺序（让 `location /接口/` 用 `^~`）。

### 三、`location /` 里的 `try_files`

```nginx
location / {
    try_files $uri $uri/ /index.html;
}
```

`$uri/` 是「试试当目录」。如果有个同名目录，会尝试找里面的 `index.html`（依赖 `index` 指令）。

前端路由（history 模式）必须这样配，否则刷新 404。

### 四、`alias` 和 `root` 混用

```nginx
location /静态/ {
    alias /var/www/静态/;      # /静态/a.css → /var/www/静态/a.css
}

location /上传/ {
    root /var/www;             # /上传/a.png → /var/www/上传/a.png
}
```

`alias` 替换掉 location 那段，`root` 拼在后面。

**`alias` 的路径末尾斜杠要对齐** —— `/静态/` 配 `/var/www/静态/`，不能配 `/var/www/静态`。

## 八、调试方法

```bash
# 看请求实际匹配到哪个 location
# 在配置里临时加 header
location /接口/ {
    add_header X-Location 「接口」;
    ...
}
```

```bash
curl -I http://127.0.0.1/接口/商品/
# X-Location: 接口
```

或者看 `error.log`（配 `error_log ... debug;` 太吵，不推荐生产用）。

## 九、一个反思

最早我把 `location` 当成「按顺序从上往下匹配」，写出来的配置经常不生效。

理解了「精确 → ^~ → 正则 → 最长前缀」这个顺序之后，配置就清楚了：**想让某个路径优先，就用 `=` 或 `^~`。**
""",
    标签=["Nginx", "location", "匹配"],
)

# ══════════════ Redis / Celery（8 → 10）
加(
    "Redis 的 Lua 脚本：原子操作",
    "redis-celery",
    "2025-10-22",
    r"""
`GET` 之后 `SET` 是两次操作，中间可能被别的请求插入。Lua 脚本能保证原子。

## 一、为什么需要

```python
# 危险：并发下会超卖
库存 = 池.get('库存:商品1')      # 10
if int(库存) >= 1:
    池.set('库存:商品1', int(库存) - 1)   # 9
```

两个请求同时读到 10，都判断「够」，都设成 9 —— 实际卖了 2 件但只减了 1。

用 `DECR` 能解决这个具体场景：

```python
剩余 = 池.decr('库存:商品1')
if 剩余 < 0:
    池.incr('库存:商品1')      # 回滚
    raise 库存不足
```

但如果逻辑更复杂（要判断、要写多个键），就需要 Lua。

## 二、Lua 脚本

```python
脚本 = "\n".join([
    'local 库存 = tonumber(redis.call(\'get\', KEYS[1]))',
    'if 库存 == nil then',
    '    return -1',
    'end',
    'local 要扣 = tonumber(ARGV[1])',
    'if 库存 < 要扣 then',
    '    return 0',
    'end',
    'redis.call(\'decrby\', KEYS[1], 要扣)',
    'redis.call(\'incrby\', KEYS[2], 要扣)      # 同时记销量',
    'return 1',
])

结果 = 池.eval(脚本, 2, '库存:商品1', '销量:商品1', 2)
# 2 = KEYS 的数量
# -1 = 不存在，0 = 库存不足，1 = 成功
```

**整个脚本在 Redis 里原子执行** —— 期间不会插入其他命令。

## 三、`KEYS` 和 `ARGV`

```
EVAL 脚本 KEYS数量 key1 key2 ... argv1 argv2 ...
```

- `KEYS[n]`：Lua 里访问键（要参与集群的分片计算）
- `ARGV[n]`：普通参数

**键必须通过 `KEYS` 传**，不能拼在脚本字符串里 —— Redis Cluster 需要根据键决定分片。

```python
# 错：键拼进脚本
池.eval(f"return redis.call('get', '{键}')", 0)

# 对
池.eval("return redis.call('get', KEYS[1])", 1, 键)
```

## 四、注册脚本（省传输）

```python
脚本哈希 = 池.script_load(脚本)

# 之后用 evalsha
结果 = 池.evalsha(脚本哈希, 2, '库存:商品1', '销量:商品1', 2)
```

脚本内容只传一次（第一次 `script_load`），之后只传 40 字节的哈希。

脚本被 Redis 缓存后重启会丢（除非用 `SCRIPT FLUSH` 之外的方式），要处理 `NOSCRIPT` 错误：

```python
try:
    结果 = 池.evalsha(哈希, ...)
except redis.exceptions.ResponseError as 错:
    if 'NOSCRIPT' in str(错):
        哈希 = 池.script_load(脚本)
        结果 = 池.evalsha(哈希, ...)
    else:
        raise
```

## 五、几个实用的脚本

### 一、分布式锁的释放

```lua
-- 只有值匹配才删（防止删掉别人的锁）
if redis.call('get', KEYS[1]) == ARGV[1] then
    return redis.call('del', KEYS[1])
else
    return 0
end
```

```python
池.eval(脚本, 1, f'锁:{键}', 我的令牌)
```

### 二、限流

```lua
local 键 = KEYS[1]
local 上限 = tonumber(ARGV[1])
local 窗口 = tonumber(ARGV[2])

local 次数 = redis.call('incr', 键)
if 次数 == 1 then
    redis.call('expire', 键, 窗口)
end

if 次数 > 上限 then
    return 0
end
return 次数
```

```python
还能做吗 = 池.eval(脚本, 1, f'限流:{ip}', 60, 60)
if not 还能做吗:
    raise 限流
```

`INCR` 和 `EXPIRE` 在同一个脚本里 —— 不会出现「设了计数但没设过期」。

### 三、批量取且带默认值

```lua
local 结果 = {}
for i, 键 in ipairs(KEYS) do
    local 值 = redis.call('get', 键)
    if 值 then
        结果[i] = 值
    else
        结果[i] = ARGV[1]
    end
end
return 结果
```

## 六、一个实际的例子：秒杀

```python
秒杀脚本 = "\n".join([
    'local 库存键 = KEYS[1]',
    'local 用户键 = KEYS[2]',
    'local 用户id = ARGV[1]',
    '',
    '-- 已经买过？',
    'if redis.call(\'sismember\', 用户键, 用户id) == 1 then',
    '    return -2',
    'end',
    '',
    'local 库存 = tonumber(redis.call(\'get\', 库存键))',
    'if 库存 == nil or 库存 <= 0 then',
    '    return -1',
    'end',
    '',
    'redis.call(\'decr\', 库存键)',
    'redis.call(\'sadd\', 用户键, 用户id)',
    'return 库存 - 1',
])

结果 = 池.eval(
    秒杀脚本, 2,
    f'秒杀:商品{编号}:库存',
    f'秒杀:商品{编号}:已购',
    str(用户id),
)

if 结果 == -2:
    return 失败('你已经买过了', '重复', 409)
if 结果 == -1:
    return 失败('卖完了', '库存不足', 409)
return 成功({'剩余': 结果})
```

**「查重、判断库存、扣减、记录」四步在 Redis 里原子完成** —— 不会超卖也不会重复。

后续再用 Celery 异步写订单到数据库。

## 七、几个坑

### 一、脚本要快

```lua
-- 危险：循环一百万次
for i = 1, 1000000 do
    redis.call('get', '键' .. i)
end
```

**Redis 是单线程的** —— 脚本执行期间所有其他命令都等着。

脚本应该「几十条命令以内、几毫秒完成」。

```conf
# redis.conf 里配超时（默认 5 秒）
lua-time-limit 5000
```

超时后 Redis 会开始拒绝其他命令并返回 `BUSY`，但脚本还在跑（除非 `SCRIPT KILL`）。

### 二、脚本里的键必须在同一个分片

Redis Cluster 下，脚本涉及的所有键要在同一个 slot：

```python
# 用 hash tag 强制同槽
{f'商品{编号}'}:库存
{f'商品{编号}'}:已购
```

`{}` 里的内容参与槽计算 —— 相同的 hash tag 落到同一个槽。

### 三、不要用 `KEYS *`

```lua
-- 千万不要
local 键们 = redis.call('keys', '*')
```

`KEYS` 是 O(n) 且阻塞。用 `SCAN`（但 `SCAN` 在脚本里要小心，因为脚本要原子）。

### 四、错误处理

```lua
local 值 = redis.call('get', KEYS[1])
-- 如果 get 失败（类型不对），整个脚本会报错
```

`redis.call` 出错会中断脚本并返回错误；`redis.pcall` 把错误包成返回值。

## 八、什么时候用 Lua

| 场景 | 用 Lua？ |
|---|---|
| 简单的 `INCR` / `DECR` | 不用，命令本身原子 |
| 单一键的条件更新 | 可以用 `SET NX` 或 `WATCH` |
| 多键的一致性操作 | 是 |
| 复杂判断（库存 + 去重 + 扣减） | 是 |
| 需要循环批量操作 | 慎用（阻塞） |

## 九、一个反思

最早我用「`GET` 再 `SET`」实现库存扣减，本地测试没问题（单线程顺序执行）。

压测时立刻暴露超卖 —— 并发下两个请求读了同一个值。

改成 Lua 之后解决了。**Redis 的单条命令是原子的，但「多条命令的组合」不是。** 需要原子就要用 Lua 或者 MULTI/EXEC。
""",
    标签=["Redis", "Lua", "原子性"],
)

加(
    "Celery 的任务路由和优先级",
    "redis-celery",
    "2025-10-28",
    r"""
短信和报表都进了同一个队列，报表把短信堵住了。

## 一、默认只有一个队列

```python
@应用.task
def 发短信(...): ...

@应用.task
def 生成报表(...): ...
```

两个任务都进 `celery` 队列。worker 按顺序取 —— 一个跑 5 分钟的报表会挡住后面的短信。

## 二、分队列

```python
应用.conf.task_routes = {
    '商店.tasks.发短信': {'queue': '快'},
    '商店.tasks.生成报表': {'queue': '慢'},
}
```

worker 分开起：

```bash
# 快队列：4 个 worker
celery -A 商店.tasks worker -Q 快 --concurrency=4 --loglevel=info

# 慢队列：1 个 worker（避免同时跑多个重任务）
celery -A 商店.tasks worker -Q 慢 --concurrency=1 --loglevel=info
```

短信不会被报表堵住。

## 三、在任务上指定

```python
@应用.task(queue='快')
def 发短信(...): ...

@应用.task(queue='慢', time_limit=1800)
def 生成报表(...): ...
```

比 `task_routes` 更直接（就近声明）。

## 四、动态指定队列

```python
任务 = 发短信.apply_async(
    args=['13800138000', '内容'],
    queue='快',
)
```

用于「同一个任务，按场景去不同队列」。

## 五、优先级

Redis 作为 broker 时，Celery 的 `priority` 支持有限：

```python
短信.apply_async(args=[...], priority=9)      # 0-9，越大越优先
```

**Redis 的优先级是通过「多个 list」实现的**（`celery`、`celery\x06\x163` 等），支持 0-9 共 10 档。

而且要求 worker 启动时：

```bash
celery -A 商店.tasks worker -Q 默认 --loglevel=info
# Redis 传输需要配
```

配置：

```python
应用.conf.broker_transport_options = {
    'priority_steps': list(range(10)),
    'sep': ':',
    'queue_order_strategy': 'priority',
}
```

**RabbitMQ 的优先级支持更好**，Redis 上容易踩坑。

**实践建议**：Redis 做 broker 时，用「分队列」代替「优先级」更可靠。

## 六、一个实际的划分

```python
应用.conf.task_routes = {
    # 用户等着的（几秒内）
    '商店.tasks.发短信': {'queue': '快'},
    '商店.tasks.发邮件': {'queue': '快'},
    '商店.tasks.推送通知': {'queue': '快'},

    # 用户可以等的（几十秒）
    '商店.tasks.生成缩略图': {'queue': '中'},
    '商店.tasks.同步库存': {'queue': '中'},

    # 很慢的（分钟级）
    '商店.tasks.生成报表': {'queue': '慢'},
    '商店.tasks.数据导出': {'queue': '慢'},
    '商店.tasks.重建索引': {'queue': '慢'},
}

应用.conf.task_default_queue = '中'
```

worker：

```bash
# 快：4 并发
celery -A 商店.tasks worker -Q 快 -c 4 -n 快@%h

# 中：2 并发
celery -A 商店.tasks worker -Q 中 -c 2 -n 中@%h

# 慢：1 并发
celery -A 商店.tasks worker -Q 慢 -c 1 -n 慢@%h
```

`-n 快@%h` 给 worker 起名，`inspect` 时能看出来。

## 七、`concurrency` 怎么定

**快队列**：任务都是 IO 等待（发 HTTP 请求），并发可以高（4-8）。

**慢队列**：任务吃 CPU 或者占内存（生成报表），并发要低（1-2），否则服务器扛不住。

**别只看核数** —— 4 核机器上开 8 个报表任务，每个吃 500MB，4G 内存就爆了。

## 八、监控每个队列

```bash
# 各队列积压
redis-cli -n 0 llen 快
redis-cli -n 0 llen 中
redis-cli -n 0 llen 慢
```

```python
def 队列积压():
    结果 = {}
    for 队列 in ['快', '中', '慢']:
        结果[队列] = 池.llen(队列)
    return 结果
```

积压持续增长说明「生产快于消费」—— 要么加 worker，要么查任务为什么慢。

## 九、几个坑

### 一、worker 没监听队列

```bash
celery -A 商店.tasks worker --loglevel=info
```

**不带 `-Q` 时只监听默认队列 `celery`。**

如果任务被路由到 `快` 队列，这个 worker 收不到。

```bash
# 监听多个
celery -A 商店.tasks worker -Q 快,中,慢 --loglevel=info
```

### 二、改了 `task_routes` 要重启

```python
应用.conf.task_routes = {...}      # 改了
```

**worker 要重启才生效**（配置在启动时读取）。

### 三、任务名拼错就静默进默认队列

```python
应用.conf.task_routes = {
    '商店.tasks.发短讯': {'queue': '快'},      # 拼错了（讯 vs 信）
}
```

`发短信` 匹配不上，进默认队列 —— 不报错，只是没按预期路由。

**用 `@应用.task(queue='快')` 更不容易错。**

### 四、多队列下 `inspect` 要指定

```bash
celery -A 商店.tasks inspect active -d 快@主机
```

不指定时可能只看到默认队列的 worker。

## 十、一个反思

最早我所有任务一个队列。上线后发现「用户下单后 5 分钟才收到短信」—— 因为前面排着一个导出报表的任务。

分队列之后短信 2 秒内发出。**不同任务的时间要求不一样，就该用不同的队列。**
""",
    标签=["Celery", "队列", "路由"],
)

输出 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_清单_31.json")
with open(输出, "w", encoding="utf-8") as f:
    json.dump(清单, f, ensure_ascii=False, indent=2)

print(f"生成 {输出}  共 {len(清单)} 篇")
总 = 0
for 项 in 清单:
    字 = len(re.sub(r"\s", "", 项["正文"]))
    总 += 字
    print(f"  {项['日期']}  {项['分类']:12} {字:5}字  {项['标题']}")
print(f"\n共 {总} 字")
