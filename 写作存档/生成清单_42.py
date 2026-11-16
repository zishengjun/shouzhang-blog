# -*- coding: utf-8 -*-
"""第四十二批：补 Python / React-Next / Redis-Celery / 构建工具（各 12 篇）+ CI-CD（13）。"""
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


# ══════════════ Python（12 → 14）
加(
    "Python 的 dataclass：比手写类省一半代码",
    "python",
    "2025-03-12",
    r"""
一个只装数据的类，手写 `__init__`、`__repr__`、`__eq__` 要二十行。

## 一、手写版本

```python
class 商品:
    def __init__(self, id, 名字, 价格分, 库存=0):
        self.id = id
        self.名字 = 名字
        self.价格分 = 价格分
        self.库存 = 库存

    def __repr__(self):
        return f'商品(id={self.id}, 名字={self.名字!r}, 价格分={self.价格分}, 库存={self.库存})'

    def __eq__(self, 其他):
        if not isinstance(其他, 商品):
            return NotImplemented
        return (
            self.id == 其他.id
            and self.名字 == 其他.名字
            and self.价格分 == 其他.价格分
            and self.库存 == 其他.库存
        )
```

二十行，还容易写漏字段。

## 二、dataclass 版本

```python
from dataclasses import dataclass


@dataclass
class 商品:
    id: int
    名字: str
    价格分: int
    库存: int = 0
```

四行。自动生成 `__init__`、`__repr__`、`__eq__`。

## 三、常用参数

```python
@dataclass(
    frozen=True,          # 不可变（类似 namedtuple）
    order=True,           # 生成 < <= > >=
    slots=True,           # 用 __slots__（Python 3.10+）
    kw_only=True,         # 只能关键字传参（3.10+）
)
class 商品:
    id: int
    名字: str
    价格分: int
```

| 参数 | 作用 |
|---|---|
| `frozen=True` | 赋值时抛 `FrozenInstanceError`（可哈希，能当字典键） |
| `order=True` | 按字段顺序比较 |
| `slots=True` | 减少内存（没有 `__dict__`） |
| `kw_only=True` | 强制 `商品(id=1, 名字='牛奶')` |

## 四、默认值和 `default_factory`

```python
from dataclasses import dataclass, field


@dataclass
class 订单:
    编号: str
    项们: list = field(default_factory=list)      # 可变默认值
    备注: str = ''
```

**不能写 `项们: list = []`** —— Python 会抛：

```
ValueError: mutable default <class 'list'> for field 项们 is not allowed
```

原因：所有实例共享同一个列表对象。

## 五、`__post_init__`：初始化后处理

```python
from dataclasses import dataclass


@dataclass
class 商品:
    名字: str
    价格分: int
    库存: int = 0

    def __post_init__(self):
        if self.价格分 < 0:
            raise ValueError('价格不能为负')
        if self.库存 < 0:
            raise ValueError('库存不能为负')
        self.名字 = self.名字.strip()
```

`__post_init__` 在 `__init__` 末尾自动调用 —— 用于校验和派生字段。

## 六、派生字段

```python
@dataclass
class 订单:
    项们: list[dict]
    折扣: int = 0
    合计分: int = field(init=False)      # 不参与 __init__

    def __post_init__(self):
        self.合计分 = sum(项['价格分'] * 项['数量'] for 项 in self.项们) - self.折扣
```

`init=False` 让它不出现在构造参数里。

## 七、继承

```python
@dataclass
class 基础:
    id: int
    创建时间: str

@dataclass
class 商品(基础):
    名字: str
    价格分: int
```

**字段顺序**：父类的在前，子类的在后。所以「有默认值的字段不能在有默认值的父字段之前」。

```python
@dataclass
class 商品(基础):
    名字: str = ''            # 有默认值
    价格分: int               # 没默认值 → 报错
```

```
TypeError: non-default argument '价格分' follows default argument
```

## 八、和 Pydantic 的区别

| | `dataclass` | `pydantic.BaseModel` |
|---|---|---|
| 校验 | 手动（`__post_init__`） | 自动（类型即校验） |
| 类型转换 | 不做 | 做（`"10"` → `10`） |
| 性能 | 快（纯 Python） | 慢（有校验开销） |
| 序列化 | `asdict()` | `.model_dump()` |
| 嵌套 | 手动 | 自动递归 |

**用途分开**：

- 内部数据结构（不需要校验，追求速度）→ `dataclass`
- 接口入参/出参（要校验、要序列化）→ Pydantic

## 九、`asdict` 和 `astuple`

```python
from dataclasses import asdict, astuple

商品对象 = 商品(id=1, 名字='牛奶', 价格分=1050)

asdict(商品对象)
# {'id': 1, '名字': '牛奶', '价格分': 1050, '库存': 0}

astuple(商品对象)
# (1, '牛奶', 1050, 0)
```

**注意**：`asdict` 是**深拷贝** —— 嵌套的 dataclass 也会转换。

## 十、几个坑

### 一、`frozen=True` 之后不能改

```python
@dataclass(frozen=True)
class 商品:
    名字: str

商品对象 = 商品(名字='牛奶')
商品对象.名字 = '面包'
# FrozenInstanceError
```

要「部分可变」的话：

```python
from dataclasses import replace

新对象 = replace(商品对象, 名字='面包')      # 生成新对象
```

### 二、`slots=True` 和 `field(default_factory=...)` 的兼容

Python 3.10 的 `slots=True` 和 `default_factory` 一起用有限制（3.11 修了）。遇到问题就升 Python 或不用 `slots`。

### 三、`__eq__` 只看字段，不看类型

```python
@dataclass
class 甲:
    值: int

@dataclass
class 乙:
    值: int

甲(值=1) == 乙(值=1)      # False（dataclass 的 __eq__ 会检查类型）
```

实际上 dataclass 生成的 `__eq__` 会检查「是否是同一个类」—— 不同类返回 `NotImplemented` → `False`。

### 四、`order=True` 和 `frozen=True`

```python
@dataclass(order=True)
class 商品:
    价格分: int
```

`order=True` 要求字段能比较。如果字段里有 `dict`，比较会抛错。

## 十一、一个实用的例子

```python
from dataclasses import dataclass, field
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class 订单项:
    商品编号: int
    数量: int
    单价分: int

    @property
    def 小计分(self) -> int:
        return self.单价分 * self.数量


@dataclass
class 订单:
    编号: str
    项们: list[订单项] = field(default_factory=list)
    折扣分: int = 0
    合计分: int = field(init=False)

    def __post_init__(self):
        for 项 in self.项们:
            if 项.数量 <= 0:
                raise ValueError(f'数量必须是正整数：{项}')
        self.合计分 = sum(项.小计分 for 项 in self.项们) - self.折扣分


单 = 订单(编号='A001', 项们=[
    订单项(商品编号=1, 数量=2, 单价分=1050),
    订单项(商品编号=2, 数量=1, 单价分=800),
], 折扣分=100)
```

`frozen=True, slots=True` 的 `订单项` 不可变、省内存 —— 适合「只读的数据」。

`订单` 有校验和派生字段。

## 十二、一个反思

最早我写「只装数据的类」都是手写 `__init__` 和 `__repr__`。

用 `dataclass` 之后发现最大的好处不是「省代码」，是**「加字段时不会忘记加到 `__repr__` 和 `__eq__` 里」**。

手写的 `__repr__` 漏一个字段时，调试时打印出来看不出问题 —— 这种 bug 很难查。
""",
    标签=["Python", "dataclass"],
)

加(
    "Python 的类型注解：写不写、写到什么程度",
    "python",
    "2025-03-20",
    r"""
`def 算价(商品, 数量):` 还是 `def 算价(商品: 商品表, 数量: int) -> int:`？

## 一、基本写法

```python
def 算合计(项们: list[dict], 折扣: int = 0) -> int:
    ...

def 取商品(编号: int) -> dict | None:
    ...

属性们: dict[str, list[int]] = {}
```

Python 3.9+ 可以直接用 `list`、`dict`（不用 `typing.List`）。

## 二、注解不强制检查

```python
def 算合计(项们: list[dict]) -> int:
    return 项们

print(算合计([]))      # 返回 []，但注解说是 int —— 运行时不管
```

**注解只是「文档 + 给工具看」**，运行时不做检查。

要检查得用：

- `mypy` / `pyright`（静态检查）
- Pydantic（运行时校验）
- `typeguard`（运行时断言）

## 三、什么时候值得写

| 情况 | 写？ |
|---|---|
| 函数超过 10 行 | 是 |
| 参数超过 3 个 | 是 |
| 返回值不是 `None` | 是 |
| 会被别人调用 | 是 |
| 一次性的脚本 | 不用 |
| 两行的工具函数 | 看情况 |

**「三个月后回来看能不能一眼看懂」** 是判断标准。

## 四、`Optional` 和 `| None`

```python
# 老写法（Python 3.10 之前）
from typing import Optional
def 取商品(编号: int) -> Optional[dict]: ...

# 新写法
def 取商品(编号: int) -> dict | None: ...
```

新写法更短，但要求 Python 3.10+。

## 五、`TypedDict`：给字典加结构

```python
from typing import TypedDict


class 商品行(TypedDict):
    id: int
    名字: str
    价格分: int


def 显示(行: 商品行) -> str:
    return f'{行["名字"]} {行["价格分"] / 100:.2f}'
```

比 `dict[str, Any]` 好 —— IDE 能补全、检查器能发现拼错的键。

**注意**：`TypedDict` 只检查「键和类型」，不检查「运行时真的有这些键」。

## 六、`Literal`：限定几个值

```python
from typing import Literal

def 改状态(订单号: str, 新状态: Literal['待付款', '待发货', '已完成']) -> None:
    ...
```

传别的值检查器会报错。

## 七、`Protocol`：结构化类型

```python
from typing import Protocol


class 能发送(Protocol):
    def 发送(self, 地址: str, 内容: str) -> bool: ...


def 发通知(通道: 能发送, 地址: str, 内容: str) -> None:
    通道.发送(地址, 内容)


# 任何有「发送」方法的类都符合
class 短信通道:
    def 发送(self, 地址: str, 内容: str) -> bool:
        ...

发通知(短信通道(), '13800138000', '下单成功')      # 检查器认可
```

**「鸭子类型」的类型化表达** —— 不用继承，只要有对应方法。

## 八、泛型

```python
from typing import TypeVar

T = TypeVar('T')


def 取第一个(项们: list[T]) -> T | None:
    return 项们[0] if 项们 else None
```

Python 3.12 的新语法：

```python
def 取第一个[T](项们: list[T]) -> T | None:
    return 项们[0] if 项们 else None
```

## 九、mypy 的严格程度

```ini
# mypy.ini
[mypy]
python_version = 3.12
warn_return_any = True
warn_unused_configs = True
disallow_untyped_defs = True
disallow_incomplete_defs = True
check_untyped_defs = True
no_implicit_optional = True
warn_redundant_casts = True
warn_unused_ignores = True
```

`disallow_untyped_defs = True` 表示「所有函数必须有注解」—— 一开始会很痛苦。

**渐进策略**：

1. 先开 `check_untyped_defs`（已有的注解要正确）
2. 再开 `disallow_incomplete_defs`（不能只标注一部分参数）
3. 最后开 `disallow_untyped_defs`（全部要有）

## 十、几个坑

### 一、注解在运行时会被求值（Python 3.9 及之前）

```python
def 处理(项: 不存在的东西) -> None:      # 定义时就报 NameError
    ...
```

用字符串避免：

```python
def 处理(项: '不存在的东西') -> None: ...
```

或者文件开头加：

```python
from __future__ import annotations
```

之后所有注解都「延迟求值」（当成字符串）—— **Python 3.11+ 计划默认这样**。

### 二、`list[int]` 在旧版本不可用

```python
def 处理(项们: list[int]) -> None: ...
```

Python 3.8 会报 `TypeError: 'type' object is not subscriptable`。

用 `from typing import List`，或者加 `from __future__ import annotations`。

### 三、`Any` 的传染

```python
def 取数据() -> Any: ...

值 = 取数据()
值.随便什么.都可以      # 检查器不报错
```

`Any` 之后所有检查都失效。

**用 `object` 或 `unknown`（Python 里没有 `unknown`，用 `object`）**：

```python
def 取数据() -> object: ...

值 = 取数据()
if isinstance(值, dict):
    值['键']      # 这里收窄了
```

### 四、注解和文档字符串重复

```python
def 算合计(项们: list[dict], 折扣: int = 0) -> int:
    # 算合计。
    # 参数：
    #   项们：订单项列表
    #   折扣：折扣额（分）
    # 返回：合计（分）
    ...
```

**类型已经说明了「什么类型」，文档该说「什么含义」** 和「边界」（比如「折扣不能超过合计」）。

## 十一、一个反思

最早我不写注解 —— 「Python 本来就是动态的，写注解是自找麻烦」。

写了一个三千行的项目之后改主意了：三个月后回来看 `def 处理(数据, 选项)`，完全不知道 `数据` 是什么结构、`选项` 有哪些键。

**注解的价值不在「运行时检查」，在「读代码时少猜」。**
""",
    标签=["Python", "类型注解", "mypy"],
)

# ══════════════ React / Next.js（12 → 14）
加(
    "React 的表单：受控和非受控怎么选",
    "react-next",
    "2025-01-16",
    r"""
每个输入框一个 `useState`，二十个字段就是二十行。

## 一、受控组件

```jsx
function 表单() {
  const [名字, 设名字] = useState('')
  const [价格, 设价格] = useState('')
  const [库存, 设库存] = useState('')

  return (
    <form onSubmit={提交}>
      <input value={名字} onChange={e => 设名字(e.target.value)} />
      <input value={价格} onChange={e => 设价格(e.target.value)} />
      <input value={库存} onChange={e => 设库存(e.target.value)} />
    </form>
  )
}
```

**特点**：React 是唯一数据源。能做实时校验、联动、禁用按钮。

**代价**：每个字段一个 state + 一个 onChange。

## 二、一个对象装所有字段

```jsx
function 表单() {
  const [字段, 设字段] = useState({ 名字: '', 价格: '', 库存: '' })

  function 改(键) {
    return (事) => 设字段(前 => ({ ...前, [键]: 事.target.value }))
  }

  return (
    <form>
      <input value={字段.名字} onChange={改('名字')} />
      <input value={字段.价格} onChange={改('价格')} />
      <input value={字段.库存} onChange={改('库存')} />
    </form>
  )
}
```

二十个字段也只用一个 state。**这是最常用的写法。**

## 三、非受控组件

```jsx
function 表单() {
  const 名字参 = useRef(null)
  const 价格参 = useRef(null)

  function 提交(事) {
    事.preventDefault()
    console.log(名字参.current.value, 价格参.current.value)
  }

  return (
    <form onSubmit={提交}>
      <input ref={名字参} defaultValue="牛奶" />
      <input ref={价格参} />
    </form>
  )
}
```

**特点**：DOM 是数据源。提交时一次性读。

**适合**：

- 字段很多、不需要实时校验
- 文件上传（`<input type="file">` 只能非受控）
- 集成非 React 的库

**不适合**：需要实时联动（「选了省份才显示城市」）。

## 四、`FormData`：更省事

```jsx
function 表单() {
  async function 提交(事) {
    事.preventDefault()
    const 数据 = new FormData(事.currentTarget)
    const 值 = Object.fromEntries(数据.entries())
    await 接口.新建商品(值)
  }

  return (
    <form onSubmit={提交}>
      <input name="名字" defaultValue="牛奶" />
      <input name="价格" type="number" defaultValue="10.5" />
      <input name="库存" type="number" defaultValue="100" />
      <button>提交</button>
    </form>
  )
}
```

**一行拿到所有字段** —— 不用 state、不用 ref。

**代价**：不能做实时校验（拿不到「正在输入的值」）。

## 五、一个混合的做法

```jsx
function 表单() {
  const [错误们, 设错误们] = useState({})

  async function 提交(事) {
    事.preventDefault()
    const 数据 = Object.fromEntries(new FormData(事.currentTarget).entries())

    const 错 = 校验(数据)
    if (Object.keys(错).length) {
      设错误们(错)
      return
    }

    await 接口.新建商品(数据)
  }

  return (
    <form onSubmit={提交} noValidate>
      <label>
        名字
        <input name="名字" />
        {错误们.名字 && <span className="错误">{错误们.名字}</span>}
      </label>
      <button>提交</button>
    </form>
  )
}
```

**提交时校验**（用 `FormData` 拿值），不用每个字段一个 state。

适合「字段多、不需要实时反馈」的表单。

## 六、什么时候必须要受控

### 一、实时校验

```jsx
const 手机号有效 = /^1[3-9]\d{9}$/.test(手机号)
```

### 二、联动

```jsx
const 城市们 = 省份 ? 城市表[省份] : []
```

### 三、格式化

```jsx
<input
  value={金额}
  onChange={e => 设金额(格式化金额(e.target.value))}
/>
```

输入 `1000` 自动变 `1,000`。

### 四、禁用按钮

```jsx
<button disabled={!字段.名字 || !字段.价格}>提交</button>
```

## 七、一个实际的取舍

商品编辑页，20 个字段：

```jsx
// 受控（一个对象）
const [字段, 设字段] = useState(初始值)
```

**理由**：需要「改了才显示保存按钮」和「价格实时算折扣价」。

登录页，2 个字段：

```jsx
// 受控（各一个 state）
const [账号, 设账号] = useState('')
const [密码, 设密码] = useState('')
```

**理由**：要「两个都填了才能点登录」。

批量导入，一个文件：

```jsx
// 非受控（ref）
const 文件参 = useRef(null)
```

**理由**：`<input type="file">` 只能非受控。

## 八、几个坑

### 一、受控组件的值不能是 `undefined`

```jsx
<input value={字段.名字} />
```

`字段.名字` 是 `undefined` 时，React 警告：

```
Warning: A component is changing an uncontrolled input to be controlled.
```

要给初始值 `''`。

### 二、`onChange` 里用旧 state

```jsx
function 改名字(事) {
  设字段({ ...字段, 名字: 事.target.value })      // 闭包里的旧值
}
```

快速输入时可能丢字符。

用函数式更新：

```jsx
设字段(前 => ({ ...前, 名字: 事.target.value }))
```

### 三、`e.target.value` 在异步里失效

```jsx
onChange={async (e) => {
  await 某事()
  设值(e.target.value)      // e 可能已被回收
}}
```

先取出值：

```jsx
onChange={(e) => {
  const 值 = e.target.value
  void (async () => {
    await 某事()
    设值(值)
  })()
}}
```

### 四、`name` 属性忘了

```jsx
<input defaultValue="牛奶" />
```

`FormData` 拿不到没有 `name` 的字段。

## 九、一个反思

最早我给每个字段写 `useState` —— 「React 就该这样」。

二十个字段的表单写了一百多行 state 声明，改一个字段名要改三处。

改成「一个对象 + 一个通用 `改(键)` 函数」之后，二十行搞定。

**受控还是非受控，取决于「需不需要实时知道值」** —— 不需要就用 `FormData`。
""",
    标签=["React", "表单", "受控"],
)

加(
    "Next.js 的 API 路由和中间件",
    "react-next",
    "2025-01-24",
    r"""
App Router 里可以写后端接口（`route.js`），也能加中间件。

## 一、API 路由

```js
// app/api/商品/route.js
import { NextResponse } from 'next/server'

export async function GET(请求) {
  const { searchParams } = new URL(请求.url)
  const 页 = Number(searchParams.get('页') || '1')

  const 商品们 = await 数据库.查商品({ 页, 每页: 20 })

  return NextResponse.json({ 成功: true, 数据: { 列表: 商品们 } })
}

export async function POST(请求) {
  const 数据 = await 请求.json()

  if (!数据.名字) {
    return NextResponse.json(
      { 成功: false, 错误: { 信息: '缺少名字' } },
      { status: 400 },
    )
  }

  const 商品 = await 数据库.建商品(数据)
  return NextResponse.json({ 成功: true, 数据: 商品 }, { status: 201 })
}
```

**目录结构决定路径**：

```
app/api/商品/route.js           → /api/商品
app/api/商品/[编号]/route.js     → /api/商品/1
app/api/订单/route.js           → /api/订单
```

## 二、动态路由参数

```js
// app/api/商品/[编号]/route.js
export async function GET(请求, { params }) {
  const { 编号 } = await params          // Next 15+ 要 await
  const 商品 = await 数据库.取商品(Number(编号))

  if (!商品) {
    return NextResponse.json(
      { 成功: false, 错误: { 信息: '没有这个商品' } },
      { status: 404 },
    )
  }

  return NextResponse.json({ 成功: true, 数据: 商品 })
}
```

## 三、读请求头和 cookie

```js
import { cookies, headers } from 'next/headers'

export async function GET(请求) {
  const 请求头 = await headers()
  const cookie仓库 = await cookies()

  const 令牌 = cookie仓库.get('会话')?.value
  const 用户代理 = 请求头.get('user-agent')

  if (!令牌) {
    return NextResponse.json({ 成功: false }, { status: 401 })
  }
  ...
}
```

## 四、缓存控制

```js
export async function GET() {
  const 数据 = await 查()

  return NextResponse.json(数据, {
    headers: {
      'Cache-Control': 'public, max-age=60, s-maxage=300',
    },
  })
}
```

或者关掉缓存：

```js
export const dynamic = 'force-dynamic'
```

**注意**：`route.js` 默认**不缓存**（和 `page.jsx` 不同），除非显式设置。

## 五、中间件

```js
// middleware.js（项目根目录）
import { NextResponse } from 'next/server'

export function middleware(请求) {
  const 令牌 = 请求.cookies.get('会话')?.value

  // 需要登录的路径
  if (请求.nextUrl.pathname.startsWith('/我的')) {
    if (!令牌) {
      const 登录地址 = new URL('/登录', 请求.url)
      登录地址.searchParams.set('下次', 请求.nextUrl.pathname)
      return NextResponse.redirect(登录地址)
    }
  }

  // 加响应头
  const 响应 = NextResponse.next()
  响应.headers.set('X-请求标识', crypto.randomUUID().slice(0, 8))
  return 响应
}

export const config = {
  matcher: ['/我的/:path*', '/后台/:path*'],
}
```

**中间件跑在 Edge Runtime** —— 不能连数据库、不能用 Node 的 API。

只能做：

- 检查 cookie / 请求头
- 重定向 / 重写
- 加响应头

## 六、重写路径

```js
export function middleware(请求) {
  // /旧商品/1 → /商品/1
  if (请求.nextUrl.pathname.startsWith('/旧商品/')) {
    const 编号 = 请求.nextUrl.pathname.replace('/旧商品/', '')
    return NextResponse.rewrite(new URL(`/商品/${编号}`, 请求.url))
  }
}
```

`rewrite` 是「服务端改路径，浏览器地址不变」；`redirect` 是「让浏览器跳转」。

## 七、CORS

```js
// app/api/商品/route.js
export async function OPTIONS() {
  return new NextResponse(null, {
    status: 204,
    headers: {
      'Access-Control-Allow-Origin': 'https://商店.example.com',
      'Access-Control-Allow-Methods': 'GET, POST, OPTIONS',
      'Access-Control-Allow-Headers': 'Content-Type',
      'Access-Control-Allow-Credentials': 'true',
    },
  })
}
```

或者用中间件统一加。

## 八、几个坑

### 一、`params` 在 Next 15 之后是 Promise

```js
export async function GET(请求, { params }) {
  const { 编号 } = params          // Next 14 及之前
  const { 编号 } = await params    // Next 15+
}
```

### 二、`route.js` 和 `page.jsx` 不能在同一目录

```
app/商品/
├─ page.jsx          ← 页面
└─ route.js          ← 会冲突！
```

同一个路径段里只能有一个。

要分开：

```
app/商品/page.jsx
app/api/商品/route.js
```

### 三、中间件不能用 Node API

```js
import fs from 'node:fs'          // 报错：Edge Runtime 不支持
```

需要 Node API 的话在 `route.js` 里做，不在中间件里。

### 四、中间件匹配所有路径

```js
export function middleware(请求) { ... }
```

不配 `matcher` 会匹配所有请求（包括静态文件）—— 拖慢每个请求。

```js
export const config = {
  matcher: ['/((?!_next/static|_next/image|favicon.ico).*)'],
}
```

排除静态资源。

## 九、一个反思

最早我把 Next 只当「前端框架」—— 接口都写在 Django 里。

后来发现有些「和页面强相关」的接口（比如表单提交、点赞）写在 `route.js` 里更方便：不用维护两套 CORS、类型能共享、部署在一起。

**但业务逻辑重的还是要独立的服务** —— Next 的 API 路由适合「轻量、和前端绑定的接口」。
""",
    标签=["Next.js", "API路由", "中间件"],
)

输出 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_清单_42.json")
with open(输出, "w", encoding="utf-8") as f:
    json.dump(清单, f, ensure_ascii=False, indent=2)

print(f"生成 {输出}  共 {len(清单)} 篇")
总 = 0
for 项 in 清单:
    字 = len(re.sub(r"\s", "", 项["正文"]))
    总 += 字
    print(f"  {项['日期']}  {项['分类']:12} {字:5}字  {项['标题']}")
print(f"\n共 {总} 字")
