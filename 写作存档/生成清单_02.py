# -*- coding: utf-8 -*-
"""第二批：2024-04-22 ~ 2024-05-30，JavaScript 进阶 + CSS + 工程化起步。

篇幅随内容走：
    · 单点小坑 500-900 字
    · 系统性话题（闭包、原型链、模块化）1500-3000 字
例子一律超市购物 APP。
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


# ────────────────────────────────────────────── 短的（单点坑）
加(
    "解构的默认值不认 null",
    "javascript",
    "2024-04-22",
    """
```js
const { 库存 = 0 } = { 库存: null }
console.log(库存)   // null，不是 0
```

默认值只在 `undefined` 时生效。`null` 不触发。

接口返回 `null` 表示「没这个字段」，和「字段不存在」是两回事，但解构时都是「没给值」的语义。

要么后端统一返回 `undefined`（JSON 做不到，序列化时会丢掉），要么自己兜：

```js
const { 库存 } = 商品
const 数量 = 库存 ?? 0
```

`??` 只对 `null` 和 `undefined` 生效。`||` 会把 `0` 和 `''` 也当假值：

```js
const 价格 = 数据.价格 ?? 0
价格 = 0 || 99     // 99，价格被吞了
价格 = 0 ?? 99     // 0，对
```

价格、库存、数量、折扣这些数值字段，一律用 `??`，不用 `||`。
""",
    标签=["解构", "空值"],
)

加(
    "展开运算符只拷贝第一层",
    "javascript",
    "2024-04-24",
    """
```js
const 原商品 = { 名字: '牛奶', 规格: { 容量: 250, 单位: 'ml' } }
const 副本 = { ...原商品 }
副本.规格.容量 = 1000
console.log(原商品.规格.容量)   // 1000
```

嵌套对象还是同一个引用。改副本等于改原对象。

购物车里常见这个错：

```js
// 想改一件商品的数量，结果把列表里所有同一商品的都改了
const 新购物车 = [...购物车]
新购物车[0].数量 = 3
// 购物车[0].数量 也变成 3
```

要真正独立：

```js
const 副本 = structuredClone(原商品)
```

`structuredClone` 支持 Date、Map、Set、ArrayBuffer，不支持函数和 DOM。

简单数据也可以用 JSON：

```js
const 副本 = JSON.parse(JSON.stringify(原商品))
```

但会丢 Date（变字符串）和 undefined。
""",
    标签=["展开", "浅拷贝"],
)

加(
    "可选链不能放在赋值左边",
    "javascript",
    "2024-04-26",
    """
```js
用户?.收货地址 = '新地址'   // SyntaxError
```

`?.` 只能读，不能写。要写先判断：

```js
if (用户) 用户.收货地址 = '新地址'
```

或者初始化好结构：

```js
const 用户 = {
  收货地址: ''
}
```

`?.` 只对 `null` 和 `undefined` 短路，遇到 `0`、`''`、`false` 继续往下取：

```js
const 数量 = { 件数: 0 }
数量?.件数     // 0，不是 undefined
```

和 `??` 一起用要加括号，否则解析出错：

```js
a?.b ?? '默认'    // 对
(a ?? b)?.c      // 对
a?.b ?? c?.d     // 对
```
""",
    标签=["可选链", "语法"],
)

加(
    "flex 里的文字截断要加 min-width: 0",
    "html-css",
    "2024-04-28",
    """
商品列表，左边图片固定宽，右边名字要截断：

```html
<div class="商品行">
  <img src="..." class="图">
  <div class="内容">
    <p class="名字">一长串很长很长的商品名称……</p>
  </div>
</div>
```

```css
商品行 { display: flex; }
内容 { flex: 1; overflow: hidden; }
名字 { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
```

结果还是撑开了。原因是 flex 子项的默认 `min-width` 是 `auto` —— 不能小于内容的自然宽度。

**必须加 `min-width: 0`**：

```css
内容 {
  flex: 1;
  min-width: 0;
  overflow: hidden;
}
```

这一行不加，前面的 `overflow: hidden` 全都白写。

纵向排列时对应的是 `min-height: 0`。
""",
    标签=["Flexbox", "CSS"],
)

加(
    "flex: 1 和 flex: auto 的差别",
    "html-css",
    "2024-04-30",
    """
```css
flex: 1;      /* 1 1 0%   基准 0，按比例分 */
flex: auto;   /* 1 1 auto 基准是内容宽度 */
```

商品卡片排三列：

```html
<div style="display:flex">
  <div style="flex:1">短名字</div>
  <div style="flex:1">很长很长的商品名字会撑开</div>
</div>
```

`flex: 1`（基准 0）→ 两个等宽，长名字那格文字会被压缩或溢出。
`flex: auto`（基准 auto）→ 长名字那格占更多空间。

**要做等宽网格用 `flex: 1` + `min-width: 0`**。
要按内容分宽度用 `flex: auto`。
""",
    标签=["Flexbox", "CSS"],
)

加(
    "gap 比 margin 好在哪",
    "html-css",
    "2024-05-02",
    """
商品列表项之间要间距。老写法：

```css
列表项 { margin-right: 12px; }
列表项:last-child { margin-right: 0; }
```

换行的时候（`flex-wrap: wrap`）还要处理最后一行的间距，很麻烦。

`gap` 一行：

```css
.商品网格 {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
}
```

- 不用管首尾
- 换行后行与行之间也有间距
- Grid 里也能用

这站所有列表都改成 `gap` 了。
""",
    标签=["CSS", "间距"],
)

加(
    "204 响应不能直接 .json()",
    "javascript",
    "2024-05-04",
    """
删除购物车商品，后端返回 204（成功但无响应体）。

```js
// 抛错
const 数据 = await fetch(`/购物车/${id}`, { method: 'DELETE' }).then(r => r.json())
// SyntaxError: Unexpected end of JSON input
```

204 没有 body，`.json()` 解析空字符串就抛。

```js
const 回 = await fetch(`/购物车/${id}`, { method: 'DELETE' })
if (回.status === 204) return null
return 回.json()
```

封装里统一处理：

```js
async function 请求(地址, 选项 = {}) {
  const 回 = await fetch(地址, 选项)
  if (!回.ok) throw new Error(`HTTP ${回.status}`)
  if (回.status === 204 || 回.headers.get('content-length') === '0') return null
  return 回.json()
}
```

DELETE、PUT 很多都不返回 body，封装里必须判。
""",
    标签=["fetch", "HTTP"],
)

加(
    "表单提交要阻止默认行为",
    "javascript",
    "2024-05-06",
    """
```html
<form class="结算表单">
  <input name="手机号">
  <button type="submit">提交订单</button>
</form>
```

```js
document.querySelector('.结算表单').addEventListener('submit', async (e) => {
  e.preventDefault()      // 不写这行，页面会刷新
  const 表单 = new FormData(e.target)
  await 请求('/下单/', { method: 'POST', body: 表单 })
})
```

不写 `preventDefault()`，浏览器会按老方式提交表单并刷新整个页面，异步请求的结果来不及显示。

另外注意 `button` 默认 `type="submit"`。如果按钮只是弹个选择器，要写 `type="button"`，否则点它也会提交表单。
""",
    标签=["表单", "事件"],
)

# ────────────────────────────────────────────── 长的（系统性）
加(
    "闭包：三个 bug 和一个正当用途",
    "javascript",
    "2024-05-08",
    """
闭包的定义是「函数记住了它出生时的作用域」。定义好背，实际用起来要搞清楚它在什么情况下咬人。

## 坑一：循环里的 var

```js
for (var i = 0; i < 3; i++) {
  setTimeout(() => console.log(i), 100)
}
// 3 3 3
```

`var` 是函数作用域，三个箭头函数共用同一个 `i`。回调执行时循环已经结束，`i` 是 3。

`let` 是块级作用域，每次迭代新建一个：

```js
for (let i = 0; i < 3; i++) {
  setTimeout(() => console.log(i), 100)
}
// 0 1 2
```

等价的老写法是用 IIFE 手动造作用域：

```js
for (var i = 0; i < 3; i++) {
  (function (j) {
    setTimeout(() => console.log(j), 100)
  })(i)
}
```

## 坑二：绑事件丢了 this

```js
class 购物车 {
  constructor() {
    this.件数 = 0
  }
  增加() {
    this.件数++
    console.log(this.件数)
  }
}

const 车 = new 购物车()
document.querySelector('.加购').addEventListener('click', 车.增加)
// TypeError: Cannot read properties of undefined (reading '件数')
```

方法单独传出去，`this` 就丢了。三种修法：

```js
// 1. bind
document.querySelector('.加购').addEventListener('click', 车.增加.bind(车))

// 2. 箭头函数包一层
document.querySelector('.加购').addEventListener('click', () => 车.增加())

// 3. 类字段写成箭头函数
class 购物车 {
  件数 = 0
  增加 = () => { this.件数++ }
}
```

第三种最省事，代价是每个实例存一份函数。组件实例通常就几个，无所谓。

## 坑三：循环绑事件全指向最后一个

```js
const 按钮们 = document.querySelectorAll('.加购按钮')
for (var i = 0; i < 按钮们.length; i++) {
  按钮们[i].addEventListener('click', () => {
    console.log('第', i, '个')     // 全是最后一个
  })
}
```

跟坑一同源。`let` 或者 `forEach` 都能解决：

```js
按钮们.forEach((按钮, i) => {
  按钮.addEventListener('click', () => console.log('第', i, '个'))
})
```

`forEach` 的回调参数天然是每次一份。

## 正当用途一：私有变量

```js
function 造购物车() {
  let 商品们 = []          // 外部访问不到
  return {
    加入(商品) { 商品们.push(商品) },
    清单() { return 商品们.slice() },
    合计() { return 商品们.reduce((和, 项) => 和 + 项.价格 * 项.数量, 0) }
  }
}

const 车 = 造购物车()
车.加入({ 名字: '牛奶', 价格: 6, 数量: 2 })
车.合计()      // 12
车.商品们      // undefined
```

`商品们` 只能通过返回的三个方法访问。ES6 之前靠这个做模块化。

## 正当用途二：函数工厂

```js
function 造校验器(最小, 最大) {
  return (数量) => {
    if (数量 < 最小) return `${最少买 ${最小} 件`
    if (数量 > 最大) return `最多买 ${最大} 件`
    return null
  }
}

const 查件数 = 造校验器(1, 99)
查件数(0)    // '最少买 1 件'
查件数(100)  // '最多买 99 件'
查件数(5)    // null
```

`最小`、`最大` 被记在返回的函数里，不用每次传。

## 正当用途三：防抖

搜索框输入要防抖：

```js
function 防抖(原函数, 等待 = 300) {
  let 定时器 = null
  return function (...参数) {
    clearTimeout(定时器)
    定时器 = setTimeout(() => 原函数.apply(this, 参数), 等待)
  }
}

const 搜索商品 = 防抖((关键词) => {
  console.log('真正搜索：', 关键词)
}, 500)
```

`定时器` 是闭包变量，每次调用共享同一个，所以能清掉上一次的。没有闭包写不出来。

## 什么时候会漏内存

闭包会让变量一直活着，只要还有函数引用它就不回收。

```js
function 造监听() {
  const 大列表 = new Array(1000000).fill(0)
  return () => 大列表.length
}

const 用了 = 造监听()
// 大列表 一直占内存，除非 用了 被销毁
```

更常见的是事件监听没解绑：

```js
const 元素 = document.querySelector('.临时提示')
元素.addEventListener('click', 处理)
元素.remove()
// 处理 仍然引用着 元素
```

要显式解绑：

```js
元素.removeEventListener('click', 处理)
元素.remove()
```

单页应用里组件销毁时忘了解绑，来回切换内存一直涨。所以框架都有 `onUnmounted` 这类钩子。
""",
    标签=["闭包", "作用域"],
)

加(
    "原型链：new 到底做了什么",
    "javascript",
    "2024-05-12",
    """
## 两个容易混的属性

- `prototype`：**函数**才有，是给「用这个函数 new 出来的实例」用的
- `__proto__`（标准写法 `Object.getPrototypeOf()`）：**每个对象**都有，指向它的原型

```js
function 商品(名字) {
  this.名字 = 名字
}

商品.prototype.显示 = function () {
  console.log(this.名字)
}

const 牛奶 = new 商品('牛奶')
牛奶.显示()                  // 牛奶

牛奶.__proto__ === 商品.prototype              // true
商品.prototype.__proto__ === Object.prototype  // true
```

## new 的四步

1. 创建一个空对象
2. 把这个空对象的 `__proto__` 指向 `商品.prototype`
3. 以这个空对象为 `this` 执行 `商品`
4. 函数没返回对象就返回这个空对象

手写一遍：

```js
function 我的New(构造函数, ...参数) {
  const 新对象 = Object.create(构造函数.prototype)
  const 结果 = 构造函数.apply(新对象, 参数)
  return (结果 && typeof 结果 === 'object') ? 结果 : 新对象
}
```

## 属性查找沿链往上

```js
牛奶.名字        // '牛奶'，自己的
牛奶.显示        // 函数，从 商品.prototype 找到
牛奶.toString    // 函数，从 Object.prototype 找到
牛奶.不存在      // undefined，链尽头也没有
```

链的尽头是 `null`。

## 方法为什么放 prototype 上

```js
// 每个实例一份
function 商品(名字) {
  this.名字 = 名字
  this.显示 = function () { console.log(this.名字) }
}

// 所有实例共用一份
function 商品(名字) {
  this.名字 = 名字
}
商品.prototype.显示 = function () { console.log(this.名字) }
```

一千个商品，前者存一千个函数，后者一份。

`class` 的写法就是这套的语法糖：

```js
class 商品 {
  constructor(名字) {
    this.名字 = 名字
  }
  显示() {        // 自动挂到 商品.prototype
    console.log(this.名字)
  }
}
```

## class 继承也是原型链

```js
class 商品 {
  constructor(名字, 价格) {
    this.名字 = 名字
    this.价格 = 价格
  }
  显示() { console.log(`${this.名字} ¥${this.价格}`) }
}

class 折扣商品 extends 商品 {
  constructor(名字, 价格, 折扣) {
    super(名字, 价格)      // 必须调，否则 this 不可用
    this.折扣 = 折扣
  }
  实付() { return this.价格 * this.折扣 }
}
```

链：`折扣商品实例 → 折扣商品.prototype → 商品.prototype → Object.prototype → null`

不调 `super()` 会报：

```
ReferenceError: Must call super constructor in derived class before accessing 'this'
```

## 一个实用场景

接口返回纯数据，想加方法：

```js
class 商品对象 {
  实付() { return this.价格 * (this.折扣 || 1) }
}

const 商品们 = 原始数据.map(项 => Object.assign(new 商品对象(), 项))
商品们[0].实付()
```

数据量大时用原型比给每个对象挂方法省内存。

## instanceof 也在查链

```js
牛奶 instanceof 商品          // true
牛奶 instanceof Object        // true
牛奶 instanceof Array         // false
```

沿 `牛奶.__proto__` 往上找，看有没有等于 `商品.prototype` 的。

跨 iframe 时会失效，因为两边的 `Object.prototype` 不是同一个对象。

## 三个坑

### 换整个 prototype 会丢老方法

```js
商品.prototype.显示 = () => console.log('hi')

商品.prototype = {
  隐藏() { console.log('隐藏') }
}

const 牛奶 = new 商品('牛奶')
牛奶.隐藏()     // 能调
牛奶.显示()     // TypeError
```

直接赋值 `prototype` 会丢掉原来的 `constructor` 和已有方法。

### 别改内置对象的原型

```js
Array.prototype.求和 = function () { /* ... */ }
```

所有数组都有了，跟别人的库冲突概率很大。

### 箭头函数没有 prototype

```js
const 商品 = (名字) => { this.名字 = 名字 }
new 商品('牛奶')   // TypeError: 商品 is not a constructor
```

箭头函数不能当构造函数，它没有 `prototype`。
""",
    标签=["原型链", "继承", "class"],
)

加(
    "模块化：从 IIFE 到 ES Module",
    "工程化",
    "2024-05-16",
    """
## 一、IIFE + 全局变量

```js
var 购物车工具 = (function () {
  var 商品们 = []

  function 加入(商品) { 商品们.push(商品) }
  function 合计() { return 商品们.reduce((和, 项) => 和 + 项.价格 * 项.数量, 0) }

  return { 加入: 加入, 合计: 合计 }
})()
```

外部拿不到 `商品们`。用的时候 `<script src="购物车工具.js"></script>`，然后 `购物车工具.加入(...)`。

能解决命名冲突。**但解决不了依赖管理** —— 谁依赖谁全靠 `<script>` 标签顺序，漏一个就是 `购物车工具 is not defined`。

## 二、CommonJS

```js
// 购物车.js
let 商品们 = []
function 加入(商品) { 商品们.push(商品) }
module.exports = { 加入 }

// 结算.js
const { 加入 } = require('./购物车.js')
```

三个特征：

1. `require` **同步**执行
2. 模块只跑一次，之后拿缓存
3. `module.exports` 是导出的东西

同步对 Node 没问题，浏览器里要发网络请求，会卡死页面。所以 CommonJS 用不到浏览器。

## 三、ES Module

```js
// 购物车.js
export function 加入(商品) { /* ... */ }
export const 最大件数 = 99

// 结算.js
import { 加入, 最大件数 } from './购物车.js'
```

和 CommonJS 的差别：

| | CommonJS | ES Module |
|---|---|---|
| 加载时机 | 运行时 | 编译时 |
| 同步/异步 | 同步 | 异步 |
| 导出的是 | 值的拷贝 | 值的引用 |
| tree shaking | 做不到 | 能 |

最后一行是重点。ESM 是静态结构，打包工具能分析出哪些导入没用到，直接删。CommonJS 的 `require` 可以写在 `if` 里，分析不出来。

## 值的引用 vs 值的拷贝

```js
// ESM
export let 件数 = 0
export function 加一() { 件数++ }

// 导入方
import { 件数, 加一 } from './购物车.js'
件数        // 0
加一()
件数        // 1   ← 跟着变
```

```js
// CommonJS
let 件数 = 0
setTimeout(() => { 件数 = 1 }, 100)
module.exports = { 件数 }

// 导入方
const { 件数 } = require('./购物车.js')
setTimeout(() => console.log(件数), 200)   // 0   ← 不变
```

CommonJS 导出的是导出那一刻的值。

## 循环依赖

```js
// 购物车.js
import { 计算运费 } from './运费.js'
export const 合计 = 100

// 运费.js
import { 合计 } from './购物车.js'
export function 计算运费() { return 合计 > 99 ? 0 : 8 }
```

谁先加载取决于入口。`购物车.js` 先加载时，`运费.js` 里的 `合计` 是 `undefined`。

不报错，只是某个变量是 `undefined`。这种问题最难查。

**避免循环依赖比理解它更重要**。两个模块互相 import，通常是结构有问题，该抽第三方模块。

## script type="module" 的三个隐含行为

```html
<script type="module" src="./结算.js"></script>
```

1. **自动 defer** —— 等 DOM 解析完才执行
2. **严格模式** —— 自动 `'use strict'`
3. **顶层是模块作用域** —— 变量不会变全局

第二条容易踩：

```js
// 普通 script：不报错，暗中创建全局变量
未声明 = 1

// type=module：报错
未声明 = 1   // ReferenceError
```

## 动态导入

`import()` 是函数，返回 Promise：

```js
按钮.addEventListener('click', async () => {
  const { 打开地址选择 } = await import('./地址选择.js')
  打开选择()
})
```

首次加载不下这个大文件，点的时候才拉。路由懒加载全靠它：

```js
const 路由们 = [
  { 路径: '/', 组件: () => import('./页面/首页.js') },
  { 路径: '/购物车', 组件: () => import('./页面/购物车.js') }
]
```

## 小结

| 方案 | 场景 | 特点 |
|---|---|---|
| IIFE + 全局 | 老项目、临时脚本 | 简单，没依赖管理 |
| CommonJS | Node | 同步，值拷贝 |
| ES Module | 现代前端 / Node 新项目 | 静态分析，值引用 |
""",
    标签=["模块化", "ESM", "CommonJS"],
)

加(
    "npm 的依赖树和版本号",
    "构建工具",
    "2024-05-20",
    """
## 一个依赖变成几百个

```json
"dependencies": {
  "vue": "^3.4.0"
}
```

装完 `node_modules` 两百多 MB。Vue 自己依赖十几个包，那些又各依赖别的。这是依赖树，不是依赖表。

```bash
npm ls --depth=0    # 只看第一层
npm ls --all        # 全部
npm why 包名        # 谁引入了它
```

## dependencies 和 devDependencies

```json
{
  "dependencies": {
    "vue": "^3.4.0"
  },
  "devDependencies": {
    "vite": "^5.0.0",
    "eslint": "^8.0.0"
  }
}
```

部署时 `npm install --omit=dev` 不装开发依赖，能少一大半。

## 版本号

```json
"vue": "^3.4.0"    // 3.4.0 <= x < 4.0.0
"vite": "~5.0.0"   // 5.0.0 <= x < 5.1.0
"axios": "1.6.2"   // 就这个
"lodash": "*"      // 任意（不要）
```

语义化版本 `主.次.修`：

- 主版本：不兼容改动
- 次版本：加功能，向后兼容
- 修订号：修 bug

`^` 允许次版本和修订号浮动，`~` 只允许修订号浮动。

**`^` 意味着不同时间 `npm install` 装到的版本可能不一样。**

## package-lock.json 必须提交

它记录整棵依赖树的精确版本和地址。有它，任何机器装出来都一样。

```bash
# .gitignore 里不要有这行
package-lock.json
```

应用项目必须提交 lock 文件。库项目可以不提交。

## 装得慢

```bash
npm config set registry https://registry.npmmirror.com
```

或者用 pnpm：

```bash
npm i -g pnpm
pnpm install
```

pnpm 在全局存一份，各项目用硬链接，同版本的包只占一份磁盘。

## 幽灵依赖

npm 把所有包平铺在 `node_modules` 根目录。你的代码能 import 一个没在 `package.json` 里声明的包 —— 因为它被别的包带进来了。

那个包一旦升级去掉这个依赖，你的代码就崩。

```js
// package.json 里没写 lodash，但能 import
import { merge } from 'lodash'   // npm 下能跑，pnpm 下报错
```

pnpm 默认不允许，算是一种保护。

## 依赖坏了

```bash
rm -rf node_modules package-lock.json
npm install
```

Windows 上文件被占用可以 `npx rimraf node_modules`。

## 别乱装

- 只为用一个 `debounce` 引 50KB 的库
- 长期不更新的包
- 只用其中一个函数的大包

```bash
npm audit          # 查漏洞
npm outdated       # 查新版本
```
""",
    标签=["npm", "依赖管理"],
)

加(
    "Vite 和 Webpack 的差别在原理上",
    "构建工具",
    "2024-05-24",
    """
同一个项目（二十来个组件）：

```
              启动      改一个文件后
Webpack 5    28 秒        1.2 秒
Vite         1.1 秒       0.08 秒
```

不是配置差异，是原理不同。

## Webpack 的流程

```
入口 → 递归分析所有 import → 每个文件过 loader → 生成 bundle → 启动 dev server
```

项目有多少文件，启动就处理多少。二十个组件 28 秒，两百个要几分钟。

改一个文件后要重建受影响的 chunk，所以热更新也要一秒多。

## Vite 的流程

```
启动：只起一个静态服务器，几乎零工作
访问页面：浏览器请求哪个文件，就现场转译哪个
```

`import` 原样交给浏览器 —— 现代浏览器原生支持 ES Module。

```js
import { createApp } from 'vue'
import 购物车 from './购物车.vue'
```

浏览器自己去请求 `/node_modules/.vite/vue.js` 和 `/购物车.vue`，Vite 现场编译 `.vue` 成 JS 返回。

**只编译真正被请求到的文件**。首屏用不到的组件根本不会被编译。

## 两个关键优化

### 预构建 node_modules

如果让浏览器逐个请求 Vue 内部那几百个模块，会发几百个请求。所以 Vite 第一次启动时用 esbuild 把依赖打成单个文件：

```
node_modules/vue 的几百个模块 → .vite/deps/vue.js
```

esbuild 是 Go 写的，比 JS 写的打包器快一到两个数量级。只做一次，之后有缓存。

缓存位置 `node_modules/.vite/deps`。删了下次重新构建。

### 按需编译源码

你的源码不预打包，请求到哪个编译哪个。

项目越大优势越明显 —— 启动时间跟项目大小基本无关。

## 热更新

Webpack：重建 → 找边界 → 替换。
Vite：只编译改动那个文件 → WebSocket 通知 → 浏览器重新请求。

改一个 `.vue`，Vite 只编译它，几十毫秒。

## 生产构建还是打包

```bash
vite build      # Rollup，输出 dist/
vite preview    # 本地预览
```

开发时不打包，生产时打包。要压缩、拆 chunk、tree shaking、兼容老浏览器。

## 四个坑

### 改了 node_modules 里的包，热更新不生效

依赖被预构建缓存了。

```bash
rm -rf node_modules/.vite
# 或
vite --force
```

### 某些包报错

老包是 CommonJS 写的，Vite 开发时用原生 ESM。

```js
// vite.config.js
export default {
  optimizeDeps: { include: ['有问题的包名'] },
  define: { 'process.env': {} }
}
```

### 路径别名要配两处

```js
// vite.config.js
import { fileURLToPath, URL } from 'node:url'
export default {
  resolve: { alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) } }
}
```

`tsconfig.json` 的 `paths` 也要配，保持一致。

### 环境变量要 VITE_ 开头

```bash
# .env
VITE_API地址=https://api.example.com
密钥=abc
```

```js
import.meta.env.VITE_API地址   // 能拿到
import.meta.env.密钥           // undefined
```

故意这样设计的，防止服务端密钥被打进前端包。

## 什么时候不用 Vite

- 要支持 IE11（原生 ESM，IE 完全不支持）
- 一个 HTML 加两个 JS 的小东西
- 已经很成熟的 Webpack 配置，迁移成本不划算
""",
    标签=["Vite", "Webpack", "构建"],
)

加(
    "Git 分支和提交信息",
    "git",
    "2024-05-28",
    """
## 别在 main 上直接改

改了半个功能，突然要修另一个 bug。切分支会把未提交的改动带过去，混在一起。

```bash
git checkout -b 修购物车合计
# 改完
git add -A
git commit -m "修正购物车合计没算折扣"
git checkout main
git merge 修购物车合计
```

## rebase 保持直线

`git pull` 会生成合并提交，历史变成一团：

```
*   Merge branch 'main'
|\
| * 改了点东西
* | 别人改的
|/
* 起点
```

本地分支用 rebase：

```bash
git checkout 功能分支
git rebase main
```

历史变成直线。

**代价**：rebase 改写提交哈希。只对还没推送到远程的分支用。

## 推错分支

```bash
git reset --soft HEAD~1
git push --force-with-lease

git checkout 正确分支
git cherry-pick 提交哈希
```

`--force-with-lease` 比 `--force` 安全：远程被别人更新过会拒绝，不会覆盖别人的东西。

## 工作流

```bash
git checkout main
git pull
git checkout -b 功能/购物车优惠券

# 干活
git add -A
git commit -m "购物车支持满减"

git fetch origin
git rebase origin/main

git push -u origin 功能/购物车优惠券
```

## 提交信息

以前写 `改了点东西`。三个月后回头看完全不知道改了什么。

```
修正购物车合计没算折扣

合计() 只累加了 价格 * 数量，漏了 折扣。
改成先算单件实付再累加。
```

第一行标题 50 字内，空一行，下面解释为什么改。改了什么看 diff 就知道，不用写。

## 救命的命令

```bash
git log --oneline --graph --all -20   # 看全部分支
git checkout -- 文件名                 # 撤销工作区改动
git reset HEAD 文件名                  # 撤销暂存
git blame 文件名                       # 每行谁改的

git reflog                             # 所有 HEAD 移动记录
git reset --hard HEAD@{2}              # 回到两步之前
```

`reflog` 能救 `reset --hard` 过头的提交。只保留 90 天，出事别拖。

## .gitignore

```
node_modules/
dist/
.env
.env.local
.vscode/
.DS_Store
*.log
```

**密钥和上传文件一开始就要加进去**。一旦推上去，历史里就有了，清理要改写全部历史。
""",
    标签=["Git", "分支"],
)

输出 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_清单_02.json")
with open(输出, "w", encoding="utf-8") as f:
    json.dump(清单, f, ensure_ascii=False, indent=2)

print(f"生成 {输出}")
总 = 0
for 项 in 清单:
    字 = len(re.sub(r"\s", "", 项["正文"]))
    总 += 字
    print(f"  {项['日期']}  {项['分类']:12} {字:5}字  {项['标题']}")
print(f"\n共 {len(清单)} 篇，{总} 字，平均 {总 // len(清单)} 字")
