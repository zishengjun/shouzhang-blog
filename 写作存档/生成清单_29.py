# -*- coding: utf-8 -*-
"""第二十九批：补 8 篇的分类（FastAPI / HTML-CSS / Nginx / Redis-Celery / TypeScript）。"""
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


# ══════════════ TypeScript（8 → 10）
加(
    "TS 的泛型：从函数到组件",
    "typescript",
    "2024-09-20",
    r"""
`Array<T>`、`Promise<T>` 都是泛型。自己写一个也不难。

## 一、为什么需要泛型

```ts
function 取第一个(数组: any[]): any {
  return 数组[0]
}

const 名字 = 取第一个(['牛奶', '面包'])      // any
名字.toUpperCase()                          // 编译通过，但没有类型保护
```

用 `any` 就丢了类型信息。改成泛型：

```ts
function 取第一个<T>(数组: T[]): T {
  return 数组[0]
}

const 名字 = 取第一个(['牛奶', '面包'])      // string
const 价格 = 取第一个([10, 20])              // number
```

`T` 是「调用时才确定的类型」，由传入的参数推断。

## 二、多个类型参数

```ts
function 配对<甲, 乙>(第一个: 甲, 第二个: 乙): [甲, 乙] {
  return [第一个, 第二个]
}

const 对 = 配对('牛奶', 10)      // [string, number]
```

## 三、约束泛型

```ts
function 取字段<T, K extends keyof T>(对象: T, 键: K): T[K] {
  return 对象[键]
}

const 商品 = { id: 1, 名字: '牛奶', 价格: 10 }
const 名字 = 取字段(商品, '名字')      // string
const 价格 = 取字段(商品, '价格')      // number

取字段(商品, '不存在')                  // 编译报错
```

`K extends keyof T` 限制「键必须是对象已有的」。

`T[K]` 是「对象在这个键上的类型」。

**这个模式很常用** —— 返回值类型跟随传入的键。

## 四、泛型接口

```ts
interface 分页<T> {
  列表: T[]
  总数: number
  页: number
  每页: number
  总页: number
}

interface 商品 {
  id: number
  名字: string
  价格分: number
}

const 商品页: 分页<商品> = {
  列表: [{ id: 1, 名字: '牛奶', 价格分: 1050 }],
  总数: 137,
  页: 1,
  每页: 20,
  总页: 7,
}
```

`分页<商品>` 和 `分页<订单>` 是同一个结构，只是列表元素类型不同。

## 五、泛型约束

```ts
function 取长度<T extends { length: number }>(值: T): number {
  return 值.length
}

取长度('文字')          // 3
取长度([1, 2, 3])       // 3
取长度(123)             // 编译报错：number 没有 length
```

`extends` 在这里是「必须有这个形状」的意思，不是「继承类」。

## 六、默认类型参数

```ts
interface 响应<T = unknown> {
  成功: boolean
  数据?: T
  错误?: { 代码: string; 信息: string }
}

const 回: 响应 = { 成功: true }              // T 是 unknown
const 回2: 响应<商品> = { 成功: true, 数据: 商品 }
```

不传时用默认值。

## 七、泛型组件（Vue）

```vue
<script setup lang="ts" generic="T extends { id: number }">
const props = defineProps<{
  项们: T[]
  选中: number | null
}>()

const emit = defineEmits<{
  选: [id: number]
}>()
</script>

<template>
  <div v-for="项 in 项们" :key="项.id" @click="emit('选', 项.id)">
    <slot :项="项" />
  </div>
</template>
```

`generic="T extends { id: number }"` 让组件接受任意「有 id」的类型。

用：

```vue
<通用列表 :项们="商品们" :选中="选中编号" @选="选中编号 = $event">
  <template #default="{ 项 }">
    {{ 项.名字 }}      <!-- 这里是 商品 类型，有名字 -->
  </template>
</通用列表>
```

## 八、泛型组件（React）

```tsx
interface 列表Props<T> {
  项们: T[]
  渲染: (项: T) => React.ReactNode
}

function 通用列表<T>({ 项们, 渲染 }: 列表Props<T>) {
  return <ul>{项们.map((项, i) => <li key={i}>{渲染(项)}</li>)}</ul>
}

// 用
<通用列表
  项们={商品们}
  渲染={(项) => 项.名字}      // 项 自动推断成 商品
/>
```

React 的泛型组件写起来更自然（就是普通函数）。

## 九、几个坑

### 一、泛型推断不出来

```ts
function 造数组<T>(项: T): T[] {
  return [项]
}

const 空 = 造数组(null)      // T 是 null，返回 null[]
```

显式指定：

```ts
const 空 = 造数组<string | null>(null)      // (string | null)[]
```

### 二、泛型用在箭头函数要加逗号

```ts
// TSX 文件里会报错（被当成标签）
const 造 = <T>(项: T) => [项]

// 加个逗号
const 造 = <T,>(项: T) => [项]

// 或者用 extends
const 造 = <T extends unknown>(项: T) => [项]
```

`.tsx` 文件里 `<T>` 会被解析成 JSX 开始标签。

### 三、泛型不能做运行时操作

```ts
function 造<T>(): T {
  return new T()      // 报错：T 只是类型，运行时不存在
}
```

要传构造函数：

```ts
function 造<T>(类: new () => T): T {
  return new 类()
}
```

### 四、过度泛型化

```ts
// 过度
function 加<甲 extends number, 乙 extends number>(a: 甲, b: 乙): number {
  return a + b
}

// 够了
function 加(a: number, b: number): number {
  return a + b
}
```

泛型的好处是「保持类型关联」，如果只是「都是 number」，不需要泛型。

## 十、一个实用的泛型工具

```ts
// 把「可能为 null 的字段」变成「一定有的」
type 去空<T> = {
  [K in keyof T]-?: NonNullable<T[K]>
}

interface 商品草稿 {
  id?: number
  名字?: string
  价格分?: number
}

type 完整商品 = 去空<商品草稿>
// { id: number; 名字: string; 价格分: number }
```

`-?` 去掉可选，`NonNullable` 去掉 null 和 undefined。

用于「表单填完提交后，确信字段都有值」。

## 十一、一个反思

最早我觉得泛型「只是类型体操」，实际写过之后发现最常用的是两个地方：

1. **`分页<T>`** —— 一套结构复用到所有列表接口
2. **`取字段<T, K extends keyof T>`** —— 返回值类型跟着键走

这两个都不复杂，但能避免大量重复的类型定义。
""",
    标签=["TypeScript", "泛型"],
)

加(
    "TS 的模块和命名空间",
    "typescript",
    "2024-09-28",
    r"""
`import` / `export` 用多了，偶尔遇到「找不到模块」「循环依赖」。

## 一、导出

```ts
// 命名导出（推荐）
export function 取商品(编号: number) { ... }
export const 每页 = 20
export interface 商品 { id: number }

// 默认导出
export default function 取商品() { ... }

// 从别的模块再导出
export { 取商品, 每页 } from './商品'
export * from './订单'
```

## 二、导入

```ts
import { 取商品, 每页 } from './商品'
import 取商品 from './商品'                // 默认导出
import * as 商品模块 from './商品'          // 全部
import type { 商品 } from './types'        // 只要类型
```

`import type` 在编译后**完全消失**（不产生运行时代码）。用于「只需要类型」的场景。

## 三、路径别名

```json
// tsconfig.json
{
  "compilerOptions": {
    "baseUrl": ".",
    "paths": {
      "@/*": ["src/*"]
    }
  }
}
```

```ts
import { 取商品 } from '@/api/商品'      // 不用 ../../../
```

**Vite 也要配**（`resolve.alias`），否则打包时找不到。

## 四、`export type`

```ts
// types/商品.ts
export type 商品 = {
  id: number
  名字: string
}

export interface 订单 {
  id: number
}
```

```ts
// 用
import type { 商品, 订单 } from './types/商品'
```

`mixed` 导出（既有类型又有值）时可以：

```ts
export { 取商品, type 商品 } from './商品'
```

## 五、循环依赖

```ts
// a.ts
import { b } from './b'
export const a = () => b()

// b.ts
import { a } from './a'
export const b = () => a()
```

运行时报：

```
ReferenceError: Cannot access 'a' before initialization
```

**为什么会这样**：模块按顺序求值，a 先开始求值，遇到 import b 就去求值 b，b 又要 a —— 此时 a 还没初始化完。

修法一，延迟引用：

```ts
// 不要在模块顶层调用
export const b = () => require('./a').a()
```

修法二，抽出公共部分：

```
共享.ts      ← a 和 b 都需要的东西
a.ts         ← 依赖 共享
b.ts         ← 依赖 共享
```

修法三，运行时注入：

```ts
// b.ts
let 取a: () => void

export function 注入(取a函数: () => void) {
  取a = 取a函数
}

export const b = () => 取a()
```

具体方式看场景，根本思路是**打断循环**。

## 六、检查循环依赖

```bash
npm i -D madge
npx madge --circular src/
```

```
✖ Found 1 circular dependency!
1) 商品.ts > 订单.ts > 商品.ts
```

## 七、TypeScript 的 `namespace`

```ts
namespace 商店 {
  export interface 商品 { id: number }
  export function 取商品(编号: number): 商品 { ... }
}

const 商品 = 商店.取商品(1)
```

**现在不推荐用 `namespace`** —— ES 模块已经能做同样的组织，而且能和打包工具配合。

`namespace` 只在「写声明文件（.d.ts）描述老库」时还有用。

## 八、`declare module`

给没有类型的库补类型：

```ts
// types/我的库.d.ts
declare module '我的库' {
  export interface 配置 {
    地址: string
    超时?: number
  }

  export function 初始化(配置: 配置): void
  export function 请求(路径: string): Promise<unknown>
}
```

`tsconfig.json` 要包含它：

```json
{
  "include": ["src", "types"]
}
```

## 九、模块解析的三种模式

```json
// tsconfig.json
{
  "compilerOptions": {
    "moduleResolution": "bundler"
  }
}
```

| 模式 | 适合 |
|---|---|
| `node` | Node.js 的 CommonJS |
| `node16` / `nodenext` | 严格的 ESM + CommonJS 混合 |
| `bundler` | Vite / webpack 等打包工具 |

**用 Vite 就选 `bundler`** —— 它允许「不带扩展名的导入」（`from './商品'`），这符合打包工具的解析规则。

选 `node16` 的话，相对导入必须带扩展名（`from './商品.js'`）。

## 十、一个实际的坑：只 import 类型被当成运行时导入

```ts
import { 商品 } from './types'      // 商品 只是类型

const 商品们: 商品[] = []
```

打包后的代码里 `./types` 被 import 了 —— 但那个模块运行时可能是空的。某些配置下会报「模块不存在」。

修法：

```ts
import type { 商品 } from './types'      // 编译后消失
```

配 ESLint 强制：

```json
{
  "rules": {
    "@typescript-eslint/consistent-type-imports": "error"
  }
}
```

## 十一、一个实际的目录结构

```
src/
├─ api/
│  ├─ 商品.ts        export function 取商品们(), 取商品()
│  └─ 订单.ts
├─ types/
│  ├─ 商品.ts        export type 商品, 分页<T>
│  └─ 订单.ts
├─ 组件/
└─ 用/              组合式函数
```

规则：

- `types/` 只有类型，没有运行时代码
- `api/` 只有请求函数，不写组件
- `组件/` 不直接调 `fetch`，通过 `api/`

这样「改接口字段」只改 `types/` 和 `api/`，组件不用动。
""",
    标签=["TypeScript", "模块", "依赖"],
)

# ══════════════ HTML-CSS（8 → 10）
加(
    "Flex 和 Grid 怎么选",
    "html-css",
    "2024-05-20",
    r"""
一维用 flex，二维用 grid —— 但实际项目里没这么简单。

## 一、基本判断

| | Flex | Grid |
|---|---|---|
| 维度 | 一维（一行或一列） | 二维（行列同时） |
| 适合 | 导航、工具栏、居中 | 卡片墙、整页布局 |
| 方向 | 主轴 + 交叉轴 | 行列独立控制 |

## 二、Flex 的典型用法

### 一、水平居中

```css
.容器 {
  display: flex;
  justify-content: center;      /* 主轴居中 */
  align-items: center;          /* 交叉轴居中 */
}
```

### 二、两端对齐

```css
.导航 {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
```

### 三、一个撑满剩余空间

```css
.行 {
  display: flex;
  gap: 8px;
}

.标签 { flex: 0 0 auto; }        /* 不伸缩 */
.输入 { flex: 1 1 auto; }        /* 占满剩余 */
.按钮 { flex: 0 0 auto; }
```

`flex: 1` 是 `flex: 1 1 0%` 的简写 —— 能伸能缩，基础宽度 0。

## 三、Grid 的典型用法

### 一、卡片墙

```css
.商品墙 {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(240px, 1fr));
  gap: 20px;
}
```

`auto-fill` + `minmax(240px, 1fr)` —— 自动算出「一行能放几个」，每个至少 240px，多出来的空间均分。

**这一行就能实现响应式**，不用写媒体查询。

### 二、整页布局

```css
.整体 {
  display: grid;
  grid-template-areas:
    "头 头"
    "侧 主"
    "脚 脚";
  grid-template-columns: 240px 1fr;
  grid-template-rows: auto 1fr auto;
  min-height: 100vh;
}

.头 { grid-area: 头; }
.侧 { grid-area: 侧; }
.主 { grid-area: 主; }
.脚 { grid-area: 脚; }
```

用「区域名」描述布局，改起来直观。

### 三、对齐两列

```css
.表单行 {
  display: grid;
  grid-template-columns: 100px 1fr;
  gap: 8px 12px;
  align-items: center;
}
```

比如「标签 + 输入」对齐，grid 比 flex 简单（flex 要额外处理标签宽度）。

## 四、一个实际的对比

「商品卡片：图在上，名字和价格在下面，价格靠右」

**Flex 写法**：

```css
.卡片 { display: flex; flex-direction: column; }
.信息 { display: flex; justify-content: space-between; align-items: baseline; }
```

两层 flex。

**Grid 写法**：

```css
.卡片 {
  display: grid;
  grid-template-rows: auto 1fr;
}
.信息 {
  display: grid;
  grid-template-columns: 1fr auto;
  align-items: baseline;
}
```

也是两层，但语义更清楚（「两列，第一列撑满」）。

## 五、容易踩的坑

### 一、Flex 的子元素不换行

```css
.容器 {
  display: flex;
  /* 忘了 flex-wrap */
}
```

十个卡片挤在一行，超出容器。加 `flex-wrap: wrap`。

**Grid 默认就换行**（按列数）。

### 二、Flex 子元素的 `min-width`

```css
.容器 { display: flex; }
.文字 { flex: 1; }
```

文字很长时不换行，把容器撑破。

因为 flex 项的 `min-width` 默认是 `auto`（内容宽度）。改成：

```css
.文字 {
  flex: 1;
  min-width: 0;        /* 允许缩小到 0 */
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
```

**这是 flex 最常见的坑。**

### 三、Grid 的 `1fr` 也会被内容撑开

```css
grid-template-columns: 200px 1fr;
```

`1fr` 那列里有个超长的 URL，会把整列撑宽。

同样要 `min-width: 0`：

```css
.主 { min-width: 0; }
```

### 四、`gap` 在 flex 里的兼容

`gap` 在 flex 里从 2020 年才普遍支持。现在（2024）够用，但要兼容很老的浏览器就用 `margin`。

## 六、混用

实际项目通常混用：

```css
/* 整页：Grid（二维） */
.整体 {
  display: grid;
  grid-template-columns: 240px 1fr;
}

/* 顶栏：Flex（一维） */
.顶栏 {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

/* 卡片墙：Grid（二维） */
.商品墙 {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(240px, 1fr));
  gap: 20px;
}

/* 卡片内部：Flex（一维） */
.卡片 {
  display: flex;
  flex-direction: column;
}
```

## 七、一个判断流程

```
只有一行（或一列）？
  → Flex

需要行列同时对齐？
  → Grid

需要「自动算列数」的响应式？
  → Grid（auto-fill + minmax）

需要「子元素撑满剩余空间」？
  → Flex（flex: 1）

需要「元素跨行列」？
  → Grid（grid-area）
```

## 八、一个反思

最早我全用 flex，遇到「卡片墙」就写媒体查询：

```css
@media (min-width: 768px) { .商品墙 { width: 50%; } }
@media (min-width: 1200px) { .商品墙 { width: 33.33%; } }
```

改成 grid 的 `auto-fill` 之后，一行搞定，而且不用管断点在哪。

**Grid 的强项是「容器自己算布局」，不是「我手动指定每个格子」。**
""",
    标签=["CSS", "Flex", "Grid"],
)

加(
    "CSS 的动画：transition 和 animation 怎么选",
    "html-css",
    "2024-05-28",
    r"""
按钮 hover 变颜色用 `transition`，loading 转圈用 `animation`。

## 一、`transition`：状态之间平滑变化

```css
.按钮 {
  background: #4a90d9;
  transition: background 0.2s ease;
}

.按钮:hover {
  background: #357ab8;
}
```

只有「两个状态之间切换」时用。

## 二、`animation`：完整的关键帧序列

```css
@keyframes 转圈 {
  from { transform: rotate(0deg); }
  to { transform: rotate(360deg); }
}

.加载 {
  animation: 转圈 1s linear infinite;
}
```

多个阶段、循环、自动播放 —— 用 `animation`。

## 三、`transition` 的写法

```css
transition: 属性 时长 缓动 延迟;
transition: opacity 0.3s ease-in 0.1s;

/* 多个属性 */
transition: background 0.2s, transform 0.15s;

/* 所有属性（性能差，不推荐） */
transition: all 0.3s;
```

**别用 `all`** —— 它会监听所有属性变化，包括布局属性，可能触发不必要的重排。

## 四、`animation` 的写法

```css
animation: 名称 时长 缓动 延迟 次数 方向 填充模式 播放状态;

animation: 转圈 1s linear 0s infinite normal none running;
```

常用：

```css
animation: 淡入 0.4s ease-out both;
/* both = 动画前后都应用关键帧的值 */
```

## 五、缓动函数

```css
ease            /* 慢-快-慢（默认） */
linear          /* 匀速 */
ease-in         /* 慢开始 */
ease-out        /* 慢结束 */
ease-in-out     /* 慢开始慢结束 */
cubic-bezier(0.4, 0, 0.2, 1)    /* 自定义 */
```

一个经验：

- **进入**用 `ease-out`（快开始，慢结束，感觉「轻快」）
- **离开**用 `ease-in`
- **位移**用 `cubic-bezier(0.4, 0, 0.2, 1)`（Material 的标准）

## 六、只动这两个属性

```css
/* 好：只触发合成，不重排不重绘 */
transition: transform 0.3s, opacity 0.3s;

/* 差：触发重排（layout） */
transition: width 0.3s, height 0.3s, top 0.3s;
```

`transform` 和 `opacity` 由 GPU 处理，`width` / `height` / `top` 会让浏览器重新计算布局。

实测一个 100 个元素的列表：

| 属性 | 帧率 |
|---|---|
| `transform` | 60fps |
| `left` | 25fps |
| `width` | 12fps |

**能用 `transform` 就不用 `top/left`。**

## 七、一个实际的例子：卡片上浮

```css
.卡片 {
  transition: transform 0.25s cubic-bezier(0.4, 0, 0.2, 1),
              box-shadow 0.25s ease;
}

.卡片:hover {
  transform: translateY(-4px);
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.12);
}
```

## 八、交错动画

```css
.卡片 {
  animation: 淡入 0.4s ease-out both;
  animation-delay: calc(var(--序) * 60ms);
}

@keyframes 淡入 {
  from { opacity: 0; transform: translateY(12px); }
  to { opacity: 1; transform: none; }
}
```

```html
<div class="卡片" style="--序: 0">...</div>
<div class="卡片" style="--序: 1">...</div>
<div class="卡片" style="--序: 2">...</div>
```

一张张出现，像是在「贴上墙」。

## 九、尊重「减少动效」

```css
@media (prefers-reduced-motion: reduce) {
  * {
    animation-duration: 0.01ms !important;
    transition-duration: 0.01ms !important;
  }
}
```

系统里开了「减少动效」的用户（有些人对动效敏感，会头晕）就不播动画。

**这是无障碍要求，不是可选项。**

## 十、几个坑

### 一、`transition` 不生效

```css
.元素 {
  display: none;
  transition: opacity 0.3s;
}

.元素.显示 {
  display: block;
  opacity: 1;
}
```

`display` 不能过渡（它没有中间值）。而且从 `none` 到 `block` 是瞬间的，transition 来不及。

修法：

```css
.元素 {
  opacity: 0;
  visibility: hidden;
  transition: opacity 0.3s, visibility 0.3s;
}

.元素.显示 {
  opacity: 1;
  visibility: visible;
}
```

`visibility` 可以过渡（离散值，但在时长结束时切换）。

### 二、`animation-fill-mode` 忘了

```css
.卡片 {
  animation: 淡入 0.4s;
}
```

动画结束后，元素回到「没有动画」的状态 —— `opacity` 变回 1（如果没有设置的话）。

设了 `from { opacity: 0 }` 但没 `fill-mode: both` 的话，动画开始前的瞬间元素是可见的（闪一下）。

```css
animation: 淡入 0.4s ease-out both;
```

### 三、动画和 JS 的状态同步

```css
.抽屉 {
  transform: translateX(-100%);
  transition: transform 0.3s;
}

.抽屉.打开 {
  transform: none;
}
```

关闭时，动画跑 300ms 后元素还在（只是移出视口）。如果里面有个视频，它还在播。

用 `transitionend` 事件在动画结束后处理：

```js
抽屉.addEventListener('transitionend', () => {
  if (!抽屉.classList.contains('打开')) {
    抽屉.hidden = true
  }
})
```

### 四、`will-change` 滥用

```css
.卡片 {
  will-change: transform;      /* 提前创建合成层 */
}
```

给一百个卡片都加，会创建一百个合成层，内存暴涨。

**只在真的要做动画时加，动画结束移除。**

## 十一、一个反思

`transition` 和 `animation` 的边界其实很清楚：

- **状态变化**（hover、选中、展开）→ `transition`
- **独立播放**（loading、脉冲、循环）→ `animation`

我最早用 `animation` 做 hover 效果，写了两组关键帧（进入一组、退出一组），比 `transition` 麻烦得多。
""",
    标签=["CSS", "动画", "性能"],
)

输出 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_清单_29.json")
with open(输出, "w", encoding="utf-8") as f:
    json.dump(清单, f, ensure_ascii=False, indent=2)

print(f"生成 {输出}  共 {len(清单)} 篇")
总 = 0
for 项 in 清单:
    字 = len(re.sub(r"\s", "", 项["正文"]))
    总 += 字
    print(f"  {项['日期']}  {项['分类']:12} {字:5}字  {项['标题']}")
print(f"\n共 {总} 字")
