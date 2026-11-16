# -*- coding: utf-8 -*-
"""第四批：2024-09 ~ 2024-12，TypeScript 深入 + Next.js / React + 第一个完整项目。

按写作基线：这阶段还没有自己的后端，Next.js 用它自带的 API Routes
（本地跑，不是线上服务）或者直接读本地 JSON。
"""
import json
import os
import re

清单 = []


def 加(标题, 分类, 日期, 正文, 标签=None):
    清单.append(
        {
            "标题": 标题,
            "分类": 分类,
            "日期": 日期,
            "标签": 标签 or [],
            "摘要": "",
            "正文": 正文.strip() + "\n",
        }
    )


# ══════════════════════════════════════ TypeScript 深入
加(
    "泛型：写一个能装任何东西的购物车",
    "typescript",
    "2024-09-10",
    """
购物车能装商品，也能装优惠券、地址、订单。逻辑差不多，类型不同。

## 不用泛型

```ts
function 第一个商品(列表: 商品[]): 商品 | undefined {
  return 列表[0]
}

function 第一个优惠券(列表: 优惠券[]): 优惠券 | undefined {
  return 列表[0]
}

function 第一个地址(列表: 地址[]): 地址 | undefined {
  return 列表[0]
}
```

三份一模一样的代码。

## 用泛型

```ts
function 第一个<T>(列表: T[]): T | undefined {
  return 列表[0]
}

const 商品 = 第一个(商品们)       // 类型是 商品 | undefined
const 券 = 第一个(优惠券们)       // 类型是 优惠券 | undefined
```

`T` 是占位符，调用时由传入的数组推断出来。不用手动指定。

## 约束泛型必须有某些字段

```ts
function 合计<T>(列表: T[]): number {
  return 列表.reduce((和, 项) => 和 + 项.价格, 0)
  // 报错：Property '价格' does not exist on type 'T'
}
```

`T` 可以是任何东西，编译器不知道它有 `价格`。加约束：

```ts
function 合计<T extends { 价格: number; 数量: number }>(列表: T[]): number {
  return 列表.reduce((和, 项) => 和 + 项.价格 * 项.数量, 0)
}
```

现在传没有 `价格` 的数组会报错，传有的就正常。

## 接口之间复用

```ts
interface 商品 {
  id: number
  名字: string
  价格: number
  数量: number
  库存: number
}

interface 优惠券 {
  id: string
  名字: string
  减多少: number
}
```

两者都有 `id`、`名字`，抽象出来：

```ts
interface 有名字和编号 {
  id: number | string
  名字: string
}

interface 商品 extends 有名字和编号 {
  价格: number
  数量: number
}

interface 优惠券 extends 有名字和编号 {
  减多少: number
}

function 取名字<T extends 有名字和编号>(项: T): string {
  return 项.名字
}
```

## 泛型默认值

```ts
interface 分页结果<T = 商品> {
  列表: T[]
  总数: number
  页码: number
}

const 商品页: 分页结果 = { 列表: [], 总数: 0, 页码: 1 }        // T 是 商品
const 订单页: 分页结果<订单> = { 列表: [], 总数: 0, 页码: 1 }
```

写了默认值就少写几次 `<商品>`。

## 泛型在 React / Vue 组件里的用法

React：

```tsx
function 列表<T>({ 数据们, 渲染 }: {
  数据们: T[]
  渲染: (项: T) => React.ReactNode
}) {
  return <ul>{数据们.map((项, i) => <li key={i}>{渲染(项)}</li>)}</ul>
}

<列表 数据们={商品们} 渲染={商品 => 商品.名字} />
```

Vue 3.3+：

```vue
<script setup lang="ts" generic="T">
defineProps<{
  数据们: T[]
}>()
</script>
```

## 什么时候不值得用泛型

只有一个地方用、类型不会变的，直接写具体类型更好读。

```ts
// 过度设计
function 转大写<T extends string>(值: T): Uppercase<T> { ... }

// 够了
function 转大写(值: string): string {
  return 值.toUpperCase()
}
```

泛型是为了「多处复用、类型不同」，只有一处用就是给自己添负担。
""",
    标签=["TypeScript", "泛型"],
)

加(
    "TS 的类型收窄（narrowing）怎么做的",
    "typescript",
    "2024-09-14",
    """
接口返回的商品价格可能是数字，也可能是字符串（有些后端这样）。处理前要先判断。

## typeof 收窄

```ts
function 算总价(价格: number | string, 数量: number): number {
  if (typeof 价格 === 'string') {
    return Number(价格) * 数量   // 这里 价格 是 string
  }
  return 价格 * 数量             // 这里 价格 是 number
}
```

`typeof` 能区分：`'string'`、`'number'`、`'boolean'`、`'undefined'`、`'object'`、`'function'`、`'bigint'`、`'symbol'`。

注意 `typeof null === 'object'`，判 null 要单独写：

```ts
if (值 === null) { /* ... */ }
```

## in 收窄

```ts
type 商品 = { 名字: string; 价格: number }
type 优惠券 = { 名字: string; 减多少: number }

function 显示(项: 商品 | 优惠券) {
  if ('价格' in 项) {
    return `${项.名字} ¥${项.价格}`      // 商品
  }
  return `${项.名字} 减 ${项.减多少}`   // 优惠券
}
```

## instanceof 收窄

```ts
function 处理错误(错: unknown): string {
  if (错 instanceof Error) {
    return 错.message          // 这里 错 是 Error
  }
  return String(错)
}
```

## 判别标签（可辨识联合）

给每种类型加一个字面量字段：

```ts
type 活动 =
  | { 种类: '满减'; 满: number; 减: number }
  | { 种类: '折扣'; 折: number }
  | { 种类: '包邮' }

function 算优惠(活动项: 活动, 原价: number): number {
  switch (活动项.种类) {
    case '满减':
      return 原价 >= 活动项.满 ? 原价 - 活动项.减 : 原价
    case '折扣':
      return 原价 * 活动项.折
    case '包邮':
      return 原价
  }
}
```

`switch` 里每个 `case` 自动收窄，能直接访问对应的字段。这是 TS 里最实用的模式。

## 穷尽检查

```ts
function 算优惠(活动项: 活动, 原价: number): number {
  switch (活动项.种类) {
    case '满减': /* ... */
    case '折扣': /* ... */
    case '包邮': /* ... */
    default:
      const 不该到这: never = 活动项
      throw new Error(`未知活动：${不该到这}`)
  }
}
```

以后加了新的活动种类但忘了处理，那个 `never` 赋值会报错。

## 断言函数

```ts
function 断言非空<T>(值: T | null | undefined, 消息: string): asserts 值 is T {
  if (值 === null || 值 === undefined) {
    throw new Error(消息)
  }
}

const 车 = 从本地读()
断言非空(车, '购物车没初始化')
车.商品们.forEach(项 => { /* 这里 车 已经不是 null */ })
```

`asserts 值 is T` 告诉编译器「这个函数返回后，值一定不是 null」。

## 数组的类型守卫

```ts
function 不是空值<T>(值: T | null | undefined): 值 is T {
  return 值 !== null && 值 !== undefined
}

const 有价格的 = 商品们.filter(项 => 不是空值(项.价格))
// 类型是 有价格的，不是 (商品 | undefined)[]
```

`.filter(Boolean)` 在 TS 里不会自动收窄类型，要显式写守卫函数。
""",
    标签=["TypeScript", "类型收窄"],
)

加(
    "TS 的工具类型：Partial、Pick、Omit、Record",
    "typescript",
    "2024-09-18",
    """
TypeScript 自带的这几个，省了手写很多重复类型。

## Partial：全都可选

```ts
interface 商品 {
  id: number
  名字: string
  价格: number
  库存: number
}

type 商品草稿 = Partial<商品>
// { id?: number; 名字?: string; 价格?: number; 库存?: number }
```

用在「编辑时只改一部分字段」：

```ts
function 改商品(编号: number, 改动: Partial<商品>) {
  Object.assign(商品们.find(项 => 项.id === 编号)!, 改动)
}

改商品(1, { 价格: 9.9 })   // 只改价格
```

## Required：全都必填

```ts
type 完整商品 = Required<商品草稿>
type 只读商品 = Readonly<商品>
```

## Pick：只取几个

```ts
type 商品摘要 = Pick<商品, 'id' | '名字' | '价格'>
// { id: number; 名字: string; 价格: number }
```

列表页只要几个字段，用 `Pick` 定义专门的类型。

## Omit：排除几个

```ts
type 不带库存的商品 = Omit<商品, '库存'>
// { id: number; 名字: string; 价格: number }
```

创建商品时还没有 id：

```ts
type 新商品 = Omit<商品, 'id'>
function 新建(数据: 新商品) { /* ... */ }
```

## Record：键值对

```ts
type 分类商品 = Record<string, 商品[]>

const 按分类: 分类商品 = {
   '生鲜': [{ ... }],
   '零食': [{ ... }]
}
```

比 `{ [键: string]: 商品[] }` 简洁。

键可以限定成字面量：

```ts
type 库存状态 = Record<'有货' | '无货' | '预售', number>

const 统计: 库存状态 = { 有货: 120, 无货: 8, 预售: 3 }
```

## 组合用

```ts
// 列表接口返回：商品去掉详情，加个序号
type 列表项 = Pick<商品, 'id' | '名字' | '价格' | '库存'> & { 序号: number }

// 表单提交：所有字段都可选，但 id 必填
type 表单改动 = Partial<Omit<商品, 'id'>> & Pick<商品, 'id'>

// 分页接口
type 分页<T> = {
  列表: T[]
  总数: number
  页码: number
  每页: number
}

type 商品分页 = 分页<商品>
type 订单分页 = 分页<订单>
```

## 几个有用的

```ts
// 从数组类型取元素类型
type 商品项 = 商品[] extends (infer U)[] ? U : never
// 或
type 商品项 = 商品[number]

// 从函数返回类型取
type 返回值 = ReturnType<typeof 取商品>

// 从 Promise 里取
type 解开 = Awaited<Promise<商品>>
```

## 一个实际的用法：接口层类型对齐

```ts
// 后端返回的原始结构
interface 商品DTO {
  id: number
  名称: string
  单价: number
  库存量: number
  上架: boolean
}

// 前端用的
interface 商品 {
  id: number
  名字: string
  价格: number
  库存: number
  上架: boolean
}

// 转换函数，类型对不上编译期就报错
function 转商品(原: 商品DTO): 商品 {
  return {
    id: 原.id,
    名字: 原.名称,
    价格: 原.单价,
    库存: 原.库存量,
    上架: 原.上架
  }
}
```

后端改了字段名，这个转换函数立刻报错，不用等到运行时。
""",
    标签=["TypeScript", "工具类型"],
)

# ══════════════════════════════════════ Next.js / React
加(
    "React 和 Vue 的状态写法差在哪",
    "react-next",
    "2024-10-08",
    """
同时写过两边之后，最明显的差别是「怎么改状态」。

## Vue：直接改

```vue
<script setup>
import { ref, reactive } from 'vue'

const 件数 = ref(0)
function 加一() {
  件数.value++
}

const 购物车 = reactive({ 商品们: [] })
function 加入(商品) {
  购物车.商品们.push(商品)     // 直接 push
}
</script>
```

Vue 用 Proxy 拦截，改了就生效。

## React：必须换一个新值

```jsx
import { useState } from 'react'

const [件数, 设置件数] = useState(0)
function 加一() {
  设置件数(件数 + 1)
}

const [购物车, 设置购物车] = useState([])
function 加入(商品) {
  设置购物车([...购物车, 商品])   // 必须新建数组
  购物车.push(商品)                // 这样不行，界面不更新
}
```

React 靠「引用变了」判断要不要重新渲染。原地改数组，引用没变，不渲染。

所以 React 里到处是展开运算符：

```js
// 加一项
设置列表([...列表, 新项])

// 删一项
设置列表(列表.filter(项 => 项.id !== 要删的))

// 改一项
设置列表(列表.map(项 => 项.id === 编号 ? { ...项, 价格: 9.9 } : 项))

// 改对象的一个字段
设置表单({ ...表单, 手机号: '138...' })
```

## 函数式更新

```js
// 有问题的写法
function 连加三次() {
  设置件数(件数 + 1)
  设置件数(件数 + 1)
  设置件数(件数 + 1)
}
// 结果只加了 1，因为三次读到的 件数 都是同一个值
```

用函数式：

```js
设置件数(前一个 => 前一个 + 1)
设置件数(前一个 => 前一个 + 1)
设置件数(前一个 => 前一个 + 1)
// 加 3
```

异步回调里尤其容易踩：

```js
setTimeout(() => {
  设置件数(件数 + 1)          // 可能读到过期值
  设置件数(前一个 => 前一个 + 1)  // 安全
}, 1000)
```

## 计算值

Vue：

```js
const 合计 = computed(() => 购物车.value.reduce((和, 项) => 和 + 项.价格 * 项.数量, 0))
```

React 没有 computed，直接算：

```js
const 合计 = 购物车.reduce((和, 项) => 和 + 项.价格 * 项.数量, 0)
```

每次渲染都重算。要缓存用 `useMemo`：

```js
const 合计 = useMemo(
  () => 购物车.reduce((和, 项) => 和 + 项.价格 * 项.数量, 0),
  [购物车]
)
```

但注意：**`useMemo` 不是必须的**。这个计算本身很快，加 `useMemo` 反而多一层开销。只有计算确实重（比如过滤几千条）才需要。

## 副作用

Vue：

```js
watch(搜索关键词, (新值) => {
  加载商品(新值)
})
```

React：

```js
useEffect(() => {
  加载商品(搜索关键词)
}, [搜索关键词])     // 依赖数组
```

React 的 `useEffect` 有两个容易出错的点：

1. **依赖数组漏写** → 用了旧值
2. **依赖是对象/数组** → 每次渲染都是新引用，无限循环

第二种的修法：

```js
// 错
useEffect(() => { /* ... */ }, [{ 页码, 每页 }])   // 每次都是新对象

// 对：拆成基本值
useEffect(() => { /* ... */ }, [页码, 每页])
```

## 我的感受

Vue 的写法更接近「改数据」，React 更接近「描述新状态」。

React 的不可变更新在一开始很别扭，写习惯了之后有个好处：**能明确知道状态是什么时候变的**，因为每次都是新对象，比对引用就知道变没变。

Vue 的 Proxy 写法省事，但有时候「改了什么」不那么直观，尤其在深层嵌套的数据里。
""",
    标签=["React", "Vue3", "状态"],
)

加(
    "Next.js 的 App Router 和文件即路由",
    "react-next",
    "2024-10-12",
    """
## 目录结构

```
app/
├─ layout.jsx          # 根布局，所有页面共用
├─ page.jsx            # 首页 /
├─ 商品/
│  ├─ page.jsx         # /商品
│  └─ [编号]/
│     └─ page.jsx      # /商品/123
├─ 购物车/
│  └─ page.jsx         # /购物车
└─ api/
   └─ 商品/
      └─ route.js      # /api/商品（接口，不是页面）
```

**文件名就是路由**，不用配路由表。

## page.jsx 和 layout.jsx

```jsx
// app/layout.jsx
export default function 根布局({ children }) {
  return (
    <html lang="zh-CN">
      <body>
        <nav>
          <a href="/商品">商品</a>
          <a href="/购物车">购物车</a>
        </nav>
        {children}
      </body>
    </html>
  )
}
```

```jsx
// app/购物车/page.jsx
export default function 购物车页() {
  return <h1>购物车</h1>
}
```

`layout` 会包住下面所有页面，切页面时它不重新渲染（导航栏状态能保留）。

## 动态路由

```jsx
// app/商品/[编号]/page.jsx
export default function 商品详情({ params }) {
  return <h1>商品编号：{params.编号}</h1>
}
```

访问 `/商品/123`，`params.编号` 就是 `'123'`。

多层：`app/分类/[分类]/商品/[编号]/page.jsx` → `/分类/生鲜/商品/123`。

## 数据获取

服务器组件里可以直接 `async`：

```jsx
// app/商品/page.jsx
export default async function 商品页() {
  const 回 = await fetch('http://127.0.0.1:3000/api/商品', { cache: 'no-store' })
  const 商品们 = await 回.json()

  return (
    <ul>
      {商品们.map(项 => <li key={项.id}>{项.名字} ¥{项.价格}</li>)}
    </ul>
  )
}
```

这段在**服务器上**跑，不是浏览器。所以：

- 不会暴露接口地址给用户
- 可以直接连数据库（不经过 HTTP）
- 首屏是服务端渲染好的 HTML

## 缓存控制

```js
fetch(地址, { cache: 'no-store' })          // 每次都取最新的
fetch(地址, { next: { revalidate: 60 } })   // 60 秒内用缓存
fetch(地址)                                  // 默认：永久缓存（静态）
```

默认行为容易踩坑 —— 商品价格改了但页面显示旧的，就是因为这个默认缓存。

## 客户端组件

需要交互（点击、useState）的组件，顶部加 `'use client'`：

```jsx
'use client'
import { useState } from 'react'

export default function 数量选择() {
  const [件数, 设置件数] = useState(1)
  return (
    <button onClick={() => 设置件数(件数 + 1)}>{件数}</button>
  )
}
```

规则：

- **默认是服务器组件**（不能有 useState、onClick）
- 要交互就加 `'use client'`，加完之后它和它的子组件都在浏览器跑

实践上是「叶子节点用客户端组件，外壳用服务器组件」：

```jsx
// app/购物车/page.jsx   服务器组件
export default async function 购物车页() {
  const 商品们 = await 取购物车()
  return (
    <div>
      <h1>购物车</h1>
      <商品列表 数据们={商品们} />      {/* 服务器组件 */}
      <结算按钮 />                     {/* 客户端组件，有 onClick */}
    </div>
  )
}
```

## API Routes

```js
// app/api/商品/route.js
export async function GET() {
  return Response.json(商品们)
}

export async function POST(请求) {
  const 数据 = await 请求.json()
  // ...
  return Response.json({ 成功: true }, { status: 201 })
}
```

访问 `/api/商品`。文件名叫 `route.js`（不是 page.jsx）。

## 和 Vue 的思路差别

Vue + Vite 是纯客户端渲染（CSR）：浏览器下载 JS，JS 再渲染页面。首屏白屏时间较长。

Next.js 默认服务端渲染（SSR）：服务器生成好 HTML 发过来，浏览器立刻能看到内容，之后再「水合」（hydration）让页面能交互。

代价是心智模型复杂一点 —— 要区分「这段代码在服务器跑」还是「在浏览器跑」。
""",
    标签=["Next.js", "React", "路由"],
)

加(
    "Next.js 的服务器组件和客户端组件怎么分",
    "react-next",
    "2024-10-16",
    """
刚接触时最容易犯的错：在服务器组件里写 `useState`，然后报错。

```
You're importing a component that needs useState.
It only works in a Client Component but none of its parents are marked with "use client"
```

## 默认是服务器组件

App Router 里，没标 `'use client'` 的都是服务器组件。

服务器组件能做的：

```jsx
export default async function 商品页() {
  const 商品们 = await 数据库.查商品()      // 直接查库
  const 评论数 = await 数据库.数评论()      // 多次查，并发

  return <列表 数据们={商品们} />
}
```

不能做的：

- `useState` / `useEffect` / 任何 Hook
- `onClick` / `onChange` 这类事件
- `window` / `document` / `localStorage`
- 依赖浏览器 API 的第三方库

## 客户端组件

```jsx
'use client'
import { useState } from 'react'

export default function 加购按钮({ 商品 }) {
  const [加载中, 设置加载中] = useState(false)

  async function 点() {
    设置加载中(true)
    await fetch('/api/购物车', { method: 'POST', body: JSON.stringify(商品) })
    设置加载中(false)
  }

  return <button onClick={点} disabled={加载中}>{加载中 ? '加入中' : '加入购物车'}</button>
}
```

## 怎么分

| 需求 | 服务器 | 客户端 |
|---|---|---|
| 查数据库 | ✓ | |
| 读密钥、环境变量 | ✓ | |
| 减少打包体积 | ✓ | |
| 点击、输入 | | ✓ |
| useState / useEffect | | ✓ |
| 浏览器 API | | ✓ |

**原则：能用服务器就用服务器，需要交互才下到客户端。**

## `'use client'` 会传染

标了 `'use client'` 的组件，它 import 的子组件全都变成客户端组件。所以要在尽量低的层级标。

```jsx
// app/商品/page.jsx  服务器组件
import 筛选栏 from './筛选栏'      // 客户端（有搜索输入）
import 商品列表 from './商品列表'  // 服务器

export default async function 商品页({ searchParams }) {
  const 商品们 = await 取商品(searchParams.关键词)
  return (
    <>
      <筛选栏 默认值={searchParams.关键词} />
      <商品列表 数据们={商品们} />
    </>
  )
}
```

只有 `筛选栏` 是客户端，`商品列表` 还是服务器渲染。如果把 `'use client'` 写在 `page.jsx` 上，整个页面都变客户端了。

## 服务器组件传数据给客户端组件

只能传**可序列化**的东西：字符串、数字、布尔、数组、普通对象、Date。

不能传：

```jsx
<客户端组件 回调={() => {}} />        // 函数不行
<客户端组件 日期={new Date()} />       // Date 可以
<客户端组件 图={require('./a.png')} /> // 组件不行
```

传函数要改成「在客户端组件里自己定义」。

## 一个实际的分法

购物车页：

```jsx
// app/购物车/page.jsx  服务器
import { 取购物车 } from '@/lib/数据'
import 购物车交互 from './购物车交互'    // 客户端

export default async function 购物车页() {
  const 商品们 = await 取购物车()      // 直接查库，不发 HTTP
  return <购物车交互 初始数据={商品们} />
}
```

```jsx
// app/购物车/购物车交互.jsx  客户端
'use client'
import { useState } from 'react'

export default function 购物车交互({ 初始数据 }) {
  const [商品们, 设置商品们] = useState(初始数据)

  function 删(编号) {
    设置商品们(商品们.filter(项 => 项.id !== 编号))
  }

  const 合计 = 商品们.reduce((和, 项) => 和 + 项.价格 * 项.数量, 0)

  return (
    <div>
      {商品们.map(项 => (
        <div key={项.id}>
          {项.名字} ¥{项.价格}
          <button onClick={() => 删(项.id)}>删除</button>
        </div>
      ))}
      <p>合计：¥{合计}</p>
    </div>
  )
}
```

数据在服务器查好，交互在客户端做。这样首屏快、又不缺交互。
""",
    标签=["Next.js", "服务器组件"],
)

加(
    "React 的 useEffect 依赖数组",
    "react-next",
    "2024-10-20",
    """
## 三种情况

```jsx
// 1. 不写：每次渲染都跑（几乎总是错的）
useEffect(() => { /* ... */ })

// 2. 空数组：只跑一次（挂载时）
useEffect(() => { /* ... */ }, [])

// 3. 有依赖：依赖变了就跑
useEffect(() => { /* ... */ }, [页码, 关键词])
```

## 漏写依赖

```jsx
const [页码, 设置页码] = useState(1)
const [关键词, 设置关键词] = useState('')

useEffect(() => {
  加载商品(页码, 关键词)
}, [页码])      // 漏了 关键词
```

关键词变了但页码没变，不会重新加载。这种 bug 表现为「搜索框输入了但列表不变」。

ESLint 的 `react-hooks/exhaustive-deps` 规则能抓这个。建议开成 `warn`，至少能看见提示。

## 依赖是对象会无限循环

```jsx
// 错
useEffect(() => {
  加载(筛选条件)
}, [筛选条件])     // 筛选条件 每次渲染都是新对象
```

`{ 页码: 1 } !== { 页码: 1 }`，引用不同，effect 每次都跑。effect 里如果又改状态，就是死循环。

修法一，拆成基本类型：

```jsx
useEffect(() => {
  加载(页码, 关键词)
}, [页码, 关键词])
```

修法二，`useMemo` 稳定引用：

```jsx
const 筛选条件 = useMemo(() => ({ 页码, 关键词 }), [页码, 关键词])
useEffect(() => {
  加载(筛选条件)
}, [筛选条件])
```

## 清理函数

```jsx
useEffect(() => {
  const 定时器 = setInterval(刷新价格, 5000)
  return () => clearInterval(定时器)     // 组件卸载或依赖变化时执行
}, [])
```

不写清理函数，组件卸载后定时器还在跑，访问了已卸载组件的状态会警告：

```
Warning: Can't perform a React state update on an unmounted component
```

常见的清理：

```jsx
useEffect(() => {
  let 已取消 = false

  fetch('/api/商品').then(r => r.json()).then(数据 => {
    if (!已取消) 设置商品们(数据)
  })

  return () => { 已取消 = true }
}, [])
```

或者用 AbortController：

```jsx
useEffect(() => {
  const 控制器 = new AbortController()
  fetch('/api/商品', { signal: 控制器.signal })
    .then(r => r.json())
    .then(设置商品们)
    .catch(错 => {
      if (错.name !== 'AbortError') console.error(错)
    })
  return () => 控制器.abort()
}, [])
```

## 异步函数不能直接当 effect

```jsx
// 错
useEffect(async () => {
  const 数据 = await 加载()
}, [])
```

effect 必须返回 `undefined` 或清理函数，`async` 函数返回 Promise，React 报错：

```
Warning: An effect function must not return anything besides a function
```

正确写法：

```jsx
useEffect(() => {
  ;(async () => {
    const 数据 = await 加载()
    设置商品们(数据)
  })()
}, [])
```

或者在外面定义好：

```jsx
async function 加载() { /* ... */ }
useEffect(() => { 加载() }, [])
```

## 什么时候不该用 useEffect

很多 `useEffect` 是多余的。

**一、可以用事件处理的，别用 effect**

```jsx
// 不要这样：点按钮后通过状态变化触发 effect
const [要提交, 设置要提交] = useState(false)
useEffect(() => {
  if (要提交) { 提交(); 设置要提交(false) }
}, [要提交])

// 直接在事件里做
function 点提交() {
  提交()
}
```

**二、能算出来的，别存状态**

```jsx
// 不要这样
const [合计, 设置合计] = useState(0)
useEffect(() => {
  设置合计(商品们.reduce((和, 项) => 和 + 项.价格 * 项.数量, 0))
}, [商品们])

// 直接算
const 合计 = 商品们.reduce((和, 项) => 和 + 项.价格 * 项.数量, 0)
```

`useEffect` 只在「要跟外部世界同步」时用：网络请求、订阅、DOM 操作、定时器。纯粹的派生值不需要。
""",
    标签=["React", "useEffect"],
)

# ══════════════════════════════════════ 第一个完整项目
加(
    "第一个完整的购物车项目：我怎么拆的",
    "工程化",
    "2024-11-05",
    """
从前端角度做的第一个完整的项目。记录结构和几个决定。

## 技术栈

```
Vue 3 + Vite + TypeScript + Pinia
数据用本地 JSON 文件，没有真后端
```

## 目录

```
src/
├─ main.ts
├─ App.vue
├─ router/
│  └─ index.ts
├─ stores/
│  ├─ 购物车.ts
│  └─ 商品.ts
├─ views/
│  ├─ 商品列表.vue
│  ├─ 商品详情.vue
│  ├─ 购物车页.vue
│  └─ 结算页.vue
├─ components/
│  ├─ 商品卡.vue
│  ├─ 数量选择.vue
│  └─ 价格显示.vue
├─ api/
│  └─ index.ts
└─ types/
   └─ index.ts
```

## 几个决定

### 一、接口层单独一层

```ts
// api/index.ts
const 基地址 = import.meta.env.VITE_接口地址 || ''

async function 请求<T>(路径: string, 选项: RequestInit = {}): Promise<T> {
  const 回 = await fetch(`${基地址}${路径}`, {
    headers: { 'Content-Type': 'application/json' },
    ...选项
  })
  if (!回.ok) throw new Error(`HTTP ${回.status}`)
  if (回.status === 204) return null as T
  return 回.json()
}

export const 接口 = {
  取商品们: () => 请求<商品[]>('/商品列表.json'),
  取商品: (编号: number) => 请求<商品>(`/商品-${编号}.json`),
  取优惠券: () => 请求<优惠券[]>('/优惠券.json')
}
```

好处：组件里不直接碰 `fetch`，换实现（比如换成 axios）只改这一个文件。

### 二、类型放一个文件

```ts
// types/index.ts
export interface 商品 {
  id: number
  名字: string
  价格: number
  库存: number
  图片: string
  分类: string
}

export interface 购物车项 {
  商品: 商品
  数量: number
  选中: boolean
}

export interface 优惠券 {
  id: string
  名字: string
  满: number
  减: number
}
```

组件之间共享的类型集中放，避免互相 import 造成循环。

### 三、购物车状态放 Pinia

```ts
// stores/购物车.ts
import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import type { 商品, 购物车项 } from '@/types'

export const use购物车 = defineStore('购物车', () => {
  const 项们 = ref<购物车项[]>([])

  const 总数 = computed(() => 项们.value.reduce((和, 项) => 和 + 项.数量, 0))

  const 合计 = computed(() =>
    项们.value
      .filter(项 => 项.选中)
      .reduce((和, 项) => 和 + 项.商品.价格 * 项.数量, 0)
  )

  function 加入(商品: 商品, 数量 = 1) {
    const 已有 = 项们.value.find(项 => 项.商品.id === 商品.id)
    if (已有) {
      已有.数量 += 数量
    } else {
      项们.value.push({ 商品, 数量, 选中: true })
    }
    存本地()
  }

  function 移除(编号: number) {
    项们.value = 项们.value.filter(项 => 项.商品.id !== 编号)
    存本地()
  }

  function 存本地() {
    localStorage.setItem('购物车', JSON.stringify(项们.value))
  }

  function 读本地() {
    const 存着 = localStorage.getItem('购物车')
    if (存着) 项们.value = JSON.parse(存着)
  }

  return { 项们, 总数, 合计, 加入, 移除, 读本地 }
})
```

### 四、路由懒加载

```ts
// router/index.ts
import { createRouter, createWebHistory } from 'vue-router'

export default createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', component: () => import('@/views/商品列表.vue') },
    { path: '/商品/:编号', component: () => import('@/views/商品详情.vue') },
    { path: '/购物车', component: () => import('@/views/购物车页.vue') },
    { path: '/结算', component: () => import('@/views/结算页.vue') }
  ]
})
```

`() => import(...)` 会让每个页面单独打一个 chunk，首屏只下载首页那个。

## 学到的三件事

**一、类型要早写**

一开始想着「先跑通再补类型」，结果补的时候发现接口返回的字段名和界面用的对不上，改了十几个文件。

**二、状态该放哪要想清楚**

商品数据放 `商品` store，购物车放 `购物车` store。一开始把商品列表也放进购物车 store，后来发现详情页也要用商品数据，拆出来才合理。

**三、本地存储要防脏数据**

```ts
function 读本地() {
  try {
    const 存着 = localStorage.getItem('购物车')
    if (!存着) return
    const 解析 = JSON.parse(存着)
    if (!Array.isArray(解析)) return
    项们.value = 解析.filter(项 => 项?.商品?.id)
  } catch {
    项们.value = []
  }
}
```

不能直接 `JSON.parse` 就用 —— 版本更新后结构变了，旧数据会让页面崩。

## 这个项目的局限

没有真后端，所有数据是本地 JSON 文件，不能真的下单、不能持久化到服务器。那时候还没学后端，只能做到这一步。

后面的计划是给它配一个真后端。
""",
    标签=["项目实战", "Vue3", "TypeScript"],
)

加(
    "把请求封装成一层之后，改接口只改一个文件",
    "工程化",
    "2024-11-12",
    """
## 不封装的后果

```js
// 商品列表.vue
const 商品们 = await fetch('/商品列表.json').then(r => r.json())

// 商品详情.vue
const 商品 = await fetch(`/商品-${编号}.json`).then(r => r.json())

// 购物车页.vue
const 券们 = await fetch('/优惠券.json').then(r => r.json())
```

后来要改成走真实接口 `http://127.0.0.1:8000/商品/`，三个文件都得改。

## 封装一层

```ts
// api/index.ts
const 基地址 = import.meta.env.VITE_接口地址 || ''

async function 请求<T>(路径: string, 选项: RequestInit = {}): Promise<T> {
  const 回 = await fetch(`${基地址}${路径}`, {
    headers: { 'Content-Type': 'application/json', ...(选项.headers as object) },
    ...选项
  })

  if (!回.ok) {
    const 错误 = await 回.json().catch(() => ({}))
    throw new Error(错误.message || `请求失败（${回.status}）`)
  }

  if (回.status === 204) return null as T
  return 回.json()
}

export const 接口 = {
  取商品们: () => 请求<商品[]>('/商品列表.json'),
  取商品: (编号: number) => 请求<商品>(`/商品-${编号}.json`),
  取优惠券: () => 请求<优惠券[]>('/优惠券.json')
}
```

## 效果

组件里：

```ts
import { 接口 } from '@/api'

const 商品们 = await 接口.取商品们()
const 商品 = await 接口.取商品(123)
```

改接口地址只改 `api/index.ts` 里的 `基地址`，或者改每个方法里的路径。

## 再加一层：错误处理

```ts
async function 请求<T>(路径: string, 选项: RequestInit = {}): Promise<T> {
  try {
    const 回 = await fetch(`${基地址}${路径}`, { ... })

    if (回.status === 401) {
      // 未登录，跳登录页
      location.href = `/登录?下一步=${encodeURIComponent(location.pathname)}`
      throw new Error('需要登录')
    }

    if (!回.ok) {
      const 错误 = await 回.json().catch(() => ({}))
      throw new Error(错误.message || `请求失败（${回.status}）`)
    }

    return 回.status === 204 ? (null as T) : 回.json()
  } catch (错) {
    if (错 instanceof TypeError) {
      // fetch 在网络层失败时抛的是 TypeError
      throw new Error('网络连接失败，检查一下网络')
    }
    throw 错
  }
}
```

`fetch` 网络失败时抛 `TypeError: Failed to fetch`，直接显示这个给用户看不懂。

## 加载状态也统一管

```ts
import { ref } from 'vue'

const 正在加载 = ref(0)     // 计数器，不是布尔值

async function 请求<T>(路径: string, 选项: RequestInit = {}): Promise<T> {
  正在加载.value++
  try {
    // ...
  } finally {
    正在加载.value--
  }
}

export { 正在加载 }
```

用计数器而不是布尔值 —— 同时发三个请求时，布尔值会在第一个完成时就变 false，但还有两个在跑。

组件里：

```vue
<template>
  <div v-if="正在加载 > 0" class="加载条"></div>
  <商品列表 v-else :数据们="商品们" />
</template>
```

## 一个反思

封装做得过早也有问题。我一开始就写了完整的封装（带重试、带缓存、带进度），结果一半功能没用上，还增加调试难度。

现在的做法：**先裸写，重复三次之后再抽**。三个地方都写了 `fetch().then(r => r.json())` 才说明真的该封装。
""",
    标签=["封装", "请求", "工程化"],
)

加(
    "Vue Router 的三个钩子和一个坑",
    "vue3",
    "2024-11-20",
    """
## 路由守卫：进入前拦截

```ts
router.beforeEach((去往, 来自) => {
  if (去往.meta.需要登录 && !用户已登录()) {
    return { path: '/登录', query: { 下一步: 去往.fullPath } }
  }
})
```

返回 `false` 取消导航，返回一个路由对象就跳过去，返回 `undefined` 继续。

## 离开前确认

结算页填了一半，用户点返回要提醒：

```ts
onBeforeRouteLeave((去往, 来自, 下一步) => {
  if (表单有内容() && !已确认()) {
    const 确认 = window.confirm('填的内容还没提交，确定离开？')
    if (!确认) 下一步(false)
  }
})
```

用 `onBeforeRouteLeave` 在组件里，比全局守卫方便 —— 只管这一个页面。

## 路由变化监听

```ts
watch(() => route.params.编号, (新编号) => {
  if (新编号) 加载商品(Number(新编号))
})
```

`/商品/1` 跳到 `/商品/2` 时，组件不会重新创建（同一个组件），所以 `onMounted` 不会跑第二次。要用 `watch` 监听参数。

## 那个坑：query 和 params 的类型

```ts
const route = useRoute()

route.params.编号      // string | string[]
route.query.关键词     // string | null
```

都是字符串。要做数字运算得手动转：

```ts
const 编号 = Number(route.params.编号)
const 页码 = Number(route.query.页码) || 1
```

`route.params.编号` 的类型是 `string | string[]`（因为可能是动态段匹配多个），直接用会报错。TS 项目里要断言或者用 `as string`。

## 保留滚动位置

```ts
const router = createRouter({
  history: createWebHistory(),
  routes: [...],
  scrollBehavior(去往, 来自, 保存的位置) {
    if (保存的位置) return 保存的位置
    return { top: 0 }
  }
})
```

不加这个，从商品详情返回列表时总是回到顶部，用户要继续翻。

## 一个实用的模式：列表到详情的返回

```ts
// 列表页跳详情时带上当前位置
router.push({
  path: `/商品/${项.id}`,
  query: { 从: route.fullPath }
})
```

```ts
// 详情页的返回按钮
function 返回() {
  const 从 = route.query.从 as string
  router.push(从 || '/商品')
}
```

这样带筛选条件的列表也能正确返回。不加的话返回就是「干净的列表页」，筛选条件丢了。
""",
    标签=["Vue3", "路由"],
)

加(
    "单元测试写什么：从购物车的合计开始",
    "工程化",
    "2024-12-03",
    """
第一次写测试，从最简单的纯函数开始。

## 环境

```bash
npm i -D vitest
```

```json
{
  "scripts": {
    "test": "vitest",
    "test:run": "vitest run"
  }
}
```

Vitest 的好处是直接吃 Vite 的配置，不用另配一套。

## 被测的函数

```ts
// utils/合计.ts
import type { 购物车项 } from '@/types'

export function 算合计(项们: 购物车项[]): number {
  return 项们
    .filter(项 => 项.选中)
    .reduce((和, 项) => 和 + 项.商品.价格 * 项.数量, 0)
}

export function 算折扣(合计: number, 券?: { 满: number; 减: number }): number {
  if (!券 || 合计 < 券.满) return 0
  return 券.减
}

export function 算实付(合计: number, 折扣: number): number {
  return Math.max(0, 合计 - 折扣)
}
```

## 测试

```ts
// utils/合计.test.ts
import { describe, it, expect } from 'vitest'
import { 算合计, 算折扣, 算实付 } from './合计'

const 造项 = (价格: number, 数量: number, 选中 = true) => ({
  商品: { id: Math.random(), 名字: '测试', 价格, 库存: 99, 图片: '', 分类: '' },
  数量,
  选中
})

describe('算合计', () => {
  it('空购物车是 0', () => {
    expect(算合计([])).toBe(0)
  })

  it('累加价格乘数量', () => {
    expect(算合计([造项(6, 2), 造项(8, 1)])).toBe(20)
  })

  it('只算选中的', () => {
    expect(算合计([造项(6, 2), 造项(8, 1, false)])).toBe(12)
  })

  it('数量是 0 时不计入', () => {
    expect(算合计([造项(6, 0)])).toBe(0)
  })
})

describe('算折扣', () => {
  it('没券是 0', () => {
    expect(算折扣(100)).toBe(0)
  })

  it('没到门槛是 0', () => {
    expect(算折扣(80, { 满: 100, 减: 10 })).toBe(0)
  })

  it('刚好到门槛', () => {
    expect(算折扣(100, { 满: 100, 减: 10 })).toBe(10)
  })

  it('超过门槛', () => {
    expect(算折扣(150, { 满: 100, 减: 10 })).toBe(10)
  })
})

describe('算实付', () => {
  it('正常减', () => {
    expect(算实付(100, 10)).toBe(90)
  })

  it('不会减成负数', () => {
    expect(算实付(5, 10)).toBe(0)
  })
})
```

## 边界情况最有价值

上面几个测试里，「数量是 0」「刚好到门槛」「不会减成负数」这三条是真正有价值的 —— 它们对应实际会出现的 bug。

正常路径通常写完就对，边界才容易错。

## 不需要测的东西

- 明显的 getter（`商品.名字`）
- 第三方库（`fetch` 本身）
- 纯粹的 UI 布局

## 什么时候写测试

```ts
// 算钱的地方必测
export function 算实付() { /* ... */ }

// 有多个分支的判断必测
export function 能不能下单(项们: 购物车项[], 用户: 用户): boolean {
  if (!用户.地址) return false
  if (项们.length === 0) return false
  if (项们.some(项 => 项.数量 > 项.商品.库存)) return false
  return true
}
```

「算钱」和「能不能做某操作」这两类是 bug 代价最高的，优先测。

## 一个心得

写测试的时候会发现自己的边界处理有漏洞。比如 `算折扣` 一开始我写的是 `合计 > 券.满`，测试「刚好到门槛」那条就挂了 —— 满 100 减 10，合计正好 100 应该能减。

测试帮我改了一个真实的口径错误。
""",
    标签=["测试", "Vitest"],
)

加(
    "把购物车项目打包上线（静态托管）",
    "建站",
    "2024-12-10",
    """
没有后端，纯前端项目也能上线。记录第一次部署。

## 打包

```bash
npm run build
```

产物在 `dist/`：

```
dist/
├─ index.html
├─ assets/
│  ├─ index-a1b2c3.js
│  ├─ 商品列表-d4e5f6.js
│  └─ index-g7h8i9.css
```

文件名带 hash，内容变了 hash 就变，浏览器能长期缓存旧的。

## 本地验证

```bash
npm run preview
```

这一步不能省。开发服务器和生产构建的行为有差异（比如代码压缩后某些写法会出问题、环境变量读的是 `.env.production`）。

## 部署到静态托管

GitHub Pages：

```bash
npm i -D gh-pages

# package.json
"scripts": {
  "deploy": "npm run build && gh-pages -d dist"
}
```

**坑**：GitHub Pages 部署在 `https://用户名.github.io/仓库名/`，不是根路径。要在 `vite.config.js` 里配：

```js
export default defineConfig({
  base: '/仓库名/'
})
```

不配的话，`index.html` 里引用的 `/assets/index-a1b2c3.js` 会 404（它去根路径找了）。

## 换个方式：自己用 Node 起静态服务

```js
// 静态服务.js
const http = require('http')
const fs = require('fs')
const path = require('path')

const 类型表 = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'application/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.png': 'image/png',
  '.svg': 'image/svg+xml'
}

http.createServer((请求, 响应) => {
  let 路径 = 请求.url.split('?')[0]
  if (路径 === '/') 路径 = '/index.html'

  const 文件 = path.join(__dirname, 'dist', 路径)

  fs.readFile(文件, (错, 内容) => {
    if (错) {
      // SPA：找不到文件就返回 index.html，让前端路由处理
      fs.readFile(path.join(__dirname, 'dist', 'index.html'), (错2, 首页) => {
        if (错2) {
          响应.writeHead(404)
          响应.end('404')
          return
        }
        响应.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' })
        响应.end(首页)
      })
      return
    }

    const 后缀 = path.extname(文件).toLowerCase()
    响应.writeHead(200, { 'Content-Type': 类型表[后缀] || 'application/octet-stream' })
    响应.end(内容)
  })
}).listen(5174)
```

## 那个「找不到就返回 index.html」很重要

前端路由是 `/购物车`，服务器上没有 `购物车.html` 这个文件。不返回 `index.html`，刷新页面就 404。

这是 SPA 部署最常见的坑：**开发时正常，刷新就 404**。

## 上线后的自查

1. 打开首页，看 Network 有没有 404 的资源
2. 直接访问 `/购物车`（刷新），看会不会 404
3. 移动端打开看布局
4. 断网后再打开，看提示是否友好

## 局限

这个项目只有静态文件，商品数据是写死的 JSON。要真的能下单、能存订单，必须有后端。那是后面要学的东西。
""",
    标签=["部署", "Vite", "建站"],
)

输出 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_清单_04.json")
with open(输出, "w", encoding="utf-8") as f:
    json.dump(清单, f, ensure_ascii=False, indent=2)

print(f"生成 {输出}")
总 = 0
for 项 in 清单:
    字 = len(re.sub(r"\s", "", 项["正文"]))
    总 += 字
    print(f"  {项['日期']}  {项['分类']:12} {字:5}字  {项['标题']}")
print(f"\n共 {len(清单)} 篇，{总} 字")
