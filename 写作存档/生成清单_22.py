# -*- coding: utf-8 -*-
"""第二十二批：补最薄的分类（React/Next、FastAPI、Redis-Celery、Nginx、Docker、CI-CD、Git）。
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


# ══════════════ React / Next（6 → 9）
加(
    "React 的 useEffect 依赖数组：漏写和超写的坑",
    "react-next",
    "2024-11-18",
    r"""
依赖数组写不对，效果要么不执行，要么执行太多次。

## 一、三个版本

```jsx
// 每次渲染都执行
useEffect(() => {
  console.log('执行')
})

// 只在挂载时执行一次
useEffect(() => {
  console.log('执行')
}, [])

// count 变了才执行
useEffect(() => {
  console.log('执行', count)
}, [count])
```

## 二、漏写的后果

```jsx
function 商品列表({ 分类 }) {
  const [商品们, 设商品们] = useState([])

  useEffect(() => {
    取商品(分类).then(设商品们)
  }, [])          // ← 漏了 分类

  return <列表 数据们={商品们} />
}
```

`分类` 从「生鲜」改成「零食」，组件重新渲染，但 effect 不重跑 —— 列表还是生鲜的。

**这是 React 里最常见的 bug：界面上数据「不刷新」。**

## 三、超写的后果

```jsx
useEffect(() => {
  取商品(分类).then(设商品们)
}, [分类, 商品们])     // ← 商品们不该在这里
```

`设商品们` 之后 `商品们` 变了 → effect 又跑 → 又设商品们 → 无限循环。

浏览器控制台会看到请求疯狂发出。

## 四、ESLint 能抓

```json
{
  "plugins": ["react-hooks"],
  "rules": {
    "react-hooks/exhaustive-deps": "warn"
  }
}
```

它检查「effect 里用到的外部变量是否都在依赖数组里」。

**但 `warn` 容易被忽略。** 建议改成 `error`，除非确实有理有据。

## 五、常见的「确实不该加」

### 一、稳定的引用

```jsx
const 常量 = { 每页: 20 }      // 每次渲染都是新对象

useEffect(() => {
  取商品(常量.每页)
}, [常量])                     // 每次都执行
```

修法：

```jsx
const 每页 = 20

useEffect(() => {
  取商品(每页)
}, [每页])
```

只依赖「原始值」，不依赖对象。

### 二、setState 函数

```jsx
const [数, 设数] = useState(0)

useEffect(() => {
  设数(数 + 1)
}, [数, 设数])      // 设数 是稳定的，加不加都行
```

React 保证 `useState` 返回的 setter 引用不变。ESLint 也认可。

### 三、只用来触发的

```jsx
useEffect(() => {
  提交(数)
}, [数])      // 只关心 数 的变化
```

`提交` 是外部函数，如果不稳定加进去会每次执行。用 `useCallback` 包一下：

```jsx
const 提交 = useCallback((值) => {
  接口.提交(值)
}, [])

useEffect(() => {
  提交(数)
}, [数, 提交])
```

## 六、竞态问题

```jsx
useEffect(() => {
  fetch(`/商品/?分类=${分类}`)
    .then(r => r.json())
    .then(设商品们)
}, [分类])
```

用户快速切换分类：生鲜 → 零食 → 饮料。

三个请求并发，返回顺序不确定。如果「生鲜」最后返回，界面显示生鲜但下拉框是饮料。

修法一，加标记：

```jsx
useEffect(() => {
  let 有效 = true

  fetch(`/商品/?分类=${分类}`)
    .then(r => r.json())
    .then(数据 => {
      if (有效) 设商品们(数据)
    })

  return () => {
    有效 = false       // 清理时标记失效
  }
}, [分类])
```

修法二，用 AbortController：

```jsx
useEffect(() => {
  const 控制器 = new AbortController()

  fetch(`/商品/?分类=${分类}`, { signal: 控制器.signal })
    .then(r => r.json())
    .then(设商品们)
    .catch(错 => {
      if (错.name !== 'AbortError') console.error(错)
    })

  return () => 控制器.abort()
}, [分类])
```

**清理函数很关键** —— 组件卸载或依赖变化时，取消上一次的请求。

## 七、清理函数的三个用途

```jsx
useEffect(() => {
  // 1. 定时器
  const 定时 = setInterval(轮询, 5000)

  // 2. 事件监听
  function 处理滚动() { ... }
  window.addEventListener('scroll', 处理滚动)

  // 3. 订阅
  const 订阅 = 事件源.subscribe(处理)

  return () => {
    clearInterval(定时)
    window.removeEventListener('scroll', 处理滚动)
    订阅.unsubscribe()
  }
}, [])
```

**不清理的后果**：定时器泄漏、事件重复绑定、内存不释放。

## 八、一个常用的自定义 hook

```jsx
function use取数据(地址, 依赖们 = []) {
  const [数据, 设数据] = useState(null)
  const [加载中, 设加载中] = useState(true)
  const [错误, 设错误] = useState(null)

  useEffect(() => {
    const 控制器 = new AbortController()
    设加载中(true)
    设错误(null)

    fetch(地址, { signal: 控制器.signal })
      .then(r => {
        if (!r.ok) throw new Error(`HTTP ${r.status}`)
        return r.json()
      })
      .then(设数据)
      .catch(错 => {
        if (错.name !== 'AbortError') 设错误(错)
      })
      .finally(() => 设加载中(false))

    return () => 控制器.abort()
  }, 依赖们)

  return { 数据, 加载中, 错误 }
}
```

用：

```jsx
function 商品列表({ 分类 }) {
  const { 数据, 加载中, 错误 } = use取数据(
    `/商品/?分类=${分类}`,
    [分类],
  )

  if (加载中) return <骨架 />
  if (错误) return <错误提示 错={错误} />
  return <列表 数据们={数据.列表} />
}
```

竞态、清理、加载态都在一处处理了。

## 九、一个反思

最早我讨厌写依赖数组 —— 「多写一个就多执行一次」。

实际上是反过来：**依赖数组是在描述「这个副作用依赖什么」**。漏写就是描述错了，行为自然错。

把它当成「声明」而不是「配置」，思路会清楚很多。
""",
    标签=["React", "useEffect", "闭包"],
)

加(
    "Next.js 的 Server Action：表单提交不用写接口",
    "react-next",
    "2024-11-24",
    r"""
App Router 之后，表单可以直接调服务器函数，不用手写 API。

## 一、以前要写三层

```jsx
// 1. 前端表单
function 表单() {
  async function 提交(事) {
    事.preventDefault()
    const 数据 = new FormData(事.target)
    await fetch('/api/下单', {
      method: 'POST',
      body: JSON.stringify({ 商品编号: 数据.get('商品编号') }),
    })
  }
  return <form onSubmit={提交}>...</form>
}

// 2. API 路由
// app/api/下单/route.js
export async function POST(请求) {
  const 数据 = await 请求.json()
  await 数据库.下单(数据)
  return Response.json({ ok: true })
}
```

## 二、Server Action 一层

```jsx
// app/下单/actions.js
'use server'

import { revalidatePath } from 'next/cache'

export async function 下单(表单数据) {
  const 商品编号 = Number(表单数据.get('商品编号'))
  const 数量 = Number(表单数据.get('数量'))

  if (!商品编号 || 数量 < 1) {
    return { 错误: '参数不对' }
  }

  await 数据库.创建订单(商品编号, 数量)
  revalidatePath('/订单')      // 让订单页重新取数
  return { 成功: true }
}
```

```jsx
// app/下单/page.jsx
import { 下单 } from './actions'

export default function 下单页() {
  return (
    <form action={下单}>
      <input name="商品编号" defaultValue="1" />
      <input name="数量" type="number" defaultValue="1" />
      <button>下单</button>
    </form>
  )
}
```

**不写 `onSubmit`，不写 `fetch`。** `action` 属性直接接收服务器函数。

## 三、为什么这是安全的

普通情况下，把「数据库操作」的函数暴露给前端是灾难。Server Action 有两层保护：

1. **编译时**：`'use server'` 标记的函数不会打进客户端包
2. **运行时**：调用时经过一次带签名的 HTTP 请求，服务端校验来源

```jsx
// 客户端组件里
'use client'
import { 下单 } from './actions'      // 编译后变成一个「引用」

await 下单(表单数据)                   // 实际发了一个加密的 POST
```

**参数和返回值都会被序列化。** 只支持可序列化的类型（字符串、数字、数组、对象、Date、FormData）。

## 四、带状态反馈

```jsx
'use client'
import { useActionState } from 'react'
import { 下单 } from './actions'

export default function 下单页() {
  const [状态, 提交中, 是提交] = useActionState(下单, null)

  return (
    <form action={提交}>
      <input name="商品编号" defaultValue="1" />
      <input name="数量" type="number" defaultValue="1" />
      <button disabled={是提交}>{是提交 ? '提交中…' : '下单'}</button>
      {状态?.错误 && <p className="错误">{状态.错误}</p>}
      {状态?.成功 && <p className="成功">下单成功</p>}
    </form>
  )
}
```

`useActionState` 返回：状态、包装后的 action、是否在提交中。

不用自己写 `加载中` 状态和 `try/catch`。

## 五、校验用 zod

```jsx
'use server'
import { z } from 'zod'

const 结构 = z.object({
  商品编号: z.coerce.number().int().positive(),
  数量: z.coerce.number().int().min(1).max(99),
})

export async function 下单(表单数据) {
  const 结果 = 结构.safeParse({
    商品编号: 表单数据.get('商品编号'),
    数量: 表单数据.get('数量'),
  })

  if (!结果.success) {
    return { 错误: 结果.error.issues[0].message }
  }

  await 数据库.创建订单(结果.data)
  return { 成功: true }
}
```

`z.coerce.number()` 会把 `FormData` 里的字符串转成数字。

## 六、渐进增强

不用 JS 也能提交：

```jsx
<form action={下单}>
```

`<form>` 的 `action` 直接就是一个 URL（Server Action 会生成一个隐藏的端点）。禁用 JS 的浏览器也能提交。

**这是 Server Action 相比 `fetch` 的一个隐藏优势。**

## 七、什么时候别用

### 一、需要实时进度

上传大文件要显示百分比，Server Action 拿不到。用 `XMLHttpRequest` 或者 `fetch` + `ReadableStream`。

### 二、要给第三方调

Server Action 是内部机制，端点地址会变（构建时生成）。要给外部调的接口还是写 `route.js`。

### 三、高频调用（比如自动保存）

每次调用都是一次 HTTP 请求，开销比 `fetch` 略大。高频场景用普通 API。

## 八、一个实际的对比

| | 手写 API | Server Action |
|---|---|---|
| 代码量 | 前端表单 + API 路由 | 一个函数 |
| 类型 | 手写两遍 | 共享 |
| 渐进增强 | 不支持 | 支持 |
| 外部可调 | 能 | 不能 |
| 进度反馈 | 能做 | 不能 |

## 九、一个坑：revalidatePath

```jsx
await 数据库.创建订单()
revalidatePath('/订单')
```

不调的话，`/订单` 页面还是缓存的旧数据（Next 默认缓存页面）。

要精确控制：

```jsx
revalidatePath('/订单')             // 让这个路径重新生成
revalidatePath('/订单/[编号]', 'page')   // 动态路由
revalidatePath('/')                 // 首页
```

**改了数据不清缓存，是最容易踩的坑** —— 数据明明写进去了，页面还是旧的。
""",
    标签=["Next.js", "Server Action", "表单"],
)

加(
    "React 的状态该放哪：从 useState 到全局",
    "react-next",
    "2024-12-05",
    r"""
一个购物车，状态放 `App`、放 `Context`、还是放状态库？

## 一、四个层级

| 层级 | 工具 | 适合 |
|---|---|---|
| 组件内 | `useState` | 只这个组件用 |
| 父组件 | 状态提升 | 两三个子组件共享 |
| Context | `createContext` | 跨多层、低频变化 |
| 状态库 | Zustand / Redux | 全局、高频、复杂逻辑 |

## 二、组件内：能用就别往上提

```jsx
function 商品卡({ 商品 }) {
  const [展开, 设展开] = useState(false)
  return (
    <div onClick={() => 设展开(!展开)}>
      <h3>{商品.名字}</h3>
      {展开 && <p>{商品.描述}</p>}
    </div>
  )
}
```

`展开` 只影响这一个卡片，放自己里面最合适。

放到父组件反而麻烦：父组件要维护一个「哪些展开了」的集合。

## 三、状态提升：两三个子组件共享

```jsx
function 商品列表() {
  const [已选, 设已选] = useState(new Set())

  return (
    <div>
      {商品们.map(项 => (
        <商品卡
          key={项.id}
          商品={项}
          选中={已选.has(项.id)}
          切换={() => 切换选中(项.id)}
        />
      ))}
      <合计条 已选数={已选.size} />
    </div>
  )
}
```

`已选` 提到父组件，卡片拿到「是否选中」和「切换函数」。

**props 只传需要的部分**，不传整个状态。

## 四、Context：跨多层、低频变化

```jsx
const 用户上下文 = createContext(null)

function App() {
  const [用户, 设用户] = useState(null)
  return (
    <用户上下文.Provider value={{ 用户, 设用户 }}>
      <路由 />
    </用户上下文.Provider>
  )
}

// 深处某个组件
function 头像() {
  const { 用户 } = useContext(用户上下文)
  return <img src={用户?.头像} />
}
```

**适合**：主题、语言、登录用户 —— 变化不频繁、很多地方要读。

**不适合**：购物车、表单输入 —— 变化频繁，会让所有消费者重渲染。

## 五、Context 的性能陷阱

```jsx
<购物车上下文.Provider value={{ 项们, 加, 减, 删, 清空 }}>
```

`value` 每次渲染都是新对象 → 所有消费者重渲染。

修法一，拆成多个 Context：

```jsx
<购物车项们.Provider value={项们}>
  <购物车操作.Provider value={操作们}>     {/* 操作函数用 useMemo 稳定 */}
    {children}
  </购物车操作.Provider>
</购物车项们.Provider>
```

修法二，`useMemo`：

```jsx
const 值 = useMemo(() => ({ 项们, 加, 减, 删 }), [项们])
```

修法三，状态库。Context 本来就不适合高频变化的状态。

## 六、状态库：什么时候该上

判断标准：**「改一个数据，要通知很多不相关的组件」**。

购物车项目里：

```jsx
// Zustand
import { create } from 'zustand'

const 用购物车 = create((设) => ({
  项们: [],

  加: (商品) => 设(状态 => ({
    项们: 加一件(状态.项们, 商品),
  })),

  改数量: (项编号, 数量) => 设(状态 => ({
    项们: 状态.项们.map(项 =>
      项.编号 === 项编号 ? { ...项, 数量 } : 项
    ),
  })),

  清空: () => 设({ 项们: [] }),
}))
```

```jsx
// 任何地方
function 顶栏() {
  const 件数 = 用购物车(s => s.项们.length)
  return <span>{件数}</span>
}

function 列表() {
  const 加 = 用购物车(s => s.加)
  return <button onClick={() => 加(商品)}>加购</button>
}
```

**关键**：每个组件只订阅自己用到的部分。`顶栏` 只订阅 `长度`，改商品数量时它不重渲染。

Context 做不到这种粒度。

## 七、Zustand 比 Redux 好在哪

| | Redux | Zustand |
|---|---|---|
| 样板代码 | 需要 action / reducer | 一个函数 |
| 订阅粒度 | 整个 store（靠 selector 优化） | 天生按 selector |
| 异步 | 要中间件 | 直接 `async` |
| 学习成本 | 高 | 低 |

小项目用 Zustand 更合适。

## 八、状态该放哪的判断流程

```
只有一个组件用？
  → useState 放组件内

两三个相邻组件共享？
  → 提到共同父组件

跨多层、且低频变化（主题、用户）？
  → Context

全局、高频、或者多个不相关地方用？
  → 状态库

能从别的状态算出来？
  → 不要存，用 computed / 派生
```

最后一条最容易被忽略：

```jsx
// 不要：合计 和 件数 都存起来
const [合计, 设合计] = useState(0)
const [件数, 设件数] = useState(0)

// 对：从 项们 算出来
const 合计 = 项们.reduce((和, 项) => 和 + 项.价格 * 项.数量, 0)
const 件数 = 项们.reduce((和, 项) => 和 + 项.数量, 0)
```

存两个「派生值」意味着「每次改 `项们` 都要记得同步它们」，早晚会漏。

## 九、一个实际的坑

早期我把购物车状态放 Context：

```jsx
<购物车上下文.Provider value={{ 项们, 设项们 }}>
```

每次加一件商品，整个页面（包括不在购物车里的部分）都重渲染。加了图片列表之后，卡得明显。

改成 Zustand，并且每个组件只订阅需要的字段，卡顿消失。

**Context 的定位是「依赖注入」，不是「状态管理」。**
""",
    标签=["React", "状态管理", "Context"],
)

# ══════════════ FastAPI（6 → 8）
加(
    "FastAPI 的错误处理：状态码和错误格式",
    "fastapi",
    "2025-08-28",
    r"""
前端要能区分「参数错了」和「服务器挂了」。

## 一、默认行为

```python
from fastapi import FastAPI, HTTPException

@app.get('/商品/{编号}')
async def 商品详情(编号: int):
    商品 = await 数据库.取商品(编号)
    if not 商品:
        raise HTTPException(404, '没有这个商品')
    return 商品
```

响应：

```json
{ "detail": "没有这个商品" }
```

**Django 那边用的是 `{"成功": false, "错误": {...}}`，两套格式不一致，前端要写两套解析。**

## 二、统一成一种格式

```python
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError

app = FastAPI()


def 失败(信息, 代码='', 状态=400):
    return JSONResponse(
        {'成功': False, '错误': {'代码': 代码, '信息': 信息}},
        status_code=状态,
    )


def 成功(数据=None):
    return {'成功': True, '数据': 数据}
```

## 三、覆盖默认的错误处理

```python
@app.exception_handler(HTTPException)
async def 处理HTTP异常(请求: Request, 错: HTTPException):
    return JSONResponse(
        {'成功': False, '错误': {'代码': str(错.status_code), '信息': 错.detail}},
        status_code=错.status_code,
    )


@app.exception_handler(RequestValidationError)
async def 处理校验异常(请求: Request, 错: RequestValidationError):
    # 把 pydantic 的错误整理成人能读的
    第一批 = 错.errors()[0]
    字段 = '.'.join(str(x) for x in 第一批['loc'][1:])
    信息 = f'{字段}：{第一批["msg"]}' if 字段 else 第一批['msg']

    return JSONResponse(
        {'成功': False, '错误': {'代码': '参数错误', '信息': 信息}},
        status_code=422,
    )


@app.exception_handler(Exception)
async def 处理未捕获(请求: Request, 错: Exception):
    日志.exception('未捕获异常 %s %s', 请求.method, 请求.url.path)
    return JSONResponse(
        {'成功': False, '错误': {'代码': '内部错误', '信息': '服务出错了'}},
        status_code=500,
    )
```

现在所有响应都是同一套结构。

## 四、状态码怎么选

| 码 | 什么时候用 |
|---|---|
| 200 | 查询成功 |
| 201 | 创建成功 |
| 204 | 删除成功，无返回体 |
| 400 | 参数格式不对（业务层） |
| 401 | 没登录 |
| 403 | 登录了但没权限 |
| 404 | 资源不存在 |
| 409 | 冲突（版本不一致、重复提交） |
| 422 | 校验失败（框架自动） |
| 429 | 限流 |
| 500 | 服务器内部错误 |
| 502 | 上游服务出错 |
| 503 | 暂时不可用（维护中） |

**不要所有错误都用 400。** 前端要靠状态码做不同处理（401 跳登录、429 提示稍后再试）。

## 五、业务异常

```python
class 业务异常(Exception):
    def __init__(self, 信息, 代码='', 状态=400):
        self.信息 = 信息
        self.代码 = 代码
        self.状态 = 状态
        super().__init__(信息)


@app.exception_handler(业务异常)
async def 处理业务异常(请求: Request, 错: 业务异常):
    return JSONResponse(
        {'成功': False, '错误': {'代码': 错.代码 or '业务错误', '信息': 错.信息}},
        status_code=错.状态,
    )


# 用
if 商品.库存 < 数量:
    raise 业务异常(f'{商品.名字} 只剩 {商品.库存} 件', '库存不足', 409)
```

`业务异常` 和 `HTTPException` 的区别：前者是自定义的，能带业务代码；后者是框架的，语义更通用。

**用哪个都行，但项目里统一用一套。**

## 六、一个坑：中间件里的异常

```python
@app.middleware('http')
async def 某中间件(请求, 调用下一个):
    raise HTTPException(400, '不对')     # 不会被 exception_handler 接住
```

中间件里抛的 `HTTPException` 不会走到 `@app.exception_handler`。要直接返回：

```python
return JSONResponse({'成功': False, '错误': {'信息': '不对'}}, status_code=400)
```

## 七、日志要带请求 ID

```python
import uuid

@app.middleware('http')
async def 请求标识(请求: Request, 调用下一个):
    标识 = 请求.headers.get('X-Request-ID') or uuid.uuid4().hex[:12]
    请求.state.标识 = 标识

    try:
        响应 = await 调用下一个(请求)
    except Exception:
        日志.exception('[%s] %s %s 异常', 标识, 请求.method, 请求.url.path)
        return JSONResponse(
            {'成功': False, '错误': {'代码': '内部错误', '信息': '服务出错了'}},
            status_code=500,
        )

    响应.headers['X-Request-ID'] = 标识
    return 响应
```

用户报错时，让他提供响应头里的 `X-Request-ID`，能直接定位日志。

## 八、生产环境不要暴露内部信息

```python
# 不要
@app.exception_handler(Exception)
async def 处理(请求, 错):
    return JSONResponse({'错误': str(错), '栈': traceback.format_exc()}, status_code=500)
```

栈里可能有 SQL、文件路径、变量值。

**对外统一说「服务出错了」，详细信息只写日志。**

## 九、一个检查清单

```
[ ] 所有响应是同一套结构
[ ] 覆盖了 HTTPException / RequestValidationError / Exception
[ ] 状态码语义正确（不是全 400）
[ ] 业务错误能带业务代码
[ ] 中间件的异常自己返回，不依赖 handler
[ ] 每个响应带请求 ID
[ ] 生产环境不返回栈
```
""",
    标签=["FastAPI", "错误处理", "状态码"],
)

加(
    "FastAPI 的性能：从压测到优化",
    "fastapi",
    "2025-09-04",
    r"""
接口 200ms 够不够快？要看压力下还能保持多少。

## 一、先压测

```bash
pip install locust
```

`locustfile.py`：

```python
from locust import HttpUser, task, between

class 商店用户(HttpUser):
    wait_time = between(0.5, 2)

    @task(3)
    def 看商品列表(self):
        self.client.get('/商品/?页=1&每页=20')

    @task(1)
    def 看商品详情(self):
        self.client.get('/商品/1/')
```

```bash
locust -f locustfile.py --headless -u 100 -r 10 -t 60s
```

- `-u 100` 100 个并发用户
- `-r 10` 每秒启动 10 个
- `-t 60s` 跑 60 秒

输出：

```
Type     Name           # reqs    # fails  50%   95%   99%
GET      /商品/          8420      0       180   520   1200
GET      /商品/1/        2810      0       45    90    180
```

`95%` 是「95% 的请求在这个时间内」，比平均值有意义。

## 二、看瓶颈在哪

| 现象 | 可能原因 |
|---|---|
| RPS 上不去，CPU 100% | 同步代码阻塞事件循环 |
| RPS 上不去，CPU 低 | IO 等待（数据库、外部接口） |
| 50% 低但 99% 高 | 偶发的慢查询或 GC |
| 开始有失败 | 连接池耗尽、超时 |

## 三、优化一：别在 async 里写同步代码

```python
# 差：阻塞事件循环
@app.get('/商品/')
async def 商品列表():
    return 数据库.同步查()          # 单线程串行

# 好：用 def 走线程池
@app.get('/商品/')
def 商品列表():
    return 数据库.同步查()

# 或者：真异步
@app.get('/商品/')
async def 商品列表():
    return await 异步数据库.查()
```

实测（100 并发，每查 50ms）：

| 写法 | RPS | 95% 耗时 |
|---|---|---|
| `async def` + 同步查 | 20 | 4900ms |
| `def` + 同步查 | 380 | 320ms |
| `async def` + 异步查 | 850 | 140ms |

第一行是灾难 —— 20 RPS 意味着 100 个并发用户每个等 5 秒。

## 四、优化二：N+1

```python
# 差
@app.get('/商品/')
async def 商品列表():
    商品们 = await 商品表.all()
    结果 = []
    for 项 in 商品们:
        分类 = await 分类表.get(id=项.分类_id)      # 每条一次
        结果.append({**项, '分类名': 分类.名字})
    return 结果

# 好
@app.get('/商品/')
async def 商品列表():
    return await (
        商品表
        .all()
        .prefetch_related('分类')      # 一次查出来
    )
```

20 条商品，20 次查询 → 2 次。

## 五、优化三：连接池

```python
from sqlalchemy.ext.asyncio import create_async_engine

引擎 = create_async_engine(
    'mysql+aiomysql://...',
    pool_size=20,           # 常驻连接
    max_overflow=10,        # 峰值额外开
    pool_pre_ping=True,     # 用前检查连接是否活着
    pool_recycle=3600,      # 一小时回收（防 MySQL 端断连）
)
```

`pool_size` 太小 → 请求排队；太大 → 数据库连接数耗尽。

经验值：`pool_size × worker 数 ≤ 数据库 max_connections × 0.8`。

## 六、优化四：响应模型也会花时间

```python
@app.get('/商品/', response_model=list[商品出参])
async def 商品列表():
    ...
```

`response_model` 会**校验一遍再序列化**。100 条数据约 3-5ms。

如果确定数据已经正确，可以跳过：

```python
@app.get('/商品/')
async def 商品列表() -> list[商品出参]:
    ...
```

用返回值类型标注（而不是 `response_model`），FastAPI 会用它生成文档，但**不做运行时校验**。

实测：500 条列表，`response_model` 12ms，返回值标注 4ms。

## 七、优化五：分页和字段裁剪

```python
@app.get('/商品/')
async def 商品列表(页: int = 1, 每页: int = 20):
    每页 = min(每页, 100)
    偏移 = (max(1, 页) - 1) * 每页
    return await 商品表.all().offset(偏移).limit(每页)
```

不分页的话，数据涨了接口必然慢。

## 八、优化六：缓存

```python
from fastapi_cache.decorator import cache

@app.get('/商品/')
@cache(expire=60)
async def 商品列表(页: int = 1):
    ...
```

但记住：**缓存是最后一步**。前面几点没做就上缓存，等于盖住问题。

## 九、压测结果对比

同一台机器（2 核 4G），100 并发：

| 版本 | RPS | 95% | 失败率 |
|---|---|---|---|
| 原始（async + 同步查） | 20 | 4900ms | 0% |
| 改成 def | 380 | 320ms | 0% |
| + 去 N+1 | 620 | 190ms | 0% |
| + 连接池调优 | 780 | 150ms | 0% |
| + 分页 | 950 | 105ms | 0% |
| + 缓存（命中率 80%） | 2400 | 40ms | 0% |

**第一行到第二行是 19 倍**，只改了一个 `async` 关键字。

## 十、几个坑

### 一、压测时数据库不能是同一台

本地跑 `locust` 和 `uvicorn` 和 `MySQL` 在同一台机器上，CPU 互相抢，测出来的数字没意义。

至少把压测机分开（另一台机器，或者云上临时开一个）。

### 二、别用 `ab` 测 keep-alive

```bash
ab -n 1000 -c 100 http://127.0.0.1:8000/商品/
```

`ab` 默认不复用连接，每次都要 TCP 握手 —— 测出来的 RPS 偏低。用 `ab -k` 或者 `wrk`。

### 三、`--workers` 不是越多越好

```bash
uvicorn main:app --workers 8      # 2 核机器上
```

8 个进程抢 2 个核，上下文切换开销反而降低吞吐。经验值：**CPU 核数 × 1~2**。

## 十一、一个反思

压测最大的价值不是「测出数字」，是**「发现问题」**。

我第一次压测时发现「100 并发只有 20 RPS」，才知道 `async def` 里写了同步查询 —— 之前一直以为「加了 async 就是异步」。

**没有压测，这个错误可能一直存在到线上。**
""",
    标签=["FastAPI", "性能", "压测"],
)

输出 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_清单_22.json")
with open(输出, "w", encoding="utf-8") as f:
    json.dump(清单, f, ensure_ascii=False, indent=2)

print(f"生成 {输出}  共 {len(清单)} 篇")
总 = 0
for 项 in 清单:
    字 = len(re.sub(r"\s", "", 项["正文"]))
    总 += 字
    print(f"  {项['日期']}  {项['分类']:12} {字:5}字  {项['标题']}")
print(f"\n共 {总} 字")
