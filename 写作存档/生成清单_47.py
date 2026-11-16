# -*- coding: utf-8 -*-
"""第四十七批（补满 300）：10 篇。

不点 Redis / Docker / FastAPI(2025-07 前) / Nginx(2025-05 前) / Celery 这些
「在文章日期还没学」的技术。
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


# ══════════════ HTML / CSS（16 → 18）
加(
    "CSS 的图片处理：object-fit 和背景图",
    "html-css",
    "2024-07-28",
    r"""
同一张图要显示成三种比例，`<img>` 会被拉变形。

## 一、`object-fit`

```html
<img src="牛奶.jpg" class="封面" alt="">
```

```css
.封面 {
  width: 240px;
  height: 180px;
  object-fit: cover;
}
```

| 值 | 效果 |
|---|---|
| `fill`（默认） | 拉满，**会变形** |
| `contain` | 完整显示，留白 |
| `cover` | 填满，裁掉多余部分 |
| `none` | 原始尺寸，可能溢出 |
| `scale-down` | `none` 和 `contain` 里较小的 |

**商品缩略图用 `cover`** —— 填满格子，不变形。

配合 `object-position` 控制「裁哪部分」：

```css
.封面 {
  object-fit: cover;
  object-position: center top;      /* 保留顶部（人脸在上方时） */
}
```

## 二、背景图方案

```css
.封面 {
  width: 240px;
  height: 180px;
  background-image: url('牛奶.jpg');
  background-size: cover;
  background-position: center;
  background-repeat: no-repeat;
}
```

**优点**：能做多层背景（渐变 + 图）、能配 `background-blend-mode`。

**缺点**：屏幕阅读器读不到（那是「装饰」）；不能右键保存。

## 三、什么时候用哪个

| 场景 | 用 |
|---|---|
| 内容图片（商品图、文章配图） | `<img>` + `object-fit` |
| 装饰背景（花纹、渐变） | `background-image` |
| 需要 alt 的图 | `<img>` |
| 卡片顶部封面（纯视觉） | 都可以，看需求 |

**内容图必须用 `<img>`** —— 无障碍要求有 `alt`。

## 四、图片不撑破容器

```css
.内容 img {
  max-width: 100%;
  height: auto;
}
```

`max-width: 100%` 让它不超过容器宽度；`height: auto` 保持比例。

**这是「响应的图片」最基本的两行。**

## 五、防止布局偏移（CLS）

```html
<img src="牛奶.jpg" width="240" height="180" alt="">
```

**必须写 `width` 和 `height`** —— 浏览器按这个比例预留空间。

图加载完之前空间已经有了 —— 不会把下面的内容往下推。

```css
img {
  max-width: 100%;
  height: auto;
}
```

配合 CSS 的 `max-width: 100%; height: auto` 时：
- `width` / `height` 属性提供**宽高比**
- CSS 让它在小屏时缩小

**两个都要** —— 只写 CSS 没有宽高比，只写属性大屏时不缩小。

## 六、`srcset` 和 `sizes`

```html
<img
  src="牛奶-480.jpg"
  srcset="牛奶-240.jpg 240w, 牛奶-480.jpg 480w, 牛奶-960.jpg 960w"
  sizes="(max-width: 640px) 100vw, 240px"
  width="240" height="180"
  alt="一盒纯牛奶"
>
```

- `srcset` 列出「不同宽度的候选」
- `sizes` 告诉浏览器「在不同视口下占多宽」
- 浏览器自己选合适的

**价值**：手机不下 960px 的图 —— 流量减半。

## 七、懒加载

```html
<img src="牛奶.jpg" loading="lazy" width="240" height="180" alt="">
```

一行。浏览器自己判断「快滚到了再加载」。

**前提**：必须写 `width` / `height`（否则加载前高度是 0，计算不准）。

## 八、几个坑

### 一、`object-fit` 在 `display: inline` 上无效

```css
.封面 { display: inline; object-fit: cover; }      /* 不生效 */
```

要 `display: block` 或 `inline-block`。

### 二、`background-size: cover` 在 `width: auto` 时不生效

```css
.封面 { width: auto; height: 180px; background-size: cover; }
```

`width: auto` 的元素宽度是 0（没有内容）—— 背景图看不见。

要显式给宽高，或者用 `aspect-ratio`：

```css
.封面 {
  width: 100%;
  aspect-ratio: 4 / 3;
  background-size: cover;
}
```

### 三、图片有白边

```css
img { display: block; }
```

`<img>` 默认是 `inline` —— 行内元素的基线对齐会留出几像素空隙。

**`display: block` 消除。**

### 四、SVG 的 `object-fit`

```html
<img src="图标.svg" class="图标">
```

```css
.图标 { width: 24px; height: 24px; object-fit: contain; }
```

SVG 是「可缩放」的 —— 也可以直接内联（`<svg>` 标签）用 `fill: currentColor` 跟随文字颜色。

## 九、一个反思

最早我用 `background-image` 做所有商品图 —— 「配 CSS 更方便」。

后来发现：图片无法被搜索引擎索引、屏幕阅读器读不到、右键存不了。

**「内容」用 `<img>`，「装饰」用 `background-image`** —— 这条区分一开始就该建立。
""",
    标签=["CSS", "图片", "性能"],
)

加(
    "CSS 的打印样式",
    "html-css",
    "2024-08-05",
    r"""
用户打印订单详情，出来一片黑（背景色）。

## 一、`@media print`

```css
@media print {
  /* 打印时的样式 */
  .不打印 { display: none; }

  body {
    background: #fff;
    color: #000;
    font-size: 12pt;
  }
}
```

## 二、必须隐藏的东西

```css
@media print {
  nav,
  .侧栏,
  .页脚,
  .按钮组,
  .返回顶部,
  .提示条 {
    display: none !important;
  }
}
```

**导航、按钮、装饰都不要打印** —— 浪费纸。

## 三、`@page`

```css
@page {
  size: A4;
  margin: 15mm 12mm;
}

@page :first {
  margin-top: 25mm;
}
```

`size` 可以是 `A4`、`A5`、`letter`，或者 `210mm 297mm`。

## 四、背景色和图片

**浏览器默认不打印背景色和背景图**（省墨）。

```css
@media print {
  .要背景 {
    -webkit-print-color-adjust: exact;
    print-color-adjust: exact;
  }
}
```

`exact` 表示「强制打印背景」。

**只对「必须有背景才能读懂」的元素用**（比如状态标签的颜色）。

## 五、分页控制

```css
@media print {
  /* 这个元素之前分页 */
  .新章节 { break-before: page; }

  /* 之后分页 */
  .章节末 { break-after: page; }

  /* 不要在中间断开 */
  .表格行 { break-inside: avoid; }

  /* 标题不要单独在页底 */
  h2 { break-after: avoid; }
}
```

老写法（兼容性好）：

```css
.page-break { page-break-before: always; }
```

## 六、链接的 URL

```css
@media print {
  a[href^='http']::after {
    content: ' (' attr(href) ')';
    font-size: 0.8em;
    color: #666;
  }
}
```

打印出来能看到链接地址 —— 纸质上没法点击。

**但 URL 很长时会撑破** —— 加 `word-break: break-all`。

## 七、一个订单详情的打印样式

```css
@media print {
  /* 隐藏 */
  .顶栏, .侧栏, .操作按钮, .页脚, .浮动工具 {
    display: none !important;
  }

  /* 主区占满 */
  .主区 {
    margin: 0;
    padding: 0;
    width: 100%;
  }

  /* 黑白化 */
  body {
    background: #fff !important;
    color: #000;
  }

  .卡片 {
    border: 1px solid #ccc;
    box-shadow: none;
    page-break-inside: avoid;
  }

  /* 表格分页友好 */
  table { page-break-inside: auto; }
  tr { page-break-inside: avoid; break-inside: avoid; }
  thead { display: table-header-group; }      /* 每页重复表头 */

  /* 字号 */
  body { font-size: 11pt; }
  h1 { font-size: 18pt; }
  h2 { font-size: 14pt; }

  /* 链接展开 */
  a[href^='http']::after { content: ' (' attr(href) ')'; }
}
```

**`thead { display: table-header-group }`** 让长表格每页都有表头 —— 很实用。

## 八、调试打印样式

Chrome DevTools：

1. `Ctrl+Shift+P`（命令面板）
2. 输入 `Rendering`
3. 勾选 `Emulate CSS media type: print`

或者：

1. DevTools → Elements → 右上角 `:hov`
2. 勾选 `print`

**不用真打印就能看效果。**

## 九、几个坑

### 一、背景色没打印

```css
.状态标签 { background: #4a90d9; color: #fff; }
```

打印出来是「黑字白底」—— 文字可能看不见。

```css
@media print {
  .状态标签 {
    background: none;
    color: #000;
    border: 1px solid #000;
  }
}
```

**打印样式要「重新设计」而不是「复用屏幕样式」。**

### 二、`position: fixed` 的元素重复

```css
.浮动按钮 { position: fixed; bottom: 20px; right: 20px; }
```

打印时可能出现在每页右下角（或者只第一页）。

**打印时 `display: none`。**

### 三、深色主题打印成黑底

```css
@media print {
  :root {
    --色-纸: #fff;
    --色-墨: #000;
  }
}
```

**打印样式要重置颜色变量**（深色主题下用户打印出来是黑纸）。

### 四、`vh` / `vw` 在打印时不对

```css
.整页 { min-height: 100vh; }
```

打印时 `vh` 是「纸张高度」，但大多数浏览器处理不一致。

**打印样式用 `pt` / `mm` / `cm`。**

## 十、一个反思

最早我完全没管打印样式 —— 有用户说「打印订单出来一页黑」。

加了 `@media print` 之后：隐藏导航和按钮、重置颜色、控制分页。

**「打印」是个被忽略的输出渠道** —— 但订单、发票、报表这类页面真的会被打印。
""",
    标签=["CSS", "打印", "media"],
)

# ══════════════ JavaScript（17 → 19）
加(
    "JS 的日期处理：不用库够吗",
    "javascript",
    "2024-08-12",
    r"""
`moment` 太重（290KB），`dayjs` 只有 2KB —— 但原生 `Date` 也能做不少事。

## 一、原生 `Date` 的坑

```js
new Date('2026-08-12')          // 某些浏览器当 UTC 解析
new Date('2026-08-12T00:00:00') // 当本地时间
new Date('2026/08/12')          // 当本地时间
```

**推荐格式：`'2026-08-12T00:00:00'`（本地）或带 `Z`（UTC）。**

## 二、格式化

```js
function 格式化(时间, 格式 = 'YYYY-MM-DD HH:mm') {
  const 补 = (数) => String(数).padStart(2, '0')
  return 格式
    .replace('YYYY', 时间.getFullYear())
    .replace('MM', 补(时间.getMonth() + 1))
    .replace('DD', 补(时间.getDate()))
    .replace('HH', 补(时间.getHours()))
    .replace('mm', 补(时间.getMinutes()))
    .replace('ss', 补(时间.getSeconds()))
}

格式化(new Date())      // '2026-08-12 14:30'
```

十行。`Intl.DateTimeFormat` 更省：

```js
new Intl.DateTimeFormat('zh-CN', {
  year: 'numeric',
  month: '2-digit',
  day: '2-digit',
  hour: '2-digit',
  minute: '2-digit',
}).format(new Date())
// '2026/08/12 14:30'
```

**注意**：`Intl` 的输出格式跟语言相关（中文用 `/` 分隔）。

## 三、相对时间

```js
function 相对时间(时间) {
  const 差 = Date.now() - 时间.getTime()
  const 秒 = Math.floor(差 / 1000)

  if (秒 < 60) return '刚刚'
  if (秒 < 3600) return `${Math.floor(秒 / 60)} 分钟前`
  if (秒 < 86400) return `${Math.floor(秒 / 3600)} 小时前`
  if (秒 < 86400 * 7) return `${Math.floor(秒 / 86400)} 天前`

  return 格式化(时间, 'YYYY-MM-DD')
}
```

## 四、日期计算

```js
// 加减天数
function 加天(时间, 天数) {
  const 新 = new Date(时间)
  新.setDate(新.getDate() + 天数)
  return 新
}

// 加减月（注意月末）
function 加月(时间, 月数) {
  const 新 = new Date(时间)
  新.setMonth(新.getMonth() + 月数)
  return 新
}
```

**`setMonth` 的坑**：

```js
const 一月末 = new Date('2026-01-31')
加月(一月末, 1)      // 2026-03-03（2 月没有 31 号，滚到下个月）
```

要「保持在月末」得自己处理：

```js
function 加月安全(时间, 月数) {
  const 新 = new Date(时间)
  const 原日 = 新.getDate()
  新.setDate(1)
  新.setMonth(新.getMonth() + 月数)
  const 月末 = new Date(新.getFullYear(), 新.getMonth() + 1, 0).getDate()
  新.setDate(Math.min(原日, 月末))
  return 新
}
```

## 五、时区

```js
// 本地时间
new Date().toString()
// 'Tue Aug 12 2026 14:30:00 GMT+0800 (中国标准时间)'

// UTC
new Date().toISOString()
// '2026-08-12T06:30:00.000Z'
```

**前端拿到 UTC 字符串，显示时转本地**：

```js
const 时间 = new Date('2026-08-12T06:30:00Z')
时间.toLocaleString('zh-CN', { timeZone: 'Asia/Shanghai' })
// '2026/8/12 14:30:00'
```

## 六、`dayjs` 的价值

```js
dayjs('2026-08-12').add(1, 'month').format('YYYY-MM-DD')
```

三件事省了：

1. **链式 API** —— 读起来清楚
2. **插件** —— `relativeTime`（「3 天前」）、`timezone`、`duration`
3. **处理了边界**（月末、闰年）

```js
import dayjs from 'dayjs'
import relativeTime from 'dayjs/plugin/relativeTime'
import 'dayjs/locale/zh-cn'

dayjs.extend(relativeTime)
dayjs.locale('zh-cn')

dayjs('2026-08-01').fromNow()      // '11 天前'
```

**2KB（核心）+ 插件按需加载。**

## 七、什么时候不用库

| 场景 | 用库？ |
|---|---|
| 只格式化日期 | 不用（`Intl` 够） |
| 只算「几天前」 | 不用（十几行） |
| 复杂时区转换 | 用 `dayjs` + timezone 插件 |
| 复杂日期运算（工作日、月末） | 用库 |
| 日期选择器组件 | 组件库自带 |

## 八、几个坑

### 一、`getMonth()` 从 0 开始

```js
new Date('2026-08-12').getMonth()      // 7
```

**月份 0-11，日期 1-31。** 这是 JS 的历史遗留。

### 二、`getDay()` 和 `getDate()`

```js
时间.getDay()      // 0-6（周日 = 0）
时间.getDate()     // 1-31
```

**容易混。** `getDay` 是「星期几」，`getDate` 是「几号」。

### 三、时间戳单位

```js
Date.now()              // 1723428600000（毫秒）
时间戳 / 1000           // 1723428600（秒）
```

后端的「秒」要乘 1000 才能给 `new Date()`。

### 四、`toLocaleString` 的性能

```js
// 一万次
数据.map(项 => 项.时间.toLocaleString())
```

`toLocaleString` / `Intl` 的构造有开销（每个语言环境要初始化）。

```js
// 复用 formatter
const 格式器 = new Intl.DateTimeFormat('zh-CN', { dateStyle: 'short' })
数据.map(项 => 格式器.format(项.时间))      // 快 5-10 倍
```

## 九、一个反思

最早我给所有项目装 `moment` —— 「日期太复杂，不自己造轮子」。

`moment` 已经停止维护，而且是 290KB。

现在：**「只格式化」用 `Intl`，「要计算和时区」用 `dayjs`** —— 大部分项目不需要 `moment`。
""",
    标签=["JavaScript", "日期", "dayjs"],
)

加(
    "JS 的数组方法：哪些会改原数组",
    "javascript",
    "2024-08-20",
    r"""
`sort` 会改原数组，`map` 不会 —— 记不清就容易出 bug。

## 一、会改原数组的（原地修改）

```js
const 数组 = [3, 1, 2]

数组.push(4)          // [3, 1, 2, 4]
数组.pop()            // [3, 1, 2]
数组.shift()          // [1, 2]
数组.unshift(0)       // [0, 1, 2]
数组.splice(1, 1)     // [0, 2]
数组.reverse()        // [2, 0]
数组.sort()           // [0, 2]
数组.fill(9)          // [9, 9]
数组.copyWithin(0, 1) // 很少用
```

**七个常见方法会改原数组。**

## 二、不改原数组的（返回新数组）

```js
const 数组 = [3, 1, 2]

数组.map(x => x * 2)         // [6, 2, 4]，原数组不变
数组.filter(x => x > 1)      // [3, 2]
数组.slice(1)                // [1, 2]
数组.concat([4])             // [3, 1, 2, 4]
数组.flat()                  // 拍平
数组.flatMap(x => [x, x])    // map + flat
数组.toSorted()              // [1, 2, 3]（ES2023）
数组.toReversed()            // [2, 1, 3]（ES2023）
数组.toSpliced(1, 1)         // （ES2023）
数组.with(0, 9)              // [9, 1, 2]（ES2023）
```

## 三、一个实际的 bug

```js
function 排序后显示(商品们) {
  return 商品们.sort((a, b) => a.价格 - b.价格)
}

const 全部 = [商品C, 商品A, 商品B]
const 按价 = 排序后显示(全部)

console.log(全部)      // 也被排序了！
```

`sort` 改了 `全部` —— 因为传的是同一个数组引用。

**修法**：

```js
function 排序后显示(商品们) {
  return [...商品们].sort((a, b) => a.价格 - b.价格)
  // 或者 商品们.toSorted(...)
}
```

## 四、React / Vue 里的坑

```jsx
// React：改了 state 里的数组，组件不重渲染
设商品们(商品们.sort(...))      // 同一个引用 → React 认为没变
```

```js
// 对：返回新数组
设商品们([...商品们].sort(...))
// 或者
设商品们(商品们.toSorted(...))
```

```js
// Vue 3 的 reactive：会触发（Vue 代理了这些方法）
商品们.sort()      // 能触发更新
```

**Vue 3 的 `reactive` 会拦截；React 必须返回新引用。**

## 五、几个方法的行为对比

### 一、`find` vs `filter`

```js
商品们.find(x => x.价格 > 10)      // 第一个匹配的，或 undefined
商品们.filter(x => x.价格 > 10)    // 所有匹配的数组
```

**`find` 找到就停** —— 数据量大时比 `filter` 快。

### 二、`some` vs `every`

```js
商品们.some(x => x.库存 === 0)     // 有没有缺货的
商品们.every(x => x.库存 > 0)      // 是不是全都有的
```

`some` 遇到第一个 `true` 就返回；`every` 遇到第一个 `false` 就返回。

### 三、`reduce` 做什么都行

```js
// 求和
项们.reduce((和, 项) => 和 + 项.价格分 * 项.数量, 0)

// 分组
商品们.reduce((组, 项) => {
  (组[项.分类] ??= []).push(项)
  return 组
}, {})

// 去重
项们.reduce((见过, 项) => {
  见过[项.id] = 项
  return 见过
}, {})
```

**`reduce` 能替代 `map` / `filter` / `groupBy`** —— 但可读性会下降。**只在没有对应方法时用。**

## 六、ES2023 的新方法

```js
const 原 = [3, 1, 2]

原.toSorted()              // [1, 2, 3]，原不变
原.toReversed()            // [2, 1, 3]
原.toSpliced(1, 1)         // [3, 2]
原.with(0, 9)              // [9, 1, 2]
```

**加了 `to` 前缀的都是「不改原数组」的版本。**

支持情况（2024）：Chrome 110+、Safari 16.4+、Node 20+。

要在旧环境用就 `[...数组].sort()`。

## 七、`for` 循环里的坑

```js
const 项们 = [{ id: 1 }, { id: 2 }, { id: 3 }]

for (const 项 of 项们) {
  if (项.id === 2) 项们.splice(项们.indexOf(项), 1)
}
```

**边遍历边删** —— 索引错位，跳过元素。

```js
// 对：先过滤
const 新的 = 项们.filter(项 => 项.id !== 2)

// 或者倒着遍历
for (let i = 项们.length - 1; i >= 0; i--) {
  if (项们[i].id === 2) 项们.splice(i, 1)
}
```

## 八、一个检查清单

```
[ ] sort / reverse / splice / push / pop / shift / unshift / fill 会改原数组
[ ] React 里必须返回新引用（[...arr] 或 toSorted）
[ ] find 找单个，filter 找多个
[ ] some / every 遇真/假即停
[ ] 边遍历边改数组要用 filter 或倒序
[ ] 大数组的链式操作会创建多个中间数组（考虑 for 循环）
```

## 九、一个反思

最早我在 React 里直接 `商品们.sort()` —— 「数据变了，组件应该重渲染」。

实际上：**数组引用没变，React 认为「没变化」** —— 界面不更新。

改成 `[...商品们].sort()` 之后正常。

**「改数据」和「通知变化」在 React 里是两件事。**
""",
    标签=["JavaScript", "数组", "不可变"],
)

输出 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_清单_47.json")
with open(输出, "w", encoding="utf-8") as f:
    json.dump(清单, f, ensure_ascii=False, indent=2)

print(f"生成 {输出}  共 {len(清单)} 篇")
总 = 0
for 项 in 清单:
    字 = len(re.sub(r"\s", "", 项["正文"]))
    总 += 字
    print(f"  {项['日期']}  {项['分类']:12} {字:5}字  {项['标题']}")
print(f"\n共 {总} 字")
