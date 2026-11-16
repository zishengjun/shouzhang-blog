# -*- coding: utf-8 -*-
"""第二十批：加密 2026 年上半年（每月 +2 篇）+ 2025-02。"""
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


# ══════════════ 2025-02
加(
    "Python 的装饰器：从用到写",
    "python",
    "2025-02-26",
    r"""
`@app.route`、`@login_required`、`@property` 都是装饰器。自己写一个也不难。

## 一、最朴素的装饰器

```python
import time

def 计时(函数):
    def 包装(*参数, **关键字):
        起 = time.perf_counter()
        结果 = 函数(*参数, **关键字)
        耗时 = (time.perf_counter() - 起) * 1000
        print(f'{函数.__name__} 耗时 {耗时:.1f}ms')
        return 结果
    return 包装


@计时
def 算商品总价(商品们):
    return sum(项['价格'] * 项['数量'] for 项 in 商品们)
```

`@计时` 等价于 `算商品总价 = 计时(算商品总价)`。

## 二、为什么需要 functools.wraps

```python
@计时
def 算商品总价(...):
    # 算总价。

print(算商品总价.__name__)      # 包装  ← 原来的名字丢了
print(算商品总价.__doc__)       # None
```

加 `@wraps`：

```python
from functools import wraps

def 计时(函数):
    @wraps(函数)
    def 包装(*参数, **关键字):
        ...
    return 包装
```

现在 `__name__` 和 `__doc__` 保留。它对调试、文档生成、`inspect` 都重要。

## 三、带参数的装饰器

```python
def 重试(次数=3, 间隔=1):
    def 装饰器(函数):
        @wraps(函数)
        def 包装(*参数, **关键字):
            for 第 in range(次数):
                try:
                    return 函数(*参数, **关键字)
                except Exception as 错:
                    if 第 == 次数 - 1:
                        raise
                    print(f'第 {第 + 1} 次失败，{间隔} 秒后重试')
                    time.sleep(间隔)
        return 包装
    return 装饰器


@重试(次数=3, 间隔=2)
def 调外部接口(地址):
    ...
```

三层嵌套：最外层收参数，中间层收函数，最内层是实际执行的包装。

## 四、一个实际的例子：缓存

```python
from functools import wraps
import json

def 缓存(过期=60):
    def 装饰器(函数):
        @wraps(函数)
        def 包装(*参数, **关键字):
            键 = f'{函数.__name__}:{参数}:{sorted(关键字.items())}'
            缓存值 = 内存缓存.get(键)
            if 缓存值 is not None:
                值, 时间戳 = 缓存值
                if time.time() - 时间戳 < 过期:
                    return 值

            结果 = 函数(*参数, **关键字)
            内存缓存[键] = (结果, time.time())
            return 结果
        return 包装
    return 装饰器


内存缓存 = {}

@缓存(过期=300)
def 取商品(编号):
    return 数据库.查商品(编号)      # 5 分钟内同编号只查一次
```

## 五、类装饰器

```python
class 单例:
    def __init__(self, 类):
        self.类 = 类
        self.实例 = None

    def __call__(self, *参数, **关键字):
        if self.实例 is None:
            self.实例 = self.类(*参数, **关键字)
        return self.实例


@单例
class 配置:
    def __init__(self):
        self.值 = 读配置()
```

`@单例` 让 `配置()` 永远返回同一个对象。

## 六、装饰器会改变函数签名

```python
@计时
def 算(a, b):
    return a + b

import inspect
print(inspect.signature(算))
# (*参数, **关键字)     ← 原来的 (a, b) 看不到
```

`@wraps` 能修一部分，但 `inspect.signature` 还是会看到包装函数的签名。

如果框架要检查签名（比如 FastAPI 用签名生成文档），就会出问题。

修法：用 `inspect.signature` 保留原签名：

```python
from functools import wraps
import inspect

def 计时(函数):
    签名 = inspect.signature(函数)

    @wraps(函数)
    def 包装(*参数, **关键字):
        ...

    包装.__signature__ = 签名
    return 包装
```

## 七、多个装饰器的执行顺序

```python
@甲
@乙
@丙
def 函数(): ...

# 等价于
函数 = 甲(乙(丙(函数)))
```

**从下往上包装，从上往下执行。**

```python
def 甲(函数):
    def 包装():
        print('甲 前')
        函数()
        print('甲 后')
    return 包装

def 乙(函数):
    def 包装():
        print('乙 前')
        函数()
        print('乙 后')
    return 包装

@甲
@乙
def 目标():
    print('目标')

目标()
# 甲 前
# 乙 前
# 目标
# 乙 后
# 甲 后
```

## 八、一个常见的错误

```python
# 错：忘了 @wraps，或者忘了返回包装
def 计时(函数):
    def 包装(*参数, **关键字):
        ...
    # 忘了 return 包装
```

加装饰器后函数变成 `None`，调用时报 `TypeError: 'NoneType' object is not callable`。

## 九、什么时候用装饰器

| 场景 | 合适吗 |
|---|---|
| 记录耗时、日志 | 是 |
| 重试、限流 | 是 |
| 权限检查（`@login_required`） | 是 |
| 缓存 | 是 |
| 参数校验 | 看情况（框架通常有更好的方式） |
| 业务流程（下订单的几步） | **不合适**，用普通函数调用更清楚 |

最后一条：装饰器适合「横切关注点」（每个函数都要做的事），不适合「业务步骤」。

## 十、一个反思

装饰器的价值是「把和业务无关的事挪出去」。

`@计时` 让函数体只写业务逻辑，耗时统计在装饰器里。

但也不能滥用 —— 一个函数上挂五个装饰器，读代码时要逐个往上翻才知道它实际做什么。**超过三个就该考虑合并或者重构。**
""",
    标签=["Python", "装饰器"],
)

# ══════════════ 2026 上半年加密
加(
    "2026 年 1 月：Vue3 组件怎么拆",
    "vue3",
    "2026-01-20",
    r"""
商品详情页一个组件 600 行。改一处要读很久。

## 一、先看它做了什么

```vue
<!-- 商品详情.vue  608 行 -->
<template>
  <div class="详情页">
    <面包屑 />
    <图片轮播 />
    <基本信息 />       <!-- 名字、价格、库存 -->
    <规格选择 />       <!-- 颜色、尺寸 -->
    <数量选择 />
    <加购按钮 />
    <优惠券列表 />
    <评价列表 />
    <推荐商品 />
    <底部栏 />         <!-- 加购、立即购买 -->
  </div>
</template>
```

## 二、拆分的判断

**不是「行数多就拆」，是「有没有独立的关注点」。**

三个信号：

1. **有自己的状态** —— 图片轮播有「当前第几张」
2. **有自己的行为** —— 规格选择有「选中哪个规格」
3. **能独立测试** —— 优惠券列表可以单独测

按这些信号，我拆出六个子组件：

```
商品详情.vue            120 行（只负责组织）
组件/
├─ 图片轮播.vue         90 行
├─ 规格选择.vue         110 行
├─ 优惠券列表.vue       80 行
├─ 评价列表.vue         120 行
└─ 底部操作栏.vue       85 行
```

## 三、怎么传数据

### 原则一：props 只传「需要的最小集合」

```vue
<!-- 差：传整个商品对象 -->
<规格选择 :商品="商品" />

<!-- 好：只传它用的 -->
<规格选择 :规格们="商品.规格们" :已选="已选规格" @选="选规格" />
```

好处：

- 子组件不知道自己「属于」哪个页面，能复用
- props 变更有明确范围

### 原则二：事件向上，不要子改父

```vue
<!-- 子组件 -->
<script setup>
const props = defineProps({ 已选: Object })
const emit = defineEmits(['选'])

function 点(规格) {
  emit('选', 规格)
}
</script>
```

```vue
<!-- 父组件 -->
<规格选择 :已选="已选规格" @选="(规格) => 已选规格 = 规格" />
```

子组件不直接改 props（会警告）。

### 原则三：深层嵌套用 provide/inject

```vue
<!-- 商品详情.vue -->
<script setup>
provide('当前商品', readonly(商品))
provide('加购物车', 加购物车)
</script>
```

```vue
<!-- 深处某个组件 -->
<script setup>
const 商品 = inject('当前商品')
const 加购物车 = inject('加购物车')
</script>
```

**适合「跨越很多层但每层都不关心」的数据。** 不要滥用 —— 它让依赖关系变隐式。

## 四、拆分后父组件的职责

只做三件事：

1. **取数据**
2. **管共享状态**
3. **组织子组件**

```vue
<script setup>
import { ref, onMounted } from 'vue'
import { 接口 } from '@/api'

const 商品 = ref(null)
const 已选规格 = ref({})
const 数量 = ref(1)

onMounted(async () => {
  商品.value = await 接口.取商品(route.params.编号)
  // 默认选中第一个规格
  已选规格.value = Object.fromEntries(
    商品.value.规格们.map(规 => [规.名, 规.选项们[0]])
  )
})

async function 加购物车() {
  if (!完整选了规格(商品.value, 已选规格.value)) {
    提示('请选择完整规格')
    return
  }
  await 接口.加购物车(商品.value.id, 数量.value, 已选规格.value)
  提示('已加入购物车')
}
</script>

<template>
  <div v-if="商品" class="详情页">
    <面包屑 :链="商品.分类链" />
    <图片轮播 :图们="商品.图片们" />
    <基本信息 :商品="商品" />
    <规格选择 :规格们="商品.规格们" :已选="已选规格" @选="选规格" />
    <优惠券列表 :券们="商品.券们" />
    <评价列表 :商品编号="商品.id" />
    <底部操作栏
      :价格="算价(商品, 已选规格)"
      :数量="数量"
      @改数量="(n) => 数量 = n"
      @加购="加购物车"
    />
  </div>
</template>
```

## 五、拆完的收益

| | 拆分前 | 拆分后 |
|---|---|---|
| 最大文件 | 608 行 | 120 行 |
| 改「图片轮播」要读多少 | 整页 | 90 行 |
| 复用（别的页面也要轮播） | 复制粘贴 | 直接 import |
| 测试 | 只能整页测 | 每个组件单独测 |

## 六、什么时候不该拆

### 一、只有一处用、且很简单

```vue
<div class="价格">{{ 商品.价格 }}</div>
```

抽成 `价格显示.vue` 是过度设计。

### 二、拆完要传十个 props

说明「拆错了地方」。这时候该反思：是不是这些组件本来就该在一起。

### 三、状态耦合太紧

```vue
<!-- 拆开后 -->
<甲 :状态="状态" @改="状态 => ..." />
<乙 :状态="状态" @改="状态 => ..." />
<丙 :状态="状态" @改="状态 => ..." />
```

三个组件改同一个状态，事件满天飞。这种情况合并成一个更清楚。

## 七、一个折中：composable

有些逻辑不需要组件，只是「一堆相关的响应式状态」：

```ts
// 用规格选择.ts
import { ref, computed } from 'vue'

export function 用规格选择(规格们) {
  const 已选 = ref({})

  function 选(规格名: string, 选项: string) {
    已选.value = { ...已选.value, [规格名]: 选项 }
  }

  const 完整 = computed(() =>
    规格们.every(规 => 已选.value[规.名])
  )

  const 当前价 = computed(() => {
    // 不同规格组合不同价格
    ...
  })

  return { 已选, 选, 完整, 当前价 }
}
```

组件里用：

```vue
<script setup>
const { 已选, 选, 完整, 当前价 } = 用规格选择(props.规格们)
</script>
```

**逻辑抽出去，UI 还在组件里。** 比拆组件更轻。

## 八、一个反思

我最早是按「行数」拆的 —— 超过 200 行就切一半。结果切出来的组件互相依赖，比原来更难读。

后来的判断标准变成：**「这个部分能不能单独说清楚它是做什么的」**。能，就拆；不能，说明它和别的东西绑在一起。
""",
    标签=["Vue3", "组件", "重构"],
)

加(
    "2026 年 2 月：TypeScript 的类型体操值不值",
    "typescript",
    "2026-02-10",
    r"""
为了「类型安全」写了一堆 `infer`、条件类型、映射类型。半年后回看，哪些值，哪些不值。

## 一、值的：字面量联合

```ts
type 订单状态 = '待付款' | '待发货' | '已发货' | '已完成' | '已取消'

function 改状态(新状态: 订单状态) { ... }

改状态('待发货')      // 对
改状态('发货了')      // 编译报错：不能赋给 订单状态
```

**收益最大、成本最低。** 一个字符串拼错，编译时就发现。

比 `enum` 好（enum 会生成运行时代码，字面量联合不会）。

## 二、值的：从常量推导

```ts
const 订单状态们 = ['待付款', '待发货', '已发货', '已完成', '已取消'] as const
type 订单状态 = typeof 订单状态们[number]
// '待付款' | '待发货' | '已发货' | '已完成' | '已取消'
```

数组和类型只维护一处。改数组，类型自动跟着变。

用于：状态列表、分类列表、配置项。

## 三、值的：工具类型

```ts
interface 商品 {
  id: number
  名字: string
  价格分: number
  描述: string
  创建时间: string
}

// 列表页只要部分字段
type 商品摘要 = Pick<商品, 'id' | '名字' | '价格分'>

// 新增时不要 id 和创建时间
type 商品新增 = Omit<商品, 'id' | '创建时间'>

// 编辑时全部可选
type 商品改动 = Partial<商品>
```

`Pick`、`Omit`、`Partial`、`Required`、`Readonly`、`Record` —— 这六个覆盖大部分需求。

## 四、值的：判别联合

```ts
type 操作 =
  | { 类型: '加购'; 商品编号: number; 数量: number }
  | { 类型: '改数量'; 项编号: number; 数量: number }
  | { 类型: '删除'; 项编号: number }
  | { 类型: '清空' }

function 处理(操作: 操作) {
  switch (操作.类型) {
    case '加购':
      return 加购(操作.商品编号, 操作.数量)      // TS 知道这里有 商品编号
    case '改数量':
      return 改数量(操作.项编号, 操作.数量)
    case '删除':
      return 删除(操作.项编号)
    case '清空':
      return 清空()
  }
}
```

**每个分支里 TS 都能收窄到具体的形状。** 加一个新类型时，`switch` 没覆盖会报错（配合 `never` 检查）。

```ts
default: {
  const 未覆盖: never = 操作
  throw new Error(`未处理的类型：${未覆盖}`)
}
```

这个 `never` 检查很值 —— 加新类型时编译器强制你处理。

## 五、不太值的：过度复杂的条件类型

```ts
type 深路径<T, P extends string> =
  P extends `${infer K}.${infer 余}`
    ? K extends keyof T
      ? 深路径<T[K], 余>
      : never
    : P extends keyof T
      ? T[P]
      : never

type 价格类型 = 深路径<商品, '规格们.0.价格'>
```

能跑，但：

1. 报错信息读不懂（一堆 `infer` 展开）
2. 新人看不懂
3. IDE 提示变慢

**收益是「少写一个接口定义」，成本是「以后每次改都要重新理解这段」。**

## 六、不太值的：为第三方库补类型

```ts
declare module '某无类型库' {
  export interface 配置 { ... }
  export function 方法(参数: 配置): Promise<...>
}
```

如果那个库就用两三次，写 `as any` 加注释更省事。类型不全会带来假的安全感。

## 七、一个实际的对比

项目里的类型代码：

| 类型技巧 | 行数 | 收益 | 判断 |
|---|---|---|---|
| 字面量联合 | 60 | 高 | 值 |
| 常量推导 | 30 | 高 | 值 |
| Pick/Omit/Partial | 80 | 高 | 值 |
| 判别联合 | 120 | 高 | 值 |
| 泛型组件 props | 40 | 中 | 看情况 |
| 深路径类型 | 35 | 低 | 删了 |
| 类型级递归 | 60 | 低 | 删了 |
| `declare module` 补库 | 90 | 中 | 保留（两个常用库） |

删掉那 95 行之后，编译快了 0.8 秒，而且没人发现少了什么。

## 八、一个判断标准

写复杂类型之前问三个问题：

1. **它防住的是「可能发生的错误」还是「理论上的错误」？**
2. **出错时，报错信息能看懂吗？**
3. **三个月后的我能改得动吗？**

三个都答「是」才写。

## 九、类型不是越多越好

```ts
// 过度
type 用户编号 = number
type 商品编号 = number
function 取商品(编号: 商品编号): Promise<商品>

// 简单
function 取商品(编号: number): Promise<商品>
```

用 branded type 能防「传错编号」，但要写一堆转换函数：

```ts
declare const 记号: unique symbol
type 商品编号 = number & { [记号]: '商品' }
```

个人项目里，这种防护的收益远小于成本。

## 十、一个反思

最早我很喜欢写类型体操 —— 「原来 TS 能这么强」。

后来维护自己的代码才发现：**能读懂的简单类型，比读不懂的精妙类型有价值得多。**

现在我的原则：

- 类型服务于「防错」和「补全」，不服务于「炫技」
- 报错信息必须能看懂
- 任何超过 5 行的条件类型，除非有充分理由，都不写

`as` 用得少，但「写一个 20 行的 `infer` 递归」用得也少 —— 后者更难维护。
""",
    标签=["TypeScript", "类型", "取舍"],
)

加(
    "2026 年 3 月：接口字段命名统一",
    "接口联调",
    "2026-03-08",
    r"""
前端用 `price`，后端返回 `价格分`，数据库字段叫 `price_cents`。三处不一致，每次对接都要查。

## 一、先梳理现状

```python
# models.py
class 商品(models.Model):
    名字 = models.CharField(max_length=100)
    价格 = models.DecimalField(max_digits=8, decimal_places=2)
    上架 = models.BooleanField(default=True)
```

```python
# views.py —— 三种写法混在一起
return 成功({
    'id': 商品对象.id,
    'name': 商品对象.名字,           # 英文
    '价格分': int(商品对象.价格 * 100),   # 中文 + 带单位
    'is_on': 商品对象.上架,           # 英文
})
```

前端：

```ts
interface 商品 {
  id: number
  name: string
  价格分: number
  is_on: boolean
}
```

三种风格混用。

## 二、定一条规则

**所有对外字段名用中文，不用缩写，带单位。**

理由：

1. 和数据库字段、Python 变量一致（这个项目全部用中文命名）
2. 中文没有「单复数」「大小写」的歧义
3. 带单位能避免「分还是元」的误解

规则写进文档：

```markdown
## 命名约定
- 字段名用中文，不用拼音、不用缩写
- 金额字段后缀 `分`（整数）
- 时间字段后缀 `时间`（ISO 8601 字符串）
- 布尔字段用「是」「已」「可」开头
- 数量、计数类用「数」「们」
```

## 三、后端统一输出

写一个序列化函数，所有接口都用它：

```python
def 商品出参(商品对象):
    return {
        'id': 商品对象.id,
        '名字': 商品对象.名字,
        '价格分': int(商品对象.价格 * 100),
        '库存': 商品对象.库存,
        '分类': 商品对象.分类,
        '已上架': 商品对象.上架,
        '创建时间': 商品对象.创建时间.isoformat(),
    }
```

好处：

- 只有一个地方定义字段，改一处全改
- 不会出现「这个接口有 `name`，那个接口有 `名字`」

用：

```python
def 商品列表(请求):
    商品们 = 商品.objects.filter(上架=True)[:20]
    return 成功({
        '列表': [商品出参(项) for 项 in 商品们],
        '总数': 商品.objects.filter(上架=True).count(),
    })
```

## 四、前端类型跟着改

```ts
// types/api.ts
export interface 商品 {
  id: number
  名字: string
  价格分: number
  库存: number
  分类: string
  已上架: boolean
  创建时间: string
}
```

**这份类型和后端 `商品出参` 一一对应。** 改一边要改另一边。

## 五、怎么保证两边不脱节

### 一、写一个字段一致性测试

```python
# tests/test_字段.py
def 测商品出参字段(客户端, 示例商品):
    回 = 客户端.get(f'/商品/{示例商品.id}/')
    数据 = 回.json()['数据']

    必须有的字段 = {'id', '名字', '价格分', '库存', '分类', '已上架', '创建时间'}
    实际字段 = set(数据.keys())

    缺 = 必须有的字段 - 实际字段
    assert not 缺, f'缺字段：{缺}'

    多的 = 实际字段 - 必须有的字段
    assert not 多的, f'多出字段：{多的}'
```

字段多了少了都报错。

### 二、类型检查

```ts
// 如果后端能导出类型（比如用 Pydantic 生成）
// 前端自动同步
```

这个项目没用 Pydantic，手动对齐 + 测试兜底。

## 六、迁移过程

不能一次全改（前端会全部崩）。

### 第一步：后端同时返回新旧字段

```python
def 商品出参(商品对象):
    return {
        'id': 商品对象.id,
        '名字': 商品对象.名字,
        'name': 商品对象.名字,           # 旧字段，兼容
        '价格分': int(商品对象.价格 * 100),
        '库存': 商品对象.库存,
        '已上架': 商品对象.上架,
        'is_on': 商品对象.上架,          # 旧字段
    }
```

### 第二步：前端逐个页面改成新字段

```ts
// 改前
{{ 商品.name }}

// 改后
{{ 商品.名字 }}
```

一个页面一个页面改，每改完一个提交一次。

### 第三步：确认没有旧字段的使用

```bash
# 前端搜
grep -r "\.name" src/ | grep -v "node_modules"
grep -r "is_on" src/
```

### 第四步：删掉旧字段

```python
def 商品出参(商品对象):
    return {
        'id': 商品对象.id,
        '名字': 商品对象.名字,
        '价格分': int(商品对象.价格 * 100),
        '库存': 商品对象.库存,
        '已上架': 商品对象.上架,
    }
```

## 七、几个常见的命名陷阱

### 一、`status` vs `状态`

两个都有，前端不知道用哪个。

**统一用一个。** 老字段保留一段时间后删掉。

### 二、`price` 是元还是分

```json
{ "price": 19.9 }
{ "价格分": 1990 }
```

第一种要靠猜（19.9 元，还是 19.9 分？），第二种明确。

### 三、时间格式

```json
{ "created": "2026-03-08" }
{ "创建时间": "2026-03-08T10:30:00+08:00" }
```

第一种丢了时分秒和时区。统一用 ISO 8601 带时区。

### 四、布尔字段的极性

```json
{ "已删除": true }
{ "可用": false }
```

两个意思一样，但前端要判断的东西相反。

**统一用正向语义**：`已上架` 而不是 `已下架`，`可用` 而不是 `不可用`。

## 八、收益

| | 改前 | 改后 |
|---|---|---|
| 前端要记几套字段名 | 3 套 | 1 套 |
| 字段写错什么时候发现 | 运行时（undefined） | 编译时（TS 报错） |
| 新接口定义字段要多久 | 查后端代码 | 看 `types/api.ts` |
| 字段一致性测试 | 无 | 有 |

## 九、一个反思

最早我觉得「字段名随便，能用就行」。结果：

- 前端 `price`，后端 `价格分`，第一个页面显示 `undefined`
- 前端 `status`，后端 `状态`，第二个页面显示空
- 前端以为是元，后端是分，价格显示成 1990 元

**每次都是小问题，但每次都花时间排查。**

统一命名之后再没出现过这类问题。
""",
    标签=["接口", "命名", "规范"],
)

加(
    "2026 年 4 月：把 Promise 用对",
    "javascript",
    "2026-04-08",
    r"""
`await` 写在 `for` 里，十个请求串行跑了两秒。

## 一、串行 vs 并行

```ts
// 串行：每个等前一个
for (const 编号 of 编号们) {
  const 商品 = await 接口.取商品(编号)       // 200ms × 10 = 2s
  商品们.push(商品)
}

// 并行：同时发
const 商品们 = await Promise.all(
  编号们.map(编号 => 接口.取商品(编号))       // 200ms 总耗时
)
```

差十倍。

## 二、`Promise.all` 的失败行为

```ts
try {
  const 结果 = await Promise.all([甲(), 乙(), 丙()])
} catch (错) {
  // 任何一个失败就抛，其它仍在跑（但结果丢了）
}
```

**「快速失败」**。适合「三个都成功才有意义」的场景。

## 三、`Promise.allSettled`：要全部结果

```ts
const 结果们 = await Promise.allSettled([甲(), 乙(), 丙()])

结果们.forEach((结果, 序) => {
  if (结果.status === 'fulfilled') {
    console.log(`${序} 成功：`, 结果.value)
  } else {
    console.log(`${序} 失败：`, 结果.reason)
  }
})
```

适合「部分失败也能接受」：批量下架商品，有几个失败就报告几个。

## 四、`Promise.race`：谁快用谁

```ts
// 超时控制
const 结果 = await Promise.race([
  接口.取商品(编号),
  new Promise((_, 拒绝) => setTimeout(() => 拒绝(new Error('超时')), 3000)),
])
```

3 秒没返回就抛超时。但**原来的请求还在跑**，只是结果被忽略。

要真取消得用 `AbortController`：

```ts
const 控制器 = new AbortController()
const 定时 = setTimeout(() => 控制器.abort(), 3000)

try {
  const 结果 = await 接口.取商品(编号, 控制器.signal)
} finally {
  clearTimeout(定时)
}
```

## 五、`Promise.any`：第一个成功的

```ts
// 两个镜像地址，哪个先返回用哪个
const 结果 = await Promise.any([
  fetch('https://甲.example.com/数据'),
  fetch('https://乙.example.com/数据'),
])
```

全部失败才抛 `AggregateError`。

## 六、控制并发数

一百个请求同时发会把服务器打垮。限制同时跑 5 个：

```ts
async function 限并发<T>(任务们: (() => Promise<T>)[], 上限 = 5): Promise<T[]> {
  const 结果们: T[] = new Array(任务们.length)
  let 下一个 = 0

  async function 工人() {
    while (true) {
      const 序号 = 下一个++
      if (序号 >= 任务们.length) return
      结果们[序号] = await 任务们[序号]()
    }
  }

  await Promise.all(Array.from({ length: 上限 }, 工人))
  return 结果们
}
```

用：

```ts
const 商品们 = await 限并发(
  编号们.map(编号 => () => 接口.取商品(编号)),
  5
)
```

五个工人轮流领任务，同时最多 5 个在跑。

## 七、`for await` 处理异步迭代

```ts
async function* 逐页取() {
  let 页 = 1
  while (true) {
    const 数据 = await 接口.取商品们({ 页 })
    if (!数据.列表.length) return
    yield 数据.列表
    页++
  }
}

for await (const 列表 of 逐页取()) {
  console.log(`这一页 ${列表.length} 条`)
}
```

适合「不知道有多少页，一直取到空」。

## 八、一个常见的坑：忘了 await

```ts
async function 加载() {
  接口.取商品()             // 忘了 await
  console.log(商品们.value)  // 还是旧的
}
```

现在有 `no-floating-promises` 规则能抓：

```json
{
  "rules": {
    "@typescript-eslint/no-floating-promises": "error"
  }
}
```

## 九、另一个坑：在 map 里忘了返回

```ts
// 错：箭头函数用 {} 没 return
const 结果们 = await Promise.all(
  编号们.map(编号 => {
    接口.取商品(编号)          // undefined
  })
)
// 结果们 = [undefined, undefined, ...]

// 对
const 结果们 = await Promise.all(
  编号们.map(编号 => 接口.取商品(编号))
)
```

第二个坑很容易犯，因为 `map(x => { ... })` 和 `map(x => ...)` 差别只有一个括号。

## 十、一个实际的优化

商品详情页要取四样东西：

```ts
// 之前：串行
const 商品 = await 接口.取商品(编号)              // 200ms
const 评价 = await 接口.取评价(编号)              // 300ms
const 券们 = await 接口.取可用券(编号)            // 150ms
const 推荐 = await 接口.取推荐(编号)              // 250ms
// 总 900ms
```

```ts
// 之后：并行
const [商品, 评价, 券们, 推荐] = await Promise.all([
  接口.取商品(编号),
  接口.取评价(编号),
  接口.取可用券(编号),
  接口.取推荐(编号),
])
// 总 300ms（最慢的那个）
```

三倍提升，改三行。

## 十一、什么时候不能并行

- **有依赖**：第二个请求要用第一个的返回值
- **要顺序**：先扣库存再生成订单
- **怕压垮后端**：并行十个请求，后端可能扛不住

第三点要注意 —— 前端优化不该变成对服务器的攻击。

## 十二、一个检查清单

```
[ ] 多个独立请求用 Promise.all / allSettled
[ ] 需要部分成功用 allSettled
[ ] 每个请求都有 await 或者 catch
[ ] 有超时控制（AbortController 或 race）
[ ] 数量多时限制并发
[ ] for 循环里有 await 的地方，确认是真的需要串行
```

最后一条最值 —— **大部分「for 里 await」都是可以改成并行的**。
""",
    标签=["JavaScript", "Promise", "异步"],
)

输出 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_清单_20.json")
with open(输出, "w", encoding="utf-8") as f:
    json.dump(清单, f, ensure_ascii=False, indent=2)

print(f"生成 {输出}  共 {len(清单)} 篇")
总 = 0
for 项 in 清单:
    字 = len(re.sub(r"\s", "", 项["正文"]))
    总 += 字
    print(f"  {项['日期']}  {项['分类']:12} {字:5}字  {项['标题']}")
print(f"\n共 {总} 字")
