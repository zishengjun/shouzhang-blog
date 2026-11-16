# -*- coding: utf-8 -*-
"""第四十九批：最后 3 篇，凑满 300。"""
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


加(
    "CSS 的 grid 布局：从卡片墙到整页框架",
    "html-css",
    "2024-08-28",
    r"""
`grid` 不只是「更强大的 flex」—— 它解决「二维对齐」的问题。

## 一、卡片墙

```css
.墙 {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(240px, 1fr));
  gap: 20px;
}
```

**一行搞定响应式** —— 容器多宽就放几个 240px 的卡片。

`auto-fill` 和 `auto-fit` 的区别：

| | `auto-fill` | `auto-fit` |
|---|---|---|
| 只有 2 个卡片时 | 保留空列（卡片保持 240px） | 卡片撑满整行 |
| 适合 | 卡片大小固定 | 卡片可以拉伸 |

## 二、整页框架

```css
.整体 {
  display: grid;
  grid-template-rows: auto 1fr auto;
  min-height: 100vh;
}
```

三行：头（自动高度）、主（撑满）、脚（自动高度）。

**不需要 flex 的 `flex: 1`** —— `1fr` 更直观。

## 三、区域命名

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

**`grid-template-areas` 用「画图」的方式描述布局** —— 改布局只改那几行字符串。

响应式：

```css
@media (max-width: 768px) {
  .整体 {
    grid-template-areas:
      "头"
      "主"
      "脚";
    grid-template-columns: 1fr;
  }

  .侧 { display: none; }
}
```

## 四、`repeat()` 和 `minmax()`

```css
/* 三个等宽列 */
grid-template-columns: repeat(3, 1fr);

/* 第一列固定 200px，其余均分 */
grid-template-columns: 200px repeat(auto-fit, 1fr);

/* 每列至少 100px，最多 1fr */
grid-template-columns: repeat(auto-fill, minmax(100px, 1fr));
```

## 五、跨行列

```css
.大卡 {
  grid-column: span 2;      /* 跨两列 */
  grid-row: span 2;         /* 跨两行 */
}
```

或者指定起止：

```css
.大卡 {
  grid-column: 1 / 3;       /* 从第 1 条线到第 3 条线（占 2 列） */
  grid-row: 2 / 4;
}
```

**「线」的编号从 1 开始** —— 三列的网格有 4 条竖线。

## 六、自动填充 vs 显式放置

```css
/* 自动填充（按顺序放进格子） */
.墙 { display: grid; grid-template-columns: repeat(3, 1fr); }

/* 显式放置 */
.甲 { grid-column: 1; grid-row: 1; }
.乙 { grid-column: 2 / 4; grid-row: 1; }
```

**自动填充时**，`span` 会让后面的元素「让位」（可能出现空洞）。

`grid-auto-flow: dense` 让 Grid 尝试填满空洞：

```css
.墙 { grid-auto-flow: dense; }
```

**代价**：视觉顺序和 DOM 顺序不一致（无障碍问题）。

## 七、对齐

```css
.容器 {
  display: grid;
  place-items: center;      /* 简写：align-items + justify-items */
}
```

| 属性 | 方向 |
|---|---|
| `justify-items` | 单元格内水平 |
| `align-items` | 单元格内垂直 |
| `justify-content` | 整个网格水平 |
| `align-content` | 整个网格垂直 |

**`place-items: center` 是「水平垂直居中」最快的写法**：

```css
.居中 {
  display: grid;
  place-items: center;
  min-height: 100vh;
}
```

## 八、几个坑

### 一、`1fr` 被内容撑开

```css
grid-template-columns: 200px 1fr;
```

`1fr` 那列有超长 URL —— 整列被撑宽。

```css
.主 { min-width: 0; }
```

**和 flex 一样，`min-width: 0` 是关键。**

### 二、`gap` 和旧版浏览器

`gap` 在 grid 里从 2017 年就支持 —— 不用考虑兼容。

`gap` 在 flex 里是 2020 年才普遍支持。

### 三、`grid-template-areas` 的引号

```css
grid-template-areas:
  "头 头"
  "侧 主";
```

**每行一个字符串，同一行的列数必须一致。**

```
"头 头"
"侧"
```

**报错** —— 第二行只有一列。

### 四、嵌套 grid 的 `fr` 基准

```css
.外层 { display: grid; grid-template-columns: 1fr 1fr; }
.内层 { display: grid; grid-template-columns: 1fr 1fr; }
```

内层的 `1fr` 是「相对内层容器」—— 不是相对页面。

## 九、一个实际的对比

同一件事（「头部 + 侧栏 + 主区 + 底部」）：

**Flex**：

```css
.整体 { display: flex; flex-direction: column; min-height: 100vh; }
.头 { flex: 0 0 auto; }
.中间 { display: flex; flex: 1; min-height: 0; }
.侧 { flex: 0 0 240px; }
.主 { flex: 1; min-width: 0; overflow: auto; }
.脚 { flex: 0 0 auto; }
```

需要嵌套两层、要处理 `min-height: 0` 和 `min-width: 0`。

**Grid**：

```css
.整体 {
  display: grid;
  grid-template-areas: "头 头" "侧 主" "脚 脚";
  grid-template-columns: 240px 1fr;
  grid-template-rows: auto 1fr auto;
  min-height: 100vh;
}
```

**一层、四行、没有 `min-*` 的坑。**

## 十、一个反思

最早我用 flex 做整页布局 —— 「够用」。

侧栏 + 主区滚动时踩了 `min-width: 0` 和 `min-height: 0` 的坑：主区内容多了会把侧栏挤掉，或者整页出现双滚动条。

改成 grid 之后，`grid-template-areas` 直接描述布局 —— 不用思考「谁该 shrink、谁该撑满」。

**Grid 的强项是「容器自己算布局」** —— 二维结构用它，一维用 flex。
""",
    标签=["CSS", "Grid", "布局"],
)

加(
    "TypeScript 的声明文件：给看不见的东西补类型",
    "typescript",
    "2024-11-26",
    r"""
用一个没有类型的库，或者给 `window` 加个属性 —— 都要写 `.d.ts`。

## 一、给第三方库补类型

```ts
// types/某库.d.ts
declare module '某库' {
  export interface 配置 {
    地址: string
    超时?: number
  }

  export function 初始化(配置: 配置): void
  export function 请求(路径: string): Promise<unknown>

  const 默认导出: {
    版本: string
  }
  export default 默认导出
}
```

`tsconfig.json` 要包含它：

```json
{
  "include": ["src", "types"]
}
```

或者：

```json
{
  "compilerOptions": {
    "typeRoots": ["./types", "./node_modules/@types"]
  }
}
```

## 二、给 `window` 加属性

```ts
// types/全局.d.ts
export {}

declare global {
  interface Window {
    我的库: {
      初始化(): void
    }
    数据层: {
     版本: string
    }
  }
}
```

```ts
window.我的库.初始化()      // 有类型了
```

**两个细节**：

1. `export {}` 让文件变成「模块」—— 不加的话 `declare global` 不生效
2. `interface Window` 靠「声明合并」扩展现有的 `Window`

## 三、给已有类型加字段

```ts
// types/扩展.d.ts
import 'express'

declare module 'express' {
  interface Request {
    用户?: { id: number; 名字: string }
    请求标识?: string
  }
}
```

**`import 'express'` 必须先有** —— 让 TypeScript 知道「我是在扩展那个模块」。

## 四、静态资源

```ts
// types/资源.d.ts
declare module '*.svg' {
  const 地址: string
  export default 地址
}

declare module '*.png' {
  const 地址: string
  export default 地址
}

declare module '*.vue' {
  import type { DefineComponent } from 'vue'
  const 组件: DefineComponent<{}, {}, any>
  export default 组件
}
```

Vite 会自动处理静态资源的**打包**，但 TypeScript 不知道「`import 图标 from './图标.svg'` 是什么类型」—— 所以要声明。

## 五、全局变量

```ts
// types/全局.d.ts
declare const __构建时间__: string
declare const __版本__: string
```

配合 `vite.config.js` 的 `define`：

```js
define: {
  __构建时间__: JSON.stringify(new Date().toISOString()),
  __版本__: JSON.stringify(process.env.npm_package_version),
}
```

```ts
console.log('构建于', __构建时间__)      // 有类型
```

## 六、`.d.ts` 和 `.ts` 的区别

| | `.ts` | `.d.ts` |
|---|---|---|
| 能写实现 | 能 | 不能 |
| 会被编译 | 是 | 不编译（只用于类型检查） |
| 打包进产物 | 是 | 不 |

`.d.ts` 里只写「声明」：

```ts
// 对
declare function 某函数(参数: string): number

// 错（.d.ts 里不能有实现）
declare function 某函数(参数: string) {
  return 1
}
```

## 七、`declare` 的几种

```ts
declare var 变量: string
declare let 变量2: number
declare const 常量: string
declare function 函数(): void
declare class 类 { }
declare namespace 命名空间 { }
declare module '模块名' { }
declare global { }
declare enum 枚举 { }
```

**`declare` 的意思是「我保证运行时存在这个东西，别报错」。**

## 八、几个坑

### 一、忘了 `export {}`

```ts
// types/全局.d.ts
declare global {
  interface Window { 我的: string }
}
```

不报错但**不生效** —— 因为文件被当成「全局脚本」，`declare global` 只在模块里有意义。

加 `export {}`。

### 二、`typeRoots` 和 `paths` 混了

```json
{
  "compilerOptions": {
    "typeRoots": ["./types"]      // 找「包级」类型（@types 那种结构）
  }
}
```

`typeRoots` 找的是「`./types/包名/index.d.ts`」这种结构 —— **不是「找所有 `.d.ts`」**。

要找所有 `.d.ts`：

```json
{
  "include": ["src", "types/**/*.d.ts"]
}
```

### 三、`declare module '某库'` 会覆盖真实类型

```ts
declare module 'vue' {
  // 如果你这么写，Vue 的真实类型就没了
}
```

**只在「库没有类型」时用**。有类型时用「扩展」的写法（`import` + `declare module` 里只改 interface）。

### 四、`any` 和「没类型」

```ts
declare module '某库'      // 没写具体内容 = any
```

这等于「告诉编译器这个库全是 any」—— 不如不写（会报「找不到模块」）。

**至少给主要函数加签名。**

## 九、一个检查

```bash
npx tsc --noEmit
```

如果 `.d.ts` 有语法错或者「声明冲突」，这里会报。

```bash
npx tsc --showConfig
```

看「实际包含了哪些文件」—— 确认 `types/` 被包含。

## 十、一个反思

最早我用 `as any` 绕过「没有类型的库」—— 「反正能用」。

后来发现：`any` 会传染，一旦某个值变成 `any`，后面所有操作都没检查。

写一个十行的 `.d.ts` 就能换来整个库的类型安全 —— **成本很低，收益很高**。
""",
    标签=["TypeScript", "声明文件", "d.ts"],
)

加(
    "Vue3 的自定义指令",
    "vue3",
    "2025-01-26",
    r"""
`v-model`、`v-show` 是内置指令。自己写一个也不难。

## 一、最简单的

```ts
// 指令/聚焦.ts
import type { Directive } from 'vue'

export const 聚焦: Directive = {
  mounted(元素) {
    元素.focus()
  },
}
```

```vue
<script setup>
import { 聚焦 } from '@/指令/聚焦'
</script>

<template>
  <input v-聚焦>
</template>
```

**`mounted` 时让输入框获得焦点。**

## 二、五个钩子

| 钩子 | 时机 |
|---|---|
| `created` | 元素创建前（能改属性，但还没插入 DOM） |
| `beforeMount` | 即将插入 DOM |
| `mounted` | 插入 DOM 后 |
| `beforeUpdate` | 父组件更新前 |
| `updated` | 父组件和子组件都更新后 |
| `beforeUnmount` | 卸载前 |
| `unmounted` | 卸载后 |

**大部分指令只用到 `mounted` 和 `updated`。**

## 三、带参数和修饰符

```vue
<div v-点击外部="关闭" v-滚动.节流="处理"></div>
```

```ts
export const 点击外部: Directive<HTMLElement, () => void> = {
  mounted(元素, 绑定) {
    const 处理 = (事: MouseEvent) => {
      if (!元素.contains(事.target as Node)) {
        绑定.value()          // 调父组件传的函数
      }
    }
    document.addEventListener('click', 处理)

    // 存起来，卸载时要用
    元素._点击处理 = 处理
  },

  unmounted(元素) {
    document.removeEventListener('click', 元素._点击处理)
  },
}
```

**必须在 `unmounted` 里清理** —— 不然内存泄漏。

## 四、生命周期和清理

```ts
export const 尺寸观察: Directive<HTMLElement, (尺寸: DOMRectReadOnly) => void> = {
  mounted(元素, 绑定) {
    const 观察 = new ResizeObserver((条们) => {
      绑定.value(条们[0].contentRect)
    })
    观察.observe(元素)
    元素._观察 = 观察
  },

  updated(元素, 绑定) {
    // 回调变了要更新（不用重新 observe）
    元素._回调用新版 = 绑定.value
  },

  unmounted(元素) {
    元素._观察?.disconnect()
  },
}
```

## 五、全局注册

```ts
// main.ts
import { 聚焦, 点击外部 } from './指令'

app.directive('聚焦', 聚焦)
app.directive('点击外部', 点击外部)
```

**注册之后任何组件都能用**，不用逐个 import。

## 六、一个实用的：`v-权限`

```ts
export const 权限: Directive<HTMLElement, string | string[]> = {
  mounted(元素, 绑定) {
    const 需要 = Array.isArray(绑定.value) ? 绑定.value : [绑定.value]
    const 有 = 取用户权限()      // 从 store 或全局拿

    if (!需要.every(码 => 有.includes(码))) {
      // 直接移除（比 display: none 更彻底）
      元素.parentNode?.removeChild(元素)
    }
  },
}
```

```vue
<button v-权限="'商品.删除'">删除</button>
```

**注意**：这只是「UI 隐藏」—— 后端必须也校验（前面「权限」那篇写过）。

## 七、一个实用的：`v-防抖点击`

```ts
export const 防抖点击: Directive<HTMLElement, { 处理: () => void; 等待?: number }> = {
  mounted(元素, 绑定) {
    let 定时: number | null = null

    元素._点 = () => {
      if (定时) clearTimeout(定时)
      定时 = window.setTimeout(() => {
        绑定.value.处理()
        定时 = null
      }, 绑定.value.等待 ?? 300)
    }

    元素.addEventListener('click', 元素._点)
  },

  unmounted(元素) {
    if (元素._点) 元素.removeEventListener('click', 元素._点)
  },
}
```

```vue
<button v-防抖点击="{ 处理: 提交, 等待: 500 }">提交</button>
```

## 八、几个坑

### 一、忘了清理

```ts
mounted(元素) {
  document.addEventListener('click', 处理)
}
// 没有 unmounted
```

**内存泄漏 + 卸载后还触发** —— 访问已销毁的组件状态会报错。

### 二、`updated` 里做重活

```ts
updated(元素) {
  重计算()      // 父组件每次更新都跑
}
```

**用 `binding.value` 变化判断**：

```ts
updated(元素, 绑定) {
  if (绑定.value !== 绑定.oldValue) {
    重新处理()
  }
}
```

### 三、指令不能用 `this`

组合式 API 里指令是「普通对象」—— 拿不到组件实例。

需要组件状态时，用「传参」或「闭包」。

### 四、`v-if` 和指令

```vue
<div v-if="显示" v-聚焦></div>
```

`v-if` 为假 → 元素不存在 → 指令不执行。

切为真时 → 元素创建 → `mounted` 执行。**正常。**

但 `v-show` 时元素一直存在 —— `mounted` 只执行一次，切换时不会重新聚焦。

## 九、什么时候用指令

| 场景 | 用指令？ |
|---|---|
| 直接操作 DOM（聚焦、滚动、尺寸） | 是 |
| 绑定事件监听（要清理的） | 是 |
| 只是「条件渲染」 | 不用（`v-if`） |
| 只是「改样式」 | 不用（`:class`） |
| 复杂逻辑（发请求、改数据） | 不用（写 composable） |

**指令的定位是「DOM 层面的复用」** —— 不是「逻辑复用」（那个用 composable）。

## 十、一个反思

最早我「需要操作 DOM」就在 `onMounted` 里写 —— 每个组件一份。

三个地方都要「点击外部关闭」—— 复制三遍代码。

抽成 `v-点击外部` 之后，三处变成一行。

**指令适合「和 DOM 强绑定的复用」** —— 逻辑复用还是 composable 更合适。
""",
    标签=["Vue3", "指令", "DOM"],
)

输出 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_清单_49.json")
with open(输出, "w", encoding="utf-8") as f:
    json.dump(清单, f, ensure_ascii=False, indent=2)

print(f"生成 {输出}  共 {len(清单)} 篇")
总 = 0
for 项 in 清单:
    字 = len(re.sub(r"\s", "", 项["正文"]))
    总 += 字
    print(f"  {项['日期']}  {项['分类']:12} {字:5}字  {项['标题']}")
print(f"\n共 {总} 字")
