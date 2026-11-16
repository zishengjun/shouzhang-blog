# -*- coding: utf-8 -*-
"""第一批（重写第二版）：2024-04-16 ~ 04-20，纯前端。

这一版固定两件事（用户明确要求的）：
  1. 例子一律用虚构的「超市购物 APP」，不用这个博客
  2. 口吻是技术笔记：陈述事实 + 原因 + 代码，不编造心情和经过

代码环境（2024 年 4 月）：纯前端，本地 JSON 文件，没有后端。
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


加(
    "XHR 要写六遍 onloadend，换成 fetch",
    "javascript",
    "2024-04-16",
    """
XHR 的老流程：new 对象、open、监听 loadend、send。四步写一次没问题，一个列表页要请求六个文件，就是六份重复。

## 差别

fetch 返回 Promise。

```js
// XHR
const xhr = new XMLHttpRequest()
xhr.open('GET', '商品列表.json')
xhr.addEventListener('loadend', () => {
  console.log(JSON.parse(xhr.response))
})
xhr.send()

// fetch
fetch('商品列表.json')
  .then(r => r.json())
  .then(数据 => console.log(数据))
```

Promise 能 `await`，这是主要的区别：

```js
async function 拿商品() {
  const 回 = await fetch('商品列表.json')
  return 回.json()
}
```

## 坑一：404 不会走 catch

```js
// 捕不到
try {
  const 回 = await fetch('不存在的文件.json')
  const 数据 = await 回.json()
} catch (e) {
  // 走不到
}
```

fetch 只在网络层失败时 reject。服务器返回 404、500 时它正常 resolve，只是 `回.ok` 是 `false`。

要自己判断：

```js
const 回 = await fetch('商品列表.json')
if (!回.ok) {
  throw new Error(`HTTP ${回.status}`)
}
const 数据 = await 回.json()
```

设计上是分层的：fetch 只保证「请求发出去了、响应收到了」，业务状态码交给调用方。用的时候必须记住这条。

## 坑二：默认不带 cookie

```js
fetch('/接口/购物车', {
  credentials: 'same-origin'
})
```

同源写 `'same-origin'`，跨域写 `'include'`。不加的话后端拿不到 session。

## 封装

每个页面都手写 fetch 会漏东西，包一层：

```js
async function 请求(地址, 选项 = {}) {
  const 回 = await fetch(地址, {
    credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json', ...(选项.headers || {}) },
    ...选项
  })

  if (!回.ok) {
    throw new Error(`请求失败（${回.status}）`)
  }

  if (回.status === 204) return null
  return 回.json()
}
```

`204` 没有响应体，直接 `.json()` 会抛错，单独处理。

封装里统一管两件事：带 cookie、解析错误。这两件散在每处早晚会漏一个。

## 什么时候还得用 XHR

上传进度。

```js
const xhr = new XMLHttpRequest()
xhr.upload.addEventListener('progress', e => {
  if (e.lengthComputable) {
    console.log(`${(e.loaded / e.total * 100).toFixed(1)}%`)
  }
})
xhr.open('POST', '上传地址')
xhr.send(表单数据)
```

fetch 能传文件，但读不到上传进度。要做进度条只能用 XHR。

下载进度 fetch 也支持，读 `response.body` 的 stream，写法比 XHR 复杂，浏览器支持也不如它。

## 小结

新代码用 fetch，包一层处理 cookie 和错误；上传进度用 XHR。一个页面里别混着用。
""",
    标签=["XHR", "fetch", "异步"],
)

加(
    "async 写成串行，页面多等 470ms",
    "javascript",
    "2024-04-18",
    """
`async/await` 好读，但一行一个 `await` 就是串行执行。

## 问题

购物车页要加载三样：商品详情、库存、优惠券。三份数据互不依赖。

```js
async function 加载购物车() {
  const 商品 = await 拿JSON('购物车商品.json')
  const 库存 = await 拿JSON('库存.json')
  const 优惠券 = await 拿JSON('可用优惠券.json')
  return { 商品, 库存, 优惠券 }
}
```

三个请求按顺序发，第一个回来才发第二个。本地文件看不出差别，加了模拟延迟就明显：

```
商品   320ms
库存   180ms
优惠券 150ms
────────────
合计   650ms
```

其中 470ms 本来可以重叠。

## 并行

```js
async function 加载购物车() {
  const [商品, 库存, 优惠券] = await Promise.all([
    拿JSON('购物车商品.json'),
    拿JSON('库存.json'),
    拿JSON('可用优惠券.json')
  ])
  return { 商品, 库存, 优惠券 }
}
```

耗时变成 320ms，最慢的那个。

## Promise.all 一个失败全失败

优惠券接口挂了不该让整个购物车空白，单个兜底：

```js
const [商品, 库存, 优惠券] = await Promise.all([
  拿JSON('购物车商品.json'),
  拿JSON('库存.json'),
  拿JSON('可用优惠券.json').catch(() => [])
])
```

要让每个请求成败独立可控，用 `allSettled`：

```js
const 结果们 = await Promise.allSettled([
  拿JSON('购物车商品.json'),
  拿JSON('库存.json'),
  拿JSON('可用优惠券.json')
])

结果们.forEach((r, i) => {
  if (r.status === 'fulfilled') console.log(`第 ${i} 个成功`, r.value)
  else console.warn(`第 ${i} 个失败`, r.reason)
})
```

`allSettled` 不 reject，永远等全部结束。

## 哪些必须串行

有依赖关系时必须串。

```js
// 先拿订单，才知道要查哪个商品的物流
const 订单 = await 拿JSON('订单.json')
const 物流 = await 拿JSON(`物流-${订单.商品id}.json`)
```

判断标准：后面的请求要不要用前面的结果。要用就必须串。

## 循环里的 await

```js
// 慢
for (const 项 of 购物车项们) {
  await 拿JSON(`商品-${项.id}.json`)
}
```

20 件商品就是 20 次往返。

```js
// 快
await Promise.all(购物车项们.map(项 => 拿JSON(`商品-${项.id}.json`)))
```

但并发不能无限。HTTP/1.1 下同一域名最多 6 个并发，超出的排队。数量大要分批：

```js
async function 分批请求(项们, 每批 = 6) {
  const 结果 = []
  for (let i = 0; i < 项们.length; i += 每批) {
    const 批 = 项们.slice(i, i + 每批)
    结果.push(...await Promise.all(批.map(处理一项)))
  }
  return 结果
}
```

## 小结

1. 先理清依赖关系
2. 无依赖的用 `Promise.all`
3. 有依赖的串起来
4. 单个失败不该拖垮整页的，单独 `.catch()`
5. 循环里批量请求必须分批

650ms 降到 320ms。本地测试看不出体感差别，但逻辑记住了。
""",
    标签=["异步", "Promise", "性能"],
)

加(
    "then 的返回值怎么传给下一个 then",
    "javascript",
    "2024-04-20",
    """
三条规则：

1. `return` 普通值 → 下一个 `then` 拿到它
2. `return` Promise → 下一个 `then` 等它结束，拿 resolve 的值
3. 抛异常 → 跳到 `catch`

第 2 条是链式调用的核心。

```js
fetch('商品列表.json')
  .then(回 => 回.json())      // 返回 Promise，下一个 then 等它
  .then(数据 => 数据.length)   // 返回数字
  .then(数量 => console.log(数量))
```

不 return 就断开：

```js
// 错的
fetch('商品列表.json')
  .then(回 => {
    回.json()                  // 忘了 return
  })
  .then(数据 => console.log(数据))   // undefined
```

箭头函数用花括号必须写 `return`，只有单表达式能省。

## 套娃不是链式

```js
// 套娃
拿JSON('用户.json')
  .then(用户 => {
    return 拿JSON(`订单-${用户.id}.json`)
      .then(订单们 => {
        return 拿JSON('收货地址.json')
          .then(地址 => ({ 用户, 订单们, 地址 }))
      })
  })
  .then(渲染)
```

拉平：

```js
拿JSON('用户.json')
  .then(用户 => 拿JSON(`订单-${用户.id}.json`)
    .then(订单们 => ({ 用户, 订单们 })))
  .then(({ 用户, 订单们 }) => 拿JSON('收货地址.json')
    .then(地址 => ({ 用户, 订单们, 地址 })))
  .then(渲染)
```

还是绕。`async/await` 就是为这个出现的：

```js
async function 加载() {
  const 用户 = await 拿JSON('用户.json')
  const 订单们 = await 拿JSON(`订单-${用户.id}.json`)
  const 地址 = await 拿JSON('收货地址.json')
  渲染({ 用户, 订单们, 地址 })
}
```

需要串行的就串行写，顺序一眼能看出。

## catch 能恢复

`catch` 返回值，链条继续。

```js
拿JSON('用户头像.json')
  .catch(() => '默认头像.png')
  .then(地址 => 显示头像(地址))
```

文件读不到就用默认图，页面不崩。

重试也这么写：

```js
function 带重试(发起请求, 次数 = 3) {
  return 发起请求().catch(错 => {
    if (次数 <= 1) throw 错
    return 带重试(发起请求, 次数 - 1)
  })
}
```

## finally

```js
const 按钮 = document.querySelector('.提交订单')
按钮.disabled = true
拿JSON('提交结果.json')
  .then(() => 提示('成功'))
  .catch(错 => 提示(错.message))
  .finally(() => {
    按钮.disabled = false
  })
```

不写 `finally`，失败后按钮永久禁用。这个 bug 只在失败路径出现，正常测试发现不了。

## catch 之后还能 then

```js
Promise.reject(new Error('炸了'))
  .catch(错 => '兜底值')
  .then(值 => console.log(值))    // '兜底值'
```

`catch` 是 `then(null, fn)` 的语法糖，返回值继续往下传。它不是终点。

## 小结

| 写法 | 下一个 then 拿到 |
|---|---|
| `return 值` | 值 |
| `return Promise` | Promise resolve 的值 |
| 不 return | `undefined` |
| `throw 错` | 跳到 catch |
""",
    标签=["Promise", "异步"],
)

输出 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_清单_01.json")
with open(输出, "w", encoding="utf-8") as f:
    json.dump(清单, f, ensure_ascii=False, indent=2)

print(f"生成 {输出}")
for 项 in 清单:
    字 = len(re.sub(r"\s", "", 项["正文"]))
    print(f"  {项['日期']}  {项['分类']:12} {字:5}字  {项['标题']}")
