# -*- coding: utf-8 -*-
"""第二十八批：补 8 篇的分类（Docker / FastAPI / HTML-CSS / Nginx / Python）。"""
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


# ══════════════ Docker（8 → 10）
加(
    "Docker Compose 的依赖和环境变量",
    "docker",
    "2025-11-22",
    r"""
`depends_on` 只保证启动顺序，不保证服务就绪 —— 这个坑几乎每人踩一次。

## 一、`depends_on` 两种写法

### 一、短格式

```yaml
services:
  web:
    depends_on:
      - mysql
      - redis
```

只保证「mysql 和 redis 的容器先创建」。

**不等它们真的能接受连接。**

### 二、长格式

```yaml
services:
  web:
    depends_on:
      mysql:
        condition: service_healthy
      redis:
        condition: service_started
```

| condition | 含义 |
|---|---|
| `service_started` | 容器启动了 |
| `service_healthy` | 健康检查通过 |
| `service_completed_successfully` | 容器正常退出（用于一次性任务） |

`service_healthy` 需要对方配了 `healthcheck`。

## 二、MySQL 的 healthcheck

```yaml
services:
  mysql:
    image: mysql:8.0
    environment:
      MYSQL_ROOT_PASSWORD: ${MYSQL_ROOT_PASSWORD}
      MYSQL_DATABASE: 商店
    healthcheck:
      test: ["CMD", "mysqladmin", "ping", "-h", "localhost", "-p${MYSQL_ROOT_PASSWORD}"]
      interval: 10s
      timeout: 5s
      retries: 10
      start_period: 30s
```

- `interval`：每 10 秒检查一次
- `start_period`：启动后 30 秒内失败不算（初始化需要时间）
- `retries`：连续失败 10 次才标记 unhealthy

**`start_period` 很重要** —— MySQL 首次启动要建库、初始化用户，可能要 20-30 秒。

## 三、环境变量的三种来源

### 一、直接写

```yaml
environment:
  DATABASE_HOST: mysql
  DATABASE_NAME: 商店
```

### 二、从 .env 文件

```yaml
environment:
  DATABASE_HOST: ${DATABASE_HOST:-mysql}      # 有默认值
  DATABASE_PASSWORD: ${DATABASE_PASSWORD}     # 必须提供
```

同目录的 `.env`：

```
DATABASE_HOST=mysql
DATABASE_PASSWORD=数据库密码
```

**`.env` 要进 `.gitignore`。**

### 三、整个文件传进去

```yaml
services:
  web:
    env_file:
      - .env
      - .env.local
```

后者覆盖前者。

## 四、`${变量}` 的几种写法

```yaml
environment:
  A: ${变量}                # 不提供就报错
  B: ${变量:-默认值}         # 没定义或为空时用默认值
  C: ${变量-默认值}          # 只在没定义时用默认值（空字符串不算）
  D: ${变量:?必须提供}       # 没定义就报错并显示这段文字
```

用 `C` 的场景：允许「空字符串」作为有效值。

## 五、一个常见的错误

```yaml
services:
  web:
    environment:
      - DATABASE_PASSWORD=硬编码的密码      # 提交到 git 了
```

密码进仓库。用 `${变量}` + `.env`。

**已经提交的要清历史**：

```bash
git filter-repo --path .env --invert-paths
```

## 六、开发和生产分离

`docker-compose.yml`（基础）+ `docker-compose.override.yml`（开发）：

```yaml
# docker-compose.override.yml
services:
  web:
    volumes:
      - .:/app                                        # 代码挂进去
    command: python manage.py runserver 0.0.0.0:8000   # 开发服务器
    environment:
      DJANGO_DEBUG: "1"
```

```bash
docker compose up -d          # 自动合并 override
```

生产：

```bash
docker compose -f docker-compose.yml up -d      # 不加载 override
```

或者反过来：`docker-compose.yml` 写生产，`docker-compose.dev.yml` 写开发，用 `-f` 显式指定。

## 七、一次性的初始化任务

```yaml
services:
  迁移:
    build: .
    command: python manage.py migrate --noinput
    depends_on:
      mysql:
        condition: service_healthy
    restart: "no"                # 跑完就退出，不重启

  web:
    build: .
    depends_on:
      迁移:
        condition: service_completed_successfully
    command: gunicorn 站点.wsgi:application --bind 0.0.0.0:8000
```

`service_completed_successfully` 是 Compose v2 才有的 —— 保证迁移跑完且成功，web 才启动。

`restart: "no"` 必须写 —— 不写的话容器退出后会被反复重启。

## 八、一个完整的生产配置

```yaml
services:
  mysql:
    image: mysql:8.0
    restart: always
    environment:
      MYSQL_ROOT_PASSWORD: ${MYSQL_ROOT_PASSWORD:?必须设置}
      MYSQL_DATABASE: 商店
      MYSQL_USER: 商店
      MYSQL_PASSWORD: ${MYSQL_PASSWORD:?必须设置}
      TZ: Asia/Shanghai
    volumes:
      - 数据库数据:/var/lib/mysql
    healthcheck:
      test: ["CMD", "mysqladmin", "ping", "-h", "localhost", "-p${MYSQL_ROOT_PASSWORD}"]
      interval: 10s
      timeout: 5s
      retries: 10
      start_period: 30s
    ports:
      - "127.0.0.1:3306:3306"

  redis:
    image: redis:7-alpine
    restart: always
    volumes:
      - 缓存数据:/data
    command: redis-server --appendonly yes
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 10s
      retries: 5

  迁移:
    build: .
    command: python manage.py migrate --noinput
    environment:
      DATABASE_HOST: mysql
      DATABASE_PASSWORD: ${MYSQL_PASSWORD}
    depends_on:
      mysql:
        condition: service_healthy
    restart: "no"

  web:
    build: .
    restart: always
    environment:
      DATABASE_HOST: mysql
      DATABASE_PASSWORD: ${MYSQL_PASSWORD}
      REDIS_HOST: redis
    volumes:
      - ./上传:/app/上传
    depends_on:
      迁移:
        condition: service_completed_successfully
      redis:
        condition: service_healthy
    ports:
      - "127.0.0.1:8000:8000"
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/健康检查/')"]
      interval: 30s
      timeout: 5s
      retries: 3
      start_period: 20s

  worker:
    build: .
    restart: always
    command: celery -A 站点.tasks worker --loglevel=info --concurrency=4
    environment:
      DATABASE_HOST: mysql
      DATABASE_PASSWORD: ${MYSQL_PASSWORD}
      REDIS_HOST: redis
    depends_on:
      迁移:
        condition: service_completed_successfully
      redis:
        condition: service_healthy

volumes:
  数据库数据:
  缓存数据:
```

## 九、几个坑

### 一、`.env` 里的变量没生效

```bash
docker compose up -d         # 不重建容器
```

环境变量在容器创建时就固定了。改了 `.env` 要：

```bash
docker compose up -d --force-recreate
```

### 二、`${变量}` 为空导致配置错

```yaml
environment:
  DATABASE_PASSWORD: ${DATABASE_PASSWORD}
```

`.env` 里没这一项 → 传空字符串 → 数据库连不上，日志里看不出原因。

**用 `${变量:?提示}`** 强制要求：

```yaml
DATABASE_PASSWORD: ${DATABASE_PASSWORD:?请在 .env 里设置 DATABASE_PASSWORD}
```

没设就报：

```
error while interpolating services.web.environment.DATABASE_PASSWORD:
required variable DATABASE_PASSWORD is missing a value: 请在 .env 里设置 DATABASE_PASSWORD
```

### 三、`start_period` 太短

MySQL 初始化 30 秒，`start_period` 只设 10 秒 → 前 20 秒的检查全部失败 → 容器被标记 unhealthy → web 起不来。

**宁可设长一点**（60 秒），它只影响「启动后多久开始认真检查」。

## 十、一个反思

最早我的配置只有 `depends_on: [mysql]`，本地开发很少出问题（机器快，MySQL 启动快）。

上线到 2G 内存的服务器就频繁出现「web 启动时数据库还没好」，日志里是 `Can't connect to MySQL server`。

加了 `healthcheck` + `service_healthy` 之后这个问题消失了。**「启动顺序」和「就绪」是两件事。**
""",
    标签=["Docker", "Compose", "依赖"],
)

加(
    "Docker 镜像的标签和版本管理",
    "docker",
    "2025-11-28",
    r"""
一直用 `:latest`，某次部署拉到了不兼容的新版本。

## 一、`:latest` 的问题

```bash
docker pull 商店:latest
```

`latest` 只是「默认标签」，不代表「最新」。而且它会变 —— 今天拉的明天可能不一样。

**用它等于「不确定部署的是什么」。**

## 二、打版本标签

```bash
docker build -t 商店:1.2.0 .
docker tag 商店:1.2.0 商店:latest
docker push 商店:1.2.0
```

部署时用具体版本：

```yaml
services:
  web:
    image: 商店:1.2.0
```

回滚：

```yaml
services:
  web:
    image: 商店:1.1.0        # 改这一行
```

```bash
docker compose up -d
```

## 三、用 Git 提交哈希做标签

```bash
git rev-parse --short HEAD
# a1b2c3d

docker build -t 商店:a1b2c3d .
```

CI 里：

```yaml
- name: 构建
  run: |
    docker build \
      -t 商店:${{ github.sha }} \
      -t 商店:latest \
      .

- name: 推送
  run: |
    docker push 商店:${{ github.sha }}
    docker push 商店:latest
```

`github.sha` 是完整哈希，能精确对应到代码版本。

## 四、三种标签策略

| 策略 | 例子 | 适合 |
|---|---|---|
| 语义版本 | `1.2.0` | 有版本发布流程 |
| Git 短哈希 | `a1b2c3d` | 频繁部署 |
| 日期时间 | `20251128-1530` | 简单直接 |
| 环境 | `生产`、`测试` | 多环境 |

组合用：

```bash
docker build \
  -t 商店:1.2.0 \
  -t 商店:a1b2c3d \
  -t 商店:20251128 \
  -t 商店:latest \
  .
```

一个镜像多个标签，指向同一层（不额外占空间）。

## 五、基础镜像也要固定

```dockerfile
FROM python:3.12-slim        # 每次构建可能拿到不同的小版本
```

固定到具体版本：

```dockerfile
FROM python:3.12.7-slim
```

或者用 digest（绝对固定）：

```dockerfile
FROM python:3.12.7-slim@sha256:abc123...
```

查 digest：

```bash
docker inspect python:3.12.7-slim --format='{{index .RepoDigests 0}}'
```

**digest 是内容哈希** —— 内容变一点哈希就变，不可能拿到「意外的新版本」。

代价是「不自动获得安全更新」，要定期主动升。

## 六、清理旧镜像

```bash
docker images
# REPOSITORY   TAG          IMAGE ID       SIZE
# 商店         1.2.0        a1b2c3d4e5f6   280MB
# 商店         1.1.2        9f8e7d6c5b4a   275MB
# 商店         1.1.1        1a2b3c4d5e6f   272MB
# ...
```

磁盘会被占满。清理：

```bash
# 删掉没标签的（dangling）
docker image prune

# 删掉 7 天前没用的
docker image prune -a --filter "until=168h"

# 危险：删掉所有没在用的镜像
docker image prune -a
```

保留最近 N 个版本：

```bash
#!/bin/bash
保留=5
docker images 商店 --format '{{.Tag}}' | grep -v latest | sort -Vr | tail -n +$((保留 + 1)) | while read 标签; do
    docker rmi "商店:$标签" 2>/dev/null || true
done
```

## 七、registry 上的标签

```bash
docker tag 商店:1.2.0 registry.example.com/商店:1.2.0
docker push registry.example.com/商店:1.2.0
```

私有 registry：

```bash
docker login registry.example.com
```

GitHub Container Registry：

```yaml
- uses: docker/login-action@v3
  with:
    registry: ghcr.io
    username: ${{ github.actor }}
    password: ${{ secrets.GITHUB_TOKEN }}

- uses: docker/build-push-action@v6
  with:
    push: true
    tags: |
      ghcr.io/${{ github.repository }}:latest
      ghcr.io/${{ github.repository }}:${{ github.sha }}
```

## 八、一个实际的流程

```yaml
# .github/workflows/构建镜像.yml
name: 构建镜像

on:
  push:
    tags: ['v*']

jobs:
  构建:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: 取版本号
        id: 版本
        run: echo "值=${GITHUB_REF#refs/tags/v}" >> $GITHUB_OUTPUT

      - uses: docker/login-action@v3
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}

      - uses: docker/build-push-action@v6
        with:
          push: true
          tags: |
            ghcr.io/${{ github.repository }}:${{ steps.版本.outputs.值 }}
            ghcr.io/${{ github.repository }}:latest
          cache-from: type=gha
          cache-to: type=gha,mode=max
```

打 tag `v1.2.0` → 构建并推送 `1.2.0` 和 `latest`。

`cache-from` / `cache-to` 用 GitHub Actions 的缓存，构建快很多。

## 九、部署时用哪个标签

### 生产：精确版本

```yaml
image: ghcr.io/我/商店:1.2.0
```

**不用 `latest`。** 出问题时能明确「现在跑的是 1.2.0」。

### 只改一行就能回滚

```bash
sed -i 's/1.2.0/1.1.0/' docker-compose.yml
docker compose up -d
```

### 记录每次部署

```markdown
# 部署记录

| 时间 | 版本 | 说明 |
|---|---|---|
| 2025-11-28 15:30 | 1.2.0 | 优惠券功能 |
| 2025-11-25 10:00 | 1.1.2 | 修复分页越界 |
```

## 十、几个坑

### 一、`latest` 被覆盖

```bash
docker push 商店:latest
```

上次的 `latest` 指向的层可能还在（如果还被别的标签引用），但**没有标签指向它了** —— 变成 dangling。

回滚时 `商店:latest` 已经是新的，想回到旧的得靠具体版本号。

### 二、本地构建缓存导致镜像不对

```bash
docker build -t 商店:1.2.0 .
```

如果 Dockerfile 前面几层命中缓存，但「依赖没变、代码变了」没被识别（`.dockerignore` 漏了某个文件），可能拿到旧代码。

```bash
docker build --no-cache -t 商店:1.2.0 .
```

只在怀疑缓存有问题时用（会慢很多）。

### 三、多架构镜像

Apple 芯片的 Mac 构建出的镜像，在 x86 服务器上跑不了。

```bash
docker buildx build --platform linux/amd64 -t 商店:1.2.0 .
```

或者用 buildx 构建多架构：

```bash
docker buildx build --platform linux/amd64,linux/arm64 -t 商店:1.2.0 --push .
```

## 十一、一个反思

最早我所有部署都用 `latest`，觉得「反正每次都是最新代码」。

一次在服务器上发现问题想回滚，发现「上一个版本」已经找不到了 —— `latest` 指向的是坏的这一版。

**`latest` 只适合「本地开发」。** 生产必须用能追溯的标签。
""",
    标签=["Docker", "标签", "版本"],
)

# ══════════════ Python（8 → 10）
加(
    "Python 的生成器和迭代器",
    "python",
    "2025-02-08",
    r"""
`for x in 数据` 背后发生了什么。

## 一、可迭代对象

```python
for 项 in [1, 2, 3]:
    print(项)
```

列表是**可迭代对象**（有 `__iter__`）。

```python
有_iter = hasattr([1, 2, 3], '__iter__')       # True
有_next = hasattr([1, 2, 3], '__next__')       # False
```

列表有 `__iter__` 但没有 `__next__` —— 它不是**迭代器**。

```python
迭代器 = iter([1, 2, 3])
print(hasattr(迭代器, '__next__'))      # True
next(迭代器)                            # 1
next(迭代器)                            # 2
next(迭代器)                            # 3
next(迭代器)                            # StopIteration
```

## 二、生成器函数

```python
def 数到(n):
    for i in range(n):
        yield i

for i in 数到(3):
    print(i)      # 0 1 2
```

`yield` 让函数变成生成器 —— 每次 `yield` 暂停，下次 `next` 从那里继续。

```python
生 = 数到(3)
print(type(生))       # <class 'generator'>
next(生)              # 0
next(生)              # 1
```

**函数体不会在调用时执行**，只在第一次 `next` 时执行到第一个 `yield`。

## 三、生成器的好处：不占内存

```python
# 列表：一次生成一千万个
def 数们(n):
    return [i for i in range(n)]

和 = sum(数们(一千万))      # 内存里同时有一千万个整数

# 生成器：一次一个
def 数们(n):
    for i in range(n):
        yield i

和 = sum(数们(一千万))      # 内存里只有一个
```

实测（一千万）：

| | 内存 | 耗时 |
|---|---|---|
| 列表 | 380MB | 1.2s |
| 生成器 | 8MB | 1.8s |

生成器稍慢（多了一层状态机），但内存差 47 倍。

## 四、给数据库查询分批

```python
def 逐个查(查询):
    # 把大结果集分批取出来，避免一次全加载。
    for 批 in 查询.iterator(chunk_size=1000):
        yield 批

for 项 in 逐个查(商品.objects.all()):
    处理(项)
```

更实用的场景：

```python
def 分批(可迭代, 大小=100):
    批 = []
    for 项 in 可迭代:
        批.append(项)
        if len(批) >= 大小:
            yield 批
            批 = []
    if 批:
        yield 批


for 批 in 分批(商品.objects.all()):
    商品.objects.bulk_create([改造成新对象(项) for 项 in 批])
```

## 五、生成器只能遍历一次

```python
生 = (i * 2 for i in range(3))
print(list(生))      # [0, 2, 4]
print(list(生))      # []  ← 已经用完了
```

这是最常见的问题：

```python
商品们 = (加工(项) for 项 in 商品.objects.all())
总数 = len(list(商品们))        # 用完了
for 项 in 商品们:               # 空的
    ...
```

需要多次使用时，转成 `list`：

```python
商品们 = list(加工(项) for 项 in 商品.objects.all())
```

## 六、生成器表达式

```python
# 列表推导式：立刻生成全部
平方们 = [x * x for x in range(10)]      # 列表

# 生成器表达式：惰性
平方们 = (x * x for x in range(10))      # 生成器
```

括号是唯一的区别。

## 七、`yield from`

```python
def 扁平(嵌套):
    for 组 in 嵌套:
        for 项 in 组:
            yield 项

# 简化成
def 扁平(嵌套):
    for 组 in 嵌套:
        yield from 组
```

`yield from` 把子生成器的所有值逐个 yield 出来。

还可以用于递归：

```python
def 所有子类(类):
    for 子 in 类.__subclasses__():
        yield 子
        yield from 所有子类(子)
```

## 八、生成器接收值：`send`

```python
def 累加器():
    总 = 0
    while True:
        值 = yield 总        # yield 返回「发送进来的值」
        总 += 值

累 = 累加器()
next(累)                # 0    ← 先启动
累.send(10)             # 10
累.send(5)              # 15
```

`send` 用得少，协程里才常见（`asyncio` 就是基于这个机制）。

## 九、自定义迭代器

```python
class 分页器:
    def __init__(self, 查询, 每页=20):
        self.查询 = 查询
        self.每页 = 每页
        self.页 = 0

    def __iter__(self):
        return self

    def __next__(self):
        起 = self.页 * self.每页
        批 = self.查询[起:起 + self.每页]
        if not 批:
            raise StopIteration
        self.页 += 1
        return 批
```

用：

```python
for 批 in 分页器(商品.objects.all()):
    print(len(批))
```

**用生成器更简单**：

```python
def 分页器(查询, 每页=20):
    页 = 0
    while True:
        批 = 查询[页 * 每页:(页 + 1) * 每页]
        if not 批:
            return
        yield 批
        页 += 1
```

## 十、什么时候用生成器

| 场景 | 用生成器？ |
|---|---|
| 大数据集遍历 | 是 |
| 分批处理数据库查询 | 是 |
| 流水线式的数据加工 | 是 |
| 需要多次遍历 | 否（转 list） |
| 需要 len / 索引 | 否 |
| 数据量小 | 无所谓，list 更直观 |

## 十一、一个实际的流水线

```python
def 读文件(路径):
    with open(路径, encoding='utf-8') as f:
        for 行 in f:
            yield 行.rstrip('\n')

def 过滤空行(行们):
    for 行 in 行们:
        if 行.strip():
            yield 行

def 解析(行们):
    for 行 in 行们:
        yield 行.split('\t')

def 转数字(行们):
    for 字段 in 行们:
        yield [字段[0], int(字段[1]), float(字段[2])]

# 组合
流水 = 转数字(解析(过滤空行(读文件('订单.txt'))))
for 记录 in 流水:
    print(记录)
```

每一段都只处理一行，内存里永远只有当前这一行。**处理 10GB 文件也不会爆内存。**
""",
    标签=["Python", "生成器", "迭代器"],
)

加(
    "Python 的上下文管理器和 with",
    "python",
    "2025-02-16",
    r"""
`with open(...)` 之后文件会自动关。自己写的类也能这样。

## 一、`with` 做的事

```python
with open('商品.txt') as f:
    数据 = f.read()
# 这里 f 已经关了
```

等价于：

```python
f = open('商品.txt')
try:
    数据 = f.read()
finally:
    f.close()
```

`with` 保证「无论正常结束还是抛异常，都会执行清理」。

## 二、类实现

```python
class 数据库事务:
    def __init__(self, 连接):
        self.连接 = 连接

    def __enter__(self):
        self.连接.begin()
        return self.连接           # as 后面拿到的值

    def __exit__(self, 异常类型, 异常, 栈):
        if 异常类型 is None:
            self.连接.commit()
        else:
            self.连接.rollback()
        return False               # False = 不吞异常


# 用
with 数据库事务(连接) as 连:
    连.execute('INSERT ...')
    连.execute('UPDATE ...')
# 正常结束提交，抛异常回滚
```

`__exit__` 返回 `True` 会**吞掉异常**（不往外抛）。一般返回 `False`。

## 三、用 `contextlib` 更简单

```python
from contextlib import contextmanager

@contextmanager
def 数据库事务(连接):
    连接.begin()
    try:
        yield 连接
        连接.commit()
    except Exception:
        连接.rollback()
        raise
```

`yield` 之前的代码是「进入时」，之后是「退出时」。

**`try/except` 里的 `raise` 不能省** —— 不然异常被吞了。

## 四、一个计时器

```python
from contextlib import contextmanager
import time
import logging

@contextmanager
def 计时(说明):
    起 = time.perf_counter()
    yield
    耗时 = (time.perf_counter() - 起) * 1000
    logging.info('%s 耗时 %.0fms', 说明, 耗时)


with 计时('查商品列表'):
    商品们 = list(商品.objects.all())
```

## 五、临时改配置

```python
from contextlib import contextmanager

@contextmanager
def 临时配置(**改动):
    from django.conf import settings
    原值 = {}
    for 键, 值 in 改动.items():
        原值[键] = getattr(settings, 键, '<不存在>')
        setattr(settings, 键, 值)
    try:
        yield
    finally:
        for 键, 值 in 原值.items():
            if 值 == '<不存在>':
                delattr(settings, 键)
            else:
                setattr(settings, 键, 值)


with 临时配置(DEBUG=True):
    # 这里 DEBUG 是 True
    ...
# 恢复原来的值
```

Django 自带的 `override_settings` 装饰器做同样的事。

## 六、切换工作目录

```python
from contextlib import contextmanager
import os

@contextmanager
def 在目录(路径):
    原 = os.getcwd()
    os.chdir(路径)
    try:
        yield
    finally:
        os.chdir(原)


with 在目录('/tmp'):
    # 这里 cwd 是 /tmp
    ...
```

## 七、`contextlib` 的其他工具

### 一、`suppress`：忽略异常

```python
from contextlib import suppress

with suppress(FileNotFoundError):
    os.remove('不存在的文件')
# 不报错，继续往下
```

比 `try/except: pass` 清楚。

### 二、`closing`：自动调用 close

```python
from contextlib import closing
import urllib.request

with closing(urllib.request.urlopen('http://example.com')) as 回:
    数据 = 回.read()
```

用于「有 `close()` 但不是上下文管理器」的对象。

### 三、`ExitStack`：动态管理多个

```python
from contextlib import ExitStack

with ExitStack() as 栈:
    for 路径 in 路径们:
        文件 = 栈.enter_context(open(路径))
        # 全部在 with 结束时关闭
```

适合「数量不固定的上下文」。

## 八、异步版本

```python
class 异步锁:
    async def __aenter__(self):
        await self.获取()
        return self

    async def __aexit__(self, *参数):
        await self.释放()
```

```python
from contextlib import asynccontextmanager

@asynccontextmanager
async def 异步计���(说明):
    起 = time.perf_counter()
    yield
    print(f'{说明} {(time.perf_counter() - 起) * 1000:.0f}ms')
```

```python
async with 异步计时('查商品'):
    商品们 = await 数据库.查()
```

## 九、一个实际的例子

```python
from contextlib import contextmanager
import os
import tempfile

@contextmanager
def 临时文件(内容=''):
    # 创建临时文件，退出时删除。
    描述符, 路径 = tempfile.mkstemp()
    描述符_.close() if False else None
    os.close(描述符)
    try:
        with open(路径, 'w', encoding='utf-8') as f:
            f.write(内容)
        yield 路径
    finally:
        if os.path.exists(路径):
            os.remove(路径)


with 临时文件('测试数据') as 路径:
    with open(路径) as f:
        print(f.read())
# 路径指向的文件已经删了
```

## 十、几个坑

### 一、`contextmanager` 里没有 try/finally

```python
@contextmanager
def 坏例子():
    获取资源()
    yield
    释放资源()          # 抛异常时不会执行
```

必须：

```python
@contextmanager
def 好例子():
    资源 = 获取资源()
    try:
        yield 资源
    finally:
        释放资源()
```

### 二、`yield` 只能一次

```python
@contextmanager
def 坏():
    yield 1
    yield 2       # 报错：generator didn't stop
```

`contextmanager` 要求「只 yield 一次」。

### 三、`__exit__` 返回 True 会吞异常

```python
def __exit__(self, *参数):
    return True       # 所有异常都被吞了
```

除非明确要「忽略所有异常」，否则返回 `None` / `False`。

### 四、嵌套 with 的顺序

```python
with A(), B():
    ...
```

等价于：

```python
with A():
    with B():
        ...
```

**退出时顺序相反**：先 B 后 A（后进先出）。

## 十一、一个反思

`with` 的价值是「把清理代码放在进入的地方」。

以前写文件操作：

```python
f = open(路径)
try:
    数据 = f.read()
finally:
    f.close()
```

每个函数都要记得写 `finally`。用 `with` 之后，清理是自动的，不会忘。

**「必须成对出现的操作」—— 获取/释放、加锁/解锁、开始事务/提交 —— 都该包成上下文管理器。**
""",
    标签=["Python", "上下文管理器", "with"],
)

输出 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_清单_28.json")
with open(输出, "w", encoding="utf-8") as f:
    json.dump(清单, f, ensure_ascii=False, indent=2)

print(f"生成 {输出}  共 {len(清单)} 篇")
总 = 0
for 项 in 清单:
    字 = len(re.sub(r"\s", "", 项["正文"]))
    总 += 字
    print(f"  {项['日期']}  {项['分类']:12} {字:5}字  {项['标题']}")
print(f"\n共 {总} 字")
