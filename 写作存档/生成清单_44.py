# -*- coding: utf-8 -*-
"""第四十四批：补 CI-CD / Git / TypeScript / 接口联调（各 13）+ Docker（14）。"""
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


# ══════════════ TypeScript（13 → 15）
加(
    "TS 的枚举：为什么我最后不用 enum",
    "typescript",
    "2024-11-10",
    r"""
`enum` 看着方便，实际有几个坑。

## 一、数值枚举允许任意数字

```ts
enum 状态 {
  待付款,
  待发货,
  已发货,
}

const 值: 状态 = 99      // 编译通过（危险）
```

`enum` 的底层是 `number` —— 任何数字都能赋值。

**用字面量联合**：

```ts
type 状态 = '待付款' | '待发货' | '已发货'

const 值: 状态 = '待付款'      // 对
const 值2: 状态 = '待收货'     // 编译报错
```

## 二、`enum` 会生成运行时代码

```ts
enum 状态 {
  待付款,
  待发货,
}
```

编译后：

```js
var 状态
;(function (状态) {
  状态[(状态['待付款'] = 0)] = '待付款'
  状态[(状态['待发货'] = 1)] = '待发货'
})(状态 || (状态 = {}))
```

**多了一段 IIFE** —— 不能 tree-shake。

字面量联合编译后什么都没有（纯类型）。

## 三、字符串枚举的表现

```ts
enum 状态 {
  待付款 = '待付款',
  待发货 = '待发货',
}
```

```js
var 状态
;(function (状态) {
  状态['待付款'] = '待付款'
  状态['待发货'] = '待发货'
})(状态 || (状态 = {}))
```

值是字符串，但同样有运行时开销。

## 四、`const enum` 的问题

```ts
const enum 每页 {
  小 = 10,
  中 = 20,
  大 = 50,
}
```

`const enum` 在编译时「内联」成数字 —— 没有运行时代码。

**但它有严重限制**：

- 不能用 `import type` 单独导入
- `isolatedModules: true` 时报错（Babel、esbuild、Vite 都是单独编译的）
- 不能反向映射

```ts
import { 每页 } from './常量'      // 报错：const enum 不能在 isolatedModules 下用
```

**现代构建工具（Vite、SWC）都不支持 `const enum`。**

## 五、用「常量对象 + typeof」

```ts
export const 状态们 = {
  待付款: '待付款',
  待发货: '待发货',
  已发货: '已发货',
} as const

export type 状态 = (typeof 状态们)[keyof typeof 状态们]
// '待付款' | '待发货' | '已发货'
```

```ts
const 值: 状态 = 状态们.待付款      // 有 IDE 补全
const 值2: 状态 = '待收货'          // 报错
```

**优点**：

- 类型和值只维护一处
- 有 IDE 补全（`状态们.` 之后弹出三个）
- 编译后是一个普通对象（能 tree-shake 到只保留用到的）
- 能反向查（`Object.values(状态们)`）

## 六、数组形式

```ts
export const 状态们 = ['待付款', '待发货', '已发货'] as const
export type 状态 = (typeof 状态们)[number]
```

```ts
状态们.map(s => <option>{s}</option>)      // 渲染下拉框
```

**适合「要遍历所有值」的场景**（下拉框、筛选器）。

## 七、一个实际的用法

```ts
// 常量/订单状态.ts
export const 订单状态们 = ['待付款', '待发货', '已发货', '已完成', '已取消'] as const

export type 订单状态 = (typeof 订单状态们)[number]

export const 状态文案: Record<订单状态, string> = {
  待付款: '等待付款',
  待发货: '等待发货',
  已发货: '运输中',
  已完成: '交易完成',
  已取消: '已取消',
}

export const 状态颜色: Record<订单状态, string> = {
  待付款: '--色-警示',
  待发货: '--色-主',
  已发货: '--色-主',
  已完成: '--色-成功',
  已取消: '--色-墨淡',
}
```

**加一个新状态时，两个 `Record` 都会报错** —— 编译器强制你补文案和颜色。

这比 `enum` 好得多：

```ts
enum 订单状态 { 待付款, 待发货 }

// 漏了新状态也不会报错
const 状态文案 = {
  [订单状态.待付款]: '等待付款',
}
```

## 八、什么时候 enum 还行

| 情况 | 用 enum？ |
|---|---|
| 数值标识（HTTP 状态码） | 可以（但常量对象也行） |
| 要和后端对齐的字符串 | 不用（字面量联合） |
| 要遍历 | 不用（数组 as const） |
| 要映射文案 | 不用（Record） |
| 传统的 Java/C# 背景团队 | 看团队约定 |

## 九、几个坑

### 一、`enum` 和字符串比较

```ts
enum 状态 {
  待付款 = '待付款',
}

'待付款' === 状态.待付款      // true（字符串比较）
```

但 `enum 状态 { 待付款 }`（数值）时：

```ts
'待付款' === 状态.待付款      // false（0 !== '待付款'）
```

### 二、从接口拿到的字符串要断言

```ts
const 数据 = await 回.json()
const 状态: 订单状态 = 数据.状态      // 报错：string 不能赋给 订单状态
```

要校验：

```ts
function 是订单状态(值: string): 值 is 订单状态 {
  return (订单状态们 as readonly string[]).includes(值)
}

if (!是订单状态(数据.状态)) throw new Error('状态不合法')
```

### 三、`as const` 忘了

```ts
const 状态们 = ['待付款', '待发货']      // string[]
type 状态 = (typeof 状态们)[number]      // string
```

不加 `as const` 时类型是 `string`，不是字面量联合。

## 十、一个反思

最早我用 `enum` —— 「TS 有这个功能，肯定比字符串好」。

后来遇到三个问题：

1. 从接口拿到的 `"待付款"` 赋给 `enum 状态` 要断言
2. `const enum` 在 Vite 里报错
3. 加新状态时「漏了文案映射」不报错

改成「常量对象 + typeof」之后，问题 1 和 3 都解决了。

**「语言有某个特性」不代表「该用它」** —— 要看它和周围工具链配不配。
""",
    标签=["TypeScript", "enum", "常量"],
)

加(
    "TS 的有类型 fetch 封装",
    "typescript",
    "2024-11-18",
    r"""
`fetch` 返回 `any` —— 等于没有类型。

## 一、问题

```ts
const 回 = await fetch('/接口/商品/')
const 数据 = await 回.json()      // any
数据.随便什么                     // 不报错
```

`json()` 返回 `Promise<any>` —— 后面全丢了类型。

## 二、第一层：泛型封装

```ts
interface 响应<T> {
  成功: boolean
  数据?: T
  错误?: { 代码: string; 信息: string }
}

async function 请求<T>(路径: string, 选项: RequestInit = {}): Promise<T> {
  const 回 = await fetch(路径, {
    credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json', ...(选项.headers as object) },
    ...选项,
  })

  const 结果: 响应<T> = await 回.json()

  if (!回.ok || !结果.成功) {
    throw new Error(结果.错误?.信息 || `请求失败（${回.status}）`)
  }

  return 结果.数据 as T
}
```

```ts
const 商品 = await 请求<商品>('/接口/商品/1/')
商品.名字      // string ✓
商品.不存在    // 报错 ✓
```

## 三、第二层：但 `as T` 还是假的

```ts
const 商品 = await 请求<商品>('/接口/商品/1/')
```

如果后端返回 `{ id: 1 }`（没有名字），`商品.名字` 是 `undefined` —— 但类型说是 `string`。

**编译期不报错，运行时崩。**

## 四、第三层：用 zod 校验

```bash
npm i zod
```

```ts
import { z } from 'zod'

const 商品结构 = z.object({
  id: z.number(),
  名字: z.string(),
  价格分: z.number().int(),
})

type 商品 = z.infer<typeof 商品结构>
```

```ts
async function 请求<TSchema extends z.ZodTypeAny>(
  路径: string,
  结构: TSchema,
  选项: RequestInit = {},
): Promise<z.infer<TSchema>> {
  const 回 = await fetch(路径, { credentials: 'same-origin', ...选项 })
  const 原始 = await 回.json()

  if (!原始.成功) {
    throw new Error(原始.错误?.信息 || '请求失败')
  }

  return 结构.parse(原始.数据)      // 校验失败会抛错，带具体字段
}
```

```ts
const 商品 = await 请求('/接口/商品/1/', 商品结构)
```

校验失败时：

```
ZodError: [
  { "code": "invalid_type", "expected": "string", "received": "undefined", "path": ["名字"] }
]
```

**能精确指出「哪个字段不对」。**

## 五、一个完整的封装

```ts
import { z } from 'zod'

class 接口错误 extends Error {
  constructor(
    public 代码: string,
    信息: string,
    public 状态: number,
    public 字段们?: Record<string, string>,
  ) {
    super(信息)
  }
}

interface 选项 extends RequestInit {
  超时毫秒?: number
  不用校验?: boolean
}

async function 请求<T extends z.ZodTypeAny>(
  路径: string,
  结构: T,
  选项: 选项 = {},
): Promise<z.infer<T>> {
  const { 超时毫秒 = 15000, ...剩余 } = 选项

  const 控制器 = new AbortController()
  const 定时 = setTimeout(() => 控制器.abort(), 超时毫秒)

  try {
    const 回 = await fetch(路径, {
      credentials: 'same-origin',
      signal: 控制器.signal,
      headers: { 'Content-Type': 'application/json', ...(剩余.headers as object) },
      ...剩余,
    })

    if (回.status === 401) {
      location.href = '/登录/?下次=' + encodeURIComponent(location.pathname)
      throw new 接口错误('未登录', '请先登录', 401)
    }

    const 原始 = await 回.json()

    if (!回.ok || !原始.成功) {
      throw new 接口错误(
        原始.错误?.代码 || String(回.status),
        原始.错误?.信息 || '请求失败',
        回.status,
      )
    }

    const 结果 = 结构.safeParse(原始.数据)
    if (!结果.success) {
      console.error('接口格式不符', 原始.数据, 结果.error)
      throw new 接口错误(
        '格式错误',
        `接口返回格式不符：${结果.error.issues[0].path.join('.')} ${结果.error.issues[0].message}`,
        500,
      )
    }

    return 结果.data
  } catch (错) {
    if ((错 as Error).name === 'AbortError') {
      throw new 接口错误('超时', '请求超时，请重试', 0)
    }
    throw 错
  } finally {
    clearTimeout(定时)
  }
}
```

## 六、结构复用

```ts
// 结构/商品.ts
import { z } from 'zod'

export const 商品 = z.object({
  id: z.number(),
  名字: z.string(),
  价格分: z.number(),
  库存: z.number(),
})

export const 分页 = <T extends z.ZodTypeAny>(项: T) =>
  z.object({
    列表: z.array(项),
    总数: z.number(),
    页: z.number(),
    总页: z.number(),
  })
```

```ts
// 接口/商品.ts
import { 请求 } from './请求'
import { 商品, 分页 } from '@/结构/商品'

export const 接口 = {
  取商品: (编号: number) => 请求(`/接口/商品/${编号}/`, 商品),
  取商品们: (参数: { 页?: number }) =>
    请求(`/接口/商品/?页=${参数.页 ?? 1}`, 分页(商品)),
}
```

## 七、几个坑

### 一、`z.infer` 和手写类型的漂移

```ts
const 商品结构 = z.object({ id: z.number(), 名字: z.string() })

// 错：手写一份
interface 商品 { id: number; 名字: string }

// 对：从 schema 推导
type 商品 = z.infer<typeof 商品结构>
```

手写两份的话，改一处忘另一处。

### 二、校验失败时用户看到什么

```ts
throw new 接口错误('格式错误', `字段 ${路径} 不对`, 500)
```

**别把 zod 的原始错误直接给用户** —— 用户看不懂 `invalid_type expected string received undefined`。

记到日志（供开发者看），给用户「数据格式异常，请联系客服」。

### 三、`safeParse` vs `parse`

```ts
结构.parse(数据)          // 失败抛 ZodError
结构.safeParse(数据)      // 返回 { success, data | error }
```

在 `try/catch` 里用 `parse` 更简洁；要自己处理错误用 `safeParse`。

### 四、性能

```ts
// 每次请求都校验一万条列表
```

zod 的校验有开销（每条约 1-2 微秒）。一千条 = 1-2 毫秒 —— 可以接受。

**但「大列表 + 高频请求」要留意**。

## 八、什么时候该上 zod

| 场景 | 上 zod？ |
|---|---|
| 内部项目、前后端同一人 | 可以不用（`as T` 够） |
| 多人协作、接口常变 | 是 |
| 第三方接口（字段不可控） | 是 |
| 表单校验 | 是（zod 也能做） |
| 性能敏感的路径 | 看（可以先只在开发环境校验） |

## 九、一个反思

最早我用 `as T` —— 「类型写对了就行」。

一次后端把 `价格分` 从 `number` 改成字符串 `"1050"`，前端 `价格分 / 100` 得 `NaN`，页面上价格显示 `NaN`。

加了 zod 之后，同样的改动会立刻报：

```
字段 价格分：Expected number, received string
```

**`as T` 是「我保证」，zod 是「我验证」。** 前者靠自觉，后者靠编译器。
""",
    标签=["TypeScript", "fetch", "zod"],
)

# ══════════════ CI/CD（13 → 15）
加(
    "CI 里的密钥扫描：别把密码提交上去了",
    "ci-cd",
    "2026-03-20",
    r"""
`config.py` 里写了数据库密码，推到 GitHub 了。

## 一、先假设「已经泄露」

只要推到了远程（哪怕是私有仓库），就当作泄露 —— 立刻换密钥。

```bash
# MySQL 改密码
ALTER USER '商店'@'%' IDENTIFIED BY '新密码';
FLUSH PRIVILEGES;

# 生成新的 Django SECRET_KEY
python -c "import secrets; print(secrets.token_urlsafe(64))"

# 换 SSH 部署密钥
ssh-keygen -t ed25519 -f ~/.ssh/新部署密钥 -N ""
```

## 二、清理 git 历史

**光删文件不够** —— `git log` 里还能看到。

```bash
# 用 git-filter-repo（推荐）
pip install git-filter-repo

git filter-repo --path .env --invert-paths
git filter-repo --path 配置.py --invert-paths

git push --force --all
git push --force --tags
```

或者用 `BFG`（更快，但功能少）：

```bash
java -jar bfg.jar --delete-files 配置.py
git reflog expire --expire=now --all
git gc --prune=now --aggressive
```

**清理后要通知所有协作者重新克隆** —— 他们的本地仓库还带着旧历史。

## 三、CI 里自动扫描：gitleaks

```bash
docker run --rm -v $(pwd):/仓 zricethezav/gitleaks:latest detect -s /仓 -v
```

或者用官方 action：

```yaml
- name: 扫描密钥
  uses: gitleaks/gitleaks-action@v2
  env:
    GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}
```

发现典型模式会报：

```
Finding:     DATABASE_PASSWORD = "密码123"
Secret:      密码123
RuleID:      generic-api-key
File:        config.py
Line:        12
Commit:      a1b2c3d4
```

## 四、`.gitignore` 要覆盖什么

```
# 环境变量
.env
.env.*
!.env.example

# 配置文件
配置.py
配置/本地.py

# 密钥
*.pem
*.key
*.p12

# 证书
证书/

# 数据库
*.sqlite3
*.sql.gz

# 上传的文件
上传/

# IDE
.vscode/settings.json
.idea/
```

**`.env.example` 要提交**（只有键名，没有值）：

```
DATABASE_HOST=127.0.0.1
DATABASE_NAME=商店
DATABASE_USER=商店
DATABASE_PASSWORD=
DJANGO_SECRET_KEY=
```

## 五、`.gitignore` 不管「已经跟踪的文件」

```bash
# 文件已经被 git 跟踪了
git add 配置.py
git commit -m "加了配置"

# 之后加到 .gitignore 里 —— 不会生效
```

要显式移除：

```bash
git rm --cached 配置.py
git commit -m "移除配置文件（含密码）"
```

**但历史里还有** —— 要 `filter-repo` 清理。

## 六、一个 CI 检查

```yaml
- name: 检查有没有把 .env 提交
  run: |
    if git ls-files | grep -E '^\.env($|\.)' | grep -v '\.env\.example'; then
      echo "错误：.env 被提交了"
      exit 1
    fi

- name: 检查代码里的密码模式
  run: |
    if grep -rInE '(password|密码)\s*=\s*["'"'"'][^"'"'"']{3,}["'"'"']' \
        --include='*.py' --include='*.js' --include='*.ts' . \
        | grep -v '你的密码\|示例\|example\|test'; then
      echo "错误：代码里有硬编码密码"
      exit 1
    fi
```

第二条例外了几个「示例值」—— 但要小心，太宽泛会漏。

## 七、几个常见的泄露点

| 位置 | 例子 |
|---|---|
| 配置文件 | `config.py` 里写死密码 |
| Dockerfile | `ENV DATABASE_PASSWORD=xxx` |
| compose | `environment: { PASSWORD: 硬编码 }` |
| 测试文件 | 测试里用真实密钥 |
| 注释 | `# 密码是 xxx` |
| 文档 | README 里写「服务器密码」 |
| 前端代码 | `const 密钥 = 'xxx'`（会打进包里） |

**前端代码里的任何东西都可能被看到** —— 用 F12 就能读。

## 八、几个坑

### 一、`filter-repo` 之后所有提交哈希都变了

```bash
# 协作者的老克隆和新历史完全不兼容
```

**必须让所有人重新克隆**（不是 `git pull`）。

### 二、fork 的仓库还有旧历史

如果有人已经 fork 了，你的清理不影响他的 fork。

**要联系他删除 fork，或者直接删仓库重建。**

### 三、CI 日志里的密钥

```yaml
- run: echo "密码是 ${{ secrets.密码 }}"
```

GitHub 会打码成 `***`，但如果做字符串处理可能绕过：

```yaml
- run: echo "${{ secrets.密码 }}" | base64
```

**base64 之后就不打码了** —— 会被写进日志。

### 四、缓存里带密钥

```yaml
- uses: actions/cache@v4
  with:
    path: |
      node_modules
      .env          # ← 危险
```

`.env` 被缓存后，理论上能通过还原缓存拿到（虽然只有同一仓库的 PR 能访问）。

## 九、一个完整的流程

```
1. 发现泄露 → 立刻换密钥（比清理历史更紧急）
2. 移除文件（git rm --cached）
3. 加进 .gitignore
4. 用 filter-repo 清理历史
5. 强制推送
6. 通知协作者重新克隆
7. 加 gitleaks 到 CI（防再犯）
8. 检查所有 fork
```

**第 1 步最重要** —— 加密钥永远比清历史快，而且「清完历史密钥还是泄露的」没有意义。

## 十、一个反思

最早我把 `配置.py` 提交了 —— 「仓库是私有的，没人看」。

后来要给别人看代码（面试、协作），才发现要么删历史、要么重写配置。

**「现在没人看」不等于「以后没人看」。** 从第一次提交就把密钥放进 `.env`，成本几乎为零。
""",
    标签=["CI/CD", "密钥", "安全"],
)

加(
    "CI 的矩阵测试：测哪些组合",
    "ci-cd",
    "2026-03-27",
    r"""
支持 Python 3.9-3.12、Node 18/20/22 —— 全测要 12 个组合。

## 一、全矩阵

```yaml
strategy:
  matrix:
    python-version: ['3.9', '3.10', '3.11', '3.12']
    os: [ubuntu-latest, windows-latest, macos-latest]
```

12 个组合 × 每个 4 分钟 = 48 分钟。Windows 2× 倍率、macOS 10× 倍率 —— 额度飞快。

## 二、只测关键组合

```yaml
strategy:
  matrix:
    include:
      # 最低支持版本（保证兼容）
      - python-version: '3.9'
        os: ubuntu-latest
        # 最新版本（保证正向兼容）
      - python-version: '3.12'
        os: ubuntu-latest
        # 部署目标平台
      - python-version: '3.12'
        os: ubuntu-latest
        extra: 全量测试
```

## 三、测试策略

| 版本 | 测什么 |
|---|---|
| **最低支持** | 全量测试（发现用了高版本才有的语法） |
| **最新** | 全量测试（发现被移除的 API） |
| **中间** | 只跑快速检查（跳过慢测试） |
| **部署目标** | 全量 + 构建 + E2E |

```yaml
strategy:
  matrix:
    include:
      - python-version: '3.9'
        全量: true
      - python-version: '3.10'
        全量: false
      - python-version: '3.11'
        全量: false
      - python-version: '3.12'
        全量: true

steps:
  - if: matrix.全量
    run: pytest tests/ --slow
  - if: ${{ !matrix.全量 }}
    run: pytest tests/ -m "not slow"
```

## 四、操作系统矩阵

| 系统 | 什么时候测 |
|---|---|
| Linux | 总是（服务器就是 Linux） |
| Windows | 团队有人用 Windows 开发时 |
| macOS | 有 macOS 专属功能，或者团队主力是 Mac |

**「部署在 Linux 就不测 Windows」是对的** —— 但要注意「文件路径大小写」这类差异：

```python
# Linux 上是两个文件，Windows 上是一个
from .商品 import 商品
from .Goods import 商品
```

只在 Linux 上测，可能掩盖「团队 Mac 开发者拉下来跑不了」的问题（macOS 默认大小写不敏感）。

## 五、Node 版本

```yaml
matrix:
  node-version: ['18', '20', '22']
```

只测 `20` 和 `22` 通常够 —— `18` 已经 EOL（2025-04）。

**看 Node 的 LTS 时间表**：

| 版本 | LTS 开始 | 维护到 |
|---|---|---|
| 18 | 2022-10 | 2025-04 |
| 20 | 2023-10 | 2026-04 |
| 22 | 2024-10 | 2027-04 |

**只测「当前 LTS」和「下一个 LTS」**。

## 六、数据库版本

```yaml
services:
  mysql:
    image: mysql:${{ matrix.mysql }}
```

```yaml
matrix:
  mysql: ['8.0', '8.4']
```

**数据库的版本差异比语言版本更危险** —— 默认字符集、SQL 模式、JSON 函数行为都可能不同。

至少测「生产用的版本」和「下一个大版本」（提前发现升级问题）。

## 七、`fail-fast`

```yaml
strategy:
  fail-fast: false
```

- `true`（默认）：一个失败就取消其他
- `false`：所有组合都跑完

**PR 上建议 `false`** —— 一次看到所有失败，不用逐个修再试。

但额度紧张时可以 `true`（省时间）。

## 八、一个实际的配置

```yaml
name: 测试

on:
  push:
    branches: [main]
  pull_request:
    branches: [main]

jobs:
  测试:
    runs-on: ${{ matrix.os }}
    timeout-minutes: 15
    strategy:
      fail-fast: false
      matrix:
        include:
          # 最低支持的 Python + 最低支持的 MySQL
          - python: '3.10'
            mysql: '8.0'
            os: ubuntu-latest
            全量: true
          # 生产组合
          - python: '3.12'
            mysql: '8.0'
            os: ubuntu-latest
            全量: true
          # 下一个大版本（提前发现升级问题）
          - python: '3.12'
            mysql: '8.4'
            os: ubuntu-latest
            全量: false

    services:
      mysql:
        image: mysql:${{ matrix.mysql }}
        env:
          MYSQL_ROOT_PASSWORD: root
          MYSQL_DATABASE: 测试
        ports: ['3306:3306']
        options: >-
          --health-cmd="mysqladmin ping -h localhost"
          --health-interval=5s
          --health-retries=10

    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: ${{ matrix.python }}
          cache: 'pip'
      - run: pip install -r requirements.txt

      - name: 快速测试
        run: pytest tests/ -m "not slow"

      - name: 全量测试
        if: matrix.全量
        run: pytest tests/
```

## 九、几个坑

### 一、矩阵里用 `exclude`

```yaml
matrix:
  python: ['3.9', '3.10', '3.11', '3.12']
  os: [ubuntu-latest, windows-latest]
  exclude:
    - python: '3.9'
      os: windows-latest
```

`exclude` 排除特定组合。

### 二、`include` 会新增组合

```yaml
matrix:
  python: ['3.11', '3.12']
  include:
    - python: '3.12'
      os: windows-latest
```

`include` 里的 `python: '3.12'` 匹配已有组合 → 给它加 `os`。如果 `python` 是新的，就新增一个组合。

### 三、`if` 里访问 matrix 变量

```yaml
- if: matrix.python == '3.12'
```

`if` 里不用 `${{ }}`（GitHub Actions 会自动包）。

### 四、服务容器的版本

```yaml
services:
  mysql:
    image: mysql:${{ matrix.mysql }}
```

如果 `matrix.mysql` 是数字（`8.0` 而不是 `'8.0'`），YAML 会解析成 `8.0`（浮点）→ `mysql:8` —— 拉不到。

**版本号要加引号。**

## 十、一个反思

最早我配了全矩阵 —— 4 个 Python × 3 个 OS。

每次 PR 跑 12 个 job，15 分钟，额度一个月用完。

改成「3 个关键组合」之后：5 分钟，覆盖了「最低支持 + 生产 + 下一个大版本」。

**矩阵的目标是「覆盖风险」，不是「覆盖所有可能」。**
""",
    标签=["CI/CD", "矩阵", "测试"],
)

输出 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_清单_44.json")
with open(输出, "w", encoding="utf-8") as f:
    json.dump(清单, f, ensure_ascii=False, indent=2)

print(f"生成 {输出}  共 {len(清单)} 篇")
总 = 0
for 项 in 清单:
    字 = len(re.sub(r"\s", "", 项["正文"]))
    总 += 字
    print(f"  {项['日期']}  {项['分类']:12} {字:5}字  {项['标题']}")
print(f"\n共 {总} 字")
