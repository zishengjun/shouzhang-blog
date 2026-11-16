# -*- coding: utf-8 -*-
"""第十一批：补齐稀疏月份的日常技术笔记（2024-12 ~ 2026-11）。"""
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


# ── 2024-12
加(
    "vite build 之后样式变了：CSS 顺序问题",
    "工程化",
    "2024-12-16",
    r"""
开发时好好的，`npm run build` 之后按钮变成方的了。

## 现象

开发：

```
.b站按钮 { border-radius: 4px; }
```

构建后：

```css
.b站按钮{border-radius:4px}.基础按钮{border-radius:0}
```

后面的赢了 —— 基础样式排到了组件样式后面。

## 原因

Vite 构建时会把 CSS 按「谁先被 import」合并。开发时用的是 ESM 的加载顺序，构建后是打包器的顺序，两者可能不同。

```
开发：main.css → 组件.css → 工具.css
构建：工具.css → main.css → 组件.css
```

## 修法一：提高选择器权重

```css
/* 原来是 */
.b站按钮 { border-radius: 4px; }

/* 改成 */
.商品列表 .b站按钮 { border-radius: 4px; }
```

能解决，但要逐个改，容易漏。

## 修法二：明确层级（推荐）

```css
@layer 基础, 组件, 工具;

@layer 基础 {
  .基础按钮 { border-radius: 0; }
}

@layer 组件 {
  .b站按钮 { border-radius: 4px; }
}
```

`@layer` 的顺序由第一行声明决定，跟文件加载顺序无关。组件层永远赢基础层。

## 修法三：把顺序写进配置

```js
// vite.config.js
export default defineConfig({
  css: {
    preprocessorOptions: {
      // 或者用 postcss-import 显式控制顺序
    }
  }
})
```

或者在入口文件里显式安排：

```js
// main.ts
import './样式/基础.css'      // 必须最先
import './样式/组件.css'
import './样式/工具.css'      // 最后
```

## 一个更隐蔽的情况

组件里的 `<style scoped>`：

```vue
<style scoped>
.商品卡 { padding: 16px; }
</style>
```

加了 `scoped` 之后会生成属性选择器：

```css
.商品卡[data-v-a1b2c3] { padding: 16px; }
```

权重比 `.商品卡` 高（多了一个属性选择器）。所以**开发时能覆盖，构建后也能覆盖** —— 这个反而不用担心。

出问题的是全局样式之间的顺序。

## 怎么验证

```bash
npm run build
npm run preview
```

**`preview` 一定要跑。** 它跑的是构建产物，和部署后一致。开发服务器跑得好不能说明构建后没问题。

打开 DevTools → Elements，选中元素 → Styles 面板，能看到实际生效的规则顺序和哪个被划掉了。

## 一个检查清单

构建后要检查：

- [ ] 样式没问题（`npm run preview`）
- [ ] 路由能直接访问（刷新不 404）
- [ ] 环境变量读的是 `.env.production`
- [ ] 图片路径没失效
- [ ] 接口地址是生产的（不是 127.0.0.1）

## 另一个常见原因：CSS 被 tree shaking

```css
/* 动态拼的类名 */
.按钮-红色 { color: red; }
.按钮-蓝色 { color: blue; }
```

```js
// 类名是拼接出来的
const 类 = '按钮-' + 颜色
```

构建工具分析不出用了哪个，可能两个都删掉。

修法：用完整类名（不拼接）：

```js
const 类 = 颜色 === '红色' ? '按钮-红色' : '按钮-蓝色'
```

或者 safelist：

```js
// tailwind.config.js
safelist: ['按钮-红色', '按钮-蓝色']
```

## 一个经验

CSS 出问题，先看构建产物里的顺序。别在开发服务器里反复试 —— 它们的顺序规则不一样。
""",
    标签=["Vite", "CSS", "构建"],
)

加(
    "Vue3 的 teleport：弹窗为什么要挂到 body",
    "vue3",
    "2024-12-22",
    r"""
弹窗写在商品卡里，`position: fixed` 却定位错了。

## 原因

```vue
<div class="商品卡">      <!-- 有 transform -->
  <div class="弹窗">      <!-- position: fixed，但相对 商品卡 定位 -->
    确认删除？
  </div>
</div>
```

祖先元素有 `transform`、`filter`、`perspective` 时，`fixed` 不再相对视口，而是相对那个祖先。

商品卡的样式：

```css
.商品卡 {
  transform: rotate(-1deg);      /* 手帐风格的微微歪一点 */
}
```

## teleport 解决

```vue
<template>
  <div class="商品卡">
    <button @click="显示 = true">删除</button>

    <Teleport to="body">
      <div v-if="显示" class="弹窗遮罩">
        <div class="弹窗">确认删除？</div>
      </div>
    </Teleport>
  </div>
</template>
```

`to="body"` 让弹窗实际渲染到 `<body>` 下面，脱离商品卡的层级。

## 保留组件上下文

关键点：**DOM 挂到别处，但组件逻辑还在原位**。

```vue
<script setup>
const 显示 = ref(false)
const props = defineProps({ 商品: Object })
const emit = defineEmits(['删除'])

function 确认() {
  emit('删除', props.商品.id)
  显示.value = false
}
</script>
```

`props`、`emit`、`ref` 全部正常工作。teleport 只改变 DOM 位置。

## 事件冒泡也变了

```vue
<div class="商品卡" @click="选中">
  <Teleport to="body">
    <div class="弹窗" @click.stop>
      点这里不会触发 选中
    </div>
  </Teleport>
</div>
```

因为弹窗渲染到了 `body` 下，不在 `商品卡` 的 DOM 树里，点击不会冒泡到 `商品卡`。

这反而是好事 —— 原来还要 `@click.stop` 阻止弹窗点击穿透到卡片，现在天然隔开了。

## 多个弹窗的层级

```vue
<Teleport to="body">
  <div class="弹窗遮罩" :style="{ zIndex: 层级 }">
    ...
  </div>
</Teleport>
```

多个弹窗都在 body 下，用 `z-index` 控制谁在上。可以做一个层级计数器：

```ts
// 弹窗层级.ts
let 当前层级 = 1000
export function 取下一层() {
  return 当前层级++
}
```

## 挂到别的目标

```vue
<!-- 挂到指定的容器 -->
<Teleport to="#弹窗容器">
```

```html
<!-- index.html -->
<div id="弹窗容器"></div>
```

适合需要精确控制层级的场景（比如全局只允许一个最高层）。

## 条件渲染和 teleport 的顺序

```vue
<!-- 错：teleport 里再 v-if，弹窗创建了但被隐藏 -->
<Teleport to="body">
  <div v-if="显示">...</div>
</Teleport>

<!-- 也可以：v-if 在外面，弹窗没显示时完全不创建 -->
<Teleport to="body" v-if="显示">
  <div>...</div>
</Teleport>
```

第二种少一层 DOM，性能好一点。但 `v-if` 在 `Teleport` 上时，每次打开都会重新挂载，弹窗里的表单状态会重置。

要保留状态就用第一种。

## 一个替代方案：CSS 解决

如果只是 `transform` 的问题，把 transform 从祖先后代移开：

```css
/* 原来 */
.商品卡 {
  transform: rotate(-1deg);
}

/* 改成：只让内容区转，容器不转 */
.商品卡外 { /* 不加 transform */ }
.商品卡内容 { transform: rotate(-1deg); }
```

弹窗挂在 `商品卡外` 下面就不用 teleport 了。

## 什么时候该用 teleport

- 弹窗、抽屉、提示框（需要盖在所有东西上面）
- 全局的 loading、toast
- 需要跳出 `overflow: hidden` 容器的下拉菜单

什么时候不用：

- 普通的父子组件嵌套
- 只需要在当前区域内显示的浮层

## 一个坑：SSR 下 teleport

服务端渲染时没有 `body`。要判断：

```vue
<Teleport to="body" :disabled="typeof window === 'undefined'">
```

或者用一个容器元素：

```html
<div id="app">
  <div id="弹窗容器"></div>
</div>
```

```vue
<Teleport to="#弹窗容器" :disabled="!已挂载">
```

`disabled` 时 teleport 不生效，内容渲染在原来的位置。
""",
    标签=["Vue3", "teleport", "弹窗"],
)

加(
    "为什么我的 CSS 变量在子组件里拿不到",
    "html-css",
    "2024-12-28",
    r"""
在 `App.vue` 的 `<style scoped>` 里定义了变量，子组件用不了。

## 问题

```vue
<!-- App.vue -->
<style scoped>
:root {
  --主色: #4a90d9;
}
</style>
```

```vue
<!-- 商品卡.vue -->
<style scoped>
.名字 { color: var(--主色); }    /* 不生效 */
</style>
```

## 原因

`scoped` 会给选择器加属性：

```css
:root[data-v-a1b2c3] {
  --主色: #4a90d9;
}
```

`<html>` 元素上没有 `data-v-a1b2c3` 这个属性，所以规则不匹配。

## 修法一：全局样式文件

```css
/* 基础.css —— 不用 scoped */
:root {
  --主色: #4a90d9;
  --纸色: #fdf8ee;
  --墨色: #36312b;
}
```

```js
// main.ts
import './样式/基础.css'
```

这是最干净的做法 —— CSS 变量本来就是全局的。

## 修法二：:global()

```vue
<style scoped>
:global(:root) {
  --主色: #4a90d9;
}
</style>
```

`:global()` 包住的部分不加属性选择器。

## 修法三：定义在容器上

```vue
<!-- App.vue -->
<template>
  <div class="应用根">
    <router-view />
  </div>
</template>

<style scoped>
.应用根 {
  --主色: #4a90d9;
}
</style>
```

变量会继承给所有子元素。**CSS 变量是继承的**，定义在哪个元素上，它的后代都能用。

这种做法的好处是「作用域」明确 —— 变量只在这个组件树里有效。

## CSS 变量为什么会继承

这是 CSS 自定义属性和普通属性最大的区别：普通属性不继承（比如 `margin`），自定义属性会继承。

```css
.盒子 {
  --间距: 12px;
}

.盒子 .子元素 {
  padding: var(--间距);      /* 拿到 12px */
}
```

所以只需要定义在共同祖先上。

## 一个常见错误：定义在错误的层级

```css
/* 想给某个列表用不同间距 */
.商品列表 {
  --间距: 8px;
}

/* 但卡片不在 商品列表 里面 */
.商品卡 {
  padding: var(--间距);      /* 拿不到，用默认值 */
}
```

如果 `.商品卡` 不是 `.商品列表` 的后代，就继承不到。

## 兜底值

```css
.名字 {
  color: var(--主色, #333);
}
```

第二个参数是默认值。变量没定义时用它，不会整条规则失效。

**这个兜底很有用** —— 变量拼错时不会导致颜色全丢，只是用默认色。

## 变量也是 DOM 可读写的

```js
// 读
const 主色 = getComputedStyle(document.documentElement).getPropertyValue('--主色')

// 写
document.documentElement.style.setProperty('--主色', '#e0735c')
```

写完之后整个页面立刻变。做主题切换就是改这一个值。

## 一个实际的用法：按数据调色

商品卡片按分类用不同的胶带色：

```vue
<div class="商品卡" :style="{ '--胶带色': 项的胶带色 }">
  <span class="胶带"></span>
</div>
```

```css
.胶带 {
  background: var(--胶带色, #ddd);
}
```

JS 只传一个字符串，CSS 自己决定怎么用。比在 JS 里拼 style 字符串干净。

## 变量在 scoped 里的权重

```vue
<style scoped>
.商品卡 {
  --间距: 16px;
}
</style>
```

这条规则加属性选择器后权重是 20（class + attribute），比全局的 `.商品卡`（权重 10）高。所以组件内定义的变量能覆盖全局的。

## 排查方法

DevTools → Elements → 选中元素 → Computed 面板，找 `--主色`：

- 显示具体值 → 定义生效了
- 显示 `--主色` 本身 → 没定义
- 不在列表里 → 完全没有这个变量

再看 Styles 面板，看那条变量定义是不是被划掉了。
""",
    标签=["CSS变量", "Vue3", "样式"],
)

# ── 2025-02
加(
    "Python 的 datetime 和 timezone：几个容易错的点",
    "python",
    "2025-02-12",
    r"""
时间和时区是 bug 重灾区。

## naive 和 aware

```python
from datetime import datetime, timezone, timedelta

naive = datetime.now()                        # 没有时区信息
aware = datetime.now(timezone.utc)            # 有

naive.tzinfo        # None
aware.tzinfo        # datetime.timezone.utc
```

两者**不能直接比较**：

```python
naive > aware
# TypeError: can't compare offset-naive and offset-aware datetimes
```

## 统一用 UTC 存，展示时转

```python
from datetime import datetime, timezone
from zoneinfo import ZoneInfo      # Python 3.9+

现在 = datetime.now(timezone.utc)
print(现在.isoformat())            # 2025-02-12T10:30:00+00:00

北京 = 现在.astimezone(ZoneInfo('Asia/Shanghai'))
print(北京.strftime('%Y-%m-%d %H:%M'))
```

`utcnow()` 已废弃（它返回 naive 时间，容易误用），用 `now(timezone.utc)`。

## 时间戳转换

```python
import time

# 当前时间戳
时间戳 = time.time()
时间戳 = datetime.now(timezone.utc).timestamp()

# 时间戳 → datetime（带时区）
时间 = datetime.fromtimestamp(时间戳, tz=timezone.utc)

# 字符串 ↔
时间.isoformat()                                    # '2025-02-12T10:30:00+00:00'
datetime.fromisoformat('2025-02-12T10:30:00+00:00')
```

## 解析用户输入

```python
# 用户输入的「2025-02-12 18:30」，默认按北京时间
本地 = datetime.strptime('2025-02-12 18:30', '%Y-%m-%d %H:%M')
带区 = 本地.replace(tzinfo=ZoneInfo('Asia/Shanghai'))
print(带区.astimezone(timezone.utc))
# 2025-02-12 10:30:00+00:00
```

`replace(tzinfo=...)` 是「假定它是这个时区」，不是「转换」。用 `astimezone` 才是转换。

## 时间加减

```python
from datetime import timedelta

三天后 = 现在 + timedelta(days=3)
两小时前 = 现在 - timedelta(hours=2)
```

**不要用 `timedelta(days=30)` 表示「一个月」** —— 有的月 31 天，有的 28 天。

要按月加减用 `dateutil`：

```python
from dateutil.relativedelta import relativedelta

一个月后 = 现在 + relativedelta(months=1)
```

或者手动算：

```python
def 加月(时间, 月数):
    月 = 时间.month - 1 + 月数
    年 = 时间.year + 月 // 12
    月 = 月 % 12 + 1
    # 处理 31 号 + 1 个月 = 下月没有 31 号的情况
    import calendar
    日 = min(时间.day, calendar.monthrange(年, 月)[1])
    return 时间.replace(year=年, month=月, day=日)
```

## 夏令时（国内不用但要知道）

```python
# 美国东部时间
纽约 = ZoneInfo('America/New_York')

# 2025-03-09 02:30 不存在（拨快一小时）
# 2025-11-02 01:30 出现两次
```

用 `zoneinfo` 自动处理。**别自己算偏移量**。

## 一个实际的坑：存 naive 时间

```python
# 错
订单.创建时间 = datetime.now()

# 对
订单.创建时间 = datetime.now(timezone.utc)
```

前者的含义取决于服务器时区。服务器换了或者部署到别的地方，同一批数据的时间就对不上了。

Django 的 `USE_TZ=True` 时，`timezone.now()` 返回 aware 的 UTC。`auto_now_add` 也是。手动赋值时要用 `timezone.now()` 而不是 `datetime.now()`。

## 前端接收

```json
{ "创建时间": "2025-02-12T10:30:00Z" }
```

```js
const 时间 = new Date('2025-02-12T10:30:00Z')
时间.toLocaleString('zh-CN', { timeZone: 'Asia/Shanghai' })
// '2025/2/12 18:30:00'
```

`Z` 表示 UTC。不带 `Z` 的 `2025-02-12T10:30:00` 在不同浏览器上解析结果不同（有的当本地时间，有的当 UTC）。

## 时间比较的坑

```python
# 判断「今天」有没有下单
今天 = datetime.now().date()
订单们 = 订单.objects.filter(创建时间__date=今天)
```

`__date` 用的是数据库时区。如果数据库存 UTC，`创建时间__date` 是 UTC 的日期 —— 北京时间 8 月 1 日 0:30 的单，UTC 是 7 月 31 日 16:30，会被算到 7 月 31 日。

正确做法：

```python
from django.utils import timezone
from datetime import timedelta

现在 = timezone.localtime()          # 转成 settings.TIME_ZONE
今天起 = 现在.replace(hour=0, minute=0, second=0, microsecond=0)
订单们 = 订单.objects.filter(创建时间__gte=今天起, 创建时间__lt=今天起 + timedelta(days=1))
```

用范围而不是 `__date`，范围比较能走索引。
""",
    标签=["Python", "时间", "时区"],
)

加(
    "Django 的 related_name：反向查询怎么写才不糊",
    "django",
    "2025-02-20",
    r"""
`related_name` 决定「从对方反查回来」用什么名字。

## 不写的话

```python
class 商品(models.Model):
    ...

class 评论(models.Model):
    商品 = models.ForeignKey(商品, on_delete=models.CASCADE)
```

反向查：

```python
评论对象.商品                    # 正向，拿到商品
商品对象.评论_set.all()          # 反向，_set 后缀
```

`_set` 是 Django 的默认命名。能跑，但含义不明确。

## 写了之后

```python
class 评论(models.Model):
    商品 = models.ForeignKey(商品, on_delete=models.CASCADE, related_name='评论们')
```

```python
商品对象.评论们.all()
```

读起来顺了。

## 命名建议：用复数

```python
商品 → 评论们、订单项们、图片们
```

`related_name='评论'` 也常见，但 `商品.评论` 看着像单个对象，实际是 manager。带「们」更清楚。

## 两个外键指向同一张表必须写

```python
class 订单(models.Model):
    ...

class 消息(models.Model):
    订单 = models.ForeignKey(订单, on_delete=models.CASCADE)
    # 想再加一个
    回复给 = models.ForeignKey(订单, on_delete=models.CASCADE)
```

报错：

```
SystemCheckError: E304 reverse accessor '订单.消息_set' clashes with '订单.消息_set'
```

两个外键默认都想要 `消息_set`，撞了。必须指定：

```python
class 消息(models.Model):
    订单 = models.ForeignKey(订单, on_delete=models.CASCADE, related_name='消息们')
    回复给 = models.ForeignKey(订单, on_delete=models.CASCADE, related_name='被回复的消息们')
```

## 用 + 关闭反向

不需要反向查时：

```python
class 操作日志(models.Model):
    用户 = models.ForeignKey('auth.User', on_delete=models.SET_NULL, null=True, related_name='+')
```

`'+'` 表示「不生成反向属性」。省一点点内存，也让 `用户` 模型干净点。

## 覆盖默认的 _set

`related_name` 也可以改正向的默认属性名（`商品.评论_set` 里的 `评论_set`），但正向访问本来就叫 `评论对象.商品`，不受影响。

## 一个实际的用法

```python
class 商品(models.Model):
    名字 = models.CharField(max_length=100)

class 订单(models.Model):
    用户 = models.ForeignKey('auth.User', on_delete=models.CASCADE, related_name='订单们')

class 订单项(models.Model):
    订单 = models.ForeignKey(订单, on_delete=models.CASCADE, related_name='项们')
    商品 = models.ForeignKey(商品, on_delete=models.PROTECT, related_name='订单项们')
    数量 = models.IntegerField()
```

查询：

```python
# 我的订单，每个订单的明细
订单们 = 请求.user.订单们.prefetch_related('项们__商品')

for 单 in 订单们:
    for 项 in 单.项们.all():
        print(项.商品.名字, 项.数量)

# 这个商品被多少个订单买过
商品对象.订单项们.count()

# 这个商品的订单
订单们 = 订单.objects.filter(项们__商品=商品对象).distinct()
```

`filter(项们__商品=...)` 就是反向名的用处。不写 `related_name` 的话要写 `订单项__商品`，而且容易和别的模型撞。

## 相关查询的坑

### 一、`distinct` 别忘了

```python
# 一个订单有多个项，每个项都是同一个商品 —— 订单被查出来多次
订单.objects.filter(项们__商品=商品对象)
# 可能返回重复订单

订单.objects.filter(项们__商品=商品对象).distinct()
```

### 二、反向管理器的 filter 是新的查询

```python
商品对象.评论们          # manager，不查询
商品对象.评论们.all()    # 查询
商品对象.评论们.filter(已通过=True)   # 另一个查询
```

`商品对象.评论们.all()` 的结果**没有缓存**，每次 `.all()` 都是一次新查询。要复用就存变量：

```python
评论集 = 商品对象.评论们.all()
print(len(评论集))       # 查询一次
for 评 in 评论集:        # 用缓存
    ...
```

### 三、没有 related_name 时的 prefetch

```python
# 有 related_name
商品.objects.prefetch_related('评论们')

# 没有
商品.objects.prefetch_related('评论_set')
```

`prefetch_related` 用的是反向名，所以 `related_name` 写错了这里也跟着错。

## 迁移的影响

改 `related_name` 会生成迁移（Django 认为是结构变化），但**不改数据库**，只改代码里的属性名。

所以改 `related_name` 是安全的，但要同时改所有用它查询的地方：

```python
商品对象.评论_set.all()     # 改名前
商品对象.评论们.all()       # 改名后
```

搜索一遍 `评论_set` 全改掉。

## 一个命名原则

`related_name` 描述的是「从对方看回来是什么」，不是「我是什么」。

```python
class 订单项(models.Model):
    订单 = models.ForeignKey(订单, related_name='项们')
```

`项们` 是从订单看回来 —— 「订单的项们」。不是从订单项看自己（那就该叫 `订单项`）。

写的时候默念一遍：`订单对象.项们` 读起来通吗？通就对了。
""",
    标签=["Django", "ORM", "related_name"],
)

# ── 2025-09
加(
    "Redis 除了缓存还能干什么",
    "redis-celery",
    "2025-09-18",
    r"""
一直当缓存用，后来发现它能顶半个中间件。

## 一、分布式锁

```python
import uuid
import time

def 抢锁(键, 过期秒=10):
    值 = uuid.uuid4().hex
    if 池.set(f'锁:{键}', 值, nx=True, ex=过期秒):
        return 值
    return None

def 放锁(键, 值):
    # 用 Lua 保证「检查再删除」是原子的
    池.eval(
        'if redis.call("get", KEYS[1]) == ARGV[1] then '
        'return redis.call("del", KEYS[1]) '
        'else return 0 end',
        1, f'锁:{键}', 值
    )
```

用：

```python
锁 = 抢锁('库存同步')
if 锁:
    try:
        同步库存()
    finally:
        放锁('库存同步', 锁)
else:
    print('别的进程在同步，跳过')
```

适合「同一时刻只能有一个进程做」的任务。

`nx=True` 是关键 —— 只有键不存在时才设成功。这是原子的（SET NX 是 Redis 单线程内的操作）。

**别用 GET + SET 两步实现**，中间可能被别人插入。

## 二、计数器

```python
池.incr('今日下单数')
池.expire('今日下单数', 86400)      # 一天后自动清

# 批量
池.incrby('商品:123:浏览', 1)
```

`INCR` 是原子的，并发下不会丢。

比数据库的 `UPDATE SET 数 = 数 + 1` 快得多。浏览量这种高频但不需要立刻准确的，用 Redis 计数 + 定时落库最合适。

## 三、排行榜

```python
# 加分数
池.zadd('销量榜', {'商品:1': 150, '商品:2': 89})

# 前 10
前10 = 池.zrevrange('销量榜', 0, 9, withscores=True)
# [('商品:1', 150.0), ('商品:2', 89.0)]

# 某商品排名
排名 = 池.zrevrank('销量榜', '商品:1')     # 0 表示第一

# 分数区间
池.zrangebyscore('销量榜', 100, 200)
```

有序集合（ZSET）就是为排行榜设计的。十万条数据取前 10 也是毫秒级。

## 四、限流

```python
def 能不能做(键, 上限, 窗口秒):
    现在 = int(time.time())
    窗口键 = f'限流:{键}:{现在 // 窗口秒}'

    次数 = 池.incr(窗口键)
    if 次数 == 1:
        池.expire(窗口键, 窗口秒)

    return 次数 <= 上限
```

用：

```python
if not 能不能做(f'下单:{用户id}', 10, 60):
    return 失败('操作太频繁', '限流', 429)
```

比内存里计数好在**多进程共享** —— gunicorn 有 4 个 worker，内存计数各自算各自的，Redis 是全局的。

## 五、简单的消息队列

```python
# 生产者
池.lpush('任务队列', json.dumps({'类型': '发邮件', '参数': {...}}))

# 消费者
while True:
    结果 = 池.brpop('任务队列', timeout=5)      # 阻塞式弹出，没有就等
    if 结果:
        _, 数据 = 结果
        处理(json.loads(数据))
```

`BRPOP` 是阻塞的，队列空时等着，不占 CPU。

**但它不保证可靠** —— 消费者拿到任务后崩了，任务就丢了。真业务还是用 Celery（有 ack 机制）。

## 六、去重 / 布隆过滤

```python
池.sadd('今日已推送', 用户id)
if 池.sadd('今日已推送', 用户id) == 1:
    推送(用户id)      # 返回 1 表示新加入
else:
    pass             # 已经推过了
```

`SADD` 返回添加成功的个数。1 表示之前没有，0 表示已存在。

比「先查再插」省一次往返，而且是原子的。

## 七、缓存网页片段

```python
def 渲染商品卡(商品对象):
    键 = f'卡片:{商品对象.id}:{商品对象.版本}'
    缓存 = 池.get(键)
    if 缓存:
        return 缓存

    网页 = render_to_string('商品卡.html', {'商品': 商品对象})
    池.setex(键, 300, 网页)
    return 网页
```

比缓存整个页面灵活 —— 页面里有一部分是动态的（用户信息），其他部分缓存。

## 八、会话共享

多台服务器时，session 不能存本地文件：

```python
# settings.py
SESSION_ENGINE = 'django.contrib.sessions.backends.cache'
SESSION_CACHE_ALIAS = 'default'

CACHES = {
    'default': {
        'BACKEND': 'django_redis.cache.RedisCache',
        'LOCATION': 'redis://127.0.0.1:6379/2',
    }
}
```

用户在哪台服务器登录都认。

## 什么不该用 Redis

### 一、当主数据库

Redis 的持久化（RDB + AOF）不是事务级的。断电可能丢最近几秒的数据。

订单、支付这类不能丢的业务不能用 Redis 存。

### 二、存大对象

```python
池.set('所有商品', json.dumps(全部商品))     # 2000 个商品，5MB
```

每次读都要全量反序列化。而且 Redis 是单线程的，一个大 key 的操作会阻塞其他请求。

存大对象要么拆开，要么用别的方案。

### 三、需要复杂查询

Redis 没有 WHERE、JOIN、ORDER BY。要按多条件筛还是用数据库。

## 一个实际的组合

购物车项目里 Redis 的四个用途：

| 用途 | 键 | 结构 |
|---|---|---|
| 缓存商品列表 | `商品列表:v3:哈希` | string |
| 浏览量计数 | `浏览:商品:123` | string，INCR |
| 销量榜 | `销量榜` | zset |
| 限流 | `限流:下单:用户1:时间片` | string，INCR + EXPIRE |

一个 Redis 实例，四个 DB（`/0` 到 `/3`）分开不互相干扰。或者用键前缀区分。
""",
    标签=["Redis", "锁", "限流"],
)

# ── 2025-10
加(
    "Docker 的网络：容器之间怎么互相访问",
    "docker",
    "2025-10-22",
    r"""
容器里 `ping 127.0.0.1` 是通的，但连不上宿主机的 MySQL。

## 四种网络模式

```bash
docker network ls
```

```
NETWORK ID     NAME      DRIVER    SCOPE
a1b2c3d4e5f6   bridge    bridge    local      ← 默认
b2c3d4e5f6a1   host      host      local
c3d4e5f6a1b2   none      null      local
```

### bridge（默认）

```bash
docker run -d --name 商店 商店:1.0
```

容器有独立 IP（`172.17.0.x`），通过 NAT 访问外网。宿主机访问容器用端口映射 `-p 8000:8000`。

**容器之间**要互相访问，得在同一个自定义网络里：

```bash
docker network create 商店网
docker run -d --name mysql --network 商店网 mysql:8.0
docker run -d --name web --network 商店网 商店:1.0
```

之后 `web` 里可以 `ping mysql`（用容器名）。

### host

```bash
docker run -d --network host 商店:1.0
```

容器直接用宿主机的网络，没有隔离。容器里 `127.0.0.1:3306` 就是宿主机的 MySQL。

Linux 上能用，**Docker Desktop（Mac/Windows）上不行** —— 那边本质是虚拟机。

### none

```bash
docker run --network none 某镜像
```

没有网络。适合纯计算任务。

### 自定义 bridge

```bash
docker network create --driver bridge 商店网
```

比默认的 `bridge` 好用 —— **支持容器名解析**。默认 bridge 网络里只能用 IP。

## 容器怎么连宿主机的服务

### Docker Desktop

```python
数据库主机 = 'host.docker.internal'
```

### Linux

```python
# 默认网桥的网关地址
数据库主机 = '172.17.0.1'

# 或者查一下
# ip addr show docker0
```

更稳的做法是让服务也进容器：

```yaml
# docker-compose.yml
services:
  mysql:
    image: mysql:8.0
  web:
    build: .
    environment:
      DATABASE_HOST: mysql     # 用服务名
```

## 端口映射的方向

```bash
-p 8000:8000
#  宿主:容器
```

宿主机 8000 转发到容器 8000。

```bash
-p 127.0.0.1:8000:8000
```

只监听宿主机的 127.0.0.1，外网访问不到。生产环境的数据库应该这样配。

```bash
-p 8080:8000
```

宿主机 8080 → 容器 8000。宿主机端口被占时用这个。

## 一个实际的问题：容器里连数据库超时

```
django.db.utils.OperationalError: (2003, "Can't connect to MySQL server on '127.0.0.1'")
```

三种可能：

### 一、用了 127.0.0.1

容器里的 `127.0.0.1` 指容器自己，不是宿主机。

### 二、MySQL 只监听 127.0.0.1

```ini
# my.cnf
bind-address = 127.0.0.1
```

MySQL 只接受本机连接。容器从别的 IP 来就连不上。

改成 `0.0.0.0`（配合防火墙），或者把 MySQL 也放进容器网络。

### 三、还没启动完

```bash
docker compose logs mysql | grep "ready for connections"
```

MySQL 初始化要几秒。`depends_on` 只保证启动顺序，不保证就绪 —— 要配 `healthcheck`。

## 排查容器网络

```bash
# 1. 容器在不在跑
docker ps

# 2. 容器的 IP
docker inspect -f '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' 容器名

# 3. 从另一个容器 ping
docker exec -it web ping mysql

# 4. 端口通不通
docker exec -it web sh -c "nc -zv mysql 3306"

# 5. 看网络里有哪些容器
docker network inspect 商店网
```

## Compose 的网络是自动的

```yaml
services:
  mysql: ...
  web: ...
```

不写 `networks` 时，Compose 自动建一个 `<项目名>_default` 网络，所有服务都在里面，能用服务名互相访问。

**所以 Compose 里写 `DATABASE_HOST: mysql` 就行，不用管 IP。**

## 一个完整的检查流程

服务之间连不上，按这个顺序：

```
1. docker compose ps                → 服务是不是都 up
2. docker compose logs 服务名       → 有没有报错
3. docker exec -it a ping b         → 网络通不通
4. docker exec -it a nc -zv b 端口  → 端口通不通
5. 看配置里的主机名                  → 是 127.0.0.1 还是服务名
```

第 4 步特别有用 —— `ping` 通只说明网络层通，端口可能没监听。

## 一个容易忽略的点

`localhost` 和 `127.0.0.1` 在容器里都是容器自己。但有些系统里 `localhost` 会先解析成 IPv6 的 `::1`，如果服务只监听 IPv4，就连不上。

用具体的 IP 或者服务名，别用 `localhost`。
""",
    标签=["Docker", "网络", "排查"],
)

# ── 2025-11
加(
    "CI 里跑测试比本地慢十倍，怎么优化",
    "ci-cd",
    "2025-11-15",
    r"""
本地测试 40 秒，CI 上 6 分钟。

## 先看时间花在哪

```yaml
- name: 装依赖
  run: pip install -r requirements.txt     # 90 秒
- name: 建库
  run: mysql -e "CREATE DATABASE 测试"     # 2 秒
- name: 迁移
  run: python manage.py migrate            # 35 秒
- name: 跑测试
  run: python manage.py test               # 240 秒
```

测试本身 240 秒，比本地慢 6 倍。

## 一、缓存依赖

```yaml
- uses: actions/setup-python@v5
  with:
    python-version: '3.12'
    cache: 'pip'
```

90 秒 → 8 秒。

缓存键是 `requirements.txt` 的哈希。依赖没变就复用。

## 二、并行跑测试

Django 的测试是串行的。用 `pytest-xdist` 并行：

```bash
pip install pytest pytest-django pytest-xdist

pytest -n auto      # auto = CPU 核数
```

GitHub Actions 的 `ubuntu-latest` 是 2 核，`-n 2` 能快一倍。

并行跑要注意：测试之间不能互相依赖。有的测试改了全局状态、或者依赖执行顺序，并行就会挂。

```python
# 每个测试自己造数据，不依赖别的测试留下的
class 测试订单(TestCase):
    def setUp(self):
        self.用户 = User.objects.create_user('测试', password='x')
        self.商品 = 商品.objects.create(名字='牛奶', 价格=10)
```
""",
    标签=["CI/CD", "测试", "优化"],
)

输出 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_清单_11.json")
with open(输出, "w", encoding="utf-8") as f:
    json.dump(清单, f, ensure_ascii=False, indent=2)

print(f"生成 {输出}  共 {len(清单)} 篇")
for 项 in 清单:
    字 = len(re.sub(r"\s+", "", 项["正文"]))
    print(f"  {项['日期']}  {项['分类']:12} {字:5}字  {项['标题']}")
