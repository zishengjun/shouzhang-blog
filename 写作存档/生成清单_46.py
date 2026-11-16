# -*- coding: utf-8 -*-
"""第四十六批（收尾）：11 篇，补到 300。

Docker ×3、FastAPI ×3、HTML-CSS ×2、Linux ×2、Nginx ×1。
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


# ══════════════ Docker（14 → 17）
加(
    "Docker 的镜像层和 Union FS",
    "docker",
    "2026-01-20",
    r"""
为什么「删了文件镜像还那么大」？因为层是只读的。

## 一、Union FS 是什么

镜像由多个**只读层**叠加而成，最上面加一个**可写层**。

```
容器可写层          ← 运行时的修改
─────────────────
第 4 层：COPY . .      
第 3 层：pip install   
第 2 层：requirements  
第 1 层：python:3.12   
```

读文件时「从上往下找，第一个找到的赢」。

## 二、`rm` 为什么不能减小镜像

```dockerfile
RUN apt-get update && apt-get install -y gcc      # 层 1：装了 gcc，+300MB
RUN apt-get remove -y gcc                          # 层 2：加了「已删除」标记
```

**层 1 里的 gcc 还在。** 层 2 只是在上层加了个「这个文件被删了」的标记（whiteout）。

最终镜像 = 300MB（层 1）+ 几 KB（层 2 的标记）。

**必须在同一个 `RUN` 里装完就删**：

```dockerfile
RUN apt-get update && apt-get install -y --no-install-recommends gcc \
    && do-something \
    && apt-get purge -y gcc \
    && rm -rf /var/lib/apt/lists/*
```

## 三、怎么看出「哪层大」

```bash
docker history 商店:1.0
```

```
IMAGE          CREATED BY                              SIZE
a1b2c3d4e5f6   CMD ["gunicorn" ...]                    0B
9f8e7d6c5b4a   COPY . . # buildkit                     42MB
1a2b3c4d5e6f   RUN /bin/sh -c pip install --user ...   186MB    ← 大头
7a8b9c0d1e2f   COPY requirements.txt .                 1.2kB
```

`<missing>` 表示那是 `FROM` 的基础层（不在当前镜像里）。

## 四、更细的查看：dive

```bash
docker run --rm -it -v /var/run/docker.sock:/var/run/docker.sock \
    wagoodman/dive:latest 商店:1.0
```

左边是层列表，右边是那一层的文件。能看出「这一层加了哪些文件、删了哪些」。

**「Wasted Space」** 一栏直接告诉你「有多少空间是白占的」（被删但还在下面层里的）。

```
Total Image size: 320 MB
Potential wasted space: 86 MB
```

## 五、层数过多的代价

```dockerfile
RUN apt-get update
RUN apt-get install -y gcc
RUN apt-get install -y curl
RUN pip install a
RUN pip install b
RUN pip install c
```

六个层 —— 每层有元数据开销，而且合并时慢。

**合并成少数几个 `RUN`**：

```dockerfile
RUN apt-get update \
    && apt-get install -y --no-install-recommends gcc curl \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir a b c
```

Docker 的层数上限是 127（老版本）—— 现代不限制了，但太多仍然慢。

## 六、一个实际的优化

```dockerfile
# 之前：680MB
FROM python:3.12
RUN apt-get update
RUN apt-get install -y build-essential
COPY . .
RUN pip install -r requirements.txt
```

```dockerfile
# 之后：280MB
FROM python:3.12-slim AS 构建

RUN apt-get update && apt-get install -y --no-install-recommends \
        gcc default-libmysqlclient-dev pkg-config \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --user --no-cache-dir -r requirements.txt


FROM python:3.12-slim

WORKDIR /app
COPY --from=构建 /root/.local /root/.local
COPY . .

ENV PATH=/root/.local/bin:$PATH
CMD ["gunicorn", "站点.wsgi:application"]
```

**省下的 400MB 主要来自**：

1. `slim` 而不是完整版（-870MB，但装了依赖之后净差约 -400MB）
2. 多阶段：编译工具不进最终镜像
3. 同一个 `RUN` 里清 apt 缓存

## 七、`docker commit` 为什么不该用

```bash
docker run -it ubuntu bash
apt-get install nginx
exit
docker commit 容器ID 我的镜像
```

能做，但：

- 不知道自己装了什么（没有记录）
- 无法复现
- 层顺序混乱

**镜像必须从 `Dockerfile` 构建** —— 否则没法维护。

## 八、几个坑

### 一、`--no-cache-dir` 忘了

```dockerfile
RUN pip install -r requirements.txt
```

pip 会把下载的包留在 `~/.cache/pip` —— 镜像里多几十到几百 MB。

### 二、`apt-get update` 和 `install` 分开

```dockerfile
RUN apt-get update
RUN apt-get install -y gcc
```

层缓存会让 `update` 那层「以为是新的」，实际用的是几天前的索引 → 装不上新包。

**必须写在一起**：

```dockerfile
RUN apt-get update && apt-get install -y --no-install-recommends gcc
```

### 三、`COPY` 大文件后删除

```dockerfile
COPY 大文件.tar.gz .
RUN tar xzf 大文件.tar.gz && rm 大文件.tar.gz
```

`大文件.tar.gz` 还在 `COPY` 那层里。**要么不拷进来，要么用 `ADD` 自动解压**。

### 四、`chown` 产生新层

```dockerfile
COPY . .
RUN chown -R 应用:应用 /app      # 这一层复制了所有文件
```

镜像又大一份。

**用 `COPY --chown`**：

```dockerfile
COPY --chown=应用:应用 . .
```

## 九、一个反思

最早我看到「镜像 2GB」就加 `rm` —— 结果一点没变小。

理解 Union FS 之后才知道：**「删除」只是加标记，文件还在下面的层里**。

**减小镜像的正确顺序**：

1. 换 `slim` 基础镜像
2. `.dockerignore` 排除无关文件
3. 多阶段构建
4. 同一个 `RUN` 里装完就清
5. `--no-cache-dir`
""",
    标签=["Docker", "镜像层", "UnionFS"],
)

加(
    "Docker 的多架构镜像",
    "docker",
    "2026-01-26",
    r"""
Mac 上构建的镜像，跑到 x86 服务器上不工作。

## 一、问题

```
WARNING: The requested image's platform (linux/arm64) does not match
the detected host platform (linux/amd64) and no specific platform was requested
```

Apple 芯片（M1/M2/M3）是 `arm64`，大多数服务器是 `amd64`。

镜像里的二进制（比如 Python 的 C 扩展、编译过的二进制文件）架构不对 —— 跑不起来或者跑得极慢（模拟）。

## 二、指定平台构建

```bash
docker build --platform linux/amd64 -t 商店:1.0 .
```

**在 Mac 上构建 `amd64` 镜像** —— 通过 QEMU 模拟，构建慢（可能慢 3-5 倍），但产物能在服务器上跑。

## 三、多架构镜像（推荐）

```bash
# 1. 建一个 builder
docker buildx create --name 多架构 --use

# 2. 构建并推送两个架构
docker buildx build \
    --platform linux/amd64,linux/arm64 \
    -t ghcr.io/我/商店:1.0 \
    --push \
    .
```

**一个标签对应两个架构** —— 拉取时 Docker 自动选匹配的。

```bash
docker manifest inspect ghcr.io/我/商店:1.0
```

```json
{
  "manifests": [
    { "platform": { "architecture": "amd64", "os": "linux" } },
    { "platform": { "architecture": "arm64", "os": "linux" } }
  ]
}
```

## 四、`--push` 必须加

```bash
docker buildx build --platform linux/amd64,linux/arm64 -t 商店:1.0 .
```

不加 `--push` 时，多架构镜像只存在于 buildx 的缓存里 —— `docker images` 看不到，也不能 `docker run`。

**要么 `--push`，要么 `--load`（只支持单架构）。**

## 五、CI 里的写法

```yaml
- uses: docker/setup-buildx-action@v3

- uses: docker/login-action@v3
  with:
    registry: ghcr.io
    username: ${{ github.actor }}
    password: ${{ secrets.GITHUB_TOKEN }}

- uses: docker/build-push-action@v6
  with:
    context: .
    platforms: linux/amd64,linux/arm64
    push: true
    tags: |
      ghcr.io/${{ github.repository }}:latest
      ghcr.io/${{ github.repository }}:${{ github.sha }}
    cache-from: type=gha
    cache-to: type=gha,mode=max
```

## 六、一个实际的选择

| 情况 | 做法 |
|---|---|
| 只在服务器（amd64）跑 | `--platform linux/amd64` 构建 |
| 团队有 Mac 也有 intel | 多架构 |
| 只自己用（Mac 本地） | 默认（arm64） |
| 要发布给别人 | 多架构 |

**「只在服务器跑」的项目最简单** —— `--platform linux/amd64` 一行。

## 七、QEMU 的性能代价

```bash
docker build --platform linux/amd64 .
```

在 arm64 机器上构建 amd64 镜像 —— 通过 QEMU 模拟。

| 操作 | 原生 | 模拟 |
|---|---|---|
| `pip install` | 60s | 240s |
| 编译 C 扩展 | 30s | 180s |

**慢 3-6 倍。** 大型项目构建可能从 3 分钟变 15 分钟。

**缓解**：

- 用 CI（GitHub Actions 的 amd64 runner 原生跑）
- 用 `cache-from`（依赖层缓存）
- 去掉编译依赖（用预编译的 wheel）

## 八、几个坑

### 一、`docker buildx` 版本

```bash
docker buildx version
```

Docker 19.03+ 自带 buildx。更老的版本要装插件。

### 二、`ENTRYPOINT` 里的二进制

```dockerfile
FROM alpine
RUN apk add --no-cache curl      # 装的是当前平台的 curl
```

构建时是 amd64，运行时是 arm64 → curl 跑不了。

**多架构构建时每次都要装对应平台的包** —— buildx 会处理（为每个平台分别构建）。

### 三、`--load` 只能单架构

```bash
docker buildx build --platform linux/amd64,linux/arm64 --load .
# 报错：docker exporter does not currently support exporting manifest lists
```

要本地测试就分别构建：

```bash
docker buildx build --platform linux/amd64 -t 商店:amd64 --load .
```

### 四、镜像里的架构相关的配置

```dockerfile
RUN curl -L https://某个地址/工具-$(dpkg --print-architecture).tar.gz | tar xz
```

`$(dpkg --print-architecture)` 在构建时求值 —— 每个平台会拿到不同的包（正确）。

但如果写死了 `amd64`，arm64 镜像里就是错的二进制。

## 九、一个检查

```bash
docker inspect 商店:1.0 --format='{{.Architecture}}'
# amd64
```

或者在服务器上：

```bash
uname -m
# x86_64
```

**两边要匹配**（`amd64` = `x86_64`，`arm64` = `aarch64`）。

## 十、一个反思

最早我在 Mac 上构建镜像推到服务器 —— 报「exec format error」（那还是 intel Mac，后来换 M1 才遇到 arm64 问题）。

现在 CI 里统一用 `--platform linux/amd64,linux/arm64` —— 一次构建两边都能跑。

**「在我机器上能跑」这句话，在容器时代变成了「在这台机器的架构上能跑」。**
""",
    标签=["Docker", "多架构", "arm64"],
)

加(
    "Docker 的 Compose Watch：改了代码自动重建",
    "docker",
    "2026-02-02",
    r"""
开发时改一行代码要 `docker compose up -d --build` 等 40 秒。

## 一、`develop.watch`（Compose 2.22+）

```yaml
services:
  web:
    build: .
    develop:
      watch:
        # Python 代码：同步文件，不重启
        - action: sync
          path: ./商品
          target: /app/商品

        # 依赖变了：重新构建
        - action: rebuild
          path: requirements.txt

        # 模板：同步并重启进程
        - action: sync+restart
          path: ./模板
          target: /app/模板
```

```bash
docker compose watch
```

之后改文件 —— 自动同步/重建。

## 二、三种动作

| 动作 | 行为 | 适合 |
|---|---|---|
| `sync` | 把文件拷进容器 | 代码、模板（热重载） |
| `sync+restart` | 拷进去并重启容器 | 配置、模板（不热重载时） |
| `rebuild` | 重新构建镜像并重启 | 依赖清单、Dockerfile |

## 三、hot reload 要配合

```yaml
services:
  web:
    command: python manage.py runserver 0.0.0.0:8000
    develop:
      watch:
        - action: sync
          path: .
          target: /app
          ignore:
            - .git/
            - __pycache__/
            - venv/
```

`runserver` 自己会监听文件变化 —— `sync` 把文件拷进去，`runserver` 自动重启。

**不需要 `sync+restart`**（Django 自己会重启）。

前端用 Vite：

```yaml
services:
  前端:
    image: node:20-slim
    working_dir: /app
    command: npm run dev -- --host
    volumes:
      - .:/app
      - /app/node_modules
    develop:
      watch:
        - action: sync
          path: ./src
          target: /app/src
```

Vite 的 HMR 自己处理 —— 只需要 `sync`。

## 四、`ignore` 和 `include`

```yaml
- action: sync
  path: .
  target: /app
  ignore:
    - '**/__pycache__/**'
    - '.git/**'
    - '*.log'
```

**不忽略 `__pycache__` 的话** —— 同步时把旧的字节码带进去，可能导致「改了代码没生效」。

## 五、一个完整的开发配置

```yaml
# docker-compose.override.yml
services:
  web:
    build:
      context: .
      target: 开发
    command: python manage.py runserver 0.0.0.0:8000
    volumes:
      - ./上传:/app/上传
    environment:
      DJANGO_DEBUG: "1"
    develop:
      watch:
        - action: sync
          path: ./商品
          target: /app/商品
        - action: sync
          path: ./订单
          target: /app/订单
        - action: sync
          path: ./模板
          target: /app/模板
          ignore: ['**/__pycache__/**']
        - action: rebuild
          path: requirements.txt
        - action: rebuild
          path: Dockerfile
```

```bash
docker compose watch
```

## 六、和 `volumes` 的区别

```yaml
volumes:
  - .:/app            # 绑定挂载
```

绑定挂载是「实时映射」—— 改了立刻生效，**不需要 watch**。

**那为什么还要 watch？**

| | 绑定挂载 | watch |
|---|---|---|
| 实时性 | 立即 | 有延迟（约 1 秒） |
| 跨平台 | Windows 上慢、权限问题 | 一致 |
| 需要 `.dockerignore` | 不需要（挂载整个目录） | 需要（第一次是 COPY） |
| 容器内 `node_modules` | 要额外处理 | 不用 |

**Linux 上绑定挂载很好用。** Windows / macOS 上绑定挂载有性能问题（文件系统差异）—— `watch` 更稳。

## 七、几个坑

### 一、`watch` 需要 `build` 而不是 `image`

```yaml
services:
  web:
    image: ghcr.io/我/商店:1.0      # watch 不会生效
    develop:
      watch: ...
```

`watch` 依赖「本地构建上下文」—— 用 `image` 时没有。

### 二、`sync` 不会删除文件

```
本地删了 商品/旧文件.py
sync 之后容器里还有 旧文件.py
```

**`sync` 只做「拷过去」** —— 删除需要在容器里手动删，或者 `rebuild`。

### 三、`rebuild` 会重建整个镜像

```yaml
- action: rebuild
  path: requirements.txt
```

改 `requirements.txt` → 完整 `docker build`（几十秒到几分钟）。

**能拆就拆** —— 把不常变的依赖和常变的代码分开（多阶段）。

### 四、`watch` 的输出可能刷屏

```bash
docker compose watch
```

每次同步都打一行。文件多时刷得看不清。

```bash
docker compose watch --no-up 2>/dev/null
```

或者只看容器日志：

```bash
docker compose logs -f web
```

## 八、什么时候不用 watch

- Linux 上用绑定挂载（更直接）
- 生产（不需要热更新）
- 只有一两个文件改动（手动 `cp` 更快）

**Windows / macOS 上开发 + 想要一致行为** → `watch` 值得配。

## 九、一个反思

最早我改代码 → `docker compose up -d --build` → 等 40 秒。

一天改二十次 = 13 分钟纯等待。

用 `watch` 之后（只 `sync` 代码，不重建）—— 一秒。

**「开发时的反馈速度」直接决定「改代码的频率」。** 等 40 秒会让人「攒几个改动一起改」，出了问题更难定位。
""",
    标签=["Docker", "Compose", "watch"],
)

# ══════════════ FastAPI（14 → 17）
加(
    "FastAPI 的后台任务和定时任务",
    "fastapi",
    "2025-10-04",
    r"""
下单后要发短信 —— 不能在请求里等 0.8 秒。

## 一、`BackgroundTasks`

```python
from fastapi import BackgroundTasks

@app.post('/下单/')
async def 下单(数据: 订单入参, 后台: BackgroundTasks):
    单 = await 建订单(数据)

    # 响应发完之后执行
    后台.add_task(发短信, 单.收货手机号, f'下单成功 {单.编号}')
    后台.add_task(写审计日志, 单.编号)

    return 成功({'订单号': 单.编号})
```

**响应立即返回**，任务在响应发送后执行。

## 二、`BackgroundTasks` 的局限

| 局限 | 后果 |
|---|---|
| 进程内 | 重启就丢 |
| 没有重试 | 失败就没了 |
| 没有持久化 | 队列里是内存对象 |
| 占着 worker | 长任务会阻塞后续请求 |
| 没有监控 | 不知道成功没成功 |

**适合**：几十毫秒的轻量任务（写日志、发个统计）。

**不适合**：发短信、发邮件、生成报表（要重试、要持久化）。

## 三、一个判断

```
任务耗时 < 100ms 且失败可接受？
  → BackgroundTasks

任务要重试 / 要持久化 / 超过 1 秒？
  → 独立的队列（Celery 之类）
```

## 四、定时任务

FastAPI 本身没有定时任务 —— 三种做法。

### 一、`asyncio` 循环（进程内）

```python
import asyncio
from contextlib import asynccontextmanager

@asynccontextmanager
async def 生命周期(app):
    任务 = asyncio.create_task(每十分钟同步())
    yield
    任务.cancel()

async def 每十分钟同步():
    while True:
        try:
            await 同步库存()
        except Exception as e:
            日志.exception('同步库存失败 %s', e)
        await asyncio.sleep(600)

app = FastAPI(lifespan=生命周期)
```

**问题**：多 worker 时每个都跑（4 个 worker = 4 次同步）。

### 二、只在主进程跑

```python
import os

@asynccontextmanager
async def 生命周期(app):
    # 只有 worker 0 跑定时任务
    if os.environ.get('WORKER_ID', '0') == '0':
        任务 = asyncio.create_task(每十分钟同步())
    yield
    ...
```

```bash
# gunicorn
gunicorn 主:app --workers 4
# 环境变量 WORKER_ID 要靠自己注入（gunicorn 没有内置）
```

**麻烦且不可靠** —— gunicorn 的 worker 编号不稳定。

### 三、独立的进程（推荐）

```python
# 定时.py
import asyncio
from 数据库 import 引擎, 会话工厂

async def 主():
    while True:
        try:
            async with 会话工厂() as 会话:
                await 同步库存(会话)
        except Exception:
            日志.exception('同步失败')
        await asyncio.sleep(600)

if __name__ == '__main__':
    asyncio.run(主())
```

```ini
# systemd
[Service]
ExecStart=/var/www/商店/venv/bin/python /var/www/商店/定时.py
Restart=always
```

**独立进程 + systemd** —— 只有一个实例，挂了自动重启，不影响 web。

## 五、一个完整的架构

```
web（gunicorn × 4）      → 处理 HTTP 请求
worker（独立进程）        → 定时任务
后台任务（BackgroundTasks）→ 轻量副作用
```

## 六、`BackgroundTasks` 里的数据库会话

```python
@app.post('/下单/')
async def 下单(数据: 订单入参, 后台: BackgroundTasks, 会话 = Depends(取会话)):
    单 = await 建订单(数据, 会话)
    后台.add_task(发短信, 单.id)
    return 成功()
```

**问题**：`发短信` 在响应后才执行 —— 那时依赖的 `会话` 已经关闭。

```python
async def 发短信(订单编号: int):
    # 自己开会话
    async with 会话工厂() as 会话:
        单 = await 会话.get(订单表, 订单编号)
        ...
```

**后台任务要用自己的会话。**

## 七、定时任务的「不重叠」

```python
async def 每十分钟():
    while True:
        起 = time.perf_counter()
        try:
            await 任务()
        except Exception:
            日志.exception('失败')
        耗时 = time.perf_counter() - 起
        # 睡「间隔 - 已用时间」，保证每 10 分钟一次
        await asyncio.sleep(max(0, 600 - 耗时))
```

```python
# 或者：跑完再睡固定时间（间隔不严格但不会重叠）
await asyncio.sleep(600)
```

**不要用 `asyncio.create_task(任务())` 在循环里** —— 任务没跑完就开下一个，会并发堆积。

## 八、几个坑

### 一、`BackgroundTasks` 里的异常没人接

```python
后台.add_task(发短信, 手机号)
```

`发短信` 抛错时 —— 只是打一条日志（Starlette 的默认行为），任务丢了。

**要自己 try/catch 并记录**。

### 二、`lifespan` 里的任务没 cancel

```python
@asynccontextmanager
async def 生命周期(app):
    任务 = asyncio.create_task(循环())
    yield
    # 忘了 任务.cancel()
```

进程退出时任务还在跑 —— 可能写一半数据。

```python
    yield
    任务.cancel()
    try:
        await 任务
    except asyncio.CancelledError:
        pass
```

### 三、`asyncio.sleep` 的精度

```python
await asyncio.sleep(600)
```

实际可能是 600.05 秒 —— 长期累积会漂移。

**对「必须在整点跑」的任务，要自己算下次时间**。

### 四、定时任务和 web 用同一个数据库连接池

```python
引擎 = create_async_engine(url, pool_size=20)
```

web 4 个 worker × 20 = 80，再加定时任务进程 20 = 100 —— 可能超数据库上限。

**定时任务用更小的池**：

```python
引擎 = create_async_engine(url, pool_size=2, max_overflow=0)
```

## 九、一个反思

最早我用 `BackgroundTasks` 发短信 —— 「反正发不出去也不影响下单」。

一次短信服务商故障，几百条短信在队列里（进程内存）—— 重启后全丢，用户没收到任何通知。

改成独立队列（有重试、有持久化）之后，服务商恢复后任务自动重发。

**「失败了会怎样」是选方案的第一个问题。**
""",
    标签=["FastAPI", "后台任务", "定时"],
)

加(
    "FastAPI 的 OpenAPI 文档定制",
    "fastapi",
    "2025-10-10",
    r"""
`/docs` 出来一堆接口，但看不出「哪个是干嘛的」。

## 一、基本信息

```python
app = FastAPI(
    title='超市购物 APP 接口',
    description='商品、购物车、订单、优惠券。',
    version='1.0.0',
    contact={'name': '我', 'email': '我@example.com'},
    license_info={'name': 'MIT'},
)
```

## 二、分组（tags）

```python
@app.get('/商品/', tags=['商品'], summary='商品列表')
async def 商品列表(): ...

@app.post('/订单/', tags=['订单'], summary='创建订单')
async def 下单(): ...
```

`/docs` 里按 tags 分组，能折叠。

**用 `APIRouter` 统一加**：

```python
路由 = APIRouter(prefix='/商品', tags=['商品'])

@路由.get('/')
async def 列表(): ...

@路由.get('/{编号}')
async def 详情(编号: int): ...

app.include_router(路由)
```

## 三、字段说明（Pydantic）

```python
from pydantic import BaseModel, Field


class 商品入参(BaseModel):
    名字: str = Field(
        ...,
        min_length=1,
        max_length=100,
        description='商品名，1-100 字',
        examples=['牛奶'],
    )
    价格分: int = Field(
        ...,
        gt=0,
        description='单价，单位：分',
        examples=[1050],
    )
    库存: int = Field(default=0, ge=0, description='剩余库存')
```

`/docs` 里能看到「描述」和「示例值」。

## 四、接口说明

```python
@app.get(
    '/商品/{编号}',
    summary='商品详情',
    description='按编号查一个上架商品。不存在返回 404。',
    response_description='商品对象',
    responses={
        404: {'description': '没有这个商品'},
        401: {'description': '未登录'},
    },
)
async def 商品详情(编号: int = Path(..., description='商品编号', ge=1)):
    ...
```

`responses` 能让文档列出「可能返回的错误」。

## 五、隐藏某些接口

```python
@app.get('/内部调试/', include_in_schema=False)
async def 调试(): ...
```

**内部接口不出现在文档里** —— 但能被调用（安全性靠权限，不靠隐藏）。

## 六、生产环境关掉 docs

```python
app = FastAPI(
    docs_url='/文档' if 配置.调试 else None,
    redoc_url=None,
    openapi_url='/接口结构.json' if 配置.调试 else None,
)
```

**生产不该暴露接口结构** —— 攻击者能省去摸索的工夫。

## 七、导出 OpenAPI JSON 给前端

```bash
curl http://127.0.0.1:8000/openapi.json > 接口结构.json
```

前端能用来生成类型：

```bash
npx openapi-typescript 接口结构.json -o src/types/api.ts
```

生成：

```ts
export interface paths {
  '/商品/{编号}': {
    get: {
      parameters: { path: { 编号: number } }
      responses: {
        200: { content: { 'application/json': components['schemas']['商品出参'] } }
      }
    }
  }
}
```

**后端改了接口 → 重新生成类型 → 前端编译报错指出哪里要改。**

## 八、CI 里检查文档有没有过期

```yaml
- name: 导出接口结构
  run: |
    python -c "
    from 主 import app
    import json
    print(json.dumps(app.openapi(), ensure_ascii=False, indent=2))
    " > 接口结构.json

- name: 检查有没有变化
  run: |
    git diff --exit-code 接口结构.json || {
      echo '接口结构变了，请提交更新后的 接口结构.json'
      exit 1
    }
```

**接口结构变了但没提交 → CI 失败** —— 强制同步。

## 九、几个坑

### 一、`title` 里有中文但乱码

```python
app = FastAPI(title='超市购物 APP 接口')
```

`/docs` 是 HTML，UTF-8 —— 一般没问题。但导出的 JSON 要确保 `ensure_ascii=False`。

### 二、`examples` 在旧版本 Pydantic 里叫 `example`

```python
# Pydantic v1
名字: str = Field(..., example='牛奶')

# Pydantic v2
名字: str = Field(..., examples=['牛奶'])
```

v2 里 `example` 会警告，要用 `examples`（列表）。

### 三、递归模型

```python
class 分类(BaseModel):
    名字: str
    子分类们: list['分类'] = []
```

要加 `model_rebuild()`（v2）：

```python
分类.model_rebuild()
```

否则 `/docs` 生成时可能报错。

### 四、文件上传的文档

```python
@app.post('/上传/')
async def 上传(文件: UploadFile = File(...)):
    ...
```

FastAPI 会正确标成 `multipart/form-data` —— 但示例里看不到「该传什么文件」。

```python
async def 上传(
    文件: UploadFile = File(..., description='图片，jpg/png/webp，最大 10MB'),
):
```

## 十、一个反思

最早我觉得 `/docs` 是「附带产物」—— 自动生成的，不用管。

后来真的用它对接口：

- 加了 `description` 和 `examples` 之后，前端不用问「这个字段什么单位」
- 加了 `responses` 之后，前端知道要处理哪些错误
- 导出的 `openapi.json` 能生成 TS 类型 —— 字段改了编译就报错

**自动生成的文档也要「填内容」才真正有用。**
""",
    标签=["FastAPI", "OpenAPI", "文档"],
)

输出 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_清单_46.json")
with open(输出, "w", encoding="utf-8") as f:
    json.dump(清单, f, ensure_ascii=False, indent=2)

print(f"生成 {输出}  共 {len(清单)} 篇")
总 = 0
for 项 in 清单:
    字 = len(re.sub(r"\s", "", 项["正文"]))
    总 += 字
    print(f"  {项['日期']}  {项['分类']:12} {字:5}字  {项['标题']}")
print(f"\n共 {总} 字")
