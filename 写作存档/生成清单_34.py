# -*- coding: utf-8 -*-
"""第三十四批：补构建与包管理（9）+ Docker（10）+ FastAPI（10）+ HTML-CSS（10）+ Nginx（10）+ Node.js（10）。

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


# ══════════════ 构建与包管理（9 → 12）
加(
    "webpack 和 Vite 的区别：为什么 Vite 快",
    "构建工具",
    "2024-08-15",
    r"""
同一个项目，webpack 冷启动 45 秒，Vite 1.2 秒。

## 一、webpack 的工作方式

```
启动 → 从入口开始，递归解析所有 import
     → 把每个模块用 loader 处理（babel、css、图片）
     → 打包成 bundle.js
     → 启动 dev server
```

**必须先打包完才能访问。** 项目越大，启动越慢。

改一行代码：webpack 要重新构建那个模块和它的依赖链，然后推送给浏览器。

## 二、Vite 的工作方式

```
启动 → 启动 dev server（几乎瞬间）
     → 浏览器请求 index.html
     → 浏览器请求 /src/main.js
     → Vite 现场编译这一个文件，返回
     → 浏览器遇到 import，再请求下一个
```

**不打包，按需编译。** 浏览器原生支持 ESM（`<script type="module">`），Vite 只需要拦截每个请求、现场转译。

冷启动从「打包时间」变成「启动一个 HTTP 服务器的时间」。

## 三、依赖预构建

```bash
vite
```

```
VITE v5.0.0  ready in 412 ms

➜  Local:   http://localhost:5173/
➜  Network: use --host to expose

  ➜  new dependencies optimized: vue, axios
```

第一次启动时 Vite 会做一次「依赖预构建」：

1. 把 `node_modules` 里的 CommonJS 包（`require` 语法）转成 ESM
2. 把一个包里的几十个文件合并成一个（减少请求数）
3. 结果缓存在 `node_modules/.vite`

之后启动就跳过了。

## 四、一个实际的对比

同一个项目（约 300 个模块）：

| | webpack 5 | Vite 5 |
|---|---|---|
| 冷启动 | 45s | 1.2s |
| 热更新（改一行） | 1.8s | 0.08s |
| 生产构建 | 38s | 22s |

热更新差 22 倍。

## 五、Vite 为什么热更新快

webpack 的 HMR 要「重新构建改动的模块 → 沿着依赖图向上找需要更新的边界 → 推送」。

Vite 的做法：

1. 只让「改动的那个模块」失效
2. 浏览器重新请求那个文件（带时间戳）
3. 走 ESM 的模块替换

**不需要遍历依赖图**，所以耗时和项目大小基本无关。

## 六、生产构建还是要打包

```bash
npm run build
```

Vite 生产构建用的是 Rollup：

```
dist/index-a1b2c3.js    180KB
dist/index-d4e5f6.css    42KB
```

**开发用 ESM（快），生产用打包（小）。** 两个阶段用不同策略。

## 七、什么时候 webpack 更合适

| 情况 | 选择 |
|---|---|
| 老项目（webpack 配置已经跑通） | 别换 |
| 需要非常特殊的 loader（某些老框架） | webpack |
| 需要 Module Federation 高级用法 | webpack（Vite 也有但生态弱） |
| 新项目 | Vite |

**「换构建工具」的成本往往大于收益** —— 除非启动慢到影响开发节奏。

## 八、Vite 的兼容性

开发时依赖浏览器原生 ESM：

| 浏览器 | 支持 |
|---|---|
| Chrome 61+ | 是 |
| Firefox 60+ | 是 |
| Safari 10.1+ | 是 |
| IE 11 | **不支持** |

要支持 IE 就用 webpack（或者 Vite 的 `@vitejs/plugin-legacy`，但它会拖慢构建）。

**2024 年之后新项目基本不用考虑 IE。**

## 九、几个坑

### 一、`require` 在 Vite 里不能用

```js
const 图 = require('./图.png')      // 报错
```

```js
import 图 from './图.png'           // 对
```

或者：

```js
const 图 = new URL('./图.png', import.meta.url).href
```

### 二、`process.env` 在 Vite 里不存在

```js
process.env.NODE_ENV       // undefined
```

```js
import.meta.env.MODE
import.meta.env.DEV
import.meta.env.VITE_接口地址
```

### 三、`__dirname` 不可用

```js
// vite.config.js 是 Node 环境，可以用
import path from 'node:path'
path.resolve(__dirname, 'src')

// 但业务代码里（浏览器环境）不行
```

## 十、一个反思

最早我按教程配 webpack —— `entry`、`output`、`module.rules`、`plugins`、`optimization`，一百多行。

换到 Vite 之后配置文件只有十行。**不是因为 Vite 更强，是因为它把「开发时不需要打包」这件事想明白了。**
""",
    标签=["Vite", "webpack", "构建"],
)

加(
    "ESLint 和 Prettier 怎么配才不打架",
    "构建工具",
    "2024-07-20",
    r"""
两个都装，保存时格式被改两遍，最后还是报错。

## 一、职责划分

| | 管什么 |
|---|---|
| ESLint | 代码质量（未使用变量、可能的 bug、风格规则） |
| Prettier | 代码格式（缩进、引号、换行、分号） |

**格式交给 Prettier，逻辑交给 ESLint。** 让 ESLint 管格式就是打架的根源。

## 二、最简配置

```bash
npm i -D eslint prettier eslint-config-prettier
```

```js
// eslint.config.js（ESLint 9 的 flat config）
import js from '@eslint/js'
import prettier从 from 'eslint-config-prettier'

export default [
  js.configs.recommended,
  prettier从,        // 关掉和 Prettier 冲突的规则
  {
    rules: {
      'no-unused-vars': 'warn',
      'no-console': ['warn', { allow: ['warn', 'error'] }],
    },
  },
]
```

`eslint-config-prettier` 唯一的作用是「关掉 ESLint 里所有和格式相关的规则」。

## 三、Prettier 配置

```json
// .prettierrc
{
  "semi": false,
  "singleQuote": true,
  "printWidth": 100,
  "tabWidth": 2,
  "trailingComma": "all"
}
```

```json
// .prettierignore
node_modules
dist
静态/第三方
*.min.js
```

## 四、编辑器统一

`.editorconfig`（大部分编辑器都读）：

```ini
root = true

[*]
charset = utf-8
indent_style = space
indent_size = 2
end_of_line = lf
insert_final_newline = true
trim_trailing_whitespace = true

[*.md]
trim_trailing_whitespace = false
```

`end_of_line = lf` 很重要 —— Windows 上是 `crlf`，会导致整个文件显示为「改动过」。

## 五、保存时自动格式化

VS Code 的 `.vscode/settings.json`：

```json
{
  "editor.formatOnSave": true,
  "editor.defaultFormatter": "esbenp.prettier-vscode",
  "editor.codeActionsOnSave": {
    "source.fixAll.eslint": "explicit"
  }
}
```

**顺序**：先 ESLint 修自动能修的，再 Prettier 统一格式。

## 六、脚本

```json
{
  "scripts": {
    "lint": "eslint . --fix",
    "format": "prettier --write .",
    "检查": "npm run lint && npm run format -- --check"
  }
}
```

`prettier --check` 只检查不改，用于 CI。

## 七、几个常见的冲突

### 一、缩进

```
ESLint: indent: [2, 2]        → 2 空格
Prettier: tabWidth: 4         → 4 空格
```

**删掉 ESLint 的 `indent` 规则**，只用 Prettier 的。

### 二、引号

```
ESLint: quotes: [2, 'double']
Prettier: singleQuote: true
```

同理，删掉 ESLint 的 `quotes`。

### 三、换行

```
ESLint: max-len: [2, 80]
Prettier: printWidth: 100
```

删掉 ESLint 的 `max-len`。

### 四、分号

```
ESLint: semi: [2, 'always']
Prettier: semi: false
```

删掉 ESLint 的 `semi`。

**规律：`eslint-config-prettier` 会帮你关掉这一批。**

## 八、Vue 项目

```bash
npm i -D eslint-plugin-vue vue-eslint-parser
```

```js
// eslint.config.js
import js from '@eslint/js'
import vue from 'eslint-plugin-vue'
import prettier从 from 'eslint-config-prettier'

export default [
  js.configs.recommended,
  ...vue.configs['flat/recommended'],
  prettier从,
  {
    files: ['**/*.vue'],
    languageOptions: {
      parser: vue.configs['flat/base'].parser,
    },
  },
]
```

## 九、CI 里跑

```yaml
- run: npm run lint
- run: npx prettier --check .
```

prettier `--check` 不过就说明「有人没格式化就提交了」。

**配合 Git hooks 更好**（提交前自动格式化）。

## 十、几个坑

### 一、一个文件被两个工具改

```
保存 → Prettier 格式化 → ESLint 又改回来 → 循环
```

删掉 ESLint 的格式规则就解决。

### 二、`eslint --fix` 改了业务逻辑

```js
// 原来
if (甲) { 做A() } else { 做B() }

// eslint --fix 之后（如果配了 no-else-return）
if (!甲) { 做B(); return }
做A()
```

某些规则会改变控制流。**`--fix` 之后要看一眼 diff。**

### 三、大文件格式化产生巨大 diff

第一次引入 Prettier 时，整个项目都在变 —— PR 里几千行改动，没法审。

**分两步**：

1. 单独一个 PR「引入 Prettier + 全量格式化」（只看「有没有改逻辑」，不看格式）
2. 之后的 PR 才正常审

并在 `.git-blame-ignore-revs` 里标记那次提交，让 `git blame` 跳过它。

## 十一、一个反思

最早我让 ESLint 管一切 —— 两百多条规则，`eslint --fix` 要跑一分钟，而且和 Prettier 互相覆盖。

后来改成「ESLint 只管质量、Prettier 只管格式」，规则从 200 条减到 30 条，速度快了十倍，冲突也没了。

**工具各管一件事，比一个工具管所有事清楚。**
""",
    标签=["ESLint", "Prettier", "规范"],
)

加(
    "npm 的依赖冲突怎么解决",
    "构建工具",
    "2025-12-20",
    r"""
```
npm ERR! ERESOLVE unable to resolve dependency tree
```

装不上包。

## 一、先看懂错误

```
npm ERR! While resolving: 商店@1.0.0
npm ERR! Found: react@17.0.2
npm ERR! node_modules/react
npm ERR!   react@"^17.0.0" from the root project
npm ERR!
npm ERR! Could not resolve dependency:
npm ERR! peer react@"^18.0.0" from 某组件库@2.0.0
```

翻译：

- 项目里装的是 React 17
- `某组件库@2.0.0` 要求 React 18
- 冲突

## 二、四种解法

### 一、升级（首选）

```bash
npm i react@18 react-dom@18
```

如果其它包也支持 18，这是最彻底的。

### 二、降级那个包

```bash
npm i 某组件库@1.5.0        # 这个版本支持 React 17
```

### 三、`overrides` 强制统一

```json
{
  "overrides": {
    "react": "18.2.0",
    "react-dom": "18.2.0"
  }
}
```

**强制所有地方用 18.2.0**，忽略包自己声明的 peer 要求。

**风险**：那个组件库在 18 上可能真的不兼容（运行时才炸）。

### 四、`--legacy-peer-deps`（最后手段）

```bash
npm install --legacy-peer-deps
```

退回 npm 6 的行为 —— 不管 peer 冲突，装就是了。

用它之后：

- 装得上了
- 但可能运行时报「找不到某个 API」

**只在「确认能跑」的情况下用**，并写进 README：

```markdown
## 安装
npm install --legacy-peer-deps
（因为 X 库还没支持 React 18）
```

## 三、`overrides` 和 `resolutions`

```json
// npm
{
  "overrides": {
    "某个间接依赖": "2.0.0"
  }
}

// yarn
{
  "resolutions": {
    "某个间接依赖": "2.0.0"
  }
}

// pnpm
{
  "pnpm": {
    "overrides": {
      "某个间接依赖": "2.0.0"
    }
  }
}
```

三个包管理器语法不同但思路一样：**强制某个包不管在哪一层被依赖，都用指定版本**。

典型用途：修安全漏洞（间接依赖有 CVE，但直接依赖还没发新版）。

## 四、看清依赖树

```bash
npm ls react
```

```
商店@1.0.0
├─ react@17.0.2
├─ 某组件库@2.0.0
│  └─ react@18.2.0        ← 冲突在这里
└─ 另一个库@1.0.0
   └─ react@17.0.2
```

```bash
npm why react
```

看「为什么装了这个版本」。

## 五、`peerDependencies` 是什么

```json
{
  "name": "某组件库",
  "peerDependencies": {
    "react": "^18.0.0"
  }
}
```

意思是「我不自己带 React，你（宿主项目）提供，而且必须是 18」。

**为什么要这样**：如果组件库自己带一份 React，就会有两份 React 实例 —— hooks 报错「Invalid hook call」。

## 六、几个坑

### 一、删了 `node_modules` 就好了

```bash
rm -rf node_modules package-lock.json
npm install
```

`package-lock.json` 里可能记着旧的解析结果。删掉重新算。

**代价**：可能装到和之前不同的次版本。

### 二、`--force` 比 `--legacy-peer-deps` 更危险

```bash
npm install --force
```

它会「忽略所有冲突并覆盖」。可能把 `package.json` 里的版本也改掉。

**优先用 `--legacy-peer-deps`。**

### 三、不同包管理器混用

```
npm install       → 生成 package-lock.json
pnpm install      → 生成 pnpm-lock.yaml
```

两个 lock 文件会让依赖树不确定。

```json
{
  "packageManager": "pnpm@9.12.0"
}
```

corepack 会照着这个用。

### 四、公司内网装不上

```bash
npm config set registry https://registry.npmmirror.com
```

或者项目级 `.npmrc`：

```
registry=https://registry.npmmirror.com
```

**别把 token 写进 `.npmrc` 并提交** —— 用环境变量。

## 七、一个检查流程

```
1. npm ls 冲突的包      → 看清谁要求什么版本
2. 能不能升级？         → 能就升（最彻底）
3. 不能升？             → 降级那个包
4. 都不行？             → overrides 强制
5. 还不确定？           → 临时 --legacy-peer-deps，记进 README
```

## 八、一个反思

最早遇到 `ERESOLVE` 我直接加 `--legacy-peer-deps` —— 「能装上就行」。

后来一次部署后运行时炸了：组件库在 React 18 上用了被移除的 API。

**冲突提示是「这个组合没被验证过」，不是在刁难你。** 先试升级，实在不行再强上，并且要测。
""",
    标签=["npm", "依赖", "排查"],
)

# ══════════════ Docker（10 → 12）
加(
    "Docker 的重启策略和健康检查",
    "docker",
    "2025-12-15",
    r"""
容器退了不自动起，起了又立刻退，不知道到底有没有好。

## 一、四种重启策略

```yaml
services:
  web:
    restart: always
```

| 值 | 行为 |
|---|---|
| `no` | 不重启（默认） |
| `on-failure` | 非 0 退出码时重启 |
| `always` | 任何情况都重启（含 Docker 重启后） |
| `unless-stopped` | 同 `always`，但手动 stop 后不再起 |

**生产用 `unless-stopped`** —— 你手动停了它就不该自己起来。

## 二、`always` 和 `unless-stopped` 的区别

```bash
docker stop 商店-web
sudo reboot
```

- `always`：重启后容器又起来了
- `unless-stopped`：重启后是停止状态（尊重你的 stop）

**维护窗口用 `unless-stopped` 更省心。**

## 三、重启间隔

```yaml
restart: unless-stopped
```

默认重启间隔是递增的（100ms、200ms、400ms…最高 1 分钟）。

要固定间隔：

```yaml
# compose 不支持直接配，用 docker run
docker run --restart=on-failure:5 ...
```

`on-failure:5` 表示「最多重启 5 次，之后放弃」。

**「无限重启」是个陷阱** —— 如果应用启动就崩，容器会一直重启，日志刷满磁盘。

## 四、健康检查

```yaml
services:
  web:
    healthcheck:
      test: ["CMD", "curl", "-f", "http://127.0.0.1:8000/健康检查/"]
      interval: 30s
      timeout: 5s
      retries: 3
      start_period: 20s
```

| 参数 | 含义 |
|---|---|
| `test` | 检查命令，退出码 0 表示健康 |
| `interval` | 多久查一次 |
| `timeout` | 单次超时 |
| `retries` | 连续失败几次标记 unhealthy |
| `start_period` | 启动初期失败不算 |

## 五、没有 curl 怎么办

`python:3.12-slim` 里没有 `curl`。

三种办法：

### 一、用 Python

```yaml
test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/健康检查/')"]
```

### 二、用 `wget`（如果有）

```yaml
test: ["CMD-SHELL", "wget -q --spider http://127.0.0.1:8000/健康检查/ || exit 1"]
```

### 三、装 curl

```dockerfile
RUN apt-get update && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*
```

代价是镜像大 5MB。

## 六、健康检查要检查依赖

```python
def 健康检查(请求):
    return JsonResponse({'状态': 'ok'})
```

**这个检查没有意义** —— 数据库挂了它照样返回 ok。

```python
def 健康检查(请求):
    try:
        with connection.cursor() as 游标:
            游标.execute('SELECT 1')
        cache.set('健康检查', '1', 10)
        if cache.get('健康检查') != '1':
            raise RuntimeError('缓存读写异常')
    except Exception as e:
        return JsonResponse({'状态': '异常', '错误': str(e)}, status=503)
    return JsonResponse({'状态': 'ok'})
```

**检查「真的能干活」，不只是「进程活着」。**

## 七、一个完整的配置

```yaml
services:
  web:
    build: .
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/健康检查/')"]
      interval: 30s
      timeout: 5s
      retries: 3
      start_period: 30s
    depends_on:
      mysql:
        condition: service_healthy

  mysql:
    image: mysql:8.0
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "mysqladmin", "ping", "-h", "localhost", "-p${MYSQL_ROOT_PASSWORD}"]
      interval: 10s
      timeout: 5s
      retries: 10
      start_period: 60s
```

`start_period: 60s` —— MySQL 首次初始化慢，给足时间。

## 八、看状态

```bash
docker ps
# STATUS: Up 5 minutes (healthy)
# STATUS: Up 2 minutes (unhealthy)
# STATUS: Restarting (1) 3 seconds ago
```

```bash
# 看健康检查的历史
docker inspect --format='{{json .State.Health}}' 商店-web | python -m json.tool
```

```json
{
  "Status": "healthy",
  "FailingStreak": 0,
  "Log": [
    {
      "Start": "2025-12-15T10:30:00+08:00",
      "End": "2025-12-15T10:30:00+08:00",
      "ExitCode": 0,
      "Output": ""
    }
  ]
}
```

`Log` 里能看到每次检查的输出 —— 失败时会有错误信息。

## 九、几个坑

### 一、`start_period` 太短导致反复重启

```
Restarting (1) 5 seconds ago
```

应用要 25 秒启动，`start_period` 只设 10 秒 → 前 15 秒检查全失败 → 标记 unhealthy → 编排系统杀掉重启 → 循环。

**`start_period` 要大于「最慢的启动时间」。**

### 二、健康检查本身太重

```yaml
test: ["CMD", "python", "脚本.py"]      # 脚本要跑 3 秒
interval: 5s
```

检查比业务还重，CPU 被检查吃满。

**检查要轻** —— 一个 SELECT 1、一次 HTTP 请求，几十毫秒。

### 三、`CMD` 和 `CMD-SHELL` 的区别

```yaml
# CMD：直接执行，不经过 shell（不支持管道、变量）
test: ["CMD", "curl", "-f", "http://127.0.0.1/健康检查/"]

# CMD-SHELL：走 /bin/sh -c（支持管道、||、$变量）
test: ["CMD-SHELL", "curl -f http://127.0.0.1/健康检查/ || exit 1"]
```

`CMD` 里写管道会失败（因为没 shell 解释）。

### 四、健康检查不触发自动重启

Docker 自己**不会**因为 unhealthy 就重启容器。

要外部机制：

- Docker Swarm：会重调度
- Kubernetes：会重启
- 单机 Docker Compose：要自己写脚本监控

```bash
# 简单的守护脚本
#!/bin/bash
for 服务 in web mysql; do
    状态=$(docker inspect --format='{{.State.Health.Status}}' "商店-$服务" 2>/dev/null)
    if [ "$状态" = "unhealthy" ]; then
        echo "$服务 不健康，重启"
        docker compose restart "$服务"
    fi
done
```

```bash
*/2 * * * * /脚本/检查健康.sh
```

## 十、一个反思

最早我只写了 `restart: always`，没配健康检查。

一次 MySQL 因为磁盘满进入了「进程活着但不接受连接」的状态 —— `always` 不会重启它（进程没退），web 一直报连不上。

加了 `healthcheck` 之后，编排系统（或者守护脚本）能在「不可用」时重启，而不只是「进程死了」才重启。

**「进程活着」和「服务可用」是两件事。**
""",
    标签=["Docker", "健康检查", "重启"],
)

加(
    "Docker 的构建缓存：为什么改了代码依赖要重装",
    "docker",
    "2025-12-22",
    r"""
改一行 Python 代码，`pip install` 又跑了一遍，构建从 15 秒变 90 秒。

## 一、原因：层缓存失效

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY . .                          # ← 代码变了，这层失效
RUN pip install -r requirements.txt   # ← 上面失效，这层也重跑
```

Docker 按层缓存，**某一层的输入变了，它之后的所有层都要重建**。

## 二、修法：先拷依赖清单

```dockerfile
FROM python:3.12-slim
WORKDIR /app

COPY requirements.txt .           # 只有依赖清单变了才失效
RUN pip install --no-cache-dir -r requirements.txt

COPY . .                          # 代码变了只重建这一层
```

改代码时：前四层命中缓存，`pip install` 跳过，只重跑 `COPY . .`。

构建从 90 秒回到 8 秒。

## 三、前端同理

```dockerfile
FROM node:20-slim
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY . .
RUN npm run build
```

`package-lock.json` 没变 → `npm ci` 跳过。

## 四、什么会让缓存失效

| 变了 | 失效的层 |
|---|---|
| `requirements.txt` 内容 | `COPY` + `pip install` + 之后全部 |
| 代码文件 | `COPY . .` + 之后全部 |
| `Dockerfile` 里某条指令 | 那条指令 + 之后全部 |
| `--build-arg` 的值 | 用到它的层 + 之后全部 |

**注意最后一条** —— `ARG` 的值参与缓存计算。

## 五、`COPY --link`（BuildKit）

```dockerfile
COPY --link . .
```

`--link` 让这一层的文件独立于下层 —— 改代码时不依赖下层的缓存状态，速度更快。

需要 BuildKit（Docker 23+ 默认启用）。

## 六、`RUN --mount=type=cache`

pip 的下载缓存在容器重建后丢失。用 BuildKit 的缓存挂载：

```dockerfile
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install -r requirements.txt
```

**`/root/.cache/pip` 会在多次构建之间保留** —— 即使 `requirements.txt` 变了，已下载的包不用重新下。

npm：

```dockerfile
RUN --mount=type=cache,target=/root/.npm \
    npm ci
```

## 七、`--no-cache-dir` 和缓存的取舍

```dockerfile
RUN pip install --no-cache-dir -r requirements.txt
```

`--no-cache-dir` 让 pip 不保留下载缓存（镜像小），但和 `--mount=type=cache` 配合时应该去掉它：

```dockerfile
# 缓存挂载在外，镜像里不留
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install -r requirements.txt
```

## 八、一个完整的 Dockerfile

```dockerfile
FROM python:3.12-slim AS 构建

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends \
        gcc default-libmysqlclient-dev pkg-config \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install --user -r requirements.txt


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
COPY --link . .

RUN python manage.py collectstatic --noinput

EXPOSE 8000
CMD ["gunicorn", "站点.wsgi:application", "--bind", "0.0.0.0:8000"]
```

## 九、实测对比

| 场景 | 无优化 | 优化后 |
|---|---|---|
| 首次构建 | 95s | 95s |
| 只改代码 | 90s | 8s |
| 改了依赖 | 95s | 45s（pip 缓存命中） |

## 十、几个坑

### 一、`.dockerignore` 漏了 `.git`

```dockerfile
COPY . .
```

`.git` 有几百 MB，而且它的 `.git/index` 一直在变 → 每次都要重新拷。

```
.git/
__pycache__/
*.pyc
venv/
.env
node_modules/
上传/
```

### 二、`COPY . .` 放在 `npm ci` 之前

```dockerfile
COPY . .          # 错
RUN npm ci
```

改代码 → `COPY` 失效 → `npm ci` 重跑。

### 三、`--no-cache` 滥用

```bash
docker build --no-cache .
```

只在「怀疑缓存有问题」时用。平时用它等于放弃缓存，每次都 90 秒。

### 四、缓存太多占磁盘

```bash
docker system df
# Build Cache   120    0    4.1GB    4.1GB
```

```bash
docker builder prune            # 清掉没用到的
docker builder prune --keep-storage 2GB
```

## 十一、一个反思

最早我的 Dockerfile 是「把所有东西拷进去，然后装依赖」—— 直觉上这就是顺序。

理解「层缓存」之后才发现顺序全反了：**「变得最少的东西放前面，变得最多的放后面」。**

这一条改完，日常构建从 90 秒变 8 秒。
""",
    标签=["Docker", "构建缓存", "优化"],
)

输出 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_清单_34.json")
with open(输出, "w", encoding="utf-8") as f:
    json.dump(清单, f, ensure_ascii=False, indent=2)

print(f"生成 {输出}  共 {len(清单)} 篇")
总 = 0
for 项 in 清单:
    字 = len(re.sub(r"\s", "", 项["正文"]))
    总 += 字
    print(f"  {项['日期']}  {项['分类']:12} {字:5}字  {项['标题']}")
print(f"\n共 {总} 字")
