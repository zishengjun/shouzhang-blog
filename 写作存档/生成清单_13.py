# -*- coding: utf-8 -*-
"""第十三批：2026 年各月加密 + 2025 下半年加厚。

分类别名对照（写错过三次，这里记清楚）：
    前端 → 前端／html-css／javascript／工程化／vue3／react-next／typescript
    后端 → python／django／fastapi／nodejs／redis-celery
    建站 → linux-ssh／nginx／docker／ci-cd／接口联调
    工具 → git／构建工具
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


# ══════════════════════════════ 2026 年各月第三篇
加(
    "前端要不要做权限控制，做到什么程度",
    "vue3",
    "2026-01-28",
    r"""
后台管理系统里，不同角色看到不同菜单。前端做还是后端做？

## 先分清两件事

| | 作用 | 能不能靠前端 |
|---|---|---|
| 按角色隐藏菜单 | 体验 | 能 |
| 拒绝越权请求 | 安全 | **不能** |

前端隐藏菜单只是「让用户不看到不该看的入口」，做不到「不让他访问」。改个请求就能绕过。

## 前端该做的：隐藏入口

```ts
// 路由配置
const 路由们 = [
  { path: '/', component: 首页, meta: { 角色们: ['管理员', '运营', '客服'] } },
  { path: '/商品', component: 商品管理, meta: { 角色们: ['管理员', '运营'] } },
  { path: '/订单', component: 订单管理, meta: { 角色们: ['管理员', '运营', '客服'] } },
  { path: '/设置', component: 系统设置, meta: { 角色们: ['管理员'] } },
]

// 守卫
router.beforeEach((去往) => {
  const 需要 = 去往.meta.角色们 as string[] | undefined
  if (!需要) return true

  const 我的角色 = 用户状态.角色
  if (!需要.includes(我的角色)) {
    return { path: '/无权访问' }
  }
})
```

菜单渲染时也过滤一遍：

```ts
const 可见菜单们 = computed(() =>
  全部菜单.filter(项 => !项.角色们 || 项.角色们.includes(用户状态.角色))
)
```

## 前端不该做的：假装能拦住

```ts
// 危险：以为这样安全
if (用户状态.角色 !== '管理员') {
  提示('无权限')
  return
}
await 接口.删商品(编号)      // 攻击者直接发这个请求，前端判断就不存在了
```

**权限必须在后端做。**

## 后端怎么做

```python
def 要角色(*角色们):
    def 装饰器(视图):
        def 包装(请求, *参数, **关键字):
            if not 请求.user.is_authenticated:
                return 失败('请先登录', '未登录', 401)
            if 请求.user.角色 not in 角色们:
                return 失败('无权限', '禁止', 403)
            return 视图(请求, *参数, **关键字)
        return 包装
    return 装饰器


@要角色('管理员')
def 删商品(请求, 编号):
    商品.objects.filter(pk=编号).delete()
    return 成功()
```

即使前端绕过了，后端也拦得住。

## 数据级的权限

菜单权限之外，还有「这条数据是不是你的」。

```python
# 错：只判断角色
def 看订单(请求, 编号):
    return 成功(订单.objects.get(pk=编号))       # 客服能看到所有人的

# 对：加上数据范围
def 看订单(请求, 编号):
    if 请求.user.角色 == '客服':
        订单对象 = 订单.objects.filter(pk=编号).first()
    else:
        订单对象 = 订单.objects.filter(pk=编号, 用户=请求.user).first()

    if not 订单对象:
        return 失败('订单不存在', '不存在', 404)
    return 成功(序列化(订单对象))
```

「按 ID 操作」的接口全都要这样。

## 一个实用的分层

| 层 | 做什么 | 谁负责 |
|---|---|---|
| 菜单/路由 | 隐藏入口，避免误点 | 前端 |
| 接口鉴权 | 拒绝无名或无权的请求 | 后端 |
| 数据过滤 | 只返回该用户能看的 | 后端 |
| 操作审计 | 记录谁做了什么 | 后端 |

前端只管第一层。后面三层前端做不了。

## 一个常见错误：按钮级权限用接口判断

```vue
<!-- 错：每次渲染调接口 -->
<button v-if="await 查能不能删()">删除</button>
```

渲染是同步的，`await` 用不了。而且列表里一百行就是一百次请求。

正确做法：**角色信息随登录接口返回一次**，前端存起来判断。

```ts
// 登录响应
{
  "用户": { "id": 1, "名字": "张三", "角色": "运营", "权限们": ["商品.编辑", "订单.查看"] }
}
```

```vue
<button v-if="用户状态.权限们.includes('商品.删除')">删除</button>
```

细到「操作级」的权限，用权限列表比角色更好维护 —— 角色变了不用改代码。

## 一个反思

早期我只做后端鉴权，前端菜单全给。结果运营看到「系统设置」点进去 403，来问「为什么进不去」。

前端隐藏入口不是为了安全，是为了**不让用户遇到本该不属于他的报错**。

两层都要做，各管一件事。
""",
    标签=["权限", "Vue3", "安全"],
)

加(
    "Vue3 里怎么处理长列表的滚动位置",
    "vue3",
    "2026-02-25",
    r"""
商品列表滚到第 5 屏，点进详情，返回时又回到顶部。用户要重新滚。

## 一、先搞清楚为什么会重置

```vue
<router-view />
```

路由切换时组件被销毁再创建，滚动位置自然重置。

而滚动发生在 `.主区` 上（整页不滚的布局），不是 `window`。

```ts
// 记录的应该是这个元素的 scrollTop
const 主区 = document.querySelector('.主区')
```

## 二、用路由的 scrollBehavior

```ts
// router/index.ts
import { createRouter, createWebHistory } from 'vue-router'

const router = createRouter({
  history: createWebHistory(),
  routes: [...],
  scrollBehavior(去往, 来自, 保存的位置) {
    if (保存的位置) return 保存的位置
    return { top: 0 }
  },
})
```

这只对「浏览器前进后退」有效。点击链接跳转不触发。

## 三、自己记录

```vue
<script setup>
import { onMounted, onUnmounted, ref } from 'vue'
import { onBeforeRouteLeave } from 'vue-router'

const 主区 = ref<HTMLElement | null>(null)
const 存键 = '列表滚动位置'

onMounted(() => {
  主区.value = document.querySelector('.主区') as HTMLElement
  const 存着 = sessionStorage.getItem(存键)
  if (存着) {
    // 等 DOM 渲染完再滚
    requestAnimationFrame(() => {
      主区.value!.scrollTop = Number(存着)
    })
  }
})

onBeforeRouteLeave(() => {
  if (主区.value) {
    sessionStorage.setItem(存键, String(主区.value.scrollTop))
  }
})
</script>
```

`sessionStorage` 而不是 `localStorage` —— 关掉标签页就该忘掉。

## 四、恢复时的一个坑：内容还没渲染

```ts
onMounted(() => {
  主区.value = document.querySelector('.主区')
  // 这时列表可能还没数据，高度是 0，scrollTop 设了也没用
  主区.value.scrollTop = 存的
})
```

数据是异步加载的，`onMounted` 时高度不够，设置 `scrollTop` 无效。

要在数据渲染后恢复：

```ts
onMounted(async () => {
  主区.value = document.querySelector('.主区')
  商品们.value = (await 接口.取商品们()).列表

  // 等这一轮 DOM 更新完
  await nextTick()

  const 存着 = sessionStorage.getItem(存键)
  if (存着) 主区.value!.scrollTop = Number(存着)
})
```

`nextTick()` 等 Vue 把 DOM 更新完。

如果列表还用了懒加载图片，高度会继续变 —— 那种情况要等图片加载完，或者给每个卡片固定高度。

## 五、给卡片固定高度

```css
.商品卡 {
  height: 320px;      /* 固定，图片加载前后高度不变 */
  overflow: hidden;
}
```

高度固定，`scrollTop` 就能精确恢复。这是最简单的做法。

## 六、回到详情页后返回按钮

详情页的「返回」不能直接 `router.back()`，因为用户可能是直接输 URL 进来的（没有上一页）。

```ts
function 返回() {
  const 从 = route.query.从 as string | undefined
  if (从) {
    router.push(从)
  } else if (window.history.length > 1) {
    router.back()
  } else {
    router.push('/商品')
  }
}
```

列表页跳详情时带上当前位置：

```ts
router.push({
  path: `/商品/${项.id}`,
  query: { 从: route.fullPath },
})
```

`fullPath` 带着筛选参数（`?类=生鲜&页=2`），返回时能回到同一个筛选状态。

## 七、筛选变了要清掉滚动位置

```ts
watch([关键词, 当前页], () => {
  sessionStorage.removeItem(存键)
  加载()
})
```

否则用户在「生鲜」分类滚到第 5 屏，切到「零食」分类时还停在第 5 屏的位置（但内容完全不同）。

## 八、一个更省事的方案：KeepAlive

```vue
<router-view v-slot="{ Component }">
  <KeepAlive :include="['商品列表']">
    <component :is="Component" />
  </KeepAlive>
</router-view>
```

组件不销毁，滚动位置天然保留。

但要注意：

1. **内存占用** —— 缓存的组件越多，内存越大
2. **数据不刷新** —— 返回时还是旧数据，要配 `onActivated` 手动刷新
3. **只对指定组件生效** —— `include` 要写组件的 `name`

```vue
<script>
export default { name: '商品列表' }
</script>

<script setup>
import { onActivated } from 'vue'

onActivated(() => {
  // 每次进来都刷新一下数据
  加载()
})
</script>
```

## 九、三种方案的选择

| 方案 | 优点 | 缺点 |
|---|---|---|
| 记录 scrollTop | 简单、内存小 | 要处理恢复时机 |
| KeepAlive | 状态全保留 | 内存大、要手动刷新 |
| 路由 scrollBehavior | 零代码 | 只对前进后退有效 |

列表页用第一种，表单页用第二种（保留用户填的内容）。第三种只能当补充。

## 一个实际的数字

商品列表 20 条，滚到底大约 3000px。

- 记录 scrollTop：恢复耗时 < 10ms
- KeepAlive：省掉一次接口请求（约 200ms），但多占约 2MB 内存

列表页的接口本身不慢，用第一种就够。表单页那边 KeepAlive 更值 —— 用户填了十个字段，回来全空是灾难。
""",
    标签=["Vue3", "路由", "滚动"],
)

加(
    "打包后的 chunk 怎么拆分",
    "工程化",
    "2026-03-28",
    r"""
`npm run build` 出来一个 800KB 的 JS。首屏要下完才能显示。

## 先看产出

```
dist/assets/
  index-a1b2c3.js      812KB
  index-d4e5f6.css      48KB
```

800KB 里有什么？用可视化工具：

```bash
npm i -D rollup-plugin-visualizer
```

```js
// vite.config.js
import { visualizer } from 'rollup-plugin-visualizer'

export default defineConfig({
  plugins: [vue(), visualizer({ open: true, gzipSize: true })],
})
```

图里能看到：

```
vue.runtime.esm-bundler.js    98KB
element-plus                  420KB   ← 大头
lodash                        72KB
dayjs                         28KB
自己的代码                    180KB
```

## 一、去掉用不到的

### Element Plus 按需引入

```bash
npm i -D unplugin-vue-components unplugin-auto-import
```

```js
// vite.config.js
import Components from 'unplugin-vue-components/vite'
import { ElementPlusResolver } from 'unplugin-vue-components/resolvers'

export default defineConfig({
  plugins: [
    vue(),
    Components({ resolvers: [ElementPlusResolver()] }),
  ],
})
```

模板里直接用 `<el-button>`，插件自动 import 对应的组件。420KB → 90KB。

### lodash 只引要用的

```ts
// 之前：整个库
import _ from 'lodash'
_.debounce(...)

// 之后：只引一个函数
import debounce from 'lodash/debounce'
```

72KB → 2KB。或者自己写：

```ts
function 防抖<T extends (...参数: never[]) => void>(fn: T, 等待 = 300) {
  let 定时: number | null = null
  return (...参数: Parameters<T>) => {
    if (定时) clearTimeout(定时)
    定时 = window.setTimeout(() => fn(...参数), 等待)
  }
}
```

十行，零 KB。

### dayjs 换掉 moment

`moment` 有 290KB，`dayjs` 只有 2KB（核心）+ 按需插件。

## 二、按路由拆

```ts
const 路由们 = [
  { path: '/', component: () => import('@/views/首页.vue') },
  { path: '/商品', component: () => import('@/views/商品列表.vue') },
  { path: '/购物车', component: () => import('@/views/购物车.vue') },
  { path: '/订单', component: () => import('@/views/订单.vue') },
]
```

产物：

```
index-a1b2c3.js        180KB   ← 首屏只要这个
首页-d4e5f6.js          12KB
商品列表-789abc.js      34KB
购物车-def012.js        28KB
订单-345ghi.js          31KB
```

用户首屏只下载 180KB。

## 三、手动分包

第三方库单独拆，能长期缓存（库不常变）：

```js
// vite.config.js
export default defineConfig({
  build: {
    rollupOptions: {
      output: {
        manualChunks: {
          vue: ['vue', 'vue-router', 'pinia'],
          ui: ['element-plus'],
        },
      },
    },
  },
})
```

产物：

```
vue-a1b2c3.js      98KB    ← 很少变，长期缓存
ui-d4e5f6.js       90KB
index-789abc.js    60KB    ← 自己的代码，常变
```

发布新版本时，用户只需要重新下载 60KB 的 `index`，另外两个走缓存。

## 四、分析 chunk 是不是太大

Vite 会警告：

```
(!) Some chunks are larger than 500 kB after minification.
```

一个 chunk 超过 500KB 值得拆。但也不要拆太碎 —— 每个 chunk 都是独立的 HTTP 请求。

## 五、预加载关键 chunk

```js
// vite.config.js
build: {
  modulePreload: {
    polyfill: true,
  },
}
```

Vite 会自动在 HTML 里插入 `<link rel="modulepreload">`，让浏览器提前并行下载后续要用的 chunk。

## 六、gzip / brotli

Nginx：

```nginx
gzip on;
gzip_types text/css application/javascript application/json;
gzip_comp_level 6;

# 有 brotli 模块的话
brotli on;
brotli_types text/css application/javascript application/json;
```

800KB 的 JS，gzip 后约 240KB，brotli 后约 200KB。

## 七、一个实际的优化过程

| 步骤 | 首屏 JS |
|---|---|
| 原始 | 812KB |
| Element Plus 按需 | 482KB |
| lodash 按需 | 412KB |
| 路由拆分（首屏只算 index） | 180KB |
| manualChunks 分出 vue | 82KB（首屏自己的代码） |
| gzip 后 | 28KB（传输） |

**812KB → 28KB（传输体积）。**

## 八、怎么确认没拆坏

```bash
npm run build
npm run preview
```

打开每一页，看 Network：

- 有没有 404 的 chunk
- 首屏有没有加载不该加载的（比如订单页的 chunk）

Vite 的产物文件名带 hash，缓存策略要配合：

```nginx
location ~* \.(js|css)$ {
  expires 1y;
  add_header Cache-Control "public, immutable";
}

location ~* \.html$ {
  add_header Cache-Control "no-cache";
}
```

HTML 不缓存（要拿最新的 chunk 引用），JS/CSS 长期缓存（hash 变了自然更新）。

## 九、什么时候不该拆

- 项目就三个页面、总共 200KB：拆了反而多几次请求
- 全部页面都要用的大组件（比如全局的富文本编辑器）：拆出来也每次都要下

**判断标准**：这个 chunk 在首屏需不需要？不需要就拆。

## 一个坑：拆完首屏反而变慢

路由拆了五个 chunk，首屏要下 `index` + `首页`，两次请求串行。

解法：把首屏必用的提到 `index`（不拆），其余拆：

```ts
const 路由们 = [
  { path: '/', component: 首页 },                                  // 同步引入
  { path: '/商品', component: () => import('@/views/商品列表.vue') }, // 拆
]
```

首页是入口，用户一定会看到，同步引入反而少一次请求。
""",
    标签=["打包", "性能", "Vite"],
)

加(
    "接口设计的几个边界问题",
    "接口联调",
    "2026-04-28",
    r"""
写完接口才想到的问题，改起来要动前端。

## 一、空列表返回什么

```json
// 方案 A
{ "成功": true, "数据": { "列表": [], "总数": 0 }, "页": 1, "每页": 20, "总页": 0 }

// 方案 B
{ "成功": true, "数据": null }
```

选 A。前端不用判空：

```ts
const 列表 = 数据.列表      // 一定是数组
```

选 B 的话，每个调用处都要 `数据?.列表 ?? []`。

## 二、单个对象不存在

```json
// 方案 A：404 + 错误
{ "成功": false, "错误": { "代码": "不存在", "信息": "没有这个商品" } }

// 方案 B：200 + null
{ "成功": true, "数据": null }
```

选 A。404 让前端能统一处理，也符合 HTTP 语义。

## 三、删除成功返回什么

```json
// 方案 A：204 无内容
（空）

// 方案 B：200 + 成功标志
{ "成功": true }
```

选 A，前端封装里判断 `status === 204` 直接返回 `null`。

```ts
async function 请求<T>(路径: string, 选项: RequestInit = {}): Promise<T | null> {
  const 回 = await fetch(路径, 选项)
  if (回.status === 204) return null
  ...
}
```

## 四、批量操作怎么设计

```json
// 方案 A：一个接口收数组
POST /商品/批量下架/
{ "编号们": [1, 2, 3] }

// 方案 B：前端循环调单个接口
```

选 A。三个请求变一个，而且能做事务。

但要注意部分失败：

```json
{
  "成功": true,
  "数据": {
    "成功": [1, 2],
    "失败": [{ "编号": 3, "原因": "商品有未完成订单" }]
  }
}
```

前端要能展示「成功 2 个，失败 1 个，原因是…」。

## 五、时间字段用哪种格式

```
"2026-04-28T10:30:00+08:00"      ISO 8601 带时区
"2026-04-28T02:30:00Z"           ISO 8601 UTC
1745818200                       秒时间戳
1745818200000                    毫秒时间戳
"2026-04-28 10:30"               本地字符串
```

**统一用 ISO 8601 带时区**。前端的 `new Date()` 能可靠解析，其他格式在不同浏览器上行为不一。

## 六、金额和数量

```json
{
  "价格分": 1990,
  "数量": 2,
  "折扣率": 0.85
}
```

- 金额用**分**的整数
- 数量用整数
- 比例用小数（0.85 = 85%）并注明

## 七、枚举用字符串不用数字

```json
// 不要
{ "状态": 2 }

// 要
{ "状态": "待发货" }
```

数字要看文档才知道 2 是什么。字符串自解释，日志里也能直接读。

## 八、可选参数的行为要写清

```markdown
| 参数 | 说明 |
|---|---|
| 分类 | 传了就按分类筛，不传查全部 |
| 页 | 默认 1 |
| 每页 | 默认 20，**超过 100 按 100 算** |
```

最后一句要说 —— 前端传 200 时以为是 200 条，实际只拿到 100 条，会以为是 bug。

## 九、排序字段的默认值

```markdown
## GET /商品/
默认按 `创建时间` 倒序。加 `?排序=价格` 按价格升序，`?排序=-价格` 按价格降序。
```

不写默认值，前端不知道第一次拿到的是什么顺序。

## 十、分页越界

```
GET /商品/?页=999
```

三种处理：

- 返回空列表（`列表: []`）
- 返回最后一页
- 返回 400

推荐**返回最后一页**并且告知：

```json
{
  "列表": [...],
  "页": 7,
  "总页": 7,
  "提示": "一共只有 7 页，已返回最后一页"
}
```

返回空列表的话，用户看到空白会以为「没有商品」。

## 十一、搜索的边界

```markdown
## ?找=关键词
- 最少 1 个字符，最多 60（超出截断）
- 前后空格自动去掉
- 匹配范围：名字、描述
- 结果按相关度排序：名字命中的排前面
```

「按相关度」这句话要写，不然前端不知道为什么搜「牛奶」第一条不是「牛奶」。

## 十二、并发写入

```markdown
## PATCH /商品/{id}/
如果响应里的 `版本` 和请求时传的 `版本` 不一致，返回 409：

{ "成功": false, "错误": { "代码": "版本冲突", "信息": "商品已被别人修改" } }
```

前端拿到 409 要提示「已被别人修改，请刷新」，而不是静默失败。

## 十三、速率限制

```markdown
## 限流
除查询接口外，每个用户每分钟 60 次。
超出返回 429：

{ "成功": false, "错误": { "代码": "限流", "信息": "操作太频繁，请稍后再试" } }
```

顺带在响应头里给信息：

```
Retry-After: 30
X-RateLimit-Remaining: 0
```

## 十四、一个检查清单

设计接口时过一遍：

```
[ ] 空列表返回 []，不是 null
[ ] 单对象不存在返回 404
[ ] 删除返回 204
[ ] 批量操作返回成功/失败明细
[ ] 时间用 ISO 8601
[ ] 金额用分
[ ] 枚举用字符串
[ ] 可选参数有默认值说明
[ ] 排序默认值写了
[ ] 分页越界的处理写了
[ ] 搜索规则写了
[ ] 并发冲突返回什么写了
[ ] 限流阈值写了
```

前四条是「格式」，后九条是「边界」—— **边界最容易在联调时才发现**。
""",
    标签=["接口", "设计", "联调"],
)

加(
    "Vue3 的 watch 用了那么多，性能账单在哪",
    "vue3",
    "2026-05-28",
    r"""
一个页面挂了三十多个 `watch`，改一个数据卡 300ms。

## 先看一个典型问题

```ts
watch(商品们, () => {
  筛选后.value = 商品们.value.filter(项 => 项.价格 > 最低价.value)
}, { deep: true })
```

`deep: true` 遍历整个数组，1000 条商品每次改一条都要遍历一千次。

而且 `最低价` 也在里面用了，但它不是监听源 —— 用户改最低价时不会触发。

## 一、能用 computed 就别用 watch

```ts
// 之前
const 筛选后 = ref<商品[]>([])
watch([商品们, 最低价], () => {
  筛选后.value = 商品们.value.filter(项 => 项.价格 > 最低价.value)
}, { deep: true })

// 之后
const 筛选后 = computed(() =>
  商品们.value.filter(项 => 项.价格 > 最低价.value)
)
```

差别：

| | watch 手同步 | computed |
|---|---|---|
| 依赖收集 | 手写，容易漏 | 自动 |
| 缓存 | 无 | 有（依赖没变不重算） |
| 初始值 | 要 `immediate` | 天然有 |

`computed` 只在「被读」的时候才算。`watch` 是数据一变就算，哪怕结果没人看。

## 二、deep: true 的代价

```ts
const 状态 = reactive({
  商品们: [...1000 条...],
  筛选: {...},
})

watch(状态, () => { ... }, { deep: true })
```

每次任意字段变化，都会深度遍历整个对象比较。

改成精确监听：

```ts
// 只关心某个字段
watch(() => 状态.筛选.分类, (新分类) => { ... })

// 只关心长度
watch(() => 状态.商品们.length, (长度) => { ... })
```

`deep: true` 只在「必须知道嵌套深处变了」时用。大多数情况不需要。

## 三、多个 watch 合并

```ts
// 三个 watch
watch(分类, 加载)
watch(页, 加载)
watch(排序, 加载)

// 合并成一个
watch([分类, 页, 排序], ([新分类, 新页, 新排序], [旧分类, 旧页]) => {
  // 分类变了要回到第 1 页
  if (新分类 !== 旧分类 && 新页 !== 1) {
    页.value = 1
    return      // 页变化会再触发一次
  }
  加载(新分类, 新页, 新排序)
})
```

三次触发变一次。

## 四、避免循环触发

```ts
watch(A, (值) => { B.value = 值 * 2 })
watch(B, (值) => { A.value = 值 / 2 })
```

互相触发，死循环。

要么只单向：

```ts
watch(A, (值) => { B.value = 值 * 2 })
```

要么加守卫：

```ts
let 正在同步 = false
watch(A, (值) => {
  if (正在同步) return
  正在同步 = true
  B.value = 值 * 2
  正在同步 = false
})
```

## 五、异步 watch 的竞态

```ts
watch(关键词, async (新词) => {
  商品们.value = await 搜索(新词)
})
```

用户快速输入 `a` → `ab` → `abc`，三个请求并发。如果 `a` 的请求最后返回，界面显示 `a` 的结果，但输入框是 `abc`。

修法一，丢弃过期结果：

```ts
let 请求序号 = 0
watch(关键词, async (新词) => {
  const 我的序号 = ++请求序号
  const 结果 = await 搜索(新词)
  if (我的序号 !== 请求序号) return      // 过期了
  商品们.value = 结果
})
```

修法二，用 AbortController：

```ts
let 控制器: AbortController | null = null
watch(关键词, async (新词) => {
  控制器?.abort()
  控制器 = new AbortController()
  try {
    商品们.value = await 搜索(新词, 控制器.signal)
  } catch (错) {
    if ((错 as Error).name !== 'AbortError') throw 错
  }
})
```

**这个 bug 在开发时几乎不会出现**（本地接口快，顺序不会乱），上线后网络慢就冒出来。

## 六、防抖

```ts
watch(关键词, 防抖跑((新词) => {
  加载(新词)
}, 300))
```

输入框每次按键都触发 watch，加上防抖后只在停下 300ms 后请求。

## 七、watchEffect 的隐式依赖

```ts
watchEffect(() => {
  document.title = `${商品名.value} - ${分类.value}`
})
```

不用写源，自动收集。但**依赖关系不显式** —— 看代码得分析函数体才知道监听什么。

我的规则：超过三行逻辑就用 `watch` 显式写源。

## 八、onCleanup 取消上一次的残留

```ts
watch(编号, (新编号, 旧编号, 清理) => {
  const 定时器 = setTimeout(() => 加载详情(新编号), 500)
  清理(() => clearTimeout(定时器))
})
```

编号快速变化时，上一次的定时器会被清掉，不会在错误的编号上执行。

## 九、一个实际的优化

页面有 34 个 `watch`，其中：

- 22 个是「A 变了算 B」→ 改成 `computed`
- 8 个是「A 变了发请求」→ 合并成 3 个
- 4 个真的需要独立 `watch`（写 localStorage、打点、操作 DOM）

改完：

| | 改前 | 改后 |
|---|---|---|
| watch 数量 | 34 | 4 |
| computed | 5 | 27 |
| 改一个商品卡顿 | 300ms | 40ms |

## 十、判断规则

```
A 变了要算出 B       → computed
A 变了要做副作用     → watch
A 变了要发请求       → watch + 防抖 + 竞态处理
A 变了要写本地/打点   → watch
```

**「算出 B」占大多数** —— 这些全该是 `computed`。
""",
    标签=["Vue3", "watch", "性能"],
)

加(
    "线上出问题时的排查顺序",
    "工程化",
    "2026-06-28",
    r"""
用户报「打不开」。按顺序查，别乱。

## 第 0 步：确认是不是真挂了

```bash
# 通不通
curl -I https://商店.example.com/
curl -I http://127.0.0.1:8000/

# 状态码、响应时间
curl -o /dev/null -s -w "%{http_code} %{time_total}s\n" https://商店.example.com/
```

三种结果：

| 结果 | 说明 |
|---|---|
| 200 | 服务是通的，可能是特定页面/特定用户的问题 |
| 502 / 504 | Nginx 活着但后端不行 |
| 连不上 | 服务器、网络、DNS、证书 |

## 第 1 步：分清「全都挂」还是「某个页面挂」

```bash
# 主要页面各测一下
for 路径 in / /商品/ /购物车/ /订单/; do
  printf "%-12s " "$路径"
  curl -o /dev/null -s -w "%{http_code}\n" "https://商店.example.com$路径"
done
```

- 全部 502 → 后端进程问题
- 某个 500 → 那个接口的代码问题
- 某些 200 某些 404 → 路由或静态文件问题

## 第 2 步：看进程在不在

```bash
sudo systemctl status 商店
# 或者
docker compose ps
```

```
Active: active (running)        ← 进程在
Active: failed                  ← 挂了
```

如果是 Docker：

```
NAME       STATUS
web        Up 2 hours
mysql      Up 2 hours
redis      Up 2 hours
```

某个 `Restarting` 就是反复崩溃。

## 第 3 步：看日志

```bash
# 应用日志（最近 50 行）
sudo journalctl -u 商店 -n 50 --no-pager

# 或者容器日志
docker compose logs --tail 50 web

# Nginx 错误日志
sudo tail -50 /var/log/nginx/error.log

# Nginx 访问日志里的 5xx
sudo grep ' 5[0-9][0-9] ' /var/log/nginx/access.log | tail -20
```

常见错误：

| 日志里出现 | 原因 |
|---|---|
| `ModuleNotFoundError` | 依赖没装 |
| `OperationalError: (2003, ...)` | 数据库连不上 |
| `WORKER TIMEOUT` | 请求超时，worker 被杀 |
| `upstream prematurely closed` | 后端崩了 |
| `Too many connections` | 数据库连接耗尽 |
| `No space left on device` | 磁盘满 |
| `Cannot allocate memory` | 内存不足 |

## 第 4 步：资源

```bash
free -h          # 内存
df -h            # 磁盘
top -b -n1 | head -20    # CPU
```

典型问题：

```
              total        used        free
Mem:           1.9Gi       1.9Gi        80Mi    ← 内存耗尽
```

```bash
# 磁盘满
df -h
# /dev/vda1  40G  40G  0  100% /            ← 满了
```

磁盘满最常见的原因是日志没清：

```bash
du -sh /var/log/* | sort -h | tail -5
sudo journalctl --vacuum-time=7d      # 清 systemd 日志
```

## 第 5 步：数据库

```bash
# 能连吗
mysql -h 127.0.0.1 -u 商店 -p -e "SELECT 1"

# 连接数
mysql -u root -p -e "SHOW STATUS LIKE 'Threads_connected'"

# 慢查询
mysql -u root -p -e "SHOW PROCESSLIST" | head -20
```

`SHOW PROCESSLIST` 里有大量 `Sleep` 之外的状态（`Sending data`、`Locked`）说明有慢 SQL 卡着。

## 第 6 步：具体接口

```bash
# 带耗时
curl -o /dev/null -s -w "%{http_code} %{time_total}s\n" \
  -X POST http://127.0.0.1:8000/订单/ \
  -H "Content-Type: application/json" \
  -d '{"商品编号":1,"数量":1}'
```

慢在哪一步：

```python
import time, logging
日志 = logging.getLogger('商店')

def 下单(请求):
    起 = time.perf_counter()
    数据 = json.loads(请求.body)
    日志.info('解析耗时 %.0fms', (time.perf_counter()-起)*1000)

    起 = time.perf_counter()
    商品对象 = 商品.objects.get(pk=数据['商品编号'])
    日志.info('查商品耗时 %.0fms', (time.perf_counter()-起)*1000)
    ...
```

## 第 7 步：前端问题

后端全 200，但用户说「点了没反应」。

```bash
# 用真浏览器打开，开 Console
```

常见原因：

- JS 报错（某个接口返回格式不对，前端解析崩了）
- 资源 404（新版 JS 加载失败，走的是旧缓存）
- CORS 被拦
- 请求发出去了但响应慢，用户以为没反应

**让用户发一下 F12 的 Console 截图**比猜快得多。

## 一个实际案例

用户报「下单失败」。

排查：

```
1. curl 首页 → 200           服务活着
2. 主要页面 → 都 200         不是全站挂
3. 日志 → 有 WORKER TIMEOUT  后端超时
4. free -h → 内存 1.9G 用了 1.9G   内存耗尽
5. 日志里找 → 有大量 慢 SQL
6. SHOW PROCESSLIST → 一个查询锁表 40 秒
```

根因：某个没走索引的查询，数据涨到八万条后扫全表，锁住了订单表。

修：加索引 + 给那个查询加超时。

## 顺序为什么重要

乱查的话容易：

- 一上来重启服务（掩盖问题，下次还犯）
- 直接改代码（没找对原因白改）
- 怀疑网络（多数时候不是）

顺序的价值是**每一层都能排除一大片可能性**。

## 一个清单

```
[ ] 服务通不通（curl）
[ ] 全都挂还是部分挂
[ ] 进程在不在（systemctl / docker ps）
[ ] 日志有没有异常
[ ] 内存 / 磁盘 / CPU
[ ] 数据库能连吗、有慢查询吗
[ ] 具体接口的耗时分布
[ ] 前端 Console 有没有报错
```

前五步能覆盖八成的问题。
""",
    标签=["排查", "线上", "运维"],
)

加(
    "LocalStorage 存购物车踩的五个坑",
    "javascript",
    "2026-07-28",
    r"""
早期把购物车存 localStorage。五个问题，最后改成服务端存。

## 坑一：换设备就没了

用户在手机上加了三件，换电脑打开是空的。

localStorage 是**绑浏览器**的，不跟账号走。

## 坑二：清缓存就没了

用户清浏览器数据，购物车全丢。

浏览器存储不是「用户的资产」，随时可以没。

## 坑三：价格会过期

```ts
// 存的时候
localStorage.setItem('购物车', JSON.stringify([
  { 商品编号: 1, 名字: '牛奶', 价格: 6, 数量: 2 },
]))
```

三天后牛奶从 6 块涨到 8 块，本地还显示 6 块。结算时后端算 8 块，用户觉得「怎么变价了」。

**存价格本身是错的** —— 应该只存编号和数量，价格每次从服务端取。

```ts
// 改：只存编号和数量
localStorage.setItem('购物车', JSON.stringify([
  { 商品编号: 1, 数量: 2 },
]))
```

但这又引出新问题：列表页要显示名字和价格，得额外请求。

## 坑四：登录后合并逻辑写不对

```ts
// 登录成功后把本地购物车合并到服务端
async function 合并购物车() {
  const 本地 = JSON.parse(localStorage.getItem('购物车') || '[]')
  for (const 项 of 本地) {
    await 接口.加购物车(项.商品编号, 项.数量)
  }
  localStorage.removeItem('购物车')
}
```

问题：

1. **同一商品重复** —— 用户登录前加了 2 件牛奶，登录后服务端本来就有 3 件，合并后变成 5 件（应该怎么算？取大？相加？）
2. **请求串行** —— 十件商品十次请求，慢
3. **部分失败** —— 第五件失败，前面的已经加上去了，状态不一致

第一版写完，用户投诉「我的购物车变成双倍了」。

## 坑五：多标签页不同步

用户开了两个标签页，在 A 里加了商品，B 里还是旧的。

```ts
// 要监听 storage 事件
window.addEventListener('storage', (事) => {
  if (事.key === '购物车') {
    购物车.value = JSON.parse(事.newValue || '[]')
  }
})
```

`storage` 事件只在**其他**标签页触发，当前标签页不触发（所以要自己更新）。

不监听的话，用户在 B 里结算，算的是旧数据。

## 改成服务端存之后

```python
class 购物车项(models.Model):
    用户 = models.ForeignKey('auth.User', on_delete=models.CASCADE, related_name='购物车项们')
    商品 = models.ForeignKey(商品, on_delete=models.CASCADE)
    数量 = models.IntegerField(default=1)
    加入时间 = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [('用户', '商品')]
```

未登录怎么办？用 session：

```python
def 取购物车归属(请求):
    # 返回 ('用户', id) 或 ('会话', key)。
    if 请求.user.is_authenticated:
        return ('用户', 请求.user.id)
    if not 请求.session.session_key:
        请求.session.create()
    return ('会话', 请求.session.session_key)
```

购物车项表加一个 `会话标识` 字段：

```python
class 购物车项(models.Model):
    用户 = models.ForeignKey('auth.User', null=True, blank=True, on_delete=models.CASCADE)
    会话标识 = models.CharField(max_length=40, blank=True, default='')
    商品 = models.ForeignKey(商品, on_delete=models.CASCADE)
    数量 = models.IntegerField(default=1)
```

登录时把会话的购物车迁到用户名下：

```python
def 登录后合并(请求):
    会话 = 请求.session.session_key
    if not 会话:
        return

    会话项们 = 购物车项.objects.filter(会话标识=会话)
    for 项 in 会话项们:
        已有 = 购物车项.objects.filter(用户=请求.user, 商品=项.商品).first()
        if 已有:
            # 合并规则：取较大的数量，不累加
            已有.数量 = max(已有.数量, 项.数量)
            已有.save(update_fields=['数量'])
            项.delete()
        else:
            项.用户 = 请求.user
            项.会话标识 = ''
            项.save(update_fields=['用户', '会话标识'])
```

**合并规则要明确** —— 取大、累加、还是覆盖。取大最符合直觉（不会因为登录变成双倍）。

## 现在回头看

| 问题 | localStorage | 服务端 |
|---|---|---|
| 换设备 | 丢 | 保留 |
| 清缓存 | 丢 | 保留 |
| 价格过期 | 会 | 不会 |
| 合并 | 逻辑复杂 | 有归属可迁 |
| 多标签同步 | 要手动 | 天然同步 |
| 服务端压力 | 无 | 有一点 |

多出来的成本是「匿名用户也占数据库」。但可以定期清理：

```python
# 每小时的定时任务
@应用.task
def 清理过期匿名购物车():
    截止 = timezone.now() - timedelta(days=30)
    购物车项.objects.filter(
        用户__isnull=True,
        加入时间__lt=截止,
    ).delete()
```

## 一个折中方案

localStorage 只存「商品编号 + 数量」的轻量数据，作为**未登录的临时购物车**；登录后迁到服务端并清空本地。

这样：

- 未登录体验好（不用建账号就能加）
- 登录后数据跟着账号走
- 本地不存价格，不会过期

比「全本地」和「全服务端」都省事。

## 一个教训

「先做简单方案，出问题再改」是对的，但要知道简单方案的**边界在哪**。

localStorage 的边界是：单设备、单浏览器、不需要跨会话。购物车恰好全违反了这三条。
""",
    标签=["localStorage", "购物车", "设计"],
)

加(
    "前端要不要做防抖节流，以及做在哪一层",
    "javascript",
    "2026-08-28",
    r"""
搜索框每敲一个字发一次请求。防抖放前端还是后端？

## 一、三种做法

### 前端防抖

```ts
const 搜索 = 防抖((词: string) => 接口.搜索(词), 300)
```

用户停下 300ms 才发请求。

### 后端限流

```python
@限流('搜索', 上限=10, 窗口秒=60)
def 搜索(请求):
    ...
```

一分钟最多 10 次，超出返回 429。

### 都不做

每敲一个字发一次。

## 二、前端防抖的收益

假设用户输入「牛奶」两个字（拼音输入会产生更多事件）：

| 做法 | 请求数 |
|---|---|
| 不防抖 | 8-15 次（含拼音中间状态） |
| 防抖 300ms | 1-2 次 |

**减少 90% 的请求。** 而且用户看到的最后结果一样。

## 三、防抖还是节流

| | 防抖 | 节流 |
|---|---|---|
| 行为 | 停下后再执行 | 固定间隔执行一次 |
| 适合 | 搜索框、窗口 resize 结束 | 滚动监听、拖拽 |

```ts
// 防抖：最后一次生效
const 搜索 = 防抖(发请求, 300)

// 节流：每 200ms 最多一次
const 滚动处理 = 节流(() => 更新位置(), 200)
```

滚动用节流 —— 用防抖的话，用户一直滚就一直不触发，到底了才触发一次，中间没有任何反馈。

## 四、防抖放在组件还是封装里

```ts
// 放在组件：每个用搜索框的地方都要写
const 搜索 = 防抖(接口.搜索, 300)

// 放在封装：统一行为
export const 接口 = {
  搜索: 防抖((词: string) => 请求(`/搜索/?q=${encodeURIComponent(词)}`), 300),
}
```

我的选择：**放在封装里**，因为：

1. 所有调用方行为一致
2. 不怕某个页面忘了写
3. 改等待时间只改一处

代价是「调用方不知道自己被防抖了」，如果有需要立即搜索的场景（按回车）就要另外开一个不防抖的。

```ts
export const 接口 = {
  搜索: 防抖(立即搜索, 300),
  立即搜索,      // 按回车时用这个
}
```

## 五、后端限流也不能省

前端的防抖只是「正常用户的体验优化」。有人写脚本直接刷接口，前端防抖拦不住。

```python
from django.core.cache import cache

def 限流(键前缀, 上限, 窗口秒):
    def 装饰器(视图):
        def 包装(请求, *参数, **关键字):
            ip = 请求.META.get('HTTP_X_REAL_IP') or 请求.META.get('REMOTE_ADDR', '')
            键 = f'限流:{键前缀}:{ip}'
            次数 = cache.get(键, 0)
            if 次数 >= 上限:
                return 失败('请求太频繁', '限流', 429)
            cache.set(键, 次数 + 1, 窗口秒)
            return 视图(请求, *参数, **关键字)
        return 包装
    return 装饰器


@限流('搜索', 上限=30, 窗口秒=60)
def 搜索(请求):
    ...
```

**前端防抖是优化，后端限流是安全。** 两个都要。

## 六、缓存也是一种防抖

```python
@限流('搜索', 30, 60)
def 搜索(请求):
    词 = 请求.GET.get('q', '').strip()
    键 = f'搜索:{词}'

    缓存 = cache.get(键)
    if 缓存 is not None:
        return 成功(缓存)

    结果 = list(商品.objects.filter(名字__icontains=词)[:20].values('id', '名字', '价格'))
    cache.set(键, 结果, 60)
    return 成功(结果)
```

同一个词被多个人搜时，只查一次数据库。热门词（比如「牛奶」）几乎永远命中缓存。

## 七、一个实际的数字

搜索接口，1000 个用户，每人搜 3 次：

| 做法 | 请求数 | 数据库查询 |
|---|---|---|
| 都不做 | 约 30000（每次 8-15 个事件） | 30000 |
| 前端防抖 | 约 3000 | 3000 |
| 前端防抖 + 缓存（命中率 70%） | 约 3000 | 900 |
| 加后端限流 | 约 3000（拦截脚本刷） | 900 |

**缓存带来的收益比防抖还大** —— 防抖减少请求次数，缓存减少真实查询。

## 八、什么时候不该防抖

### 一、必须即时反馈的

```ts
// 输入数量时立即更新合计
<input v-model.number="数量" @input="更新合计()">
```

用户改数量想看合计，延迟 300ms 才更新会觉得卡。

### 二、本地计算

```ts
// 过滤本地数组，不用请求
watch(关键词, (词) => {
  筛选后.value = 全部.filter(项 => 项.名字.includes(词))
})
```

一千条以内的本地过滤，同步做完很快，不需要防抖。

### 三、提交类操作

```ts
// 提交订单不能防抖 —— 用户点两次应该是两次不同的操作（或者被禁用挡住）
```

提交类用「禁用按钮」防重复，不用防抖。

## 九、防抖和「取消」

```ts
function 防抖(fn, 等待 = 300) {
  let 定时: number | null = null

  const 包装 = (...参数) => {
    if (定时) clearTimeout(定时)
    定时 = window.setTimeout(() => fn(...参数), 等待)
  }

  // 组件卸载时取消，不然定时器还会在之后触发
  包装.取消 = () => {
    if (定时) clearTimeout(定时)
    定时 = null
  }

  return 包装
}
```

```ts
onUnmounted(() => 搜索.取消())
```

不取消的话，组件卸载后定时器还会触发，可能报「不能对已卸载的组件操作」。

## 十、一个判断顺序

```
1. 本地能算的就本地算（不用请求，不用防抖）
2. 要发请求的加前端防抖（300ms 左右）
3. 高频接口加缓存（按查询词缓存）
4. 所有接口加后端限流（防脚本）
```

四层都做，成本不大，效果叠加。
""",
    标签=["防抖", "节流", "性能"],
)

加(
    "一次数据库迁移失败的处理过程",
    "django",
    "2026-09-28",
    r"""
给商品表加一个索引，`migrate` 卡住不动了。

## 现象

```bash
$ python manage.py migrate
Running migrations:
  Applying 商店.0008_商品索引... 
```

卡了十分钟，进程还在，CPU 不高，数据库连接没断。

## 第一步：先别 kill

```bash
# 看数据库里在干什么
mysql -u root -p -e "SHOW FULL PROCESSLIST"
```

```
| Id  | User | Time | State          | Info                                      |
| 123 | 商店 |  620 | Waiting for table metadata lock | ALTER TABLE 商店_商品 ADD INDEX ... |
```

`Waiting for table metadata lock` —— 有个别的连接正占着这张表，DDL 拿不到元数据锁。

**kill 掉只会让它回滚，可能花更长时间。先查谁占着。**

## 第二步：找占着的事务

```sql
SELECT * FROM information_schema.innodb_trx\G
```

```
*************************** 1. row ***************************
                    trx_id: 4218001
                    trx_state: RUNNING
                trx_started: 2026-09-28 10:15:33
      trx_mysql_thread_id: 456
                trx_query: SELECT * FROM 商店_商品 WHERE 名字 LIKE '%牛奶%'
```

一个 `LIKE '%...%'` 的查询跑了十分钟还没结束，它持有表上的共享锁，DDL 在等它。

## 第三步：处理

两个选择：

### 一、等它跑完（能等就等）

```sql
SELECT trx_started, TIMESTAMPDIFF(SECOND, trx_started, NOW()) AS 秒
FROM information_schema.innodb_trx;
```

如果那个查询本身也在变慢（扫全表），可能要很久。

### 二、kill 掉那个查询

```sql
KILL 456;
```

只 kill 查询，不 kill 连接。DDL 会继续。

**风险**：如果那是个写事务（`INSERT`/`UPDATE`），kill 会回滚，未提交的数据丢失。要确认是只读查询再 kill。

## 第四步：确认 DDL 继续了

```sql
SHOW PROCESSLIST;
```

看到 `ALTER TABLE` 从 `Waiting for table metadata lock` 变成 `copy to tmp table` 或 `altering table` 就说明在做了。

## 为什么 DDL 会锁表

MySQL 的 `ALTER TABLE` 分两种：

| 类型 | 是否需要重建表 | 锁 |
|---|---|---|
| `ALGORITHM=INSTANT` | 不重建 | 几乎不锁 |
| `ALGORITHM=INPLACE` | 不重建，但可能锁元数据 | 短暂 |
| `ALGORITHM=COPY` | 重建整张表 | 长时间锁写 |

加索引在 MySQL 8 一般是 `INPLACE`，但仍然需要短暂的元数据锁。有长事务占着就等不到。

## 预防：加索引加超时

```sql
SET SESSION lock_wait_timeout = 5;
ALTER TABLE 商店_商品 ADD INDEX idx_名字 (名字);
```

拿不到锁就 5 秒后失败，不会一直挂着。

Django 迁移里没法直接设，可以：

```python
# migrations/0008_商品索引.py
from django.db import migrations

def 加索引(apps, schema_editor):
    with schema_editor.connection.cursor() as 游标:
        游标.execute("SET SESSION lock_wait_timeout = 5")
        游标.execute("ALTER TABLE 商店_商品 ADD INDEX idx_名字 (名字)")


class Migration(migrations.Migration):
    dependencies = [('商店', '0007_xxx')]
    operations = [migrations.RunPython(加索引, migrations.RunPython.noop)]
```

## 预防：避免在高峰期做

```bash
# 看当前连接数
mysql -u root -p -e "SHOW STATUS LIKE 'Threads_connected'"
```

连接少的时候（凌晨）做迁移，撞上长事务的概率低。

## 预防：大表用在线 DDL 工具

表超过千万行，`ALTER TABLE` 要几十分钟。用 `pt-online-schema-change` 或 `gh-ost`：

```bash
pt-online-schema-change \
  --alter "ADD INDEX idx_名字 (名字)" \
  D=商店,t=商店_商品 \
  --execute
```

原理：建一张新表、把数据慢慢拷过去、同步增量、最后改名。全程不锁原表。

代价是要有足够的磁盘空间（等于多一份表的大小）。

## 一次失败之后的处理

如果 migrate 已经失败了：

```bash
# 看迁移状态
python manage.py showmigrations 商店
```

```
[ ] 0008_商品索引
```

`[ ]` 表示没执行。Django 记录的状态是「没有这条迁移」。

但 MySQL 里那个索引可能已经加上去了（DDL 部分完成）。检查：

```sql
SHOW INDEX FROM 商店_商品 WHERE Key_name = 'idx_名字';
```

如果已经有了，但 Django 认为没有：

```bash
python manage.py migrate 商店 0008 --fake
```

`--fake` 只更新 Django 的迁移记录，不动数据库。

**这个操作要谨慎** —— 只在确认数据库状态已经是目标状态时才用。

## 一个完整的操作流程

```bash
# 1. 备份（大表也要备，别省）
python 备份.py 数据库

# 2. 看有没有长事务
mysql -u root -p -e "SELECT * FROM information_schema.innodb_trx\G"

# 3. 设锁等待超时
# （在迁移脚本里设，或者用 RunPython）

# 4. 执行
python manage.py migrate

# 5. 确认
mysql -u root -p 商店 -e "SHOW INDEX FROM 商店_商品"
python manage.py showmigrations 商店
```

## 一个教训

那次最后是 kill 了那个 `LIKE '%牛奶%'` 的查询。它扫了八万行，本来就是没索引的慢查询 —— 而我加的索引正是为了优化它。

顺序上：**先加索引再优化查询**。反过来的话，还没索引的时候就跑那个查询，会一直慢。

更好的做法是先给那个慢查询加超时，再没人用的时候做迁移。
""",
    标签=["MySQL", "迁移", "排查"],
)

加(
    "项目文档该放哪：仓库里还是别处",
    "工程化",
    "2026-10-28",
    r"""
文档散在三处：代码注释、仓库里的 md、某个在线文档。找的时候翻半天。

## 一、先分类

| 类型 | 例子 | 放哪 |
|---|---|---|
| 代码级 | 这个函数为什么这么写 | 代码注释 |
| 项目级 | 怎么跑起来、目录结构 | 仓库根 README |
| 操作级 | 怎么部署、怎么回滚 | 仓库 docs/ |
| 接口级 | 接口怎么调 | 仓库或自动生成 |
| 决策级 | 为什么选 A 不选 B | 仓库 docs/决策/ |
| 临时 | 这次改了什么 | 提交信息 |

**核心原则：和代码一起演进的东西放仓库。**

## 二、仓库里的结构

```
商店/
├─ README.md              从零跑起来的步骤
├─ docs/
│  ├─ 部署.md             部署、回滚、常见问题
│  ├─ 数据库.md           表结构、索引、备份恢复
│  ├─ 接口.md             接口清单（或指向自动生成）
│  └─ 决策/
│     ├─ 001-为什么用-Django.md
│     ├─ 002-购物车为什么存服务端.md
│     └─ 003-为什么不用-Kubernetes.md
└─ 商品/
   └─ models.py           代码里的注释解释「为什么」
```

## 三、README 只放六件事

```markdown
# 商店

超市购物 APP，个人练手项目。

## 是什么
前端 Vue3 + Vite，后端 Django 5 + MySQL + Redis，Docker Compose 部署。
数据量：商品约 2000 条，订单约 500 单/月。

## 怎么跑
（七步，每条能直接复制）

## 目录结构
（关键目录一句话说明）

## 部署
（指向 docs/部署.md）

## 还有什么没做
（诚实列出）

## 联系方式
```

**README 超过两屏就太长了**，细节挪到 `docs/`。

## 四、决策记录怎么写

```markdown
# 购物车为什么存服务端

时间：2026-07-28
状态：已采纳

## 背景
早期购物车存 localStorage，遇到五个问题：
换设备丢、清缓存丢、价格过期、登录后合并逻辑复杂、多标签页不同步。

## 选项
1. 继续用 localStorage，修补问题
2. 存服务端（数据库 + 匿名会话）
3. 用第三方购物车服务

## 决定
选 2。

## 理由
- 问题 1-4 是 localStorage 的本质限制，修补不了
- 匿名用户占数据库的成本可控（每月清理 30 天前的）
- 第三方服务对个人项目过重

## 代价
- 匿名用户也写数据库
- 要写会话迁移逻辑
- 多一个定期清理任务

## 后来
（三个月后回看：解决了全部五个问题，没引入新问题。匿名购物车只占 3MB。）
```

关键几段：**背景、选项、决定、理由、代价**。有「后来」更好 —— 能验证判断对不对。

## 五、接口文档：自动生成还是手写

### 自动生成（DRF + drf-spectacular）

```python
# settings.py
INSTALLED_APPS += ['drf_spectacular']

REST_FRAMEWORK = {
    'DEFAULT_SCHEMA_CLASS': 'drf_spectacular.openapi.AutoSchema',
}
```

```python
# urls.py
path('api/schema/', SpectacularAPIView.as_view()),
path('api/docs/', SpectacularSwaggerView.as_view(url_name='schema')),
```

**优点**：代码即文档，不会不同步。
**缺点**：注释写得不好，生成的文档很简陋；边界情况（比如「每页超过 100 按 100 算」）表达不出来。

### 手写

```markdown
## GET /商品/

| 参数 | 类型 | 说明 |
|---|---|---|
| 分类 | string | 分类别名 |
| 每页 | number | 默认 20，**超过 100 按 100 算** |
```

**优点**：边界、约定能写清。
**缺点**：会和代码不同步。

我的做法：**自动生成骨架 + 手写补充**。Swagger 给个大概，`docs/接口.md` 写边界和约定，并加一句「以 Swagger 为准，边界的详细规则见本文」。

## 六、别放哪

### 一、别只放聊天记录

「上次谁跟我说过这个配置在哪」—— 找不到了。

### 二、别只放本地文件

换机器就没了，别人也看不到。

### 三、别放在会过期的在线文档

独立于仓库的文档，代码改了没人想起来去更新它。半年后全是错的。

### 四、别用注释代替文档

```python
# 部署步骤：
# 1. ...
# 2. ...
```

代码注释里写部署步骤，找的时候要翻代码。而且新人不会想到去 `models.py` 里找部署方法。

## 七、怎么保证文档不过期

**一、代码改了就改文档，同一次提交**

```bash
git commit -m "订单表加付款时间字段

同步更新 docs/数据库.md"
```

**二、把文档检查放进 CI**

```yaml
- name: 检查文档里的命令能不能跑
  run: |
    # 简单做法：文档里的 bash 片段做语法检查
    grep -A 5 '```bash' README.md > /tmp/片段.sh
    bash -n /tmp/片段.sh
```

**三、每季度读一遍**

看有没有和现实不符的。特别是版本号、路径、命令。

## 八、一个实际的效果

把文档整理进仓库之后：

| | 之前 | 之后 |
|---|---|---|
| 新人跑起来的耗时 | 半天（问人） | 半小时（看 README） |
| 找部署步骤 | 翻聊天记录 | 打开 docs/部署.md |
| 三个月后自己回看 | 看不懂 | 看决策记录能想起来 |

## 九、一个提醒

**文档不是给别人看的，是给三个月后的自己看的。**

那时候你会忘记：为什么用这个方案、这个配置是什么意思、部署要跑哪几条命令。

写下来，比记住可靠。
""",
    标签=["文档", "工程", "协作"],
)

输出 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_清单_13.json")
with open(输出, "w", encoding="utf-8") as f:
    json.dump(清单, f, ensure_ascii=False, indent=2)

print(f"生成 {输出}  共 {len(清单)} 篇")
总 = 0
for 项 in 清单:
    字 = len(re.sub(r"\s", "", 项["正文"]))
    总 += 字
    print(f"  {项['日期']}  {项['分类']:12} {字:5}字  {项['标题']}")
print(f"\n共 {总} 字")
