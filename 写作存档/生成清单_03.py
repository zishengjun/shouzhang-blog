# -*- coding: utf-8 -*-
"""第三批：2024-06 ~ 2024-09，Vue3 入门 + Vite 实战 + TypeScript 起步。

按写作基线：
    2024-06  还是纯前端，把 CSS/JS 收尾
    2024-07  Vue3 入门（本地 json-server 模拟数据）
    2024-08  Vite（真实用上）
    2024-09  TypeScript

篇幅随内容走。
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


# ══════════════════════════════════════════ 2024-06 收尾（纯前端）
加(
    "CSS 选择器权重算不明白，样式就老是被盖",
    "html-css",
    "2024-06-03",
    """
商品价格要红色，写了 `.价格 { color: red }` 不生效。原因是别处有个 `.详情页 .商品行 .价格 { color: #333 }` 权重更高。

## 权重怎么算

四个等级，从高到低：

| 来源 | 权重 |
|---|---|
| 行内 `style=""` | 1000 |
| id `#结算` | 100 |
| class `.商品` / 属性 `[type="text"]` / 伪类 `:hover` | 10 |
| 标签 `div` / 伪元素 `::before` | 1 |

按位相加，不进位。`.详情页 .商品行 .价格` = 10+10+10 = 30，打赢 `.价格` = 10。

## 别用 !important 硬压

```css
.价格 { color: red !important; }
```

能赢，但下一个想改这个颜色的人也得加 `!important`，最后满屏都是。

## 三种更干净的改法

**一、提权重**：把选择器写得稍微具体一点

```css
.商品行 .价格 { color: red }
```

**二、用 :where() 降对方的权重**

```css
:where(.详情页 .商品行) .价格 { color: #333 }
```

`:where()` 里面整段的权重算 0，只算外面的 `.价格` = 10。这样后来的人容易覆盖。

**三、分层（@layer）**

```css
@layer 基础, 组件, 工具;

@layer 基础 {
  .价格 { color: #333 }
}

@layer 组件 {
  .价格 { color: red }   /* 后声明的层赢，不用比权重 */
}
```

层的顺序决定一切，层内再比权重。适合有一定规模的项目。

## 我现在的规则

1. 不写超过三层的选择器
2. 需要覆盖时首选「加一层父级」，不用 `!important`
3. 确实要覆盖第三方样式才用 `!important`，并且写在注释里说明原因
""",
    标签=["CSS", "选择器"],
)

加(
    "定位：absolute 是相对谁定位的",
    "html-css",
    "2024-06-06",
    """
`.角标` 写了 `position: absolute; top: 0; right: 0`，结果跑到页面右上角去了，不是商品卡片的右上角。

## 规则

`absolute` 是相对**最近的已定位祖先**定位的。已定位 = `position` 不是 `static`（也就是 relative / absolute / fixed / sticky）。

商品卡片没写 `position`，所以一路往上找，找到了浏览器视口。

```css
.商品卡片 {
  position: relative;   /* 给子元素当参照物 */
}

.角标 {
  position: absolute;
  top: 0;
  right: 0;
}
```

**`position: relative` 不加任何偏移值时，元素位置不变**，只提供一个「坐标系」。所以这是最常用的写法。

## 四个定位的区别

| 值 | 参照物 | 是否脱离文档流 |
|---|---|---|
| static | 无（默认） | 否 |
| relative | 自己原来的位置 | 否（原位置保留） |
| absolute | 最近的已定位祖先 | 是 |
| fixed | 视口 | 是 |
| sticky | 滚动到阈值后变 fixed | 否 |

## fixed 的一个坑

`fixed` 相对视口定位。但如果祖先元素有 `transform`、`filter`、`perspective`，`fixed` 会变成相对那个祖先定位。

```css
.modal {
  transform: translateX(-50%);   /* 为了居中 */
}
.modal .关闭按钮 {
  position: fixed;   /* 以为相对视口，其实相对 .modal */
}
```

这个坑很隐蔽，查半天查不到。修法是把 `transform` 挪到别的元素上，或者干脆不用 `fixed`。

## sticky 的前提

```css
.商品筛选栏 {
  position: sticky;
  top: 0;
}
```

要生效，必须：

1. 指定 `top` / `bottom` / `left` / `right` 之一
2. 祖先链上不能有 `overflow: hidden` / `auto` / `scroll`

第 2 条最容易翻车。外层某个容器为了裁剪圆角写了 `overflow: hidden`，`sticky` 就失效了。
""",
    标签=["CSS", "定位"],
)

加(
    "盒模型：box-sizing 改了之后省一堆计算",
    "html-css",
    "2024-06-10",
    """
```css
.商品卡 {
  width: 200px;
  padding: 16px;
  border: 1px solid #ddd;
}
```

实际宽度是 `200 + 16*2 + 1*2 = 234px`，不是 200。这是默认的 `box-sizing: content-box` —— `width` 只管内容区。

## 改成 border-box

```css
*, *::before, *::after {
  box-sizing: border-box;
}
```

以后 `width: 200px` 就是 200 含 padding 和 border。做栅格、算百分比时不用再减。

这一条我放在所有 CSS 文件的最开头，所有项目都这么写。

## 百分比宽度的坑

```css
.商品列表 {
  display: flex;
  gap: 12px;
}
.商品卡 {
  width: 33.33%;   /* 再加 gap 就溢出了 */
}
```

三个 33.33% 加两个 12px，超过 100%。

用 `flex: 1` 或者 `calc`：

```css
.商品卡 { flex: 1 1 0; min-width: 0; }
/* 或者 */
.商品卡 { width: calc((100% - 24px) / 3); }
```

`flex: 1` 更省事，它会自动把 gap 算进去。

## margin 折叠

```css
.商品标题 { margin-bottom: 12px; }
.商品描述 { margin-top: 16px; }
```

两段之间不是 28px，是 16px —— 取大的那个。这叫外边距折叠，只发生在**垂直方向**、**块级元素**之间。

不想折叠：

- 用 `padding` 代替 `margin`
- 或者父元素加 `display: flow-root`（比 `overflow: hidden` 干净，不裁剪内容）
""",
    标签=["CSS", "盒模型"],
)

加(
    "数组方法：map、filter、reduce 用顺手之后",
    "javascript",
    "2024-06-14",
    """
购物车的数据处理基本就靠这三个方法。

## map：一对一转换

```js
const 商品们 = [
  { 名字: '牛奶', 价格: 6, 数量: 2 },
  { 名字: '面包', 价格: 8, 数量: 1 }
]

// 取出名字列表
const 名字们 = 商品们.map(项 => 项.名字)
// ['牛奶', '面包']

// 算出每件的小计
const 带小计 = 商品们.map(项 => ({
  ...项,
  小计: 项.价格 * 项.数量
}))
```

`map` 返回新数组，长度不变。

## filter：筛选

```js
const 贵一点的 = 商品们.filter(项 => 项.价格 > 6)
// [{ 名字: '面包', 价格: 8, 数量: 1 }]
```

不加条件就是筛选「真值」，可以配合：

```js
const 有优惠的 = 商品们.filter(项 => 项.打折)
```

## reduce：归并成一个值

求和：

```js
const 合计 = 商品们.reduce((和, 项) => 和 + 项.价格 * 项.数量, 0)
// 6*2 + 8*1 = 20
```

第二个参数 `0` 是初始值。**这个参数不写的问题**：

```js
const 合计 = 商品们.reduce((和, 项) => 和 + 项.价格 * 项.数量)
```

不写初始值时，第一次迭代的 `和` 是数组第一个元素（一个对象），`对象 + 数字` 得到字符串 `"[object Object]16"`。

空数组 reduce 不写初始值还会直接抛 `TypeError: Reduce of empty array with no initial value`。

**一律写初始值。**

## 按分类汇总

```js
const 按分类 = 商品们.reduce((结果, 项) => {
  if (!结果[项.分类]) 结果[项.分类] = []
  结果[项.分类].push(项)
  return 结果
}, {})
```

或者用 `Object.groupBy`（ES2024，Node 21+ / 现代浏览器）：

```js
const 按分类 = Object.groupBy(商品们, 项 => 项.分类)
```

## 链式

```js
const 有货的合计 = 商品们
  .filter(项 => 项.库存 > 0)
  .map(项 => 项.价格 * 项.数量)
  .reduce((和, 小计) => 和 + 小计, 0)
```

## 别用的场景

```js
// 想改变原数组，用 forEach 更清楚
商品们.forEach(项 => { 项.选中 = false })

// 想找第一个，用 find
const 那件 = 商品们.find(项 => 项.名字 === '牛奶')

// 想判断有没有，用 some
const 有没货的 = 商品们.some(项 => 项.库存 === 0)

// 想判断是不是都满足，用 every
const 都上架 = 商品们.every(项 => 项.上架)
```

`map` 只用来转换，不要在里面做副作用（比如 push 到另一个数组），那样不如直接 `forEach`。
""",
    标签=["数组", "JavaScript"],
)

加(
    "JSON 的坑：undefined、Date、循环引用",
    "javascript",
    "2024-06-18",
    """
## undefined 会被丢掉

```js
JSON.stringify({ 名字: '牛奶', 库存: undefined, 数量: null })
// '{"名字":"牛奶","数量":null}'
```

`undefined` 整个键消失，`null` 保留。从对象里读一个不存在的字段再存回去，会变成没这个字段。

## Date 变成字符串

```js
const 数据 = { 下单时间: new Date('2024-06-18 10:00') }
JSON.stringify(数据)
// '{"下单时间":"2024-06-18T02:00:00.000Z"}'
```

注意变成了 UTC 时间（多 8 小时的差）。反序列化后要自己转回 Date：

```js
const 解析后 = JSON.parse(字符串, (键, 值) => {
  if (键.endsWith('时间')) return new Date(值)
  return 值
})
```

`JSON.parse` 的第二个参数 `reviver` 能按 key 处理。

## NaN 和 Infinity 变 null

```js
JSON.stringify({ 折扣: NaN })   // '{"折扣":null}'
JSON.stringify({ 数量: Infinity })   // '{"数量":null}'
```

价格计算出错得到 `NaN`，存进去变 `null`，读回来是 `null` 不是 `NaN`。判断要跟着改。

## 循环引用直接抛错

```js
const 商品 = { 名字: '牛奶' }
商品.自己 = 商品
JSON.stringify(商品)
// TypeError: Converting circular structure to JSON
```

## 函数、Symbol 也会被丢掉

```js
JSON.stringify({ 名字: '牛奶', 打个折() {} })
// '{"名字":"牛奶"}'
```

## 深拷贝用 JSON 的代价

```js
const 副本 = JSON.parse(JSON.stringify(原))
```

会丢：`undefined`、函数、`Date`（变字符串）、`NaN`（变 null）、`Map`、`Set`、正则。

要用深拷贝用 `structuredClone`：

```js
const 副本 = structuredClone(原)
```

它支持 Date、Map、Set、ArrayBuffer、TypedArray，不支持函数和 DOM 节点。
""",
    标签=["JSON", "序列化"],
)

# ══════════════════════════════════════════ 2024-07 Vue3 入门
加(
    "Vue3 的组合式 API 和选项式 API 到底差在哪",
    "vue3",
    "2024-07-02",
    """
同一个购物车，两种写法。

## 选项式（Vue2 风格）

```js
export default {
  data() {
    return {
      商品们: [],
      搜索关键词: ''
    }
  },
  computed: {
    筛选后() {
      return this.商品们.filter(项 => 项.名字.includes(this.搜索关键词))
    },
    合计() {
      return this.筛选后.reduce((和, 项) => 和 + 项.价格 * 项.数量, 0)
    }
  },
  methods: {
    async 加载() {
      const 回 = await fetch('商品列表.json')
      this.商品们 = await 回.json()
    }
  },
  mounted() {
    this.加载()
  }
}
```

## 组合式

```js
import { ref, computed, onMounted } from 'vue'

const 商品们 = ref([])
const 搜索关键词 = ref('')

const 筛选后 = computed(() =>
  商品们.value.filter(项 => 项.名字.includes(搜索关键词.value))
)

const 合计 = computed(() =>
  筛选后.value.reduce((和, 项) => 和 + 项.价格 * 项.数量, 0)
)

async function 加载() {
  const 回 = await fetch('商品列表.json')
  商品们.value = await 回.json()
}

onMounted(加载)
```

## 实际的差别

**一、代码可以按功能分组**

选项式里，一个功能的 `data`、`computed`、`methods`、`mounted` 分散在四个区块。组件一大就要跳来跳去。

组合式里所有相关的东西写在一起：

```js
// ── 商品列表
const 商品们 = ref([])
async function 加载商品() { /* ... */ }

// ── 搜索
const 搜索关键词 = ref('')
const 筛选后 = computed(() => /* ... */)

// ── 结算
const 合计 = computed(() => /* ... */)
```

**二、逻辑能抽出去复用**

```js
// use购物车.js
import { ref, computed } from 'vue'

export function use购物车() {
  const 商品们 = ref([])
  const 合计 = computed(() => 商品们.value.reduce((和, 项) => 和 + 项.价格 * 项.数量, 0))
  function 加入(商品) { 商品们.value.push(商品) }
  return { 商品们, 合计, 加入 }
}
```

```js
// 组件里
import { use购物车 } from './use购物车'

const { 商品们, 合计, 加入 } = use购物车()
```

这是选项式做不到的 —— 逻辑和组件实例绑死了，没法抽出来单独用。

**三、`this` 没了**

不用 `this`，也就没有 `this` 指向搞错的问题。代价是要写 `.value`。

## `.value` 烦不烦

```js
const 件数 = ref(0)
件数.value++          // 模板外必须写 .value
```

模板里自动解包：

```html
<span>{{ 件数 }}</span>
```

但注意：**模板里嵌套在对象/数组里的 ref 不解包**：

```js
const 状态 = { 件数: ref(0) }
```

```html
{{ 状态.件数 }}       <!-- 显示 [object Object] -->
{{ 状态.件数.value }} <!-- 才对 -->
```

`schema` 顶层返回的 ref 才自动解包。

## 什么时候用 reactive

```js
const 状态 = reactive({
  商品们: [],
  搜索关键词: ''
})

状态.商品们 = 数据     // 不用 .value
```

`reactive` 不用 `.value`，看着舒服。但有两个限制：

1. **整个对象替换会丢响应性**

```js
let 状态 = reactive({ 商品们: [] })
状态 = { 商品们: [1, 2] }   // 响应性没了
```

2. **解构出来会丢响应性**

```js
const { 商品们 } = 状态     // 商品们 只是个普通数组
```

要用 `toRefs`：

```js
const { 商品们 } = toRefs(状态)
```

## 我现在的选择

主状态用 `ref`，因为不会踩替换和解构的坑。

一组相关的、不会整体替换的表单数据用 `reactive`：

```js
const 地址表单 = reactive({
  收货人: '',
  手机号: '',
  详细地址: ''
})
```

表单字段多的时候 `reactive` 写起来清爽很多，而且表单不会整体替换。
""",
    标签=["Vue3", "组合式API"],
)

加(
    "ref 和 reactive 的响应式原理",
    "vue3",
    "2024-07-05",
    """
Vue3 用 `Proxy` 做响应式，Vue2 用的是 `Object.defineProperty`。这个差别解释了为什么 Vue3 不用 `$set`。

## Vue2 的问题

`Object.defineProperty` 只能拦截「已存在的属性」的读写。所以：

```js
// Vue2 里不会触发更新
this.商品们[3] = 新商品        // 数组索引
this.对象.新字段 = 值          // 新增字段
this.商品们.length = 0         // 改长度
```

要 `this.$set(this.商品们, 3, 新商品)`。数组的 `push`/`splice` 能被拦截，是因为 Vue2 把那七个方法重写了。

## Vue3 的 Proxy

`Proxy` 包住整个对象，任何操作都能拦截：

```js
const 目标 = { 商品们: [] }

const 代理 = new Proxy(目标, {
  get(对象, 键) {
    console.log('读', 键)
    return 对象[键]
  },
  set(对象, 键, 值) {
    console.log('写', 键, '=', 值)
    对象[键] = 值
    return true
  },
  deleteProperty(对象, 键) {
    console.log('删', 键)
    delete 对象[键]
    return true
  }
})

代理.商品们.push({ 名字: '牛奶' })   // 能捕获
代理.新字段 = 1                      // 能捕获
delete 代理.商品们                    // 能捕获
```

所以 Vue3 里直接赋值、加新字段、删属性都能触发更新，不需要 `$set`。

## 但仍有三个不响应的情况

### 一、解构

```js
const 状态 = reactive({ 商品们: [] })
const { 商品们 } = 状态      // 拿到的不是代理，是原始数组
商品们.push(新商品)          // 界面不变
```

用 `toRefs`：

```js
const { 商品们 } = toRefs(状态)
商品们.value.push(新商品)    // 生效
```

### 二、整个替换 reactive 对象

```js
let 状态 = reactive({ 商品们: [] })
状态 = { 商品们: 新数据 }    // 变量指向了新对象，不再是被代理的那个
```

用 `ref` 就没这个问题：

```js
const 状态 = ref({ 商品们: [] })
状态.value = { 商品们: 新数据 }   // 生效
```

### 三、给 ref 加属性

```js
const 商品 = ref({ 名字: '牛奶' })
商品.库存 = 100      // 错，少了 .value
商品.value.库存 = 100   // 对
```

## 性能上的一点

`reactive` 是**深度代理** —— 嵌套的对象也会被代理。大对象（比如一万条商品数据）会有开销。

不需要响应式的数据用 `shallowRef`：

```js
import { shallowRef } from 'vue'

const 全部商品 = shallowRef([])
全部商品.value = await 加载()   // 整体替换能响应
全部商品.value[0].价格 = 99     // 深层改动不响应
```

商品列表只在加载时整体替换，不需要深层响应，用 `shallowRef` 省开销。

## 为什么不需要 Vue2 的 $set

一句话：Proxy 能拦截「新增属性」和「数组索引赋值」，defineProperty 不能。

## 一个调试技巧

```js
import { isRef, isReactive, toRaw } from 'vue'

isRef(某变量)        // 是不是 ref
isReactive(某变量)   // 是不是 reactive 代理
toRaw(代理)          // 拿到原始对象
```

`toRaw` 很有用 —— 把响应式对象传给第三方库（比如图表库）时，传原始对象更安全。
""",
    标签=["Vue3", "响应式", "Proxy"],
)

加(
    "v-model 到底是什么语法糖",
    "vue3",
    "2024-07-08",
    """
```html
<input v-model="搜索关键词">
```

等价于：

```html
<input
  :value="搜索关键词"
  @input="搜索关键词 = $event.target.value"
>
```

## 在不同元素上的行为不同

| 元素 | 绑定 | 监听 |
|---|---|---|
| `input[type=text]` / `textarea` | `value` | `input` |
| `input[type=checkbox]` | `checked` | `change` |
| `input[type=radio]` | `checked` | `change` |
| `select` | `value` | `change` |

## 修饰符

```html
<!-- 输入后自动转数字 -->
<input type="number" v-model.number="数量">

<!-- 自动去掉首尾空格 -->
<input v-model.trim="搜索关键词">

<!-- 只在 change 时更新（失焦或回车），不逐字更新 -->
<input v-model.lazy="搜索关键词">
```

`.number` 在数量输入上必用 —— 不写的话拿到的是字符串 `"2"`，`"2" * 价格` 能算但 `"2" + 1` 会变 `"21"`。

## 组件上的 v-model

```html
<!-- 父组件 -->
<数量选择 v-model="件数" />
```

子组件：

```js
defineProps({ modelValue: { type: Number, default: 1 } })
const emit = defineEmits(['update:modelValue'])
```

```html
<!-- 数量选择.vue -->
<input
  type="number"
  :value="modelValue"
  @input="emit('update:modelValue', Number($event.target.value))"
>
```

**约定是 `modelValue` + `update:modelValue`**。Vue2 是 `value` + `input`，Vue3 改了，是 `v-model` 支持多个参数才这么设计的。

## 多个 v-model

```html
<地址表单 v-model:收货人="地址.收货人" v-model:手机号="地址.手机号" />
```

```js
defineProps({ 收货人: String, 手机号: String })
const emit = defineEmits(['update:收货人', 'update:手机号'])
```

不过字段一多，不如直接传 reactive 对象：

```html
<地址表单 v-model="地址对象" />
```

## 一个坑：v-model 和 computed 组合

```js
const 数量修正后 = computed({
  get: () => 件数.value,
  set: (新值) => {
    // 限制 1 到 99
    件数.value = Math.max(1, Math.min(99, Number(新值) || 1))
  }
})
```

```html
<input type="number" v-model="数量修正后">
```

`computed` 有 `get` 和 `set` 时就能当 `v-model` 用。这是做输入校验最顺的方式 —— 不用额外写 watch。
""",
    标签=["Vue3", "v-model"],
)

加(
    "v-for 的 key 为什么不能写索引",
    "vue3",
    "2024-07-12",
    """
```html
<li v-for="(项, 索引) in 商品们" :key="索引">
  <input type="checkbox"> {{ 项.名字 }}
</li>
```

看着能用。删除第一项之后就出问题了：选中状态错位。

## 原因

Vue 用 `key` 判断「这个元素是不是同一个」。用索引当 key，删除第一项后：

| 原索引 | 原数据 | 删除后索引 | 新数据 |
|---|---|---|---|
| 0 | 牛奶 | 0 | 面包 |
| 1 | 面包 | 1 | 饼干 |
| 2 | 饼干 | — | — |

「索引 0」的元素还是原来那个 DOM，Vue 不会重建它，只更新文本。它身上绑的 `checked` 状态还留着。

## 正确做法

```html
<li v-for="项 in 商品们" :key="项.id">
  <input type="checkbox"> {{ 项.名字 }}
</li>
```

用数据的唯一 id。没有 id 的话，至少用唯一且稳定的字段：

```html
<li v-for="商品 in 商品们" :key="`${商品.编码}-${商品.规格}`">
```

## 什么时候索引勉强能用

- 列表**只渲染不交互**（纯展示）
- 列表**不会增删**，只会整体替换

但这两条太脆弱。养成习惯：**一律用 id**。

## 另一个坑：key 重复

```html
<li v-for="(项, i) in 商品们" :key="项.名字">
```

如果有两个商品同名，key 重复，Vue 会报：

```
Duplicate keys found during update
```

并且渲染结果可能诡异。

## 用 index 当 key 时 React 也是一样

这个问题跟框架无关，是「用位置当身份」的通病。React 的 `key` 同样的规则。
""",
    标签=["Vue3", "v-for", "key"],
)

加(
    "computed 和 watch 该选哪个",
    "vue3",
    "2024-07-16",
    """
## computed：派生值

由别的状态算出来的值，用 `computed`。

```js
const 商品们 = ref([])
const 搜索关键词 = ref('')

const 筛选后 = computed(() =>
  商品们.value.filter(项 => 项.名字.includes(搜索关键词.value))
)

const 合计 = computed(() =>
  筛选后.value.reduce((和, 项) => 和 + 项.价格 * 项.数量, 0)
)
```

特征：

- 有返回值
- 依赖变化时自动重算
- **有缓存** —— 依赖不变就不重算
- 不应该有副作用（不要在里面对外赋值、发请求）

`computed` 的缓存很关键。模板里 `{{ 合计 }}` 出现五次，也只算一次。

## watch：响应变化做副作用

```js
watch(搜索关键词, (新值, 旧值) => {
  console.log(`从「${旧值}」变成「${新值}」`)
  打点上报(新值)
})
```

典型用途：

- 发请求
- 写 localStorage
- 打点上报
- 手动操作 DOM（比如图表重绘）

## watch 的三种源

```js
// 1. ref
watch(搜索关键词, (新值) => { /* ... */ })

// 2. getter 函数
watch(() => 商品们.value.length, (长度) => {
  if (长度 === 0) 显示空状态()
})

// 3. 多个源
watch([搜索关键词, 当前页], ([新关键词, 新页]) => {
  加载商品(新关键词, 新页)
})
```

## 深监听

```js
watch(地址表单, (新值) => { /* ... */ }, { deep: true })
```

`reactive` 对象默认就是深监听。`ref` 包着对象时要显式 `deep: true`。

注意深监听大对象有性能开销，能不深就不深：

```js
// 只关心某一个字段
watch(() => 地址表单.手机号, (手机号) => 校验(手机号))
```

## 立即执行

```js
watch(当前页, 加载这一页, { immediate: true })
```

不然初始值不会触发。列表页切页码时必用，否则第一页要等用户点了才加载。

## watchEffect

不用指定源，自动收集依赖：

```js
watchEffect(() => {
  // 用了哪些响应式数据，就监听哪些
  document.title = `${搜索关键词.value} - 商品搜索`
})
```

方便，但依赖关系不明显。我倾向用 `watch` 显式写出源 —— 三个月后看代码能一眼知道在监听什么。

## 什么时候用哪个

| 场景 | 用什么 |
|---|---|
| 由状态算出另一个值 | computed |
| 状态变了要发请求 | watch |
| 状态变了要存本地 | watch |
| 状态变了要操作 DOM | watch |
| 由 A 算出 B，再渲染 B | computed |

## 一个常见的错

```js
// 想算出合计
watch(商品们, () => {
  合计.value = 商品们.value.reduce((和, 项) => 和 + 项.价格 * 项.数量, 0)
}, { immediate: true })
```

用 `watch` 手动同步一个派生值，应该用 `computed`：

```js
const 合计 = computed(() =>
  商品们.value.reduce((和, 项) => 和 + 项.价格 * 项.数量, 0)
)
```

`computed` 更短、有缓存、不用 `immediate`。
""",
    标签=["Vue3", "computed", "watch"],
)

加(
    "组件通信：props 往下，emit 往上",
    "vue3",
    "2024-07-20",
    """
## 父传子：props

```js
// 商品卡.vue
defineProps({
  商品: {
    type: Object,
    required: true
  },
  显示库存: {
    type: Boolean,
    default: false
  }
})
```

```html
<!-- 商品列表.vue -->
<商品卡
  v-for="项 in 商品们"
  :key="项.id"
  :商品="项"
  :显示库存="true"
/>
```

## 子传父：emit

```js
// 商品卡.vue
const emit = defineEmits(['加入购物车'])

function 点加入() {
  emit('加入购物车', 商品)
}
```

```html
<!-- 商品列表.vue -->
<商品卡 @加入购物车="加到购物车" />
```

```js
function 加到购物车(商品) {
  购物车.value.push(商品)
}
```

## props 不能改

```js
const props = defineProps({ 商品: Object })
props.商品.数量 = 3     // 报错（开发模式有警告）
```

单向数据流：数据从父往下流，改动要通过事件回上去。

确实需要一个本地可改的值时，用 `computed` 或者拷贝一份：

```js
const 本地数量 = ref(props.商品.数量)

function 改数量(新值) {
  本地数量.value = 新值
  emit('改数量', 新值)
}
```

## provide / inject：跨层传

祖孙好几层，中间层只是转发 props 很麻烦。

```js
// 祖组件
import { provide, ref } from 'vue'
const 购物车 = ref([])
provide('购物车', 购物车)
```

```js
// 任意后代
import { inject } from 'vue'
const 购物车 = inject('购物车', ref([]))   // 第二个参数是默认值
```

**注意**：注入进来的如果是 `reactive` 对象，解构会丢响应性。用 `ref` 更安全。

## 什么时候用什么

| 关系 | 用什么 |
|---|---|
| 父子 | props / emit |
| 兄弟 | 提到共同的父级，或者用状态管理 |
| 跨多层 | provide / inject |
| 全局共享（购物车、用户） | Pinia |

`provide` / `inject` 适合「主题、当前用户、配置」这类不变的东西。频繁变的数据用 Pinia 更清晰 —— `inject` 的依赖关系不容易追踪。

## 一个坑：props 解构会丢响应性

```js
const props = defineProps({ 商品: Object })
const { 商品 } = props          // 丢响应性
商品.价格 = 99                  // 不会更新界面
```

Vue 3.5 之后 `defineProps` 的解构是响应式的了，但老版本不行。稳妥的写法：

```js
import { toRefs } from 'vue'
const { 商品 } = toRefs(props)
```

或者直接用 `props.商品`。
""",
    标签=["Vue3", "props", "emit"],
)

加(
    "Pinia 和 Vuex 的区别，以及为什么不用 Vuex 了",
    "vue3",
    "2024-07-24",
    """
## Vuex 的写法

```js
const store = createStore({
  state: {
    商品们: [],
    购物车: []
  },
  getters: {
    合计: (state) => state.购物车.reduce((和, 项) => 和 + 项.价格 * 项.数量, 0)
  },
  mutations: {
    加入购物车(state, 商品) {
      state.购物车.push(商品)
    }
  },
  actions: {
    async 加载商品({ commit }) {
      const 回 = await fetch('商品列表.json')
      commit('设置商品', await 回.json())
    }
  }
})
```

用的时候：

```js
store.commit('加入购物车', 商品)         // 同步改
await store.dispatch('加载商品')         // 异步
```

## 问题

1. **mutations 和 actions 的区别很别扭** —— 同步必须走 mutation，异步走 action 再 commit
2. **TypeScript 支持差** —— 要写一堆类型声明
3. **模块嵌套时命名容易撞**

## Pinia

```js
// 购物车.js
import { defineStore } from 'pinia'
import { ref, computed } from 'vue'

export const use购物车 = defineStore('购物车', () => {
  const 商品们 = ref([])
  const 优惠券 = ref(null)

  const 合计 = computed(() =>
    商品们.value.reduce((和, 项) => 和 + 项.价格 * 项.数量, 0)
  )

  const 实付 = computed(() => {
    let 价 = 合计.value
    if (优惠券.value?.满减) 价 -= 优惠券.value.满减
    return Math.max(0, 价)
  })

  function 加入(商品) {
    商品们.value.push(商品)
  }

  async function 应用优惠券(码) {
    const 回 = await fetch(`优惠券-${码}.json`)
    优惠券.value = await 回.json()
  }

  return { 商品们, 优惠券, 合计, 实付, 加入, 应用优惠券 }
})
```

用起来：

```js
import { use购物车 } from './stores/购物车'

const 车 = use购物车()
车.加入({ 名字: '牛奶', 价格: 6, 数量: 2 })
车.合计        // 12
await 车.应用优惠券('满50减10')
```

## 差别

| | Vuex | Pinia |
|---|---|---|
| 概念 | state / getters / mutations / actions | state / getters / actions |
| 改状态 | 必须 commit mutation | 直接改 |
| TS 支持 | 差 | 好 |
| 模块 | 嵌套 modules | 平铺多个 store |
| 写法 | 一个对象 | 组合式函数（和组件一样） |

**最大的改善是「不需要 mutation」**。同步异步都在 action 里，改状态直接赋值。

## Pinia 的几个细节

### 解构要 storeToRefs

```js
import { storeToRefs } from 'pinia'
const 车 = use购物车()
const { 商品们, 合计 } = storeToRefs(车)   // 保持响应性
const { 加入 } = 车                        // 方法可以直接解构
```

直接 `const { 商品们 } = 车` 会丢响应性。

### 改状态可以，但别乱来

```js
车.商品们.push(新商品)     // 能用
车.$patch({ 商品们: [] })  // 批量改
车.$reset()                // 回到初始值
```

### store 里能用别的 store

```js
export const use结算 = defineStore('结算', () => {
  const 车 = use购物车()
  const 应付 = computed(() => 车.实付 + 运费.value)
  return { 应付 }
})
```

组合式写法下很自然。

## 我为什么用组合式写法

`defineStore('id', () => {...})` 这种写法，和组件里的组合式 API 一模一样。不用再学一套 state/getters/actions 的心智模型。

代价是每个要暴露的东西都得在最后 `return` 里列出来 —— 少写一个就访问不到，而且报错是 `undefined`，不太明显。

选项式写法（`defineStore('id', { state, getters, actions })`）不用 return，但没法在 store 里用其他 composable。

我选组合式，因为想在 store 里复用 `use防抖` 这类函数。
""",
    标签=["Pinia", "Vue3", "状态管理"],
)

# ══════════════════════════════════════════ 2024-08 Vite 实战
加(
    "Vite 新建项目到跑起来",
    "构建工具",
    "2024-08-02",
    """
## 创建

```bash
npm create vite@latest 超市购物 -- --template vue
cd 超市购物
npm install
npm run dev
```

模板选项：`vue`、`vue-ts`、`react`、`react-ts`、`vanilla` 等。

## 目录结构

```
超市购物/
├─ index.html          # 入口，被 Vite 直接当模板用
├─ vite.config.js
├─ package.json
├─ public/             # 不处理的静态文件，原样拷到 dist
└─ src/
   ├─ main.js
   ├─ App.vue
   ├─ components/
   └─ assets/          # 会处理的资源（图片、css）
```

**`index.html` 在项目根目录，不在 `public` 里** —— 这点和 Vue CLI 不同。Vite 把 `index.html` 当入口，里面的 `<script type="module" src="/src/main.js">` 就是起点。

## vite.config.js

```js
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { fileURLToPath, URL } from 'node:url'

export default defineConfig({
  plugins: [vue()],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url))
    }
  },
  server: {
    port: 5173,
    proxy: {
      // 前端请求 /商品/ 时转发到后端
      '/商品': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true
      }
    }
  }
})
```

## 常用命令

```bash
npm run dev       # 开发服务器
npm run build     # 打包到 dist/
npm run preview   # 本地预览打包结果
```

`preview` 很重要 —— 打包后的东西和开发时行为不一定一样，上线前要 `preview` 看一眼。

## 环境变量

```bash
# .env.development
VITE_接口地址=http://127.0.0.1:8000

# .env.production
VITE_接口地址=https://api.超市.example.com
```

```js
const 基地址 = import.meta.env.VITE_接口地址
```

只有 `VITE_` 开头的才会注入前端。这样设计防止服务端密钥被打包进去。

## public 和 assets 的区别

| | 放哪 | 怎么引用 | 会处理吗 |
|---|---|---|---|
| public/ | 原样拷贝 | `/文件.png` | 不处理 |
| src/assets/ | 被处理 | `import 图 from './assets/图.png'` | 会加 hash、压缩 |

`public` 适合 `favicon.ico`、`robots.txt` 这类固定路径的文件。

`assets` 适合组件里用的图片 —— 加了 hash 之后能长期缓存。

## 一个小坑

```html
<!-- 错的 -->
<img src="./assets/牛奶.png">

<!-- 对的 -->
<script setup>
import 牛奶图 from '@/assets/牛奶.png'
</script>
<template>
  <img :src="牛奶图">
</template>
```

直接写相对路径，打包后路径就找不到。要么 `import`，要么放 `public`。
""",
    标签=["Vite", "项目搭建"],
)

加(
    "Vite 的代理解决跨域",
    "构建工具",
    "2024-08-08",
    """
开发时前端在 `localhost:5173`，后端在 `127.0.0.1:8000`，浏览器直接请求会跨域被拦。

```
Access to fetch at 'http://127.0.0.1:8000/商品/' from origin 'http://localhost:5173'
has been blocked by CORS policy
```

## 两种解法

**一、后端配 CORS 允许**

Django 装 `django-cors-headers`，FastAPI 装 `CORSMiddleware`。

**二、Vite 代理（开发时）**

```js
// vite.config.js
export default defineConfig({
  server: {
    proxy: {
      '/商品': { target: 'http://127.0.0.1:8000', changeOrigin: true },
      '/购物车': { target: 'http://127.0.0.1:8000', changeOrigin: true },
      '/订单': { target: 'http://127.0.0.1:8000', changeOrigin: true }
    }
  }
})
```

前端代码里直接写：

```js
fetch('/商品/')
```

Vite 服务器收到 `/商品/` 的请求，转发到 `http://127.0.0.1:8000/商品/`。对浏览器来说，请求是同源的，没有跨域问题。

## 更省的写法

接口多时可以按前缀统一代理：

```js
proxy: {
  '/接口': {
    target: 'http://127.0.0.1:8000',
    changeOrigin: true,
    rewrite: 路径 => 路径.replace(/^\/接口/, '')
  }
}
```

前端写 `/接口/商品/`，实际转发到 `http://127.0.0.1:8000/商品/`。

## 生产环境怎么办

**代理只在开发时生效**。打包后的静态文件由 Nginx 托管，跨域要靠 Nginx 配代理或者后端配 CORS。

Nginx：

```nginx
location /商品/ {
    proxy_pass http://127.0.0.1:8000;
}
```

或者干脆前后端同域部署（Nginx 同时托管静态文件和转发接口），就没有跨域问题了。

## `changeOrigin` 是什么

设成 `true` 时，把请求头的 `Host` 改成目标地址的。有些后端会根据 `Host` 做校验，不改会 403。

## 一个坑

```js
// 前端的请求封装的基地址写死了
const 基地址 = 'http://127.0.0.1:8000'
fetch(`${基地址}/商品/`)
```

这样代理就没用了，浏览器还是直接请求 8000 端口。

基地址应该是空字符串（同源），靠代理转发：

```js
const 基地址 = import.meta.env.VITE_接口地址 || ''   // 开发时是空串
fetch(`${基地址}/商品/`)
```

`.env.production` 里再填真实地址。
""",
    标签=["Vite", "跨域", "代理"],
)

加(
    "TypeScript 的 interface 和 type 该用哪个",
    "typescript",
    "2024-09-03",
    """
## 基本能力

大部分场景可以互换：

```ts
interface 商品 {
  名字: string
  价格: number
}

type 商品 = {
  名字: string
  价格: number
}
```

## type 独有的

**联合类型**

```ts
type 订单状态 = '待付款' | '待发货' | '已发货' | '已完成' | '已取消'
```

**交叉类型组合**

```ts
type 带时间 = 商品 & { 上架时间: Date }
```

**基础类型别名**

```ts
type 商品编号 = number
```

**条件类型**

```ts
type 数组元素<T> = T extends (infer U)[] ? U : never
```

## interface 独有的

**声明合并** —— 同名 interface 会自动合并：

```ts
interface 配置 {
  超时: number
}

interface 配置 {
  重试: number
}

// 相当于 { 超时: number; 重试: number }
```

这个特性用来扩展第三方库的类型：

```ts
declare module 'vue' {
  interface ComponentCustomProperties {
    $我的工具: typeof 我的工具
  }
}
```

**性能上稍微好一点** —— interface 是「懒加载」的，type 要立即计算。类型特别复杂时能感觉出来。

## 我现在的规则

1. **对象结构用 interface** —— 报错信息更清楚
2. **联合类型、工具类型用 type**
3. **要声明合并用 interface**

```ts
interface 商品 {
  id: number
  名字: string
  价格: number
  库存: number
}

type 订单状态 = '待付款' | '待发货' | '已完成'

interface 订单 {
  id: number
  状态: 订单状态
  商品列表: 商品[]
 合计: number
}
```

## 一个实际的差别：可读性

鼠标悬停时的提示：

```ts
interface A { 名字: string; 价格: number }
type B = { 名字: string; 价格: number }

const a: A = { ... }   // 提示「A」
const b: B = { ... }   // 提示「{ 名字: string; 价格: number }」
```

interface 显示名字，type 展开结构。类型复杂时，interface 的报错更好读。
""",
    标签=["TypeScript", "interface", "type"],
)

加(
    "TS 里 any、unknown、never 的区别",
    "typescript",
    "2024-09-06",
    """
## any：关掉类型检查

```ts
let 值: any = 1
值 = '文本'
值.随便什么.都行   // 不报错
```

用 `any` 就等于放弃了类型。它的「传染性」很强 —— 一个 `any` 传出去，下一个人也得 `any`。

**能不用就不用。**

## unknown：安全版的 any

```ts
let 值: unknown = 1
值 = '文本'          // 可以赋值
值.随便什么          // 报错：Object is of type 'unknown'
```

必须收窄类型才能用：

```ts
function 处理接口返回(数据: unknown) {
  if (typeof 数据 === 'string') {
    数据.toUpperCase()   // 这里 数据 是 string
  }
}
```

`unknown` 适合「来源不可信」的数据：接口返回、`JSON.parse`、`catch` 的参数。

```ts
try {
  // ...
} catch (错: unknown) {
  if (错 instanceof Error) {
    console.log(错.message)
  }
}
```

TypeScript 4.4 起 `catch` 的参数默认就是 `unknown`。

## never：不可能出现

三种情况：

```ts
// 1. 函数永远不返回
function 抛错(消息: string): never {
  throw new Error(消息)
}

// 2. 死循环
function 死循环(): never {
  while (true) {}
}

// 3. 收窄到不可能的分支
function 处理状态(状态: '待付款' | '已完成') {
  if (状态 === '待付款') return '去支付'
  if (状态 === '已完成') return '看订单'
  const 兜底: never = 状态   // 这里 状态 是 never
}
```

第三种最有用 —— 加了新的状态值忘记处理时，那个 `never` 赋值会报错：

```
Type '"已取消"' is not assignable to type 'never'
```

## 三者对比

| 类型 | 能赋值给它 | 能用它的方法 | 用在哪 |
|---|---|---|---|
| any | 任何值 | 任何方法 | 尽量不用 |
| unknown | 任何值 | 都报错，要收窄 | 外部数据 |
| never | 什么都不行 | 都不行 | 不返回的函数、穷尽检查 |

## 一个实际用法

接口返回的类型不确定：

```ts
async function 取数据(地址: string): Promise<unknown> {
  const 回 = await fetch(地址)
  return 回.json()
}

const 数据 = await 取数据('/商品/')
// 数据是 unknown，直接用会报错

// 要么断言（自己负责）
const 商品们 = 数据 as 商品[]

// 要么校验（推荐）
import { z } from 'zod'
const 商品们 = z.array(商品结构).parse(数据)
```

`as` 是「我保证它是」，错了运行时才炸。运行时校验库（zod、valibot）更安全，代价是多一个依赖。

## 别用 @ts-ignore

```ts
// @ts-ignore
某函数(错参数)      // 错误被吞掉，以后出问题也发现不了
```

真要压制，用 `@ts-expect-error` —— 如果那行其实没错误，它本身会报错提醒你删掉。
""",
    标签=["TypeScript", "类型"],
)

输出 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_清单_03.json")
with open(输出, "w", encoding="utf-8") as f:
    json.dump(清单, f, ensure_ascii=False, indent=2)

print(f"生成 {输出}")
总 = 0
for 项 in 清单:
    字 = len(re.sub(r"\s", "", 项["正文"]))
    总 += 字
    print(f"  {项['日期']}  {项['分类']:12} {字:5}字  {项['标题']}")
print(f"\n共 {len(清单)} 篇，{总} 字")
