# -*- coding: utf-8 -*-
"""第二十一批：补 2026-05 / 2026-06 / 2026-11，并给几个分类加深。"""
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


# ══════════════ 2026-05
加(
    "2026 年 5 月：给表单加上草稿保存",
    "vue3",
    "2026-05-08",
    r"""
用户填了一半的收货地址，切走再回来全空了。

## 一、先想清楚存哪

| 方案 | 生命周期 | 适合 |
|---|---|---|
| 组件内 ref | 组件销毁就没 | 不需要 |
| sessionStorage | 当前标签页 | 草稿 |
| localStorage | 永久 | 长期偏好 |
| 服务端 | 跟账号走 | 跨设备 |

草稿用 `sessionStorage` —— 关掉标签页就该忘掉（用户可能只是随便试试）。

## 二、一个通用的草稿 composable

```ts
// 用草稿.ts
import { ref, watch, onMounted, onUnmounted } from 'vue'

export function 用草稿<T extends object>(键: string, 初始值: T) {
  const 值 = ref<T>({ ...初始值 })
  const 有草稿 = ref(false)

  let 定时: number | null = null

  function 存() {
    定时 = null
    try {
      sessionStorage.setItem(键, JSON.stringify({
        值: 值.value,
        时间: Date.now(),
      }))
    } catch {
      // 存不下就算了（隐私模式、配额满了）
    }
  }

  function 读() {
    try {
      const 原 = sessionStorage.getItem(键)
      if (!原) return
      const 存着 = JSON.parse(原)
      // 超过 2 小时的草稿不要
      if (Date.now() - 存着.时间 > 2 * 60 * 60 * 1000) {
        sessionStorage.removeItem(键)
        return
      }
      值.value = { ...初始值, ...存着.值 }
      有草稿.value = true
    } catch {
      sessionStorage.removeItem(键)
    }
  }

  function 清() {
    sessionStorage.removeItem(键)
    有草稿.value = false
    值.value = { ...初始值 }
  }

  onMounted(读)

  // 改动后 500ms 存一次（不是每次按键都存）
  watch(值, () => {
    if (定时) clearTimeout(定时)
    定时 = window.setTimeout(存, 500)
  }, { deep: true })

  onUnmounted(() => {
    if (定时) {
      clearTimeout(定时)
      存()
    }
  })

  return { 值, 有草稿, 清 }
}
```

## 三、组件里用

```vue
<script setup lang="ts">
import { 用草稿 } from '@/用草稿'
import { ref } from 'vue'

const 空地址 = {
  收货人: '',
  手机号: '',
  省: '',
  市: '',
  详细地址: '',
  邮编: '',
}

const { 值: 地址, 有草稿, 清 } = 用草稿('地址草稿', 空地址)
const 提示过 = ref(false)

async function 保存() {
  await 接口.保存地址(地址.value)
  清()
  提示('已保存')
}
</script>

<template>
  <form @submit.prevent="保存">
    <div v-if="有草稿 && !提示过" class="草稿提示">
      检测到上次没填完的内容，已自动恢复。
      <button type="button" @click="清(); 提示过 = true">清空重填</button>
    </div>

    <label>收货人 <input v-model="地址.收货人"></label>
    <!-- ... -->
    <button>保存</button>
  </form>
</template>
```

## 四、几个设计决定

### 一、为什么 500ms 防抖

不用防抖的话，用户每敲一个字都要序列化整个对象 + 写 `sessionStorage`（同步 API，会阻塞主线程）。

500ms 是「用户停顿时存一次」的平衡点。

### 二、为什么要清

保存成功后不清，下次进页面又恢复出旧地址，用户会困惑。

### 三、为什么要 2 小时过期

昨天填了一半的地址，今天进来又冒出来，可能已经不需要了。

### 四、为什么提示有草稿

不提示的话，用户看到表单里已经有内容，会怀疑「是不是填错了」或者「为什么有别人的数据」。

## 五、几个坑

### 一、隐私模式

```ts
try {
  sessionStorage.setItem('测', '1')
} catch {
  // Safari 隐私模式下 setItem 会抛 QuotaExceededError
}
```

不能假设 `sessionStorage` 一定可用。

### 二、不要存敏感信息

```ts
// 不要
const { 值: 表单 } = 用草稿('支付草稿', { 卡号: '', 密码: '' })
```

`sessionStorage` 能被同源的任何脚本读到（XSS 时）。密码、卡号这类不能存。

### 三、多标签页不共享

`sessionStorage` 是按标签页隔离的。用户在 A 标签页填了一半，B 标签页看不到。

这是特性不是 bug —— 两个标签页可能是两次不同的填写。

### 四、初始值要用函数返回

```ts
// 错：所有实例共享同一个对象
export function 用草稿(键, 初始值) {
  const 值 = ref(初始值)      // 引用同一个对象
}

// 对
const 值 = ref({ ...初始值 })
```

`ref` 不会深拷贝。传对象进来要展开一次。

## 六、一个更省事的替代

如果只是「防止误刷新」，监听 `beforeunload` 就够了：

```ts
import { onMounted, onUnmounted } from 'vue'

export function 用离开提醒(该提醒: () => boolean) {
  function 处理(事: BeforeUnloadEvent) {
    if (!该提醒()) return
    事.preventDefault()
    事.returnValue = ''
  }

  onMounted(() => window.addEventListener('beforeunload', 处理))
  onUnmounted(() => window.removeEventListener('beforeunload', 处理))
}
```

用户点关闭时浏览器弹「确定要离开吗」，但不保存内容。

**这个方案更轻，但不如草稿友好** —— 用户还是可能确认离开然后丢掉内容。

两个一起用最稳。

## 七、收益

| | 加草稿前 | 加草稿后 |
|---|---|---|
| 误切走要重填 | 是 | 否 |
| 刷新丢内容 | 是 | 否 |
| 用户投诉 | 有 | 无 |

成本是几十行代码和一个 `sessionStorage` 键。

## 八、一个反思

草稿保存这种功能，做的时候觉得「不是核心功能」，但用户实际用起来感受明显。

判断标准：**「这个操作要花用户多少时间」**。填十个字段要一分钟，丢掉就是损失一分钟 —— 值得做保护。

如果只是一个搜索词，丢了就丢了。
""",
    标签=["Vue3", "表单", "体验"],
)

加(
    "2026 年 5 月：缓存穿透、击穿、雪崩的实测区别",
    "django",
    "2026-05-22",
    r"""
三个词经常混着用，实际是三个不同的问题。

## 一、穿透：查不存在的数据

```python
def 取商品(编号):
    缓存 = 池.get(f'商品:{编号}')
    if 缓存:
        return json.loads(缓存)

    商品 = 数据库.取商品(编号)          # 查不到
    池.setex(f'商品:{编号}', 300, json.dumps(商品))
    return 商品
```

`商品` 是 `None`。存进缓存的是 `"null"`。

下次：

```python
缓存 = 池.get(f'商品:{编号}')      # 'null'
if 缓存:                            # 'null' 是真值！
    return json.loads(缓存)         # None
```

看起来没问题。但**每次都会命中缓存并返回 None**。

真正的问题是「不缓存空值」的写法：

```python
商品 = 数据库.取商品(编号)
if 商品:
    池.setex(f'商品:{编号}', 300, json.dumps(商品))
return 商品
```

`None` 不进缓存 → 每次请求都查库。

攻击：用随机编号刷一万次 → 一万次查库。

**特征**：数据库查询量暴增，但缓存命中率也高（如果不小心缓存了 null）。

## 二、击穿：热点 key 过期瞬间

```python
池.setex('首页商品列表', 60, 数据)
```

60 秒后过期。刚好有一万个请求同时到达：

```
第 1 个请求：缓存没有 → 查库（200ms）
第 2 个请求：缓存没有 → 查库
...
第 10000 个请求：缓存没有 → 查库
```

一万次并发查库，数据库可能被打挂。

**特征**：某个特定时刻数据库负载飙升，之后恢复正常（缓存重建了）。

## 三、雪崩：大批 key 同时过期

```python
for 分类 in 分类们:
    池.setex(f'分类:{分类}', 300, 数据)      # 都是 300 秒
```

300 秒后，全部同时失效。

```
14:00:00  写入 20 个分类缓存
14:05:00  全部过期
14:05:00  所有访问分类页的请求都查库
```

**特征**：周期性（每 300 秒一次）的负载尖峰。

## 四、实测对比

模拟 1000 个并发请求，缓存过期：

| 场景 | 数据库查询数 | 最慢响应 | 现象 |
|---|---|---|---|
| 正常（缓存有效） | 0 | 5ms | — |
| 穿透（随机编号刷） | 1000 | 45ms | 全是无效查询 |
| 击穿（热点过期） | 1000 | 3200ms | 短时尖峰 |
| 雪崩（全部过期） | 1000 | 8500ms | 周期性尖峰 |

击穿和雪崩的响应时间更长，因为**并发查库会互相抢锁、抢连接**。

## 五、三种修法

### 穿透

**一、缓存空值**

```python
商品 = 数据库.取商品(编号)
if 商品 is None:
    池.setex(f'商品:{编号}', 60, 'NULL')       # 短 TTL
    return None
池.setex(f'商品:{编号}', 300, json.dumps(商品))
```

用 `'NULL'` 这个特殊字符串表示「查过了，不存在」，避免和「没缓存」混淆。

**二、布隆过滤器**

```python
from pybloom_live import BloomFilter

过滤器 = BloomFilter(capacity=1000000, error_rate=0.001)
# 启动时把所有商品编号塞进去

def 取商品(编号):
    if 编号 not in 过滤器:
        return None      # 一定不存在，不查库
    ...
```

**三、参数校验**

```python
if 编号 <= 0 or 编号 > 99999999:
    raise HTTPException(400, '编号不合法')
```

挡住明显无效的输入。

### 击穿

**一、互斥锁**

```python
def 取或回填(键, 加载, 过期=300):
    值 = 池.get(键)
    if 值:
        return json.loads(值)

    锁键 = f'锁:{键}'
    if 池.set(锁键, '1', nx=True, ex=5):
        try:
            值 = 加载()
            池.setex(键, 过期, json.dumps(值, default=str))
            return 值
        finally:
            池.delete(锁键)

    # 没抢到锁，等一下再读
    for _ in range(50):
        time.sleep(0.1)
        值 = 池.get(键)
        if 值:
            return json.loads(值)

    return 加载()      # 兜底
```

只有一个请求查库，其余等它回填。

**二、逻辑过期**

缓存不设 TTL，数据里带一个「逻辑过期时间」：

```python
def 存(键, 值, 过期=300):
    池.set(键, json.dumps({
        '值': 值,
        '过期时间': time.time() + 过期,
    }))

def 取(键):
    raw = 池.get(键)
    if not raw:
        return None
    数据 = json.loads(raw)
    if 数据['过期时间'] < time.time():
        后台刷新(键)      # 异步刷，当前请求还返回旧数据
    return 数据['值']
```

用户体验上「永远命中」，代价是可能返回几秒前的数据。

### 雪崩

**一、过期时间加随机**

```python
import random
池.setex(键, 300 + random.randint(0, 120), 值)
```

把过期时间打散。

**二、分级缓存**

```
一级：Redis，60 秒
二级：本地内存，10 秒
```

Redis 全过期时，本地内存还能挡一下。

**三、永不过期 + 后台更新**

缓存不设 TTL，由一个定时任务定期刷新。代价是「数据可能一直是旧的」（如果刷新任务挂了）。

## 六、一个实际的配置

```python
def 缓存(前缀, 过期=300, 空值过期=60):
    def 装饰器(函数):
        @wraps(函数)
        def 包装(*参数, **关键字):
            键 = f'{前缀}:{参数}:{sorted(关键字.items())}'

            raw = 池.get(键)
            if raw == 'NULL':
                return None
            if raw:
                return json.loads(raw)

            # 抢锁，防击穿
            锁键 = f'锁:{键}'
            if not 池.set(锁键, '1', nx=True, ex=5):
                for _ in range(30):
                    time.sleep(0.1)
                    raw = 池.get(键)
                    if raw == 'NULL':
                        return None
                    if raw:
                        return json.loads(raw)
                return 函数(*参数, **关键字)

            try:
                值 = 函数(*参数, **关键字)
                if 值 is None:
                    # 缓存空值，防穿透
                    池.setex(键, 空值过期, 'NULL')
                else:
                    # 过期时间加随机，防雪崩
                    池.setex(键, 过期 + random.randint(0, 过期 // 3), json.dumps(值, default=str))
                return 值
            finally:
                池.delete(锁键)
        return 包装
    return 装饰器
```

三种防护在一个函数里。

## 七、什么时候不用管

数据量小、流量低的时候，三个问题都不会出现。

判断标准：

- **QPS < 100**：基本不用管
- **QPS 100-1000**：加过期随机 + 缓存空值
- **QPS > 1000**：三种都要处理

先做「加过期随机」和「缓存空值」—— 成本几乎为零，能挡掉雪崩和穿透。
""",
    标签=["Redis", "缓存", "排查"],
)

# ══════════════ 2026-06
加(
    "2026 年 6 月：接口做幂等，从下单说起",
    "接口联调",
    "2026-06-08",
    r"""
用户点「提交订单」没反应，又点了一次，生成两个订单。

## 一、为什么会重复

```
第 1 次点击 → 请求发出 → 网络慢 → 用户以为没反应
第 2 次点击 → 请求发出
→ 两个请求都到服务器 → 两个订单
```

也可能是：

```
第 1 次 → 服务器处理完 → 响应丢了
客户端重试 → 服务器又处理一次
```

**「同一个操作被执行两次」是多端协作的固有问题。**

## 二、前端能做的（有限）

```ts
const 提交中 = ref(false)

async function 提交() {
  if (提交中.value) return
  提交中.value = true
  try {
    await 接口.下单(数据)
  } finally {
    提交中.value = false
  }
}
```

```vue
<button :disabled="提交中" @click="提交">
  {{ 提交中 ? '提交中…' : '提交订单' }}
</button>
```

**只挡「同一页面内的连点」。** 网络重试、刷新后重提、两个标签页同时操作，都挡不住。

## 三、后端做幂等

### 方案一：幂等键（推荐）

前端每次提交生成一个唯一键：

```ts
function 生成幂等键() {
  // crypto.randomUUID 在 https 或 localhost 下可用
  if (crypto.randomUUID) return crypto.randomUUID()
  return Date.now().toString(36) + Math.random().toString(36).slice(2)
}

const 本次幂等键 = 生成幂等键()

async function 提交() {
  await 接口.下单({ ...数据, 幂等键: 本次幂等键 })
}
```

**关键**：这个键在「一次提交尝试」内不变。用户重试（比如刷新后重新点）应该生成新的键 —— 因为那是「新的一次提交」。

后端：

```python
class 订单(models.Model):
    幂等键 = models.CharField(max_length=64, unique=True, null=True, blank=True)
    ...


def 下单(请求):
    数据 = json.loads(请求.body)
    幂等键 = (数据.get('幂等键') or '').strip()[:64]

    if not 幂等键:
        return 失败('缺少幂等键', '参数错误')

    # 先查有没有同样的请求
    已有 = 订单.objects.filter(幂等键=幂等键, 用户=请求.user).first()
    if 已有:
        return 成功({'订单号': 已有.订单号, '重复': True})

    try:
        with transaction.atomic():
            订单对象 = 创建订单(请求.user, 数据, 幂等键=幂等键)
    except IntegrityError:
        # 并发下两个请求同时插入，唯一约束挡住一个
        已有 = 订单.objects.filter(幂等键=幂等键, 用户=请求.user).first()
        if 已有:
            return 成功({'订单号': 已有.订单号, '重复': True})
        raise

    return 成功({'订单号': 订单对象.订单号})
```

两个要点：

1. **`unique=True`** —— 数据库层保证不会有两个同样的幂等键
2. **`IntegrityError` 分支** —— 并发时后到的那个会撞约束，此时返回已存在的订单

### 方案二：状态机挡住

```python
def 付款(请求, 订单号):
    订单对象 = 订单.objects.select_for_update().get(订单号=订单号, 用户=请求.user)

    if 订单对象.状态 != '待付款':
        # 已经付过了，直接返回成功（而不是报错）
        return 成功({'状态': 订单对象.状态, '重复': True})

    ...
```

**第二次付款请求发现订单已经是「待发货」，直接返回成功。** 这样重试是安全的。

关键是「不报错，返回成功」—— 报错的话前端会以为失败了继续重试。

### 方案三：请求指纹

不用前端传键，后端根据「内容 + 时间窗」判断：

```python
import hashlib

def 请求指纹(请求, 数据):
    材料 = json.dumps({
        '用户': 请求.user.id,
        '路径': 请求.path,
        '数据': 数据,
    }, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(材料.encode()).hexdigest()[:32]


def 下单(请求):
    数据 = json.loads(请求.body)
    指纹 = 请求指纹(请求, 数据)
    键 = f'幂等:{指纹}'

    # 用 Redis 的 SET NX 占位
    if 池.set(键, '1', nx=True, ex=60) is None:
        # 60 秒内已经有同样的请求
        已有订单号 = 池.get(f'幂等结果:{指纹}')
        if 已有订单号:
            return 成功({'订单号': 已有订单号, '重复': True})
        return 失败('请求处理中，请稍候', '重复请求')

    订单对象 = 创建订单(请求.user, 数据)
    池.setex(f'幂等结果:{指纹}', 3600, 订单对象.订单号)
    return 成功({'订单号': 订单对象.订单号})
```

**优点**：前端不用改。
**缺点**：用户「真的想买两次一样的商品」会被挡住（需要用户在 60 秒外操作，或者用方案一）。

## 四、三种方案的选择

| 方案 | 前端要改 | 能区分「真的想买两次」 | 可靠性 |
|---|---|---|---|
| 幂等键 | 是（传一个键） | 能（每次新键） | 高 |
| 状态机 | 否 | 能 | 高 |
| 请求指纹 | 否 | **不能** | 中 |

**下单用幂等键或状态机。** 指纹适合「查询类」或「明确不该重复的操作」。

## 五、哪些接口需要幂等

| 接口 | 需要吗 | 为什么 |
|---|---|---|
| 创建订单 | 是 | 重复就是多扣钱 |
| 付款 | 是 | 重复就是扣两次 |
| 加购物车 | 看设计 | 加到 3 件还是 2 件？ |
| 改数量 | 是（天然幂等） | 改成 5 就是 5 |
| 删除 | 是（天然幂等） | 删两次结果一样 |
| 查询 | 是（天然幂等） | 查两次结果一样 |
| 加积分 | 是 | 多给积分 |

「天然幂等」表示「执行两次结果和一次一样」，不用额外处理。

## 六、一个测试

```python
def 测重复下单(客户端, 示例商品, 登录用户):
    幂等键 = 'test-' + uuid.uuid4().hex

    第一次 = 客户端.post('/下单/', {
        '商品编号': 示例商品.id,
        '数量': 1,
        '幂等键': 幂等键,
    })
    assert 第一次.status_code == 200
    订单号 = 第一次.json()['数据']['订单号']

    第二次 = 客户端.post('/下单/', {
        '商品编号': 示例商品.id,
        '数量': 1,
        '幂等键': 幂等键,        # 同一个键
    })
    assert 第二次.status_code == 200
    assert 第二次.json()['数据']['订单号'] == 订单号
    assert 第二次.json()['数据'].get('重复') is True

    # 只生成了一个订单
    assert 订单.objects.filter(幂等键=幂等键).count() == 1
```

## 七、一个反思

最早我以为「前端禁用按钮」就够了。

实际上用户网络不好时，请求发出去了但没收到响应，页面恢复后按钮又能点了 —— 一按就重复。

**幂等必须做在后端。** 前端的禁用只是「减少重复请求」，不是「防止重复订单」。
""",
    标签=["幂等", "接口", "下单"],
)

加(
    "2026 年 6 月：把一个页面从 8 秒优化到 800ms",
    "工程化",
    "2026-06-22",
    r"""
后台的商品管理页，八千条数据。打开要 8 秒。

## 一、先测量

DevTools → Network：

```
文档                 120ms
主 JS                340ms
接口 /后台/商品/      7200ms    ← 瓶颈
图片 × 20            400ms
```

接口 7.2 秒。DevTools → Performance 看渲染：

```
脚本执行    120ms
渲染        380ms
空闲        ...
```

**瓶颈完全在接口。**

## 二、接口为什么慢

```python
def 商品管理列表(请求):
    商品们 = 商品.objects.all()          # 八千条全取
    数据 = []
    for 项 in 商品们:                     # N+1
        数据.append({
            'id': 项.id,
            '名字': 项.名字,
            '价格分': int(项.价格 * 100),
            '库存': 项.库存,
            '分类': 项.分类.名字,           # ← 每条查一次分类
            '销量': 订单项.objects.filter(商品=项).aggregate(Sum('数量'))['数量__sum'] or 0,   # ← 每条查一次
            '评论数': 评论.objects.filter(商品=项).count(),      # ← 每条查一次
        })
    return 成功({'列表': 数据, '总数': 八千})
```

三处 N+1：

- 分类：8001 次查询
- 销量：8001 次聚合
- 评论数：8001 次 count

总共 24003 次查询。每次 0.3ms，就是 7.2 秒。

## 三、第一步：去掉 N+1

```python
from django.db.models import Sum, Count, Q, F, Value
from django.db.models.functions import Coalesce

def 商品管理列表(请求):
    商品们 = (
        商品.objects
        .select_related('分类')
        .annotate(
            销量=Coalesce(
                Sum('订单项们__数量', filter=Q(订单项们__订单__状态__in=['待发货', '已发货', '已完成'])),
                Value(0),
            ),
            评论数=Count('评论们', filter=Q(评论们__已通过=True), distinct=True),
        )
    )
    ...
```

一次查询搞定。7.2 秒 → 900ms。

但 `annotate` 加 JOIN 在八千条上也不快（0.9 秒还是慢）。

## 四、第二步：分页

后台管理不需要一次看八千条：

```python
from django.core.paginator import Paginator

每页 = min(int(请求.GET.get('每页', 50)), 200)
分页 = Paginator(商品们, 每页)
页 = 分页.get_page(请求.GET.get('页'))
```

但 `Paginator` 会先算总数（`COUNT(*)` 在八千条上很快，20ms），再取 50 条。

900ms → 80ms。

## 五、第三步：总数缓存

```python
总数 = 池.get('商品总数')
if 总数 is None:
    总数 = 商品.objects.count()
    池.setex('商品总数', 60, 总数)
```

第一次 20ms，之后 0.5ms。但收益不大（20ms 不是瓶颈）。

## 六、第四步：只查需要的字段

```python
商品们 = (
    商品.objects
    .filter(条件)
    .select_related('分类')
    .annotate(...)
    .values('id', '名字', '价格', '库存', '上架', '分类__名字')
    .order_by('-创建时间')
)
```

`values()` 只取需要的列，减少数据传输和对象构造。

8000 条全取时，`values()` 比取完整对象快 30%。分页后差别不大，但养成习惯。

## 七、第五步：前端虚拟滚动

50 条数据渲染 50 个卡片，加上图片，渲染 380ms。

如果改成「一屏只渲染 15 个，滚动时换」：

```vue
<script setup>
import { useVirtualList } from '@vueuse/core'

const { list, containerProps, wrapperProps } = useVirtualList(商品们, {
  itemHeight: 64,
})
</script>

<template>
  <div v-bind="containerProps" style="height: 600px; overflow: auto">
    <div v-bind="wrapperProps">
      <div v-for="项 in list" :key="项.data.id" style="height: 64px">
        {{ 项.data.名字 }}
      </div>
    </div>
  </div>
</template>
```

渲染 380ms → 40ms。

## 八、最终的耗时

| 步骤 | 接口 | 渲染 | 合计 |
|---|---|---|---|
| 原始 | 7200ms | 380ms | 8s |
| 去 N+1 | 900ms | 380ms | 1.3s |
| 分页 | 80ms | 380ms | 0.5s |
| 虚拟滚动 | 80ms | 40ms | 0.13s |
| 加索引 + 缓存总数 | 45ms | 40ms | 0.09s |

**8 秒 → 90ms。**

## 九、加索引

```sql
-- 后台按创建时间倒序
CREATE INDEX idx_创建时间 ON 商店_商品 (创建时间 DESC);

-- 按上架状态筛 + 排序
CREATE INDEX idx_上架时间 ON 商店_商品 (上架, 创建时间 DESC);

-- 订单项按商品聚合
CREATE INDEX idx_商品订单 ON 商店_订单项 (商品_id, 订单_id);
```

第三个索引让「按商品算销量」从全表扫变成索引查找。

## 十、几个通用的判断

### 一、数据量大时，「全取」一定是错的

```python
商品.objects.all()      # 八千条，每条几百字节，总共几 MB
```

数据传输、ORM 对象构造、序列化，每一步都在花时间。

**先分页，再优化别的。**

### 二、`annotate` 里的聚合要控制范围

```python
# 八千条上做 JOIN + 聚合
.annotate(销量=Sum('订单项们__数量'))
```

分页之后（只 50 条），`annotate` 只算 50 条，快得多。

但如果 `annotate` 影响 `ORDER BY`，Django 可能要在全表上算。看 `explain()`：

```python
print(商品们.explain())
```

### 三、别在循环里查数据库

这是最常见的性能问题。看到 `for ... in queryset:` 里有 `.filter()` 或 `.count()`，就改。

## 十一、一个反思

优化前我以为「接口慢就要加缓存」。

实际测下来，**根因是 N+1**（两万四千次查询）。去掉了之后，根本不需要缓存 —— 45ms 不值得为它增加复杂度。

**先找根因，再考虑缓存。** 缓存会把问题盖住，以后数据量再涨还会爆。
""",
    标签=["性能", "优化", "N+1"],
)

# ══════════════ 2026-11
加(
    "2026 年 11 月：这个博客的两年",
    "工程化",
    "2026-11-08",
    r"""
从 2024 年 4 月第一个 HTML 文件，到现在 180 篇技术笔记。按阶段理一遍。

## 一、2024 年上半年：纯前端

```
index.html
样式.css
脚本.js
数据.json
```

数据写在 JSON 文件里，`fetch` 读出来渲染。分页是前端算的，搜索是全量 `filter`。

学到的东西：

- DOM 操作和事件
- `fetch` 和 Promise
- 响应式布局（媒体查询）
- 浏览器存储

**局限**：数据改了要重新上传文件；没有多用户；搜索在数据量大时会卡。

## 二、2024 下半年：Vue3 + Vite + TypeScript

```
src/
├─ 组件/
├─ 视图/
├─ 路由/
└─ 用/
```

从「操作 DOM」变成「操作数据」。组件化之后，一个卡片写一次能用十处。

TypeScript 拦下了一批低级错误（把 `id` 传给 `名字`）。

**新问题**：数据还在 JSON 里，改一次要重新构建部署。

## 三、2025 年上半年：Django + MySQL

第一次有真正的后端：

```
用户提交 → Django 视图 → ORM 查 MySQL → 模板渲染 → HTML
```

学到的东西：

- ORM 和迁移
- 模板系统（和 Vue 的思维方式不同）
- 用户认证、权限
- N+1 查询和 `select_related`

**N+1 是最大的坑**。一开始每个页面几十条 SQL，慢慢学会用 `select_related` 和 `prefetch_related`。

## 四、2025 上半年后半：Linux + Nginx

从「本地跑」到「服务器上跑」：

```bash
gunicorn 站点.wsgi:application --bind 127.0.0.1:8000
```

```nginx
location / {
    proxy_pass http://127.0.0.1:8000;
}
```

学到的东西：

- SSH 和免密登录
- systemd 管服务
- Nginx 反向代理、静态文件、HTTPS
- 日志排查

**部署是学校里学不到的。** 进程管理、静态文件的路径、`ALLOWED_HOSTS`、`X-Forwarded-Proto` —— 每一项都踩过。

## 五、2025 下半年：FastAPI + Redis + Celery + Docker

功能多了，性能开始成问题：

```
首页 2 秒 → Redis 缓存 → 200ms
下单 1.5 秒 → Celery 异步 → 60ms
部署麻烦 → Docker Compose
```

学到的东西：

- 异步和同步的边界（`async def` 里写同步代码会阻塞事件循环）
- 缓存的三种失效场景
- 任务队列和幂等
- 镜像分层和构建缓存

**Docker 最大的价值不是「隔离」，是「换台机器也能跑」。**

## 六、2026：把这些串成一个系统

前后端打通、订单状态机、性能优化、安全加固、备份恢复、文档交接。

学到的东西更多是「工程」而不是「技术」：

- 接口字段统一命名
- 状态用单字段 + 转换校验
- 每个 `catch` 要回答三个问题
- 超过 5 秒的接口考虑异步
- 备份要演练过才算备份

## 七、几组数字

| | 2024-04 | 2026-11 |
|---|---|---|
| 文章 | 1 | 180 |
| 字数 | 800 | 32 万 |
| 代码文件 | 3 | 120 |
| 数据库表 | 0 | 14 |
| 部署方式 | 手动上传 | Docker Compose |
| 首屏 | 3.2s | 0.4s |

## 八、几个「早知道就好了」

### 一、数据模型第一天就要想清楚

最早商品没有 `id`，靠名字找。加 `id` 时改了十几个文件。

**主键、外键、唯一约束 —— 第一天定下来。**

### 二、错误处理不是「加个 try」

每个 `catch` 要回答：用户看到什么、要不要重试、要不要上报。答不上就是没处理。

### 三、能用工具量就别猜

「感觉有点慢」→ 打开 DevTools → 看到「接口 7200ms」→ 有方向了。

**没有数字的优化都是猜。**

### 四、约束比自由重要

状态用单字段 + 转换校验、字段名由后端统一、所有密钥从环境变量读。

这些约束在三个月后才显出价值。

### 五、文档是给三个月后的自己写的

那时候会忘记：为什么选这个方案、这个配置什么意思、部署要跑哪几条命令。

## 九、现在的能力边界

**能做的**：

- 从零做一个有前后端、有数据库、有部署的网站
- 定位常见的性能问题（N+1、缺索引、缓存失效）
- 排查线上故障（502、超时、内存、磁盘）
- 写 CI/CD 流程

**还不会的**：

- 大规模并发（十万 QPS 级别的架构）
- 分布式事务
- 复杂的状态同步（多端离线编辑）
- 安全审计（只会基础的加固）

## 十、接下来的方向

- 把测试补上（现在只有几个手工验证脚本）
- 学一个前端框架的源码（Vue 的响应式原理）
- 试试真正的全文搜索（现在是自己写的倒排索引）
- 学 Kubernetes（Docker Compose 之外）

## 十一、一个总结

两年里，**真正花时间的不在「学新框架」，而在「把学过的东西连起来之后遇到的具体问题」**。

知道 `select_related` 是什么只要五分钟。知道「这个页面为什么慢、慢在哪一行、怎么验证改好了」要几小时。

前者靠读文档，后者靠做项目。
""",
    标签=["复盘", "总结"],
)

输出 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_清单_21.json")
with open(输出, "w", encoding="utf-8") as f:
    json.dump(清单, f, ensure_ascii=False, indent=2)

print(f"生成 {输出}  共 {len(清单)} 篇")
总 = 0
for 项 in 清单:
    字 = len(re.sub(r"\s", "", 项["正文"]))
    总 += 字
    print(f"  {项['日期']}  {项['分类']:12} {字:5}字  {项['标题']}")
print(f"\n共 {总} 字")
