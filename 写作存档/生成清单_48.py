# -*- coding: utf-8 -*-
"""第四十八批：7 篇，凑满 300。

都在各分类日期基线之后，不点「那个时间还没学」的技术。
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


# ══════════════ Vue3（15 → 17）
加(
    "Vue3 的 provide / inject：跨层级传数据",
    "vue3",
    "2025-01-10",
    r"""
三层组件传一个配置，中间那层什么都不做也要转发 props。

## 一、问题

```vue
<!-- 甲.vue -->
<乙 :主题="主题" />

<!-- 乙.vue -->
<丙 :主题="主题" />       <!-- 只是转发 -->

<!-- 丙.vue -->
<script setup>
const props = defineProps({ 主题: String })
</script>
```

中间层「只是转发」—— 加一个要传的东西就要改三层。

## 二、`provide` / `inject`

```vue
<!-- 甲.vue -->
<script setup>
import { provide, ref, readonly } from 'vue'

const 主题 = ref('亮')
provide('主题', readonly(主题))

const 切换主题 = () => {
  主题.value = 主题.value === '亮' ? '暗' : '亮'
}
provide('切换主题', 切换主题)
</script>
```

```vue
<!-- 丙.vue（任意深度的后代） -->
<script setup>
import { inject } from 'vue'

const 主题 = inject('主题', '亮')          // 第二参数是默认值
const 切换主题 = inject('切换主题', () => {})
</script>

<template>
  <button @click="切换主题">{{ 主题 }}</button>
</template>
```

**中间层完全不用改。**

## 三、`readonly` 为什么重要

```js
provide('主题', 主题)              // 后代能直接改
provide('主题', readonly(主题))    // 后代改了会警告
```

**不包 `readonly` 的话**，任何后代都能 `主题.value = '暗'` —— 数据流变成「谁都能改」。

包上之后：

```
[Vue warn] Set operation on key "value" failed: target is readonly.
```

## 四、要改就提供「改的方法」

```js
provide('主题', readonly(主题))
provide('设主题', (值) => { 主题.value = 值 })
```

后代调 `设主题('暗')` —— 改动集中在一个地方（能加校验、能打日志）。

## 五、用 Symbol 做 key

```js
// 键.ts
export const 主题键 = Symbol('主题')
export const 设主题键 = Symbol('设主题')
```

```js
provide(主题键, readonly(主题))
```

```js
const 主题 = inject(主题键)
```

**好处**：不会和别人的 `'主题'` 冲突；IDE 能跳转。

**坏处**：要多一个文件。

小项目用字符串够，大型项目或写组件库用 Symbol。

## 六、一个实际的用法

商品详情页有十几个子组件，都要知道「当前商品」：

```vue
<!-- 商品详情.vue -->
<script setup>
import { provide, readonly } from 'vue'

const 商品 = ref(null)
const 已选规格 = ref({})

provide('当前商品', readonly(商品))
provide('当前规格', readonly(已选规格))
provide('选规格', (规格名, 选项) => {
  已选规格.value = { ...已选规格.value, [规格名]: 选项 }
})
</script>

<template>
  <图片轮播 />
  <基本信息 />
  <规格选择 />
  <价格显示 />
  <底部操作栏 />
</template>
```

五个子组件直接 `inject('当前商品')`，不用层层传。

## 七、`inject` 的默认值

```js
const 主题 = inject('主题', '亮')
```

**第二参数是「找不到时的默认值」** —— 让组件能在「没有 Provider」时也能用（比如单独测试）。

```js
// 要区分「没提供」和「提供了 undefined」
const 主题 = inject('主题', Symbol('没提供'))
if (typeof 主题 === 'symbol') {
  // 没提供
}
```

或者用工厂函数：

```js
const 主题 = inject('主题', () => ref('亮'))()
```

## 八、几个坑

### 一、`inject` 不能在 `setup` 之外调

```js
// 错：在事件处理函数里
function 点() {
  const 主题 = inject('主题')      // 警告：inject() can only be used inside setup()
}
```

`inject` 必须在 `setup` 的**同步执行阶段**调用。

### 二、改 `readonly` 的 ref 不报错但无效

```js
const 主题 = inject('主题')
主题.value = '暗'      // 警告 + 不生效
```

### 三、跨组件通信不适合用 provide

```js
// 兄弟组件之间
provide('消息', ...)      // 兄弟之间没有父子关系 —— provide 传不过去
```

**兄弟之间用状态库（Pinia）或者事件总线。**

### 四、`provide` 的值不是响应式时会「快照」

```js
provide('配置', { 每页: 20 })      // 普通对象
```

后代改了对象属性能看到（同一引用），但**替换整个对象不会同步**。

```js
provide('配置', readonly(配置ref))      // 用 ref
```

## 九、一个判断

```
父子之间（1-2 层）？        → props / emit
跨多层、且「大家都需要」？    → provide / inject
兄弟、或全局？              → Pinia
只是「传个回调」？           → provide 一个函数
```

**provide / inject 的定位是「依赖注入」** —— 像「主题」「当前用户」「i18n」这种「整个子树都需要」的东西。

## 十、一个反思

最早我用 props 一层层传 —— 「显式更清楚」。

一个五层的组件树要传「当前用户」—— 中间三层都加了 `用户` prop（自己都不用）。

改成 provide / inject 之后，中间层干净了。

**「显式」的价值在「一两层」时成立** —— 层数多了，转发本身就是噪音。
""",
    标签=["Vue3", "provide", "inject"],
)

加(
    "Vue3 的异步组件和 Suspense",
    "vue3",
    "2025-01-18",
    r"""
一个富文本编辑器 300KB —— 不该在首屏加载。

## 一、`defineAsyncComponent`

```vue
<script setup>
import { defineAsyncComponent } from 'vue'

const 富文本编辑器 = defineAsyncComponent(
  () => import('@/组件/富文本编辑器.vue')
)
</script>

<template>
  <富文本编辑器 v-if="编辑中" />
</template>
```

**`v-if` 为真时才下载那个 chunk。**

## 二、带加载和错误状态

```js
const 富文本编辑器 = defineAsyncComponent({
  loader: () => import('@/组件/富文本编辑器.vue'),
  加载中: 骨架,
  出错: 错误提示,
  延迟: 200,        // 200ms 内加载完就不显示加载态（避免闪烁）
  超时: 10000,      // 10 秒还没加载完就报错
  onError(错, 重试, 失败, 尝试次数) {
    if (尝试次数 <= 3) {
      重试()
    } else {
      失败()
    }
  },
})
```

`onError` 的第四个参数是「第几次失败」—— 能做「重试 3 次后放弃」。

## 三、路由懒加载

```ts
const 路由们 = [
  { path: '/', component: () => import('@/视图/首页.vue') },
  { path: '/商品', component: () => import('@/视图/商品列表.vue') },
  { path: '/后台', component: () => import('@/视图/后台.vue') },
]
```

**首屏只下载首页那个 chunk。**

## 四、`Suspense`

```vue
<template>
  <Suspense>
    <template #default>
      <异步组件 />
    </template>
    <template #fallback>
      <骨架 />
    </template>
  </Suspense>
</template>
```

`Suspense` 会等「异步组件的 setup 里的 await」完成，期间显示 `fallback`。

```vue
<!-- 异步组件.vue -->
<script setup>
const 商品们 = await 接口.取商品们()      // setup 里的顶层 await
</script>
```

**这是 `<script setup>` 的「异步 setup」** —— `Suspense` 会等它。

## 五、`Suspense` 的坑

```vue
<Suspense>
  <组件甲 />
  <组件乙 />
</Suspense>
```

**多个子组件时，只等第一个 `await`**（或者更准确：只要有一个 resolve 就结束）—— 不是「全部完成」。

要「全都完成才显示」，得自己包一层：

```vue
<!-- 全等.vue -->
<script setup>
const props = defineProps({ 组件们: Array })
await Promise.all(props.组件们.map(c => c.准备?.()))
</script>
```

**`Suspense` 目前还是实验性 API** —— API 可能变，错误处理也不完善（子组件报错会直接冒到上层）。

**生产项目谨慎用**。用「`defineAsyncComponent` + 加载态」更稳。

## 六、一个实际的划分

```ts
// 首屏必用：直接 import
import 顶栏 from '@/组件/顶栏.vue'
import 商品卡 from '@/组件/商品卡.vue'

// 交互后才用：异步
const 弹窗 = defineAsyncComponent(() => import('@/组件/弹窗.vue'))
const 图表 = defineAsyncComponent(() => import('@/组件/图表.vue'))

// 路由级：懒加载
{ path: '/后台', component: () => import('@/视图/后台.vue') }
```

## 七、prefetch：提前下载

```ts
// 首屏加载完之后，空闲时预取「可能要用」的
import { onMounted } from 'vue'

onMounted(() => {
  requestIdleCallback(() => {
    import('@/视图/后台.vue')      // 只是下载，不渲染
  })
})
```

用户点「后台」时 chunk 已经在缓存里 —— 秒开。

**小心**：预取太多会抢带宽，反而拖慢首屏。

## 八、几个坑

### 一、`defineAsyncComponent` 不能直接用在 `v-if` 的表达式里

```vue
<template>
  <component :is="条件 ? defineAsyncComponent(...) : 另一个" />
</template>
```

要在 `script` 里定义好。

### 二、异步组件的 `ref`

```vue
<异步组件 ref="参" />
```

```js
const 参 = ref(null)
onMounted(() => {
  // 可能还是 null（组件还没加载完）
})
```

要等：

```js
watch(参, (值) => {
  if (值) 值.某个方法()
})
```

### 三、SSR 时异步组件会「闪」

服务端渲染时异步组件还没加载 —— 客户端接管时会重建。

**用 `<Suspense>` 或者只在客户端用**（`<ClientOnly>`）。

### 四、chunk 太碎

```js
const 甲 = defineAsyncComponent(() => import('@/组件/甲.vue'))
const 乙 = defineAsyncComponent(() => import('@/组件/乙.vue'))
// ... 20 个
```

20 个小 chunk —— 每次都是独立请求（HTTP/2 下还行，HTTP/1.1 下很慢）。

**按「功能块」拆，不是按「组件」拆。**

## 九、一个反思

最早我把所有组件都直接 `import` —— 「简单」。

后台管理页的图表库（ECharts，约 1MB）被打进了首屏 bundle —— 用户看首页也要下 1MB。

改成异步之后，首屏从 1.2MB 降到 180KB。

**「用户实际会不会用到」是拆分的标准** —— 首屏不用的一律异步。
""",
    标签=["Vue3", "异步组件", "Suspense"],
)

# ══════════════ Python（14 → 16）
加(
    "Python 的字符串格式化：f-string 的几个细节",
    "python",
    "2025-03-28",
    r"""
`f'{值}'` 用得多，但格式化选项很少用全。

## 一、基本

```python
名字 = '牛奶'
价格 = 10.5

print(f'{名字} {价格}')              # 牛奶 10.5
print(f'{名字=} {价格=}')            # 名字='牛奶' 价格=10.5（调试用）
```

`f'{值=}'`（Python 3.8+）会自动带上变量名 —— 调试时很省。

## 二、数字格式

```python
值 = 1234.5678

f'{值:.2f}'        # '1234.57'（两位小数）
f'{值:.0f}'        # '1235'（四舍五入）
f'{值:,.2f}'       # '1,234.57'（千分位）
f'{值:e}'          # '1.234568e+03'（科学计数）
f'{值:%}'          # '123456.780000%'（自动乘 100）
f'{值:.1%}'        # '123456.8%'

整数 = 42
f'{整数:05d}'      # '00042'（补零到 5 位）
f'{整数:x}'        # '2a'（十六进制）
f'{整数:o}'        # '52'（八进制）
f'{整数:b}'        # '101010'（二进制）
```

## 三、金额格式化

```python
价格分 = 1050

f'{价格分 / 100:.2f}'          # '10.50'
f'¥{价格分 / 100:,.2f}'        # '¥10.50'
```

**用「分」存，显示时除 100** —— 避免浮点误差。

## 四、对齐和宽度

```python
f'{"左":<10}|'      # '左         |'（左对齐，宽 10）
f'{"中":^10}|'      # '    中    |'（居中）
f'{"右":>10}|'      # '        右|'（右对齐）
f'{"填":*^10}|'     # '****填*****|'（用 * 填充）
```

**中文字符宽度问题**：

```python
f'{"牛奶":<10}|'    # '牛奶        |'（看起来是 8 个空格，但实际宽度更宽）
```

Python 按「字符数」算，中文在终端里占 2 个字符宽度 —— 对齐会偏。

要按「显示宽度」对齐要用库（`wcwidth`）：

```python
from wcwidth import wcswidth, wcswidth

def 补齐(文本, 宽度):
    差 = 宽度 - wcswidth(文本)
    return 文本 + ' ' * max(0, 差)
```

## 五、日期格式化

```python
from datetime import datetime

现在 = datetime.now()

f'{现在:%Y-%m-%d}'              # '2025-03-28'
f'{现在:%Y-%m-%d %H:%M:%S}'     # '2025-03-28 14:30:00'
f'{现在:%Y年%m月%d日}'          # '2025年03月28日'
```

**直接用 `strftime` 的格式符** —— 不用 `.strftime()`。

## 六、嵌套和表达式

```python
商品们 = [{'名字': '牛奶', '价格分': 1050}]

f'{len(商品们)} 个商品'                    # '1 个商品'
f'{商品们[0]["名字"]}'                      # '牛奶'
f'{10.5 * 2:.2f}'                          # '21.00'
f'{名字.upper()}'                          # '牛奶'.upper()
```

**f-string 里能放任意表达式** —— 但复杂表达式会难读。

**别在 f-string 里做副作用**：

```python
f'{列表.pop()}'      # 能跑，但「格式化时改了数据」很危险
```

## 七、多行 f-string（3.12+）

```python
# Python 3.12 之前：引号不能嵌套
f'{商品["名字"]}'      # 报错（外层单引号，内层也单引号）

# 3.12 之后可以
f'{商品["名字"]}'
```

3.12 之前要：

```python
f"{商品['名字']}"      # 外层双引号
```

## 八、性能

```python
# 一万次循环里
结果 = f'{甲} {乙} {丙}'
```

f-string 比 `%` 和 `.format()` 快（编译成字节码，不走格式化函数调用）。

| 方式 | 相对耗时 |
|---|---|
| f-string | 1.0 |
| `'%s' % 值` | 1.3 |
| `'{}'.format(值)` | 1.8 |
| `''.join()` | 0.9（大量拼接时） |

**大量字符串拼接用 `''.join(列表)`** —— 比 `+=` 快得多（`+=` 每次都创建新字符串）。

## 九、几个坑

### 一、`!r` 和 `!s`

```python
名字 = '牛奶'

f'{名字}'        # '牛奶'
f'{名字!r}'      # "'牛奶'"（repr，带引号）
f'{名字!s}'      # '牛奶'（str）
```

**调试时用 `!r`** —— 能看出「字符串里有空格」。

### 二、`{}` 字面量要写两次

```python
f'{{"键": {值}}}'      # '{"键": 10}'
```

f-string 里的 `{` 和 `}` 要 `{{` `}}` —— 转义。

**写 JSON 字符串时很容易漏。**

### 三、`=` 和 `:` 一起用

```python
价格 = 10.5
f'{价格=:.2f}'      # '价格=10.50'（3.8+）
```

### 四、`%` 格式化里的 `%%`

```python
'100%% 完成' % ()      # '100% 完成'
```

f-string 里不用转义：

```python
f'100% 完成'           # '100% 完成'
```

## 十、一个反思

最早我写：

```python
print('名字：' + 名字 + '，价格：' + str(价格))
```

改成 f-string 之后：

```python
print(f'名字：{名字}，价格：{价格:.2f}')
```

**少打字、不用 `str()`、格式控制更细。**

`f'{值=}'` 这个小功能在调试时特别省 —— 不用手写 `print('值是：', 值)`。
""",
    标签=["Python", "f-string", "格式化"],
)

加(
    "Python 的异常处理：别 try/except 一把梭",
    "python",
    "2025-04-08",
    r"""
```python
try:
    ...一百行...
except Exception:
    pass
```

这是最糟的写法 —— 出了问题什么都查不到。

## 一、只捕获「预期的」异常

```python
# 差
try:
    商品 = 商品表.objects.get(pk=编号)
except Exception:
    return None

# 好
try:
    商品 = 商品表.objects.get(pk=编号)
except 商品表.DoesNotExist:
    return None
```

**`DoesNotExist` 是「预期的」** —— 编号不存在很正常。

`Exception` 会连「数据库连不上」「字段拼错」都吞掉。

## 二、`except` 的顺序

```python
try:
    ...
except 具体异常:
    处理具体
except 父异常:
    处理父的
except Exception:
    兜底
```

**从具体到宽泛** —— 写反了的话宽泛的会先接住。

## 三、捕获后要做什么

```python
# 差：吞掉
except Exception:
    pass

# 差：只打印
except Exception as 错:
    print(错)

# 好：记录 + 采取行动
except 库存不足 as 错:
    日志.warning('库存不足 用户=%s 商品=%s', 用户id, 商品编号)
    raise
```

**每个 `except` 要回答**：

1. 记什么日志？
2. 要不要重试？
3. 给用户看什么？
4. 要不要告警？

## 四、`raise` 和 `raise ... from`

```python
# 保持原栈
except 库存不足:
    日志.warning(...)
    raise

# 换成自己的异常（保留原因）
except 库存不足 as 错:
    raise 业务异常('无法下单') from 错
```

`from 错` 让栈里显示：

```
库存不足: 牛奶只剩 2 件
The above exception was the direct cause of the following exception:
业务异常: 无法下单
```

**没有 `from` 的话，「直接原因」会变成「在处理上述异常时又发生了另一个异常」** —— 语义不同。

## 五、自定义异常

```python
class 业务异常(Exception):
    def __init__(self, 信息, 代码='', 状态=400):
        self.信息 = 信息
        self.代码 = 代码
        self.状态 = 状态
        super().__init__(信息)


class 库存不足(业务异常):
    def __init__(self, 商品名, 剩余):
        super().__init__(f'{商品名} 只剩 {剩余} 件', '库存不足', 409)
        self.商品名 = 商品名
        self.剩余 = 剩余
```

**带数据** —— 上层能拿到 `剩余` 做进一步处理。

## 六、`finally` 和 `else`

```python
try:
    数据库连接()
except 连接失败:
    处理失败()
else:
    成功处理()          # 没异常时执行
finally:
    关闭连接()          # 无论如何都执行
```

`else` 的价值：让 `try` 块尽量小（只包「可能抛错的」）。

```python
# 差：finally 里也可能抛错，把原异常盖住
try:
    危险操作()
finally:
    关闭()      # 关闭也可能失败

# 好
try:
    危险操作()
finally:
    try:
        关闭()
    except Exception:
        日志.exception('关闭失败')
```

## 七、`contextlib.suppress`

```python
from contextlib import suppress

# 差
try:
    os.remove('临时文件')
except FileNotFoundError:
    pass

# 好
with suppress(FileNotFoundError):
    os.remove('临时文件')
```

**更清楚** —— 一眼看出「就是要忽略这个异常」。

## 八、Django 视图里的统一处理

```python
# 中间件
class 异常中间件:
    def __init__(self, 取响应):
        self.取响应 = 取响应

    def __call__(self, 请求):
        try:
            return self.取响应(请求)
        except 业务异常 as 错:
            日志.info('业务异常 %s %s：%s', 请求.method, 请求.path, 错.信息)
            return JsonResponse(
                {'成功': False, '错误': {'代码': 错.代码, '信息': 错.信息}},
                status=错.状态,
            )
        except Exception:
            日志.exception('未捕获 %s %s', 请求.method, 请求.path)
            return JsonResponse(
                {'成功': False, '错误': {'代码': '内部错误', '信息': '服务出错了'}},
                status=500,
            )
```

**视图里只 `raise 业务异常(...)`** —— 不用每个视图写 try/except。

## 九、几个坑

### 一、`except` 里再抛错

```python
try:
    ...
except Exception as 错:
    日志.error(str(错))
    raise ValueError('出错了')      # 丢了原栈
```

用 `raise ValueError('出错了') from 错`。

### 二、`finally` 里的 `return`

```python
def 函数():
    try:
        return 1
    finally:
        return 2       # 覆盖了 1
```

**`finally` 里的 `return` 会吞掉异常和 return** —— 永远别这么写。

### 三、裸 `except:`

```python
try:
    ...
except:              # 连 KeyboardInterrupt 和 SystemExit 都抓
    pass
```

Ctrl+C 都不管用了。**至少写 `except Exception:`**。

### 四、异常太多层的栈

```
Traceback (most recent call last):
  File ..., line 10, in 甲
  File ..., line 20, in 乙
  ... 四十层 ...
```

真实项目里栈很深。**在「边界」记录关键信息**（用户 ID、请求路径），比栈更有用。

## 十、一个反思

最早我「怕出错」就包一层 `try/except: pass` —— 「反正不崩就行」。

结果出问题时：日志里什么都没有，用户看到「操作失败」，我完全不知道原因。

**异常处理的目的是「知道发生了什么并做出正确反应」**，不是「让程序不崩」。
""",
    标签=["Python", "异常", "错误处理"],
)

输出 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_清单_48.json")
with open(输出, "w", encoding="utf-8") as f:
    json.dump(清单, f, ensure_ascii=False, indent=2)

print(f"生成 {输出}  共 {len(清单)} 篇")
总 = 0
for 项 in 清单:
    字 = len(re.sub(r"\s", "", 项["正文"]))
    总 += 字
    print(f"  {项['日期']}  {项['分类']:12} {字:5}字  {项['标题']}")
print(f"\n共 {总} 字")
