# -*- coding: utf-8 -*-
"""第十九批：补「构建与包管理」+ 加密 2026 年下半年。

分类别名：构建工具 / 工程化 / vue3 / react-next / typescript / javascript
          python / django / fastapi / nodejs / redis-celery
          linux-ssh / nginx / docker / ci-cd / 接口联调 / git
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


# ══════════════ 构建与包管理（补 3 篇）
加(
    "package.json 的版本号规则",
    "构建工具",
    "2025-09-06",
    r"""
`"vue": "^3.4.0"` 和 `"vue": "3.4.0"` 的区别，直接决定「明天装出来还是不是同一份代码」。

## 一、语义化版本

```
3.4.2
│ │ └─ 修订号（patch）：修 bug，不改接口
│ └─── 次版本（minor）：加功能，向后兼容
└───── 主版本（major）：破坏性改动
```

## 二、五种写法

| 写法 | 允许的范围 | 装到 |
|---|---|---|
| `3.4.2` | 只有 3.4.2 | 精确 |
| `~3.4.2` | >=3.4.2 <3.5.0 | 只升修订号 |
| `^3.4.2` | >=3.4.2 <4.0.0 | 升次版本 |
| `>=3.4.2` | 3.4.2 及以上 | 无上限（危险） |
| `*` | 任何版本 | 最危险 |

**`^` 是 npm 的默认。** `npm install vue` 会写成 `"^3.4.2"`。

## 三、^ 的风险

```json
{ "某库": "^2.3.0" }
```

三个月后 `2.4.0` 发布，里面有个行为变化（虽然理论上次版本不该破坏兼容，但现实中经常破坏）。

今天 `npm install` 装到 `2.3.0`，明天就是 `2.4.0`。同一个 `package.json`，不同结果。

## 四、lock 文件解决这个问题

`package-lock.json`（npm）/ `pnpm-lock.yaml` / `yarn.lock` 记录了**精确的版本和依赖树**。

```bash
npm install          # 有 lock 文件时按 lock 装
npm ci               # 严格按 lock 装，且 lock 和 package.json 不一致就报错
```

**CI 里必须用 `npm ci`** —— 保证每次装出完全一样的依赖。

## 五、什么时候该锁死

| 场景 | 写法 |
|---|---|
| 生产依赖 | `^` + lock 文件 |
| 需要绝对稳定的核心库 | 精确版本 `3.4.2` |
| 开发工具（eslint 等） | `^` 就够 |
| 有破坏性历史的库 | 精确版本 |
| 内部私有包 | 精确版本 + 定期升级 |

## 六、升级依赖

```bash
# 看哪些过时了
npm outdated

# 输出
# Package  Current  Wanted  Latest
# vue      3.4.0    3.4.21  3.5.13
# vite     5.0.0    5.4.11  6.0.2

npm update            # 升到「Wanted」（不破坏版本范围）
npm update vue        # 只升 vue
```

`Current` 是现在装的，`Wanted` 是按 `^` 允许的最高，`Latest` 是最新（可能是新的主版本）。

## 七、主版本升级

```bash
npm install vue@latest
```

**要读 changelog**，主版本一定有破坏性改动。

或者用工具：

```bash
npx npm-check-updates        # 交互式地升级
npx npm-check-updates -u     # 直接改 package.json
```

## 八、peerDependencies

```json
{
  "peerDependencies": {
    "vue": "^3.0.0"
  }
}
```

表示「我这个包需要宿主提供 vue 3」。用于插件、组件库。

装的时候如果宿主版本不符：

```
npm WARN ERESOLVE overriding peer dependency
```

npm 7 之后会报错，要手动加 `--legacy-peer-deps` 或者升宿主。

## 九、resolutions / overrides

间接依赖的版本冲突：

```json
{
  "overrides": {
    "某个间接依赖": "2.0.0"
  }
}
```

强制所有地方都用 2.0.0。用于「修复安全漏洞但直接依赖还没升」。

**这是临时手段**，长期应该等直接依赖发布新版。

## 十、一个实际的配置

```json
{
  "dependencies": {
    "vue": "^3.4.0",
    "vue-router": "^4.2.0",
    "pinia": "^2.1.0",
    "axios": "^1.6.0"
  },
  "devDependencies": {
    "vite": "^5.0.0",
    "typescript": "~5.3.0",
    "vue-tsc": "^1.8.0",
    "vitest": "^1.0.0",
    "eslint": "^8.56.0"
  },
  "engines": {
    "node": ">=18"
  }
}
```

细节：

- `typescript` 用 `~` —— TS 的次版本经常带来新的类型检查，可能让原本能编译的代码报错
- `engines` 声明 Node 版本要求，`npm install` 时检查
- `devDependencies` 和 `dependencies` 分开 —— 前者不进生产包

## 十一、一个检查清单

```
[ ] CI 用 npm ci 而不是 npm install
[ ] lock 文件提交进仓库
[ ] 核心库的版本范围不要太宽
[ ] engines 声明了 Node 版本
[ ] 定期跑 npm outdated
[ ] 主版本升级前读 changelog
[ ] 不用 * 和 >=x 这种无上限的写法
```

## 十二、一个反思

早期我不提交 lock 文件（觉得「反正能装回来」）。

团队协作时才发现：同事 A 装出来能跑，同事 B 装出来报错 —— 因为 `^` 装到了不同的版本。

**lock 文件不是可选项。** 它保证「同一份代码，装出的依赖树完全一样」。
""",
    标签=["npm", "版本", "依赖"],
)

加(
    "Vite 的配置：几个常用项",
    "构建工具",
    "2025-09-15",
    r"""
`vite.config.js` 里改得最多的几项。

## 一、一个完整的配置

```js
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { fileURLToPath, URL } from 'node:url'

export default defineConfig({
  plugins: [vue()],

  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },

  server: {
    port: 5173,
    host: true,
    proxy: {
      '/接口': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
    },
  },

  build: {
    outDir: 'dist',
    sourcemap: false,
    chunkSizeWarningLimit: 600,
    rollupOptions: {
      output: {
        manualChunks: {
          vue: ['vue', 'vue-router', 'pinia'],
        },
      },
    },
  },

  css: {
    preprocessorOptions: {},
  },

  define: {
    __构建时间__: JSON.stringify(new Date().toISOString()),
  },
})
```

## 二、alias：不用写长长的相对路径

```js
resolve: {
  alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) },
}
```

```ts
// 之前
import 接口 from '../../../api'

// 之后
import 接口 from '@/api'
```

TypeScript 也要配 `tsconfig.json`：

```json
{
  "compilerOptions": {
    "baseUrl": ".",
    "paths": { "@/*": ["src/*"] }
  }
}
```

两处都要配 —— Vite 管打包，TS 管类型检查。

## 三、server.proxy：解决开发时的跨域

```js
server: {
  proxy: {
    '/接口': {
      target: 'http://127.0.0.1:8000',
      changeOrigin: true,
    },
  },
}
```

前端请求 `/接口/商品/`，Vite 转发到 `http://127.0.0.1:8000/接口/商品/`。

同源，没有 CORS 问题。

**`changeOrigin: true`**：把请求头里的 `Host` 改成目标地址。某些后端会校验 Host。

**路径重写**：

```js
proxy: {
  '/接口': {
    target: 'http://127.0.0.1:8000',
    changeOrigin: true,
    rewrite: (路径) => 路径.replace(/^\/接口/, ''),
  },
}
```

这样 `/接口/商品/` 转发到 `http://127.0.0.1:8000/商品/`（去掉了 `/接口` 前缀）。

## 四、build.rollupOptions.manualChunks

把不常变的第三方库单独拆出来，能长期缓存：

```js
manualChunks: {
  vue: ['vue', 'vue-router', 'pinia'],
  ui: ['element-plus'],
}
```

产物：

```
vue-a1b2c3.js      98KB    ← 很少变
ui-d4e5f6.js       90KB
index-789abc.js    60KB    ← 自己的代码，常变
```

发布新版本时用户只需重新下载 60KB。

## 五、define：编译时替换

```js
define: {
  __构建时间__: JSON.stringify(new Date().toISOString()),
  __版本__: JSON.stringify(process.env.npm_package_version),
}
```

```ts
console.log('构建于', __构建时间__)
```

**值必须是 JSON 字符串**（带引号）。`JSON.stringify` 用来加引号。

常用于：区分环境、注入版本号、关掉开发用的代码。

```js
define: {
  __开发__: JSON.stringify(process.env.NODE_ENV !== 'production'),
}
```

```ts
if (__开发__) {
  console.log('调试信息')
}
```

生产构建时 `__开发__` 变成 `false`，rollup 会把整个 if 块去掉。

## 六、环境变量

```bash
# .env.development
VITE_接口地址=http://127.0.0.1:8000

# .env.production
VITE_接口地址=
```

```ts
const 基地址 = import.meta.env.VITE_接口地址 || ''
```

**只有 `VITE_` 开头的会暴露给前端**。其他的（比如 `数据库密码`）只在 Node 端可用。

这个设计是安全考虑 —— 防止不小心把密钥打进前端包。

## 七、css 相关的常见配置

### 全局注入变量

```js
css: {
  preprocessorOptions: {
    scss: {
      additionalData: `@use "@/样式/变量.scss" as *;`,
    },
  },
}
```

每个 `.scss` 文件自动引入变量，不用手写 `@use`。

### 关掉 CSS 的 sourcemap

```js
css: {
  devSourcemap: false,
}
```

## 八、build.sourcemap

```js
build: {
  sourcemap: false,       // 生产不生成
}
```

**开发时** Vite 默认有 sourcemap（DevTools 里看到源码）。

**生产时**开了 sourcemap 会生成 `.map` 文件，体积翻倍。但如果要接 Sentry 之类做错误追踪，需要它。

折中：

```js
build: {
  sourcemap: 'hidden',    // 生成 .map 但不在 JS 里引用注释
}
```

`.map` 文件上传到 Sentry，不部署到生产服务器。

## 九、一个坑：路径在生产环境失效

```ts
import logo from '/静态/logo.png'      // 生产会 404
```

绝对路径在开发时能访问（Vite 的 dev server 从根目录提供服务），生产环境子路径部署就失效。

正确：

```ts
import logo from '@/assets/logo.png'    // 走打包，会处理路径
// 或者
const logo = new URL('./logo.png', import.meta.url).href
```

## 十、base：子路径部署

```js
export default defineConfig({
  base: '/商店/',
})
```

部署在 `https://example.com/商店/` 下时，所有资源路径前加 `/商店/`。

不配的话，JS/CSS 会请求 `/assets/xxx.js`（根目录），404。

## 十一、一个检查清单

```
[ ] alias 的 @ 指向 src，tsconfig 也配了
[ ] 开发时用 proxy 解决跨域
[ ] 环境变量只用 VITE_ 前缀的
[ ] 生产构建 sourcemap 关掉或设 hidden
[ ] 子路径部署配了 base
[ ] manualChunks 拆了大的第三方库
[ ] 构建后用 npm run preview 验一次
```

最后一条最重要 —— 开发服务器和生产构建的行为不同（CSS 顺序、路径、tree shaking），只在开发环境测会漏问题。
""",
    标签=["Vite", "配置", "构建"],
)

加(
    "pnpm 和 npm 有什么不一样",
    "构建工具",
    "2025-09-20",
    r"""
换到 pnpm 之后 `node_modules` 从 800MB 变成 200MB。

## 一、node_modules 的结构

### npm 的扁平结构

```
node_modules/
├─ vue/
├─ vue-router/
├─ axios/
└─ ...（所有间接依赖也铺平在这一层）
```

npm 3 之后把所有依赖「提升」到顶层，避免深层嵌套。代价是**幽灵依赖**：`package.json` 里没写 `axios`，但因为某个包依赖它，你也能 `require('axios')`。

### pnpm 的内容寻址 + 符号链接

```
node_modules/
├─ .pnpm/                  # 实际的包，按版本存一份
│  ├─ vue@3.4.0/node_modules/vue/
│  └─ axios@1.6.0/node_modules/axios/
├─ vue -> .pnpm/vue@3.4.0/node_modules/vue
└─ axios -> .pnpm/axios@1.6.0/node_modules/axios
```

**只有你在 `package.json` 里写的，才会出现在 `node_modules` 顶层。**

依赖通过符号链接指向 `.pnpm`，同一版本只存一份（硬盘省很多）。全局还有一份 store，多个项目共享。

## 二、幽灵依赖被挡住了

```ts
// npm 下能跑（axios 是间接依赖，被提升到顶层）
import axios from 'axios'

// pnpm 下报错：Cannot find module 'axios'
```

这是好事 —— 强迫你在 `package.json` 里显式声明。

修法：

```bash
pnpm add axios
```

## 三、常用命令对照

| 作用 | npm | pnpm |
|---|---|---|
| 装全部 | `npm install` | `pnpm install` |
| 装一个 | `npm i 包` | `pnpm add 包` |
| 装开发依赖 | `npm i -D 包` | `pnpm add -D 包` |
| 装全局 | `npm i -g 包` | `pnpm add -g 包` |
| 删 | `npm uninstall 包` | `pnpm remove 包` |
| 严格按 lock | `npm ci` | `pnpm install --frozen-lockfile` |
| 跑脚本 | `npm run dev` | `pnpm dev`（可省 run） |
| 看过时 | `npm outdated` | `pnpm outdated` |
| 更新 | `npm update` | `pnpm update` |

`pnpm dev` 能省 `run` —— 只要不和内置命令冲突。

## 四、速度快在哪

| 项目 | 依赖数 | npm | pnpm |
|---|---|---|---|
| 小项目 | 200 | 25s | 12s |
| 中型 | 800 | 90s | 28s |
| 大型 | 2000 | 240s | 55s |

两个原因：

1. **全局 store** —— 装过的包不再下载、不再解压（硬链接）
2. **并发** —— pnpm 的依赖解析和链接更并行

第二次装同一个项目，pnpm 几乎是瞬间的。

## 五、几个常见的坑

### 一、某些工具找不到间接依赖

```bash
pnpm add -D 某工具
```

如果那个工具内部 `require` 了一个它没声明的包，pnpm 下会失败（npm 能跑）。

修法：

```ini
# .npmrc
shamefully-hoist=true
```

把所有依赖提升到顶层（退回 npm 的行为）。**但这就失去了 pnpm 的优势**，只在真的没办法时用。

### 二、CI 里的 lock 文件

```yaml
- uses: pnpm/action-setup@v4
  with:
    version: 9
- run: pnpm install --frozen-lockfile
```

`--frozen-lockfile` 保证「不修改 lock 文件」。lock 和 `package.json` 不一致时直接失败。

### 三、别混用包管理器

```
npm install       # 生成 package-lock.json
pnpm install      # 生成 pnpm-lock.yaml
```

两个 lock 文件会让依赖树不确定。项目里只用一个。

在 `package.json` 里声明：

```json
{
  "packageManager": "pnpm@9.12.0"
}
```

corepack 会照着这个用。

### 四、Docker 里的缓存

```dockerfile
COPY package.json pnpm-lock.yaml ./
RUN corepack enable && pnpm install --frozen-lockfile
```

先只拷 lock 和 `package.json`，依赖层能复用缓存。

## 六、monorepo

pnpm 的 workspace 是它的强项：

```yaml
# pnpm-workspace.yaml
packages:
  - '应用/*'
  - '包/*'
```

```
商店/
├─ pnpm-workspace.yaml
├─ 应用/
│  ├─ 前台/
│  └─ 后台/
└─ 包/
   └─ 共享类型/
```

```json
// 应用/前台/package.json
{
  "dependencies": {
    "共享类型": "workspace:*"
  }
}
```

`workspace:*` 表示「用本地的包，不要从 npm 下载」。

修改 `共享类型` 后，前台立刻能用到 —— 不用打包、不用发布。

## 七、什么时候不用 pnpm

- 团队已有成熟的 npm 流程，换的成本大于收益
- 项目依赖了某些「靠幽灵依赖才能跑」的老工具
- 需要发布包到 npm（`pnpm publish` 有，但一些细节和 npm 不同）

## 八、一个实际的对比

同一个项目（Vue3 + Vite + Element Plus，约 700 个包）：

| | npm | pnpm |
|---|---|---|
| 首次安装 | 85s | 32s |
| 删除重装 | 78s | 6s（store 命中） |
| node_modules 体积 | 780MB | 210MB |
| 磁盘占用（3 个项目） | 2.3GB | 850MB（共享 store） |

**首次安装快 2.6 倍，重装快 13 倍。** 主要收益来自共享 store 和复用。
""",
    标签=["pnpm", "包管理", "工具"],
)

# ══════════════ 2026 下半年加密（每月 +2 篇）
加(
    "2026 年 7 月：一次慢查询引发的连锁反应",
    "django",
    "2026-07-15",
    r"""
一个没走索引的查询，导致整个系统慢了半小时。

## 现象

```
14:20  用户反馈「页面打不开」
14:22  监控告警：接口平均响应 8 秒
14:25  数据库连接数 200/200（满了）
14:28  Nginx 开始出现 504
14:35  数据库 CPU 100%
```

## 排查

```bash
# 1. 数据库在干什么
mysql -u root -p -e "SHOW FULL PROCESSLIST" | head -30
```

```
| Id  | User | Time | State         | Info                                              |
| 892 | 商店 |  420 | Sending data  | SELECT * FROM 商店_商品 WHERE 名字 LIKE '%牛%'     |
| 893 | 商店 |  418 | Sending data  | SELECT * FROM 商店_商品 WHERE 名字 LIKE '%牛%'     |
...（十一个同样的查询）
```

十一个 `LIKE '%牛%'` 都在跑，每个都跑了 400 多秒。

## 为什么慢

```sql
SELECT * FROM 商店_商品 WHERE 名字 LIKE '%牛%';
```

`LIKE '%...'` 前面有通配符，**索引失效**。八千条商品逐条扫。

一条要 40 秒，十一个并发就是 440 秒。

## 为什么会有十一个并发

```python
def 搜索(请求):
    词 = 请求.GET.get('找', '')
    结果们 = 商品.objects.filter(名字__icontains=词)      # 就是 LIKE '%词%'
    return 成功([...])
```

前端搜索框**每敲一个字发一次请求**，没有防抖。用户输入「牛奶」，产生两个请求；输入「牛奶奶粉」，四个请求。

而且上一个请求还没返回，新的又发出去 —— 累积。

## 连带影响

```
1. 十一个慢查询占满数据库连接池（200 个）
2. 其他接口拿不到连接，全部等待
3. 等待超过 gunicorn 的 timeout（60 秒），worker 被杀
4. Nginx 等不到响应，返回 504
5. 用户重试，请求更多
```

**一个慢查询 → 连接池耗尽 → 全站挂。**

## 修复

### 立即止血

```sql
-- 杀掉所有慢查询
SELECT CONCAT('KILL ', id, ';') FROM information_schema.processlist
WHERE time > 60 AND info LIKE '%LIKE%';
```

```bash
# 重启应用，释放连接
sudo systemctl restart 商店
```

### 短期：前端加防抖

```ts
const 搜索 = 防抖((词: string) => 接口.搜索(词), 400)
```

### 短期：后端加超时

```python
from django.db import connection

def 搜索(请求):
    词 = 请求.GET.get('找', '')[:60]      # 限制长度
    if not 词:
        return 成功([])

    with connection.cursor() as 游标:
        游标.execute('SET SESSION max_execution_time = 3000')      # 3 秒
    ...
```

`max_execution_time` 让查询 3 秒后自己放弃，不会一直占着连接。

### 长期：加全文索引

```sql
ALTER TABLE 商店_商品 ADD FULLTEXT INDEX ft_名字 (名字, 描述) WITH PARSER ngram;
```

```python
商品.objects.filter(名字__search=词)
```

MySQL 的 `ngram` 分词器支持中文。八千条商品，`LIKE` 要 40 秒，全文索引约 30ms。

### 长期：连接池设上限 + 队列

```python
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.mysql',
        'OPTIONS': {
            'max_allowed_packet': 64 * 1024 * 1024,
        },
        'CONN_MAX_AGE': 60,
    }
}
```

配合 `CONN_MAX_AGE` 复用连接，而不是每个请求新建。

## 监控怎么做

```python
# 慢查询记录
import time, logging
日志 = logging.getLogger('商店')

class 慢查询中间件:
    def __init__(self, 取响应):
        self.取响应 = 取响应

    def __call__(self, 请求):
        from django.db import connection
        起 = time.perf_counter()
        响应 = self.取响应(请求)
        耗时 = (time.perf_counter() - 起) * 1000

        if 耗时 > 3000:
            日志.warning(
                '慢请求 %s %s %.0fms 查询%d条',
                请求.method, 请求.path, 耗时, len(connection.queries)
            )
        return 响应
```

```bash
# 数据库连接数监控
mysql -u root -p -e "SHOW STATUS LIKE 'Threads_connected'"
```

超过 80% 就该告警。

## 三条教训

### 一、`LIKE '%x%'` 在数据量上来后必然变慢

小数据量时（几百条）感觉不出来。涨到几千条就开始卡。

**知道要搜索的地方，一开始就上全文索引。**

### 二、没有超时的查询是定时炸弹

任何用户能触发的查询都要有超时。一条卡住的查询能拖垮整个连接池。

### 三、前端防抖不是「优化」，是「必要」

搜索框、滚动加载、窗口 resize —— 这些高频触发的地方，不做防抖就是在攻击自己的服务器。

## 事后检查

修复后加了几条：

```ts
// 前端：所有搜索框统一防抖
const 搜索 = 防抖((词) => 接口.搜索(词), 400)
```

```python
# 后端：搜索接口限流 + 超时
@限流('搜索', 上限=20, 窗口秒=60)
def 搜索(请求):
    游标.execute('SET SESSION max_execution_time = 3000')
    ...
```

```sql
-- 数据库：全文索引
ALTER TABLE 商店_商品 ADD FULLTEXT INDEX ft_名字 (名字) WITH PARSER ngram;
```

```nginx
# Nginx：搜索接口单独限流
location = /接口/搜索/ {
    limit_req zone=搜索 burst=5 nodelay;
    proxy_read_timeout 10s;
}
```

四层防护，任何一层出问题都不至于全站挂。
""",
    标签=["慢查询", "排查", "性能"],
)

加(
    "2026 年 8 月：把项目的依赖全升了一遍",
    "构建工具",
    "2026-08-08",
    r"""
一年没升依赖，`npm outdated` 出来一屏红。

## 先看现状

```bash
npm outdated
```

```
Package         Current  Wanted  Latest
vue              3.2.0   3.2.47   3.5.13
vite             4.0.0   4.5.5    6.0.2
typescript       4.9.0   4.9.5    5.7.2
element-plus     2.2.0   2.9.1    2.9.1
pinia            2.0.0   2.3.0    2.3.0
eslint           8.30.0  8.57.1   9.17.0
```

分三类：

| 类型 | 例子 | 风险 |
|---|---|---|
| `Current` → `Wanted` | vue 3.2.0 → 3.2.47 | 低（同主版本） |
| 主版本升级 | vite 4 → 6 | 中（有破坏性改动） |
| 主版本升级 | eslint 8 → 9 | 高（配置格式变了） |

## 第一步：先升 Wanted

```bash
npm update
npm run build
npm run test
```

同主版本内的升级通常安全。这一步能把大部分「修订级」的问题解决。

如果这里就挂了，说明某个库在次版本里做了破坏性改动 —— 查它的 changelog。

## 第二步：一个个升主版本

**不要一次全升。** 一次一个，每次跑一遍构建和测试。

### vite 4 → 6

```bash
npm i -D vite@latest
npm run build
```

```
Error: Cannot find module 'vite-plugin-vue-devtools'
```

vite 的插件也要一起升：

```bash
npm i -D @vitejs/plugin-vue@latest
```

再看构建输出：

```
(!) Some chunks are larger than 500 kB after minification.
```

vite 6 的默认 chunk 策略变了。改配置：

```js
build: {
  rollupOptions: {
    output: {
      manualChunks: { vue: ['vue', 'vue-router', 'pinia'] },
    },
  },
}
```

### typescript 4.9 → 5.7

```bash
npm i -D typescript@latest vue-tsc@latest
npm run type-check
```

TS 5 的主要变化：

```
error TS5095: Option 'bundler' can only be used when 'module' is set to 'preserve' or to 'es2015' or later.
```

`tsconfig.json` 要改：

```json
{
  "compilerOptions": {
    "module": "ESNext",
    "moduleResolution": "bundler"
  }
}
```

还有几处类型错误：

```
error TS2307: Cannot find module '@/api'
```

```json
{ "compilerOptions": { "paths": { "@/*": ["src/*"] } } }
```

`baseUrl` 在 TS 5 里不需要了（`paths` 相对 `tsconfig.json` 解析）。

### eslint 8 → 9

最大的变化：从 `.eslintrc` 换成 `eslint.config.js`（flat config）。

```js
// eslint.config.js
import js from '@eslint/js'
import vue from 'eslint-plugin-vue'

export default [
  js.configs.recommended,
  ...vue.configs['flat/recommended'],
  {
    rules: {
      'vue/multi-word-component-names': 'off',
    },
  },
]
```

老配置要逐项翻译 —— 这个升级最费时间。

## 第三步：处理意外的破坏

### element-plus 组件行为变了

```vue
<el-table :data="商品们">
```

升级后表头文字变成英文 —— 语言包要显式引入：

```ts
import zhCn from 'element-plus/es/locale/lang/zh-cn'

app.use(ElementPlus, { locale: zhCn })
```

### pinia 的 store 写法

```ts
// 2.0：能用，但某些内部 API 变了
const 用户 = defineStore('用户', {
  state: () => ({ 名: '' }),
})

// 2.3：推荐组合式写法
const 用户 = defineStore('用户', () => {
  const 名 = ref('')
  return { 名 }
})
```

老写法还能用，但新的更清晰。

### vue 3.2 → 3.5

`defineModel` 是 3.4 才稳定的宏：

```vue
<script setup>
// 之前：要写 props + emit
const props = defineProps({ 值: String })
const emit = defineEmits(['update:值'])

// 3.4+：一行
const 值 = defineModel<string>()
</script>
```

能简化不少代码，但要注意「用了它就不能再用老写法」。

## 一个实际的流程

```bash
# 1. 建分支
git checkout -b 升级/依赖

# 2. 先升同主版本
npm update
npm run build && npm run test
git commit -m "依赖：升到 wanted 版本"

# 3. 一个个升主版本
npm i -D vite@latest @vitejs/plugin-vue@latest
npm run build
git commit -m "构建：vite 4 -> 6"

npm i -D typescript@latest vue-tsc@latest
npm run type-check
git commit -m "类型：typescript 4.9 -> 5.7"

npm i -D eslint@latest
# 换 flat config
npm run lint
git commit -m "规范：eslint 8 -> 9，换成 flat config"

# 4. 全局回归
npm run preview
# 手动点一遍所有页面
```

**每个主版本一个提交** —— 出问题能单独回退。

## 升级花了多久

| 项目 | 时间 |
|---|---|
| vite 4 → 6 | 40 分钟 |
| typescript 4.9 → 5.7 | 1 小时 |
| eslint 8 → 9 | **2.5 小时** |
| element-plus | 20 分钟 |
| pinia | 15 分钟 |
| 手动回归测试 | 40 分钟 |

总共约 5 小时。eslint 占了一半 —— flat config 要翻译所有规则。

## 什么时候不升级

- 马上要上线，不动
- 当前版本没有安全问题
- 升级成本大于收益（比如 eslint，规则能跑就别动）

判断：**有安全漏洞、或者需要某个新特性时才升。**

## 一个习惯

```bash
# 每月跑一次
npm outdated
npm audit
```

不积累到一年一升 —— 跨度越大，破坏性改动叠在一起越难查。

## 一个反思

升级完最大的感受：**大部分「破坏性改动」是配置格式变了，不是 API 变了。**

vite 的配置项、eslint 的配置文件、tsconfig 的字段 —— 这些「基础设施配置」变动最频繁，而且报错信息往往不直观（找不到模块、选项无效）。

真要升的时候，先读官方的迁移指南（Migration Guide），比逐个试快得多。
""",
    标签=["依赖升级", "构建", "实践"],
)

加(
    "2026 年 9 月：把 CSS 从 4000 行拆开",
    "html-css",
    "2026-09-12",
    r"""
一个 CSS 文件写到 4000 行，改一个类要搜索半天，而且不确定改了会不会影响别处。

## 先看现状

```
静态/样式/手帐.css     4127 行   68KB
```

内容大致分布：

| 区域 | 行数 | 说明 |
|---|---|---|
| CSS 变量 | 80 | 颜色、字体、间距 |
| 基础重置 | 120 | `*`、`body`、`a` |
| 布局框架 | 300 | 侧栏、主区、栅格 |
| 卡片 | 900 | 各种卡片的样式 |
| 组件 | 1400 | 按钮、表单、分页 |
| 页面特有 | 1200 | 各页面的定制 |
| 响应式 | 130 | 媒体查询 |

问题：

1. 改一个卡片要滚很久
2. 不确定某个类有没有被用到
3. 两个地方定义了同一个类（后一个覆盖前一个）

## 拆分的思路

### 按「改动的原因」分，不按「东西」分

不好的分法：

```
按钮.css
表单.css
卡片.css
```

好的分法：

```
变量.css        改设计风格时改这里
基础.css        重置和全局（很少改）
布局.css        骨架（很少改）
卡片.css        卡片长相
组件/按钮.css
组件/表单.css
页面/商品列表.css    只有这个页面用的
响应式.css
```

**关键在于「什么时候会改这个文件」** —— 改主题只动 `变量.css`，改某个页面只动那个文件。

## 拆分后的结构

```
静态/样式/
├─ 主.css                 ← 入口，只 import
├─ 变量.css
├─ 基础.css
├─ 布局.css
├─ 卡片.css
├─ 组件/
│  ├─ 按钮.css
│  ├─ 表单.css
│  ├─ 分页.css
│  └─ 标签.css
├─ 页面/
│  ├─ 商品列表.css
│  ├─ 购物车.css
│  └─ 后台.css
└─ 响应式.css
```

**`主.css` 只做一件事**：

```css
@import url('变量.css');
@import url('基础.css');
@import url('布局.css');
@import url('卡片.css');
@import url('组件/按钮.css');
@import url('组件/表单.css');
@import url('组件/分页.css');
@import url('组件/标签.css');
@import url('页面/商品列表.css');
@import url('页面/购物车.css');
@import url('页面/后台.css');
@import url('响应式.css');
```

## 拆分的顺序很重要

`@import` 是按顺序合并的，后面的能覆盖前面的。

顺序排错 → 样式失效。

我的顺序：

```
1. 变量      （几乎没有具体选择器）
2. 基础      （body、a、*）
3. 布局      （容器、栅格）
4. 卡片      （容器类）
5. 组件      （具体元素）
6. 页面      （页面级覆盖）
7. 响应式    （媒体查询，最后）
```

**越具体越靠后。** 这样「页面特有」能覆盖「组件默认」，符合直觉。

## 但 @import 有性能问题

```css
@import url('变量.css');
```

浏览器要**串行**下载 —— 先拿到 `主.css`，发现 `@import`，再去请求，再发现下一个。

12 个文件就是 12 次串行往返。

### 修法：构建时合并

生产环境用一个命令把 12 个文件合成 1 个：

```bash
# 用 postcss-import
npm i -D postcss postcss-import postcss-cli
```

```js
// postcss.config.js
module.exports = {
  plugins: [require('postcss-import')()],
}
```

```bash
npx postcss 静态/样式/主.css -o 静态/样式/主.合并.css
```

或者用 Vite（如果项目有构建流程）：

```js
// vite.config.js
build: {
  cssCodeSplit: false,      // 所有 CSS 合成一个文件
}
```

**开发时用 `@import`（好维护），生产时合并（好加载）。**

## 拆的时候怎么保证没拆坏

### 一、先截图

```bash
python 截图.py http://127.0.0.1:8094/ 桌面 拆分前_首页.png
python 截图.py http://127.0.0.1:8094/商品/ 桌面 拆分前_商品.png
```

拆完再截一次，逐张对比。

### 二、用 diff 工具比 CSS 内容

```bash
# 拆分前
cp 静态/样式/手帐.css /tmp/原.css

# 拆分后合并
npx postcss 静态/样式/主.css -o /tmp/新.css

# 比较（去掉空行和注释后）
diff <(grep -v '^\s*$' /tmp/原.css | grep -v '^\s*/\*') \
     <(grep -v '^\s*$' /tmp/新.css | grep -v '^\s*/\*')
```

**内容差异应该为零** —— 拆分只改位置，不改内容。

如果 diff 有输出，说明顺序错了或者漏了文件。

## 一个实际的拆分过程

```bash
# 1. 备份
cp 静态/样式/手帐.css 备份/手帐-拆分前.css

# 2. 建目录
mkdir -p 静态/样式/组件 静态/样式/页面

# 3. 用脚本按注释块切分
python 切分CSS.py 备份/手帐-拆分前.css 静态/样式/
```

切分脚本的核心逻辑：

```python
import re

with open('备份/手帐-拆分前.css', encoding='utf-8') as f:
    内容 = f.read()

# 按 /* ==== 标题 ==== */ 切
块们 = re.split(r'/\*\s*=+\s*(.+?)\s*=+\s*\*/', 内容)

# 块们 = ['', '变量', '内容...', '基础', '内容...', ...]
对照 = {
    '变量': '变量.css',
    '基础': '基础.css',
    '布局': '布局.css',
    '卡片': '卡片.css',
}

for i in range(1, len(块们), 2):
    标题 = 块们[i].strip()
    正文 = 块们[i + 1]
    文件名 = 对照.get(标题)
    if 文件名:
        with open(f'静态/样式/{文件名}', 'w', encoding='utf-8') as f:
            f.write(正文)
```

**前提是原文件有清晰的分块注释。** 没有的话先手工加一遍 `/* ==== 标题 ==== */`。

## 拆完之后的收益

| | 拆分前 | 拆分后 |
|---|---|---|
| 最大文件 | 4127 行 | 680 行 |
| 找「卡片样式」要多久 | 滚 1000+ 行 | 打开 `卡片.css` |
| 改主题 | 全局搜索变量 | 只开 `变量.css` |
| 新加页面 | 塞进大文件 | 新建 `页面/xxx.css` |
| 生产 CSS 体积 | 68KB | 68KB（合并后不变） |

体积没变，**可维护性变了**。

## 一个坑：别拆太碎

第一次我拆成 30 个文件，每个 100 行左右。结果：

- 找一个样式要在 30 个文件里搜
- 小改一个按钮要开 3 个文件（基础、尺寸、hover）

**按「改动的原因」分，通常 10 个左右文件最合适。**

## 另一个坑：命名冲突

拆分前，两个文件都定义了 `.卡片标题`：

```css
/* 卡片.css */
.卡片标题 { font-size: 16px; }

/* 页面/商品列表.css */
.卡片标题 { font-size: 14px; }     /* 只在这个页面生效？不，全局生效了 */
```

CSS 是全局的，没有「只在某页面生效」的作用域。

修法一，加前缀：

```css
.商品列表 .卡片标题 { font-size: 14px; }
```

修法二，用新的页面级类名：

```css
.商品卡标题 { font-size: 14px; }
```

我选第一种 —— 用父级限定，语义更清楚。
""",
    标签=["CSS", "重构", "维护"],
)

加(
    "2026 年 10 月：给博客做了个全站搜索",
    "工程化",
    "2026-10-15",
    r"""
135 篇文章，站内搜索只能搜标题。要搜正文。

## 一、先看数据量

```
文章：135 篇
总字数：20 万字
最大一篇：4800 字
```

二十万字。全量放进内存也就几 MB，不需要 Elasticsearch。

## 二、方案对比

| 方案 | 适合的数据量 | 复杂度 |
|---|---|---|
| `LIKE '%词%'` | < 1000 条 | 极低，但慢 |
| MySQL 全文索引 | < 10 万条 | 低 |
| 内存倒排索引 | < 10 万条 | 中 |
| Elasticsearch / Meilisearch | 任意 | 高 |

我选**内存倒排索引** —— 数据量小，能做到毫秒级，而且不需要额外服务。

## 三、倒排索引是什么

正排：文档 → 包含哪些词。

```
文章1: "牛奶 价格 计算"
文章2: "购物车 合计 价格"
```

倒排：词 → 出现在哪些文档。

```
牛奶   → [文章1]
价格   → [文章1, 文章2]
购物车 → [文章2]
```

搜「价格」直接查表，不用扫所有文档。

## 四、中文分词

英文按空格分词。中文没有空格，需要分词器。

**方案一：用 jieba**

```python
import jieba

list(jieba.cut('购物车合计价格计算'))
# ['购物车', '合计', '价格', '计算']
```

准，但要多一个依赖（约 20MB 词典）。

**方案二：二元切分（bigram）**

```python
def 二元切分(文本):
    文本 = ''.join(文本.split())
    词们 = set()
    for i in range(len(文本) - 1):
        词们.add(文本[i:i+2])
    return 词们

二元切分('购物车合计')
# {'购物', '物车', '车合', '合计'}
```

不需要词典，索引体积大一点（每个汉字参与两个词），但**搜索召回率更高**（不会因为分词错误搜不到）。

我选二元切分 —— 135 篇文章，体积不是问题。

## 五、建索引

```python
# 搜索.py
import re
from collections import defaultdict

索引 = defaultdict(set)
标题索引 = defaultdict(set)
文档表 = {}

def 归一(文本):
    # 只保留中文、数字、字母，全部小写。
    return re.sub(r'[^\u4e00-\u9fa5a-z0-9]+', '', (文本 or '').lower())

def 二元切分(文本):
    文本 = 归一(文本)
    if len(文本) < 2:
        return {文本} if 文本 else set()
    return {文本[i:i + 2] for i in range(len(文本) - 1)}

def 建索引(文章们):
    索引.clear()
    标题索引.clear()
    文档表.clear()

    for 篇 in 文章们:
        文档表[篇.id] = {
            'id': 篇.id,
            '标题': 篇.标题,
            '摘要': (篇.正文 or '')[:120],
            '分类': 篇.分类.名字 if 篇.分类 else '',
            '地址': 篇.get_absolute_url(),
            '时间': 篇.发布时间.strftime('%Y-%m-%d'),
            '字数': len(re.sub(r'\s', '', 篇.正文 or '')),
        }

        for 词 in 二元切分(篇.标题):
            标题索引[词].add(篇.id)

        for 词 in 二元切分(篇.标题 + 篇.正文):
            索引[词].add(篇.id)

    return len(文档表)
```

## 六、搜索

```python
def 搜索(词, 上限=20):
    词 = 归一(词)
    if not 词:
        return []

    词们 = 二元切分(词)
    if not 词们:
        return []

    # 每个词能匹配的文档
    命中计数 = defaultdict(int)
    for 片段 in 词们:
        for 编号 in 索引.get(片段, ()):
            命中计数[编号] += 1

    if not 命中计数:
        return []

    # 评分：标题命中权重更高
    结果们 = []
    for 编号, 次数 in 命中计数.items():
        # 所有片段都命中才算完整匹配
        if 次数 < len(词们):
            continue

        标题命中 = sum(1 for 片段 in 词们 if 编号 in 标题索引.get(片段, ()))
        分数 = 次数 + 标题命中 * 5

        结果们.append((分数, 文档表[编号]))

    结果们.sort(key=lambda 对: -对[0])
    return [文档 for _, 文档 in 结果们[:上限]]
```

## 七、什么时候建索引

```python
# 应用启动时
from django.apps import AppConfig

class 文章配置(AppConfig):
    def ready(self):
        if os.environ.get('RUN_MAIN') != 'true':
            return
        from 文章.models import 文章
        from 文章.搜索 import 建索引
        n = 建索引(文章.objects.filter(已发布=True).select_related('分类'))
        print(f'搜索索引建好：{n} 篇')
```

问题：**文章新增或修改后索引不更新。**

修法一，用信号：

```python
from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver

@receiver(post_save, sender=文章)
def 更新索引(sender, instance, **kwargs):
    from 文章.搜索 import 更新一篇
    更新一篇(instance)
```

修法二，定期重建（简单但滞后）：

```python
# 每 10 分钟
@应用.task
def 重建搜索索引():
    from 文章.models import 文章
    建索引(文章.objects.filter(已发布=True).select_related('分类'))
```

135 篇建一次约 200ms，全量重建完全可接受。**我选这个** —— 比信号简单，不会有遗漏。

## 八、一个实际的性能

| 操作 | 耗时 |
|---|---|
| 建索引（135 篇，20 万字） | 210ms |
| 搜索（2 字词） | 3ms |
| 搜索（6 字词） | 8ms |
| 对比：`LIKE '%词%'` | 400ms |

## 九、高亮

```python
def 高亮片段(正文, 词, 长度=100):
    # 返回包含关键词的一段文字，词用 <mark> 包起来。
    位置 = 正文.lower().find(词.lower())
    if 位置 < 0:
        return 正文[:长度]

    起 = max(0, 位置 - 30)
    止 = min(len(正文), 位置 + len(词) + 长度 - 30)
    片段 = 正文[起:止]

    # 转义后再高亮，防止 XSS
    from django.utils.html import escape
    片段 = escape(片段)
    片段 = re.sub(
        f'({re.escape(escape(词))})',
        r'<mark>\1</mark>',
        片段,
        flags=re.IGNORECASE,
    )

    return ('…' if 起 > 0 else '') + 片段 + ('…' if 止 < len(正文) else '')
```

**先转义再高亮** —— 反过来会把用户输入当 HTML 渲染，是 XSS 漏洞。

## 十、几个坑

### 一、搜不到单字

二元切分下，「牛」这个词的索引里没有（它出现在「牛奶」「肉牛」里）。

```python
# 搜单字时
if len(词) == 1:
    # 直接扫（135 篇很快）
    return [文档 for 文档 in 文档表.values() if 词 in 文档['标题']]
```

### 二、词太长

```python
词 = 词[:30]        # 限制长度
```

不限制的话，一个超长输入会生成几百个片段。

### 三、空结果要提示

```html
{% if 关键词 and not 结果们 %}
<p>没有找到「{{ 关键词 }}」相关的文章。</p>
{% endif %}
```

用户搜不到时会怀疑功能坏了。

## 十一、什么时候该换方案

| 数据量 | 方案 |
|---|---|
| < 1000 篇 | 内存倒排（本文） |
| 1000 - 10 万 | MySQL 全文索引 或 Meilisearch |
| > 10 万 | Elasticsearch |

判断标准是**内存占用**：二十万字建索引约 3MB。涨到两千万字就是 300MB，那时候进程内存吃不消。

## 一个反思

一开始想用 Elasticsearch —— 「搜索就该用 ES」。

但它是另一个服务（要装、要运维、要监控内存），而我的需求是「135 篇文章，搜标题和正文」。

**技术选型先看数据量，再看复杂度。** 20 万字用内存索引，3 毫秒出结果，没必要上分布式方案。
""",
    标签=["搜索", "索引", "实践"],
)

输出 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_清单_19.json")
with open(输出, "w", encoding="utf-8") as f:
    json.dump(清单, f, ensure_ascii=False, indent=2)

print(f"生成 {输出}  共 {len(清单)} 篇")
总 = 0
for 项 in 清单:
    字 = len(re.sub(r"\s", "", 项["正文"]))
    总 += 字
    print(f"  {项['日期']}  {项['分类']:12} {字:5}字  {项['标题']}")
print(f"\n共 {总} 字")
