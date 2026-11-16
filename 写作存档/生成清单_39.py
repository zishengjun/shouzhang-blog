# -*- coding: utf-8 -*-
"""第三十九批：补 Docker / FastAPI / HTML-CSS / Linux / Nginx（各 12 篇）。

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


# ══════════════ Docker（12 → 14）
加(
    "Docker 的安全：别用 root、别暴露 socket",
    "docker",
    "2026-01-08",
    r"""
容器的隔离没有虚拟机强。跑在 root 的容器被突破后，影响更大。

## 一、默认就是 root

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY . .
CMD ["python", "主.py"]
```

进程跑在容器里的 `root`（uid 0）。

**容器里 root 的危害**：

- 挂载宿主目录时，容器里的 root 能改宿主机的文件（按宿主机的 uid 映射）
- 某些内核漏洞能让容器 root 提权到宿主 root
- 容器里的进程误操作范围更大

## 二、用非 root 用户

```dockerfile
FROM python:3.12-slim

# 建一个用户
RUN useradd -m -u 1000 应用

WORKDIR /app
COPY --chown=应用:应用 . .

USER 应用

CMD ["python", "主.py"]
```

`--chown` 让拷进来的文件属主是那个用户 —— 不然容器里读不了。

**`COPY --chown` 需要在 `COPY` 时就指定**，之后 `chown -R` 会多一层（镜像更大）。

## 三、监听 `0.0.0.0` 不是问题

```dockerfile
CMD ["gunicorn", "站点.wsgi:application", "--bind", "0.0.0.0:8000"]
```

容器里必须绑 `0.0.0.0` —— 绑 `127.0.0.1` 的话宿主机端口映射进不来。

**安全性靠「不映射到公网」**：

```yaml
ports:
  - "127.0.0.1:8000:8000"      # 只绑宿主机本地
```

## 四、别暴露 Docker socket

```yaml
# 危险
volumes:
  - /var/run/docker.sock:/var/run/docker.sock
```

挂了 socket 的容器等于「有宿主机 root 权限」—— 能启动特权容器、读所有镜像。

**只在确实需要时挂**（比如 Watchtower、CI 里的构建容器），并且限制那个容器的权限。

## 五、只读文件系统

```yaml
services:
  web:
    read_only: true
    tmpfs:
      - /tmp
    volumes:
      - ./上传:/app/上传          # 单独给可写的目录
```

`read_only: true` 让容器内除了 `/tmp` 和挂载的目录都是只读。

**好处**：攻击者即使拿到 shell 也改不了代码。

要小心：很多程序会往自己的目录写缓存（Python 的 `__pycache__`、pip 的缓存）。

## 六、限制能力（capabilities）

```yaml
services:
  web:
    cap_drop:
      - ALL
    cap_add:
      - NET_BIND_SERVICE        # 只有需要绑 80/443 时
```

默认容器有一批 capabilities（`CHOWN`、`SETUID`、`NET_RAW` 等）。

`cap_drop: ALL` 全去掉，需要的再加回来。

## 七、资源限制

```yaml
services:
  web:
    deploy:
      resources:
        limits:
          cpus: '1.5'
          memory: 512M
    pids_limit: 200              # 最多 200 个进程（防 fork 炸弹）
```

**不限制的话**，一个有 bug 的容器能吃掉整机内存。

## 八、镜像来源

```dockerfile
FROM python:3.12-slim
```

**只用官方镜像或可信的镜像**：

- 官方（`python`、`mysql`、`nginx`、`redis`）
- 有认证的发布者（`bitnami` 等）
- 自己构建

**别用来源不明的镜像** —— 可能内置了挖矿程序或后门。

## 九、镜像里的密钥

```dockerfile
# 危险：密码会留在镜像层
ENV DATABASE_PASSWORD=123456
RUN echo "password=123456" > /app/.env
```

```bash
docker history 商店:1.0
# 能看到每一层的命令
```

**密钥运行时注入**：

```yaml
environment:
  DATABASE_PASSWORD: ${数据库密码}
```

或者用 BuildKit 的 secret：

```dockerfile
RUN --mount=type=secret,id=密码 cat /run/secrets/密码
```

```bash
docker build --secret id=密码,env=数据库密码 .
```

## 十、一个完整的安全配置

```yaml
services:
  web:
    build: .
    user: "1000:1000"
    read_only: true
    tmpfs:
      - /tmp:size=64M
    volumes:
      - ./上传:/app/上传
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    deploy:
      resources:
        limits:
          cpus: '1.5'
          memory: 512M
    pids_limit: 200
    ports:
      - "127.0.0.1:8000:8000"
    environment:
      DATABASE_PASSWORD: ${数据库密码}
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/健康检查/')"]
      interval: 30s
      timeout: 5s
      retries: 3
      start_period: 30s
```

一条条都有用：

- `user` —— 不以 root 跑
- `read_only` —— 代码不可改
- `tmpfs` —— 临时目录可写
- `cap_drop: ALL` —— 去掉所有特权
- `no-new-privileges` —— 不能通过 setuid 提权
- `pids_limit` —— 防 fork 炸弹
- `ports: 127.0.0.1` —— 不暴露公网

## 十一、几个坑

### 一、非 root 用户写不了挂载的目录

```
PermissionError: [Errno 13] Permission denied: '/app/上传'
```

宿主机的 `./上传` 属于 uid 1000（你），容器里跑 uid 1000（应用）—— 应该能写。

但如果容器用 uid 33（`www-data`），就对不上。

```bash
sudo chown -R 33:33 ./上传
```

或者用命名卷（Docker 会处理好权限）。

### 二、`read_only` 后 pip 缓存写不了

```dockerfile
RUN pip install --no-cache-dir -r requirements.txt
```

`--no-cache-dir` 在构建时用（不是运行时），所以不影响。

但运行时如果程序写缓存（比如 Python 的 `.pyc`），要：

```dockerfile
ENV PYTHONDONTWRITEBYTECODE=1
```

### 三、`user: "1000:1000"` 覆盖了 Dockerfile 的 `USER`

```dockerfile
USER 应用
```

```yaml
user: "1000:1000"      # compose 里写的会覆盖 Dockerfile
```

两处保持一致。

### 四、`no-new-privileges` 影响 sudo

容器里如果要用 `sudo`（不该用），加了 `no-new-privileges` 会失败。

**这本来就是好事** —— 容器里不需要 sudo。

## 十二、一个反思

最早我的所有容器都是 root —— 「能跑就行」。

后来意识到「容器里的 root」比「宿主机的普通用户」权限大：它能改挂载的所有文件、能绑任意端口、能发原始网络包。

改成非 root + `cap_drop: ALL` 之后踩了两个坑（文件权限、`__pycache__`），但都容易解决。

**安全配置的成本是一次性的调试，收益是「被攻破时影响更小」。**
""",
    标签=["Docker", "安全", "权限"],
)

加(
    "Docker Compose 的 profiles 和扩展",
    "docker",
    "2026-01-14",
    r"""
只想起 web 和 mysql，不想起 worker 和 beat。或者想给「工具容器」单独开一套。

## 一、`profiles`

```yaml
services:
  mysql:
    image: mysql:8.0

  redis:
    image: redis:7-alpine

  web:
    build: .
    depends_on: [mysql, redis]

  worker:
    build: .
    command: celery -A 站点.tasks worker --loglevel=info
    profiles: [完整]

  beat:
    build: .
    command: celery -A 站点.tasks beat --loglevel=info
    profiles: [完整]

  迁移:
    build: .
    command: python manage.py migrate --noinput
    profiles: [一次性]
```

```bash
docker compose up -d                  # 只起 mysql / redis / web
docker compose up -d --profile 完整    # 加上 worker 和 beat
docker compose run --rm 迁移           # 跑一次迁移
```

**没有 `profiles` 的服务总是启动** —— 有 `profiles` 的只在指定 profile 时才启动。

## 二、一个实际的用法

开发时不需要 worker（短信发不出去也无所谓）：

```bash
docker compose up -d          # 只 web + mysql + redis
```

要测异步任务时：

```bash
docker compose --profile 完整 up -d
```

## 三、`extends`：复用配置

```yaml
# 基础.yml
services:
  应用基础:
    build: .
    environment:
      DATABASE_HOST: mysql
      DATABASE_PASSWORD: ${MYSQL_PASSWORD}
    depends_on:
      mysql: { condition: service_healthy }
```

```yaml
# docker-compose.yml
include:
  - 基础.yml

services:
  web:
    extends: 应用基础
    command: gunicorn 站点.wsgi:application --bind 0.0.0.0:8000
    ports:
      - "127.0.0.1:8000:8000"

  worker:
    extends: 应用基础
    command: celery -A 站点.tasks worker --loglevel=info
```

`extends` 在 Compose v2 里跨文件用法变了 —— 更推荐 `include` + 一个「基础服务」。

## 四、YAML 锚点（更轻的复用）

```yaml
x-应用: &应用
  build: .
  environment:
    DATABASE_HOST: mysql
    DATABASE_PASSWORD: ${MYSQL_PASSWORD}
  depends_on:
    mysql:
      condition: service_healthy

services:
  web:
    <<: *应用
    command: gunicorn 站点.wsgi:application --bind 0.0.0.0:8000

  worker:
    <<: *应用
    command: celery -A 站点.tasks worker --loglevel=info
```

`x-应用` 是「自定义顶层字段」（`x-` 开头 Compose 会忽略），`&应用` 定义锚点，`<<: *应用` 展开。

**优点**：同一个文件内，不用多个文件。
**缺点**：`<<` 是浅合并 —— 嵌套的 `environment` 会被整个覆盖，不是合并。

```yaml
x-基础: &基础
  environment:
    A: 1
    B: 2

services:
  web:
    <<: *基础
    environment:
      C: 3          # 结果是 { C: 3 }，A 和 B 被覆盖了
```

要后者要显式写全：

```yaml
  web:
    environment:
      A: 1
      B: 2
      C: 3
```

## 五、`docker-compose.override.yml`

```yaml
# docker-compose.yml（生产配置）
services:
  web:
    image: ghcr.io/我/商店:1.2.0
    restart: always
```

```yaml
# docker-compose.override.yml（开发配置，自动合并）
services:
  web:
    build: .
    volumes:
      - .:/app
    command: python manage.py runserver 0.0.0.0:8000
```

```bash
docker compose up -d          # 自动合并 override
```

生产：

```bash
docker compose -f docker-compose.yml up -d      # 不加载 override
```

**约定优于配置** —— 不用记参数。

## 六、多个文件组合

```bash
docker compose -f docker-compose.yml -f docker-compose.生产.yml up -d
```

后面的文件覆盖前面的。

```yaml
# docker-compose.生产.yml
services:
  web:
    restart: always
    logging:
      options:
        max-size: "50m"
```

## 七、几个坑

### 一、`!reset` 清空继承的值

```yaml
# docker-compose.override.yml
services:
  web:
    volumes: !reset []      # 清掉基础配置里的 volumes
```

Compose v2.24+ 支持 `!reset`。之前只能靠「不写」或者换文件。

### 二、`!!merge` 深层合并

默认 `<<` 是浅合并。要深层合并：

```yaml
services:
  web:
    environment: !override
      C: 3
```

`!override` 表示「完全替换」，不加则是「合并」（但只合并一层）。

### 三、profiles 和 `depends_on` 的组合

```yaml
services:
  web:
    depends_on: [worker]
  worker:
    profiles: [完整]
```

不指定 profile 时 `worker` 不存在，但 `web` 依赖它 → 报错：

```
service "web" depends on undefined service "worker"
```

**要么给 `web` 也加 profile，要么让 `depends_on` 可选。**

### 四、`include` 的相对路径

```yaml
include:
  - 基础.yml
```

相对于**当前文件**的目录，不是工作目录。

## 八、一个完整的项目

```
商店/
├─ docker-compose.yml              基础（mysql、redis、web）
├─ docker-compose.override.yml     开发（挂载代码、runserver）
├─ docker-compose.生产.yml          生产（日志、资源限制）
├─ .env                            密钥
└─ .env.example                    模板
```

开发：

```bash
docker compose up -d
```

生产：

```bash
docker compose -f docker-compose.yml -f docker-compose.生产.yml --profile 完整 up -d
```

## 九、一个反思

最早我只有一个 `docker-compose.yml`，包含所有服务。

开发时 `worker` 也在跑（占内存），而且它连的是生产的 Redis（配置文件写死了）。

用 `profiles` 分开之后：

- 开发默认只起必要的三个
- 要测异步任务时才加 `--profile 完整`
- 生产用 `-f` 组合文件

**「一个文件管所有环境」看着简单，实际上每次都要改。**
""",
    标签=["Docker", "Compose", "profiles"],
)

# ══════════════ FastAPI（12 → 14）
加(
    "FastAPI 的认证：JWT 和 Session 怎么选",
    "fastapi",
    "2025-09-22",
    r"""
两种都能做「登录」，但失效机制不同。

## 一、JWT：无状态

```python
from datetime import datetime, timedelta, timezone
from jose import jwt, JWTError

密钥 = 配置.令牌密钥
算法 = 'HS256'


def 发令牌(用户id: int) -> str:
    载荷 = {
        '用户id': 用户id,
        '过期': datetime.now(timezone.utc) + timedelta(hours=24),
    }
    return jwt.encode(载荷, 密钥, algorithm=算法)


def 验令牌(令牌: str) -> int | None:
    try:
        载荷 = jwt.decode(令牌, 密钥, algorithms=[算法])
        return 载荷['用户id']
    except JWTError:
        return None
```

```python
async def 当前用户(authorization: str = Header(None)):
    if not authorization or not authorization.startswith('Bearer '):
        raise HTTPException(401, '请先登录')

    用户id = 验令牌(authorization[7:])
    if not 用户id:
        raise HTTPException(401, '登录已过期')

    return await 取用户(用户id)
```

**特点**：

- 服务端不存任何东西（无状态）
- 多台服务器都能验（只要有同一个密钥）
- **没法「立刻失效」** —— 除非换密钥（所有人掉线）

## 二、Session：有状态

```python
import uuid

def 建会话(用户id: int) -> str:
    标识 = uuid.uuid4().hex
    池.setex(f'会话:{标识}', 7 * 24 * 3600, str(用户id))
    return 标识


def 验会话(标识: str) -> int | None:
    值 = 池.get(f'会话:{标识}')
    return int(值) if 值 else None


async def 当前用户(request: Request):
    标识 = request.cookies.get('会话')
    用户id = 验会话(标识) if 标识 else None
    if not 用户id:
        raise HTTPException(401, '请先登录')
    return await 取用户(用户id)
```

**特点**：

- 服务端要存（Redis 或数据库）
- 能立刻失效（`delete` 那个键）
- 多台服务器要共享存储

## 三、对照表

| | JWT | Session |
|---|---|---|
| 服务端存储 | 不需要 | 需要（Redis） |
| 立刻失效 | **做不到** | 能 |
| 跨服务验证 | 容易（共享密钥） | 要共享存储 |
| 携带的数据 | 可以放用户信息 | 只放标识 |
| 体积 | 较大（几百字节） | 很小（32 字节） |
| 泄露风险 | 有效期长，风险窗口大 | 可随时撤销 |

## 四、什么时候选 JWT

**适合**：

- 多个独立的服务要验同一个令牌（微服务）
- 移动端 / 第三方客户端（不依赖 cookie）
- 短期令牌（15 分钟）+ 刷新令牌

**不适合**：

- 需要「立刻踢下线」
- 需要「改密码后所有设备失效」
- 后台管理系统（用户少，Session 更简单）

## 五、JWT 的「立刻失效」怎么实现

**方案一，短期令牌 + 刷新令牌**

```
访问令牌：15 分钟（JWT）
刷新令牌：30 天（存 Redis）
```

要踢人时删刷新令牌 —— 15 分钟后访问令牌也过期了。

代价是「最多 15 分钟内还能用」。

**方案二，黑名单**

```python
def 验令牌(令牌):
    载荷 = jwt.decode(令牌, 密钥, algorithms=[算法])
    # 检查是否在「已撤销」列表里
    if 池.sismember('已撤销令牌', 载荷['jti']):
        return None
    return 载荷['用户id']
```

`jti` 是 JWT 的唯一 ID。踢人时把 `jti` 加进黑名单。

**代价**：每次验令牌要查一次 Redis —— 等于「有状态」了。

## 六、一个实际的实现：短期 JWT + Redis

```python
async def 登录(请求: 登录入参, response: Response):
    用户 = 校验账号密码(请求.账号, 请求.密码)
    if not 用户:
        raise HTTPException(401, '账号或密码不对')

    访问令牌 = 发令牌(用户.id, 分钟=15)
    刷新标识 = uuid.uuid4().hex
    池.setex(f'刷新:{刷新标识}', 30 * 24 * 3600, str(用户.id))

    response.set_cookie('刷新', 刷新标识, max_age=30*24*3600,
                        httponly=True, secure=True, samesite='lax')

    return 成功({'访问令牌': 访问令牌})


@app.post('/刷新')
async def 刷新(request: Request):
    标识 = request.cookies.get('刷新')
    用户id = 验会话标识(标识) if 标识 else None
    if not 用户id:
        raise HTTPException(401, '请重新登录')
    return 成功({'访问令牌': 发令牌(用户id, 分钟=15)})


@app.post('/踢下线/{用户id}')
async def 踢下线(用户id: int, 请求 = Depends(管理员)):
    # 删掉这个用户的所有刷新令牌
    for 键 in 池.scan_iter('刷新:*'):
        if 池.get(键) == str(用户id):
            池.delete(键)
    return 成功()
```

## 七、几个坑

### 一、JWT 的密钥泄露

```python
密钥 = 'dev-secret'      # 提交到 git 了
```

攻击者能造任意用户身份的令牌。**从环境变量读，生产环境必须随机且长**：

```bash
python -c "import secrets; print(secrets.token_urlsafe(64))"
```

### 二、JWT 里放敏感信息

```python
载荷 = {'用户id': 1, '手机号': '13800138000', '密码': '...'}
```

**JWT 的载荷是 base64 编码，不是加密** —— 任何人解一下就能看。

在 jwt.io 粘贴一下就能看内容。

### 三、忘了校验 `alg`

```python
jwt.decode(令牌, 密钥)      # 用令牌里声明的算法
```

攻击者可以把 `alg` 改成 `none`（无签名）或者 `HS256` 换 `RS256`（用公钥当密钥）。

**必须指定 `algorithms=['HS256']`。**

### 四、Session 没有 `httponly`

```python
response.set_cookie('会话', 标识)      # 默认不是 httponly
```

XSS 时能读走。**三个属性都要**：`httponly`、`secure`、`samesite`。

## 八、一个反思

最早我选了 JWT —— 「无状态、现代、微服务友好」。

用到「管理员要踢某个用户下线」时发现做不到 —— 只能等令牌过期（24 小时）。

改成「短期 JWT + Redis 刷新令牌」之后，踢人变成「删掉刷新令牌 + 等 15 分钟」。

**选认证方案前先问：需不需要「立刻失效」。** 需要的话，纯 JWT 就不合适。
""",
    标签=["FastAPI", "认证", "JWT"],
)

加(
    "FastAPI 的分页和排序",
    "fastapi",
    "2025-09-28",
    r"""
`offset` + `limit` 简单但不准，`cursor` 准但要改前端。

## 一、`offset` / `limit`

```python
@app.get('/商品')
async def 商品列表(
    页: int = 1,
    每页: int = 20,
    会话: AsyncSession = Depends(取会话),
):
    每页 = min(max(每页, 1), 100)
    页 = max(页, 1)
    偏移 = (页 - 1) * 每页

    总数 = await 会话.scalar(select(func.count()).select_from(商品表))

    结果 = await 会话.execute(
        select(商品表)
        .order_by(商品表.id.desc())
        .offset(偏移)
        .limit(每页)
    )

    return 成功({
        '列表': [出参(项) for 项 in 结果.scalars()],
        '总数': 总数,
        '页': 页,
        '每页': 每页,
        '总页': (总数 + 每页 - 1) // 每页,
    })
```

**问题**：

1. **深分页慢** —— `OFFSET 100000` 要让数据库跳过十万行
2. **翻页时数据会重** —— 第 1 页看过的商品，新增一条后可能出现在第 2 页

## 二、深分页为什么慢

```sql
SELECT * FROM 商品 ORDER BY id DESC LIMIT 20 OFFSET 100000;
```

MySQL 要先扫过 100020 行，丢掉前 100000 行 —— 越翻越慢。

| `OFFSET` | 耗时 |
|---|---|
| 0 | 2ms |
| 10000 | 18ms |
| 100000 | 180ms |
| 1000000 | 1.8s |

## 三、`cursor`（键集分页）

```python
@app.get('/商品')
async def 商品列表(
    上一页最后一个: int | None = None,      # 上一页最后一个商品的 id
    每页: int = 20,
    会话: AsyncSession = Depends(取会话),
):
    每页 = min(max(每页, 1), 100)

    查询 = select(商品表).order_by(商品表.id.desc()).limit(每页 + 1)
    if 上一页最后一个:
        # 从「上一页最后一个之后」开始
        查询 = 查询.where(商品表.id < 上一页最后一个)

    结果 = await 会话.execute(查询)
    行们 = list(结果.scalars())

    有下一页 = len(行们) > 每页
    if 有下一页:
        行们 = 行们[:每页]

    return 成功({
        '列表': [出参(项) for 项 in 行们],
        '下一个游标': 行们[-1].id if 有下一页 else None,
    })
```

**关键**：`WHERE id < 上一页最后一个` 用索引直接定位，不用扫前面的行。

| | `offset/limit` | `cursor` |
|---|---|---|
| 第一页 | 2ms | 2ms |
| 第 5000 页 | 180ms | 2ms |
| 数据变动时 | 可能重复/漏 | 不会 |
| 能跳页 | 能 | 不能 |
| 能显示总数 | 能（一次 COUNT） | 不能（或者估） |

## 四、什么时候用哪个

| 场景 | 用 |
|---|---|
| 后台管理（要跳页、要总数） | `offset/limit` |
| 前端无限滚动 | `cursor` |
| 数据量大（> 十万） | `cursor` |
| 数据实时变化 | `cursor` |
| 需要「第 37 页」的链接 | `offset/limit` |

**后台管理用 `offset` 完全够** —— 没人翻到第 5000 页。

## 五、排序

```python
@app.get('/商品')
async def 商品列表(
    排序: str = '新到旧',
    页: int = 1,
    会话: AsyncSession = Depends(取会话),
):
    排序们 = {
        '新到旧': 商品表.创建时间.desc(),
        '旧到新': 商品表.创建时间.asc(),
        '价格低到高': 商品表.价格.asc(),
        '价格高到低': 商品表.价格.desc(),
        '销量': 商品表.销量.desc(),
    }

    排序子句 = 排序们.get(排序)
    if 排序子句 is None:
        raise HTTPException(400, f'不支持的排序：{排序}')

    查询 = select(商品表).order_by(排序子句, 商品表.id.desc())
```

**用白名单，不要拼字符串**：

```python
# 危险：SQL 注入
查询 = select(商品表).order_by(text(排序))
```

## 六、排序要「稳定」

```python
.order_by(商品表.价格.asc())
```

价格相同的行顺序不确定 —— 同一页可能出现两次或漏掉。

```python
.order_by(商品表.价格.asc(), 商品表.id.desc())
```

**加一个唯一字段做「第二排序」** —— 顺序就确定了。

## 七、`cursor` 的复合键

按价格排序时，`cursor` 不能只用 `id`：

```python
# 上一页最后一个是 (价格=1050, id=42)
查询 = 查询.where(
    or_(
        商品表.价格 > 1050,
        and_(商品表.价格 == 1050, 商品表.id < 42),
    )
)
```

**用「(排序字段, 唯一字段)」的元组做游标。**

## 八、几个坑

### 一、`总数` 很贵

```python
总数 = await 会话.scalar(select(func.count()).select_from(商品表))
```

一百万行的 `COUNT(*)` 要几百毫秒。

**方案**：缓存总数（60 秒）、或者用估算（`SHOW TABLE STATUS`）。

### 二、`每页` 没上限

```python
每页: int = 20
```

用户传 `每页=100000` → 一次拉十万行 → 内存爆。

```python
每页 = min(max(每页, 1), 100)
```

### 三、`页` 越界

```python
页 = max(页, 1)
```

传 `页=0` 或负数时纠正。传 `页=99999` 时返回空列表（可以配一个提示）。

### 四、`offset` 和 `order_by` 配合不当

```python
查询 = select(商品表).offset(偏移).limit(每页)      # 没有 order_by
```

**没有 `ORDER BY` 时顺序不确定** —— 每页可能重复或漏。

## 九、一个反思

最早我的列表接口都是 `offset/limit` —— 简单直观。

一次后台的商品列表（八千条）翻到第 300 页时，接口从 80ms 变 400ms。查下来是 `OFFSET 5980` 让 MySQL 扫了六千行。

加了「深分页用 cursor」之后，后台管理仍用 `offset`（没人翻那么深），前端列表用 `cursor`（无限滚动）。

**分页方案要按「谁用、怎么用」来选。**
""",
    标签=["FastAPI", "分页", "排序"],
)

输出 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_清单_39.json")
with open(输出, "w", encoding="utf-8") as f:
    json.dump(清单, f, ensure_ascii=False, indent=2)

print(f"生成 {输出}  共 {len(清单)} 篇")
总 = 0
for 项 in 清单:
    字 = len(re.sub(r"\s", "", 项["正文"]))
    总 += 字
    print(f"  {项['日期']}  {项['分类']:12} {字:5}字  {项['标题']}")
print(f"\n共 {总} 字")
