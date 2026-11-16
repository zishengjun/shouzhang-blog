# -*- coding: utf-8 -*-
"""第十四批：补薄弱分类 —— React/Next、TypeScript、FastAPI、Nginx、Git、Linux。"""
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


# ══════════════════════ Git（现在只有 1 篇）
加(
    "git revert 和 reset 什么时候用哪个",
    "git",
    "2025-06-26",
    r"""
都用来「撤销」，但一个改写历史，一个不改。

## reset：本地还没推

```bash
# 情况：刚才的提交写错了，还没推
git reset --hard HEAD~1        # 彻底丢掉那次提交和改动
git reset --soft HEAD~1        # 丢掉提交，改动回到暂存区
git reset --mixed HEAD~1       # 丢掉提交，改动回到工作区（默认）
```

三种模式的区别：

| 模式 | 提交 | 暂存区 | 工作区 |
|---|---|---|---|
| `--soft` | 撤销 | 保留 | 保留 |
| `--mixed` | 撤销 | 撤销 | 保留 |
| `--hard` | 撤销 | 撤销 | **撤销** |

`--hard` 会丢改动，用完 `git reflog` 还能救回来（未 gc 之前）。

## revert：已经推了

```bash
git revert 提交哈希
```

生成一个**新提交**，内容是「把那次提交的改动反向应用」。历史保留，只是加了一条。

```
* 撤销"加了错误的索引"        ← revert 生成的
* 加了错误的索引
* 之前的提交
```

**已经推到远端的提交不要 reset** —— 别人的历史会和你分叉，再合并会有重复提交。

## 一个实际的场景

```bash
# 1. 发现线上有问题，是自己三小时前推的提交
git log --oneline -5
# a1b2c3d 加了错误的库存扣减逻辑
# d4e5f6g 商品列表优化

# 2. 确认那个提交只改了库存逻辑
git show a1b2c3d --stat

# 3. revert 它
git revert a1b2c3d

# 4. 推送
git push
```

不用回滚整个版本，只撤掉那一处改动。

## revert 一个 merge 提交

```bash
git revert -m 1 合并提交哈希
```

`-m 1` 表示「保留第一个父提交」（一般是主干）。不写会报错：

```
error: commit is a merge but no -m option was given
```

**注意**：revert 一个 merge 之后，那个分支以后想再合并进来，会有麻烦（Git 认为已经合并过）。要重新合并先 revert 那次 revert。

## 另一个选择：git restore

```bash
# 丢掉工作区某个文件的改动
git restore 文件.txt

# 从暂存区退出来，改动保留在工作区
git restore --staged 文件.txt

# 用某个提交的版本覆盖工作区
git restore --source=HEAD~2 文件.txt
```

`restore` 是 Git 2.23 才有的，职责更单一，比 `checkout` 不容易混。

## 一个对照表

| 想做什么 | 命令 | 改历史吗 |
|---|---|---|
| 丢掉工作区改动 | `git restore 文件` | 否 |
| 取消暂存 | `git restore --staged 文件` | 否 |
| 撤销最近一次提交（未推） | `git reset --soft HEAD~1` | 是 |
| 撤销某次提交（已推） | `git revert 哈希` | 否 |
| 回到某个历史状态看看 | `git checkout 哈希` | 否（脱离 HEAD） |
| 强行回到某个历史状态 | `git reset --hard 哈希` | 是 |

判断标准：**推过没有。** 推过就用 revert。

## 一个坑：reset 之后强推

```bash
git reset --hard HEAD~1
git push --force
```

如果别人已经基于那个提交工作了，强推会让他们的历史对不上。

`--force-with-lease` 稍微安全一点：

```bash
git push --force-with-lease
```

远程被别人更新过就拒绝，不会覆盖别人的提交。

但团队的共享分支还是别强推。

## reflog 救命

```bash
git reflog
# a1b2c3d HEAD@{0}: reset: moving to HEAD~1
# d4e5f6g HEAD@{1}: commit: 加了错误的索引
# ...

git reset --hard HEAD@{1}      # 回到 reset 之前
```

`reflog` 记录 HEAD 的每一次移动。`reset --hard` 过头了能靠它回来。

只保留 90 天（`gc.reflogExpire`），别拖。

## 一个反思

早期我只会 `reset --hard`。有一次在共享分支上推错了，reset 完强推，同事拉下来一堆冲突，花了两小时理。

后来学到 revert 才明白：**共享分支上的历史是公共的，不能改。**
""",
    标签=["Git", "撤销", "协作"],
)

加(
    "git stash：临时存一下，别让它变成垃圾场",
    "git",
    "2025-07-02",
    r"""
改了一半，突然要切分支修 bug。`stash` 能把改动收起来。

## 基本用法

```bash
git stash                        # 存（默认不含未跟踪文件）
git stash -u                     # 连未跟踪的新文件一起存
git stash -a                     # 连 .gitignore 忽略的也存
git stash list                   # 看都存了什么
git stash pop                    # 取出最近一个并删除
git stash apply                  # 取出最近一个但保留
git stash drop                   # 删掉最近一个
git stash clear                  # 全清掉
```

## 一个典型流程

```bash
# 在 功能A 分支改了一半
git stash -u

# 切到主干修 bug
git checkout main
# 修完提交
git checkout 功能A
git stash pop
```

## 命名，别只靠 pop

```bash
git stash push -m "购物车优惠券计算，改到一半"
```

`git stash list`：

```
stash@{0}: On 功能A: 购物车优惠券计算，改到一半
stash@{1}: WIP on main: a1b2c3d 商品列表
```

不写 `-m` 的话只有 `WIP on ...`，过两天完全不知道是什么。

## 取指定的某一个

```bash
git stash apply stash@{1}
```

默认取 `stash@{0}`（最近一个）。存多了要指定。

## 只看某个 stash 改了什么

```bash
git stash show -p stash@{0}
```

`-p` 显示具体 diff。

## 冲突怎么处理

```bash
git stash pop
# CONFLICT (content): Merge conflict in 购物车.vue
```

`pop` 遇到冲突时**不会删除 stash**（安全设计）。解决冲突后手动删：

```bash
git stash drop
```

`apply` 遇到冲突也会留着。

## 坑一：stash 不是备份

```bash
git stash clear     # 删掉全部，没有确认
```

`clear` 删了就找不回来（不在 reflog 里）。

要长期保存用分支：

```bash
git stash push -m "临时"
git stash branch 暂存分支 stash@{0}     # 把 stash 变成分支
```

`stash branch` 会创建分支、应用 stash、删除 stash。

## 坑二：stash 里的改动会过期

改了半年没取的 stash，取出来时和当前代码差很远，冲突一片。

**stash 是「几小时内」的临时措施**，不是长期存储。

## 坑三：pop 之后原来的 stash 没了

```bash
git stash pop       # 应用 + 删除
git stash apply     # 只应用
```

不确定能应用成功就用 `apply`，成功了再 `drop`。

## 坑四：switched branch 时忘带 stash

```bash
git stash -u
git checkout main
# ... 忘了 stash，直接在 main 上改了别的
git checkout 功能A
git stash pop
```

如果两次改动碰了同一个文件，会冲突。所以 stash 名字要写清楚，`list` 时能看出来。

## 一个替代方案：直接提交

```bash
git commit -m "WIP: 购物车优惠券，改到一半"     # 临时提交
# ... 去修 bug
git checkout 功能A
git reset --soft HEAD~1                        # 把临时提交变回改动
```

思路和 stash 一样，但更「看得见」—— 在 `git log` 里，也不怕忘。

不过 WIP 提交会污染历史。如果是短期的，`stash` 更干净。

## 一个对照

| 需求 | 用 |
|---|---|
| 几小时内切一下 | `stash` |
| 要长期保存 | 开分支 |
| 要给别人看 | 提交 + 推分支 |
| 不确定能不能应用成功 | `apply` 而不是 `pop` |

## 一个实际经验

`stash` 用得最多的时候是「正在改 A，被叫去修 B」—— 一天可能三次。

后来改成：**任何改动都先开分支**。这样不切分支就不需要 stash。

```bash
git checkout -b 功能/优惠券
# 改到一半被叫走
# 直接切到别的分支，改动留在原分支的工作区（但 checkout 会带着走...）
```

不行，`checkout` 会把工作区改动带到新分支。所以还是有 `stash` 或临时提交的需求。

**结论**：只要你在同一个仓库里多任务，`stash` 或临时提交总要选一个。加 `-m` 命名，别让它变成垃圾场。
""",
    标签=["Git", "stash"],
)

# ══════════════════════ TypeScript（现在 5 篇）
加(
    "TS 的类型断言不是转换，别用它修 bug",
    "typescript",
    "2024-10-02",
    r"""
```ts
const 价格 = 数据.价格 as number
console.log(价格 * 2)      // NaN
```

`as number` 只告诉编译器「相信我这是数字」，运行时什么都没变。如果 `数据.价格` 是字符串 `'10'`，`'10' * 2` 得 `20`（JS 会隐式转换），但 `'十' * 2` 是 `NaN`。

## 断言不改变运行时

```ts
const 值 = '文字' as unknown as number
console.log(typeof 值)      // 'string'  —— 完全没变
console.log(值 + 1)         // '文字1'
```

`as` 是**编译期的承诺**，编译完就消失了。

## 什么时候可以用

### 一、你比编译器更清楚

```ts
// document.getElementById 返回 HTMLElement | null
const 画布 = document.getElementById('画布') as HTMLCanvasElement
const 上下文 = 画布.getContext('2d')
```

`getElementById` 不知道具体是哪种元素，但写代码的人知道这里一定是 canvas。

### 二、类型定义不完整

```ts
// 第三方库的类型定义漏了某个字段
const 配置 = window.我的库配置 as 我的配置类型
```

### 三、收窄之后

```ts
if (某值 === null) return
// 到这里 某值 一定不是 null，不需要断言
```

## 什么时候别用

### 一、接口返回的数据

```ts
// 危险
const 商品们 = await 回.json() as 商品[]
```

接口返回什么就是什么，`as` 不会校验。字段名错了、类型错了，运行时才炸。

**应该校验**：

```ts
import { z } from 'zod'

const 商品结构 = z.object({
  id: z.number(),
  名字: z.string(),
  价格: z.number(),
})

const 商品们 = z.array(商品结构).parse(await 回.json())
```

校验失败会抛错，带具体哪个字段不对：

```
ZodError: [
  { "code": "invalid_type", "expected": "number", "received": "string", "path": ["0", "价格"] }
]
```

### 二、想「修掉」类型错误

```ts
// 编译器说不匹配，加个 as 让它闭嘴
const 结果: 结果类型 = 拿到的东西 as 结果类型
```

这只是把错误藏起来。真跑起来可能崩。

**正确的做法是搞清楚为什么不匹配。**

### 三、双重断言

```ts
const 值 = 某值 as unknown as 目标类型
```

`as unknown as X` 表示「这两个类型毫无关系，但我硬要转」。几乎总是错的。

## 一个替代：类型守卫

```ts
function 是商品(值: unknown): 值 is 商品 {
  return (
    typeof 值 === 'object' &&
    值 !== null &&
    typeof (值 as 商品).id === 'number' &&
    typeof (值 as 商品).名字 === 'string'
  )
}

const 数据 = await 回.json()
if (是商品(数据)) {
  // 这里 数据 是 商品
}
```

`值 is 商品` 让编译器在判断之后收窄类型。运行时真的检查了，比 `as` 安全。

## 一个更省事的写法

```ts
const 商品们 = (await 回.json()) as 商品[]
```

如果只是「结构肯定对」，用 `as` 也能跑。但要接受两个后果：

1. **字段改名了不会报错** —— 比如后端把 `名字` 改成 `name`，前端 `商品.名字` 是 `undefined`
2. **类型错了不会报错** —— `价格` 变成字符串，算合计时得 `NaN`

如果接口不稳定，用 zod 之类校验一次，成本不高：

```ts
const 回 = await fetch('/商品/')
const 原始 = await 回.json()
const 商品们 = 商品们结构.parse(原始)      // 一次校验，之后全安全
```

## 一个实际踩的坑

```ts
interface 商品 {
  id: number
  价格: number
}

const 商品 = (await 回.json()) as 商品
const 合计 = 商品.价格 * 数量       // NaN
```

后端返回 `"价格": "19.90"`（因为 Django 的 `Decimal` 序列化成了字符串）。`as` 让它通过了编译，但 `'19.90' * 2` 得 `39.8`（字符串转数字成功了），换成 `'19.90元' * 2` 就是 `NaN`。

修法有两个：

```ts
// 一、后端改成返回数字
return {'价格': float(商品.价格)}

// 二、前端显式转换
const 价格 = Number(商品.价格) || 0
```

**根因在后端**。用 `as` 掩盖了它。

## 一个规则

```
as 只用在「我知道类型，编译器不知道」的地方。
不用在「编译器发现了问题，我想让它闭嘴」的地方。
```

前者是补信息，后者是藏 bug。
""",
    标签=["TypeScript", "类型断言"],
)

加(
    "TS 里处理 null 的几种写法哪个好用",
    "typescript",
    "2024-10-10",
    r"""
`strictNullChecks` 打开后，`null` 和 `undefined` 变成必须显式处理的类型。

## 五种写法

```ts
// 一、直接判断
let 名字: string | null = 取名字()
if (名字 === null) {
  名字 = '匿名'
}
console.log(名字.length)      // 收窄成 string

// 二、?? 默认值
const 名字2 = 取名字() ?? '匿名'

// 三、?. 可选链
const 长度 = 用户?.资料?.名字?.length

// 四、! 非空断言
const 长度2 = 用户!.资料!.名字!.length      // 危险

// 五、类型守卫函数
function 有值<T>(值: T | null | undefined): 值 is T {
  return 值 !== null && 值 !== undefined
}
```

## 什么时候用哪个

### 一、`??` 最常用

```ts
const 每页 = Number(参数.get('每页')) ?? 20
const 名字 = 用户.昵称 ?? 用户.账号 ?? '匿名'
```

链式的 `??` 很清晰：第一个有值就用它。

**注意 `??` 和 `||` 的区别**：

```ts
0 || 20      // 20  ← 0 被当成假值
0 ?? 20      // 0   ← 对

'' || '默认'  // '默认'
'' ?? '默认'  // ''
```

数字和字符串的默认值必须用 `??`。

### 二、`?.` 用于层级访问

```ts
const 城市 = 订单?.地址?.城市 ?? '未填'
```

只对 `null` 和 `undefined` 短路。如果 `订单` 是 `{}`（没有 `地址`），`订单?.地址` 得 `undefined`，继续短路，最终 `'未填'`。

### 三、`!` 尽量别用

```ts
const 元素 = document.getElementById('画布')!
元素.width = 800
```

`!` 是「我保证不是 null」。如果真是 null，运行时报：

```
TypeError: Cannot set properties of null
```

**比编译错误难查得多。**

替代：

```ts
const 元素 = document.getElementById('画布')
if (!元素) {
  throw new Error('找不到画布元素')
}
元素.width = 800      // 这里 元素 是 HTMLElement
```

多三行，但出错时有明确消息。

### 四、类型守卫函数

```ts
function 有值<T>(值: T | null | undefined): 值 is T {
  return 值 !== null && 值 !== undefined
}

// 过滤掉空值
const 有价格的 = 商品们.filter(项 => 有值(项.价格))
// 类型是 { id: number; 价格: number }[]
```

`.filter(Boolean)` 在 TS 里不会收窄类型，要显式写守卫。

## 一个实际的问题：可选字段和 undefined

```ts
interface 商品 {
  名字: string
  摘要?: string        // 可选
}

const 商品: 商品 = { 名字: '牛奶' }
console.log(商品.摘要.length)      // 报错：可能为 undefined
```

修法：

```ts
// 一、?? 兜底
const 摘要长度 = (商品.摘要 ?? '').length

// 二、判断
if (商品.摘要) {
  console.log(商品.摘要.length)
}

// 三、改接口定义：null 而不是可选
interface 商品 {
  名字: string
  摘要: string | null     // 字段一定有，值可能是 null
}
```

第三种更明确 —— 「有没有这个字段」和「值是不是空」是两回事。

前端解析 JSON 时，可选字段和值为 null 的字段行为一样（都是 `undefined` 或 `null`），不如统一定义成 `string | null`。

## 数组查找的 null

```ts
const 商品 = 商品们.find(项 => 项.id === 编号)
console.log(商品.名字)      // 报错：可能 undefined
```

三种处理：

```ts
// 一、抛错（找不到就是异常）
const 商品 = 商品们.find(项 => 项.id === 编号)
if (!商品) throw new Error(`找不到商品 ${编号}`)
console.log(商品.名字)

// 二、给默认值
const 商品 = 商品们.find(...) ?? { id: 0, 名字: '（已下架）', 价格: 0 }

// 三、早返回
function 显示(编号: number) {
  const 商品 = 商品们.find(项 => 项.id === 编号)
  if (!商品) return null
  return 商品.名字
}
```

**别用 `!` 一把梭**：

```ts
const 商品 = 商品们.find(项 => 项.id === 编号)!
console.log(商品.名字)      // 找不到就崩，栈还看不出原因
```

## 一个配置建议

```json
// tsconfig.json
{
  "compilerOptions": {
    "strict": true,
    "noUncheckedIndexedAccess": true
  }
}
```

`noUncheckedIndexedAccess` 让数组下标访问返回 `T | undefined`：

```ts
const 第一个 = 商品们[0]
// 类型是 商品 | undefined
```

更啰嗦，但避免「数组是空的却当成有值」。

## 一个总结

```
??  → 给默认值（首选）
?.  → 层级访问
判断 → 需要走不同分支时
守卫函数 → 处理数组和 unknown
!   → 几乎不用
```

`!` 是唯一会让你「编译过、运行时崩」的写法。其他四种都安全。
""",
    标签=["TypeScript", "null", "类型"],
)

# ══════════════════════ React / Next（现在 4 篇）
加(
    "React 的 hooks 规则为什么不能破坏",
    "react-next",
    "2024-11-02",
    r"""
```
React Hook "useState" is called conditionally.
React Hooks must be called in the exact same order in every component render.
```

这个错误不是风格问题，是 React 的机制决定的。

## hooks 靠调用顺序工作

```jsx
function 组件() {
  const [甲, 设甲] = useState(1)      // 第 1 个 hook
  const [乙, 设乙] = useState(2)      // 第 2 个 hook
  useEffect(() => {}, [])             // 第 3 个 hook
}
```

React 内部用一个数组存这些状态：

```
[甲的值, 乙的值, effect]
  ↑ 索引 0  ↑ 索引 1  ↑ 索引 2
```

每次渲染都按顺序取。所以**顺序必须一致**。

## 破坏顺序的写法

```jsx
function 组件({ 是管理员 }) {
  const [名字, 设名字] = useState('')

  if (是管理员) {
    const [权限, 设权限] = useState([])      // 条件调用
  }

  const [页, 设页] = useState(1)
}
```

`是管理员` 为 true 时，hook 顺序是：`名字(0)`、`权限(1)`、`页(2)`。
为 false 时：`名字(0)`、`页(1)`。

React 第二次渲染时，读到索引 1 的是 `页` 的状态，但组件以为那是 `权限`。状态错位。

## 正确写法：把条件放在 hook 内部

```jsx
function 组件({ 是管理员 }) {
  const [名字, 设名字] = useState('')
  const [权限, 设权限] = useState([])      // 总是调用
  const [页, 设页] = useState(1)

  // 用的时候才判断
  const 有效权限 = 是管理员 ? 权限 : []
}
```

hook 全部无条件调用，条件只影响「怎么用这个值」。

## 早返回也会破坏顺序

```jsx
function 组件({ 数据 }) {
  const [甲] = useState(1)

  if (!数据) return null          // 早返回

  const [乙] = useState(2)        // 上面返回了就不执行
  return <div>{甲}{乙}</div>
}
```

第二次渲染 `数据` 有了，`乙` 才开始调用 —— 顺序变了。

修法：

```jsx
function 组件({ 数据 }) {
  const [甲] = useState(1)
  const [乙] = useState(2)        // 先全部调用

  if (!数据) return null          // 再返回
  return <div>{甲}{乙}</div>
}
```

**所有 hook 放在函数最上面，早返回放在 hook 之后。**

## 循环里调 hook

```jsx
function 列表({ 项们 }) {
  return 项们.map(项 => {
    const [选中, 设选中] = useState(false)     // 数量不固定
    return <div onClick={() => 设选中(!选中)}>{项.名字}</div>
  })
}
```

`项们` 长度变了，hook 数量也变。

修法：把状态提到父组件，或者抽成子组件：

```jsx
function 项({ 项 }) {
  const [选中, 设选中] = useState(false)       // 每个子组件一份
  return <div onClick={() => 设选中(!选中)}>{项.名字}</div>
}

function 列表({ 项们 }) {
  return 项们.map(项 => <项 key={项.id} 项={项} />)
}
```

## 自定义 hook 也是 hook

```tsx
function 用选中(初始: boolean) {
  const [选中, 设选中] = useState(初始)
  return { 选中, 设选中: () => 设选中(!选中) }
}

function 组件() {
  if (某条件) {
    const 选中 = 用选中(false)      // 一样违规
  }
}
```

自定义 hook 内部也是 `useState`，所以调用它同样受规则限制。

## ESLint 能抓

```bash
npm i -D eslint-plugin-react-hooks
```

```json
{
  "plugins": ["react-hooks"],
  "rules": {
    "react-hooks/rules-of-hooks": "error",
    "react-hooks/exhaustive-deps": "warn"
  }
}
```

`rules-of-hooks` 抓的正是这些：条件调用、循环调用、早返回之后的调用。

**这条规则要开成 error，不能只是 warn。**

## 为什么 Vue 没这个问题

Vue3 的组合式 API 也是函数式写状态：

```ts
const 计数 = ref(0)
```

但它不依赖调用顺序 —— 每个 `ref` 自己是个独立对象，不存在「按索引取」。所以 Vue 里可以条件调用 `useXxx()`：

```ts
if (要统计) {
  const 统计 = use统计()
}
```

这是 Vue 和 React 的根本差别之一。

## 一个绕过的写法（不推荐）

```jsx
function 组件({ 类型 }) {
  const 状态 = 类型 === 'A' ? useA状态() : useB状态()
}
```

看起来像条件调用，但**两个 hook 都执行了**（三元表达式两边都求值？不 —— 只求值一边）。

这是违规的。正确做法：

```jsx
function 组件({ 类型 }) {
  const A状态 = useA状态()      // 都调
  const B状态 = useB状态()
  const 状态 = 类型 === 'A' ? A状态 : B状态
}
```

代价是多调了一个 hook（如果它发请求，两个都发）。这时候该判断是不是真的需要两个。

## 一个反思

最早觉得这条规则很烦：「我明明知道条件不会变，为什么不能写 if」。

理解机制之后就明白了：**React 不知道条件会不会变**，它只能保证「顺序一致就一定正确」。规则是为了让这个保证成立。
""",
    标签=["React", "hooks"],
)

加(
    "Next.js 的数据获取：server component 里能做什么",
    "react-next",
    "2024-11-10",
    r"""
App Router 里，`page.jsx` 默认是服务器组件，可以直接 `async`。

## 可以直接做的事

### 一、查数据库

```jsx
// app/商品/page.jsx
export default async function 商品页() {
  const 商品们 = await 数据库.查商品({ 上架: true })
  return <列表 数据们={商品们} />
}
```

不用发 HTTP，直接调数据库。省一次网络往返。

### 二、读密钥

```jsx
export default async function 页() {
  const 密钥 = process.env.数据库密码       // 只在服务器，不会打进前端包
  ...
}
```

在客户端组件里读 `process.env` 只能是 `NEXT_PUBLIC_` 开头的，其他都是 `undefined`。

### 三、多次并发查

```jsx
export default async function 商品详情({ params }) {
  const [商品, 评论, 相关] = await Promise.all([
    数据库.取商品(params.编号),
    数据库.取评论(params.编号),
    数据库.取相关商品(params.编号),
  ])
  ...
}
```

服务器组件的 `await` 不阻塞其他请求（Node 的异步），并发查很快。

## 不能做的事

```jsx
export default async function 页() {
  const [状态, 设状态] = useState(0)        // 报错
  onClick={() => {}}                        // 不能用
  window.localStorage.getItem('x')          // window 不存在
}
```

服务器上没有 `window`、`document`、`localStorage`。

## 数据获取的三种方式

### 一、直接查（推荐）

```jsx
// 服务器组件里直接调数据层
const 商品们 = await 数据层.查商品()
```

好处：少一层 HTTP、能直接用内部函数、类型共享。

### 二、fetch 内部 API

```jsx
const 回 = await fetch('http://127.0.0.1:8000/api/商品/')
const 商品们 = await 回.json()
```

**不推荐** —— 服务器组件再去请求自己的 API，多一次网络往返，而且要把地址写死。

只有「API 是独立的第三方服务」时才这么用。

### 三、在客户端组件里 fetch

```jsx
'use client'
export default function 列表() {
  const [商品们, 设商品们] = useState([])
  useEffect(() => {
    fetch('/api/商品/').then(r => r.json()).then(设商品们)
  }, [])
  ...
}
```

首屏白屏（要等 JS 下载 + 请求），除非数据必须依赖客户端状态（比如用户交互后才决定查什么）。

## 缓存要显式控制

```jsx
// 默认：永久缓存（构建时生成静态页）
const 商品们 = await 数据层.查商品()

// 每次请求都取最新
export const dynamic = 'force-dynamic'

// 或者
const 商品们 = await 数据层.查商品({ cache: 'no-store' })

// 定时重新验证
const 商品们 = await 数据层.查商品({ next: { revalidate: 60 } })
```

**默认永久缓存是最容易踩的坑** —— 后台改了商品，前台还是旧的。

## 页面级配置

```jsx
// app/商品/page.jsx

// 每次请求都重新渲染
export const dynamic = 'force-dynamic'

// 或者：每 30 秒重新生成
export const revalidate = 30

export default async function 商品页() {
  ...
}
```

## 分页和搜索参数

```jsx
export default async function 商品页({ searchParams }) {
  const 页 = Number(searchParams.页) || 1
  const 分类 = searchParams.分类 || ''

  const 数据 = await 数据层.查商品({ 页, 分类 })
  return <列表 数据们={数据.列表} 总数={数据.总数} />
}
```

`searchParams` 是 `?页=2&分类=生鲜` 解析出来的对象。

注意 `searchParams` 在 Next 15 之后是 Promise：

```jsx
export default async function 商品页({ searchParams }) {
  const 参数 = await searchParams        // Next 15+
  const 页 = Number(参数.页) || 1
  ...
}
```

## 加载状态

```jsx
// app/商品/loading.jsx
export default function 加载中() {
  return <骨架列表 />
}
```

放在同目录，页面在加载时自动显示。

## 错误处理

```jsx
// app/商品/error.jsx
'use client'
export default function 出错({ error, reset }) {
  return (
    <div>
      <p>出错了：{error.message}</p>
      <button onClick={reset}>再试一次</button>
    </div>
  )
}
```

服务器组件抛错会转到最近的 `error.jsx`。

## 一个实际的对比

同一个商品列表页：

| | 客户端渲染（Vue/React SPA） | 服务器组件（Next） |
|---|---|---|
| 首屏 HTML | 空壳 | 完整内容 |
| 数据请求 | 浏览器发 | 服务器直接查 |
| 密钥安全 | 不能放前端 | 安全 |
| 交互 | 全支持 | 要下到客户端组件 |
| 服务器压力 | 小 | 每次渲染都查库 |

**代价是服务器压力** —— 每次访问都要渲染一次。流量大时这个差别明显。

## 一个坑：服务器组件的日期格式化

```jsx
export default async function 页() {
  return <span>{new Date().toLocaleString()}</span>
}
```

服务器和浏览器的时区可能不同。用户在北京看到的是服务器的时区。

```jsx
// 显式指定
new Intl.DateTimeFormat('zh-CN', { timeZone: 'Asia/Shanghai' }).format(new Date())
```

或者下到客户端组件里格式化。

## 一个判断

| 数据 | 在哪查 |
|---|---|
| 页面初始数据 | 服务器组件 |
| 依赖用户交互才查 | 客户端组件 |
| 需要密钥 | 服务器组件 |
| 频繁变化（实时） | 客户端轮询 / WebSocket |

服务器组件优先，只有必须交互时才下到客户端。
""",
    标签=["Next.js", "React", "数据获取"],
)

# ══════════════════════ FastAPI（现在 3 篇）
加(
    "FastAPI 的异步：什么时候 async 反而更慢",
    "fastapi",
    "2025-08-08",
    r"""
看着「异步一定快」，把同步接口全改成 `async`，结果并发能力反而降了。

## 先看 FastAPI 怎么跑

```python
@app.get('/商品/')
async def 商品列表():
    return await 数据库.异步查()
```

FastAPI 把 `async def` 的接口放在事件循环里跑。多个请求并发时，一个在等 IO，事件循环去处理另一个。

```python
@app.get('/商品/')
def 商品列表():          # 注意：没有 async
    return 数据库.同步查()
```

同步接口不在事件循环里跑 —— FastAPI 会把它丢到**线程池**（默认 40 个线程）执行。

两种方式都能并发，但机制不同。

## 异步接口里写同步代码 = 灾难

```python
@app.get('/商品/')
async def 商品列表():
    # 这个查询是同步的（比如用同步的 SQLAlchemy）
    return 数据库.同步查()      # 阻塞整个事件循环
```

`async def` 里的同步代码会**阻塞事件循环**。这期间所有其他请求（包括别的异步接口）都等着。

**一个慢查询能把整个服务卡住。**

## 实测对比

假设每个查询耗时 100ms，10 个并发请求：

| 写法 | 总耗时 | 说明 |
|---|---|---|
| `async def` + 同步查询 | 1000ms | 串行了 |
| `def` + 同步查询 | 约 100ms | 线程池并行 |
| `async def` + 异步查询 | 约 100ms | 事件循环并发 |

第二种反而比第一种快。

## 怎么判断该用哪个

### 一、用 async 的前提：整条链都是异步的

```python
# 异步 ORM（Tortoise / SQLAlchemy async）
@app.get('/商品/')
async def 商品列表():
    return await 商品表.all()

# 异步 HTTP 客户端
@app.get('/外部数据/')
async def 外部():
    async with httpx.AsyncClient() as 客户端:
        return (await 客户端.get('https://api.example.com/')).json()
```

数据库驱动、HTTP 客户端都要用异步版。

### 二、有一个环节是同步的，就用 def

```python
@app.get('/商品/')
def 商品列表():
    # pymysql / mysqlclient 都是同步的
    return 数据库.同步查()
```

FastAPI 自动放线程池，不阻塞事件循环。

### 三、混合情况用 run_in_threadpool

```python
from starlette.concurrency import run_in_threadpool

@app.get('/商品/')
async def 商品列表():
    # 主体是异步，个别地方要调同步函数
    参数 = await 取缓存参数()
    结果 = await run_in_threadpool(同步查数据库, 参数)
    return 结果
```

明确告诉框架「这段是阻塞的，放到线程池」。

## 为什么早期我改错了

当时的代码：

```python
# 改之前
@app.get('/商品/')
def 商品列表():
    return 数据库.同步查()

# "优化"成异步
@app.get('/商品/')
async def 商品列表():
    return 数据库.同步查()      # 只是加了个 async，代码没变
```

只是加 `async` 关键字，内部还是同步查询。结果：并发时串行，比原来慢十倍。

**改异步不是加关键字，是把整条链换掉。**

## 线程池的大小

```python
# 默认 40
import anyio
anyio.to_thread.current_default_thread_limiter().total_tokens = 100
```

同步接口多、每个都慢的时候，线程池会成为瓶颈。默认 40 个线程意味着「最多 40 个同步请求同时处理」，第 41 个要等。

## 一个折中：区分读和写

```python
# 读接口：同步（走线程池）
@app.get('/商品/')
def 商品列表():
    ...

# 等待型接口：异步（比如调外部慢接口）
@app.get('/推荐/')
async def 推荐():
    async with httpx.AsyncClient() as 客户端:
        结果们 = await asyncio.gather(*[客户端.get(地址) for 地址 in 外部地址们])
    return 合并(结果们)
```

「等外部多个接口」是异步最有价值的地方 —— 20 个请求并发，总耗时等于最慢的那个。

## 一个检查清单

```
[ ] 接口是 async def 吗？
    → 里面有没有同步的数据库/HTTP/文件操作？
       → 有：改成 def，或者用 run_in_threadpool 包住
[ ] 接口是 def 吗？
    → 里面有没有很慢的 CPU 计算？
       → 有：线程池也帮不了（GIL），考虑 multiprocessing 或拆任务
[ ] 有没有大量长时间的异步任务？
    → 有：用 BackgroundTasks 或者 Celery，别占着请求
```

## 一个实际的数字

商品列表接口，同步查询 100ms：

| 并发数 | def（线程池） | async def（错的） |
|---|---|---|
| 1 | 100ms | 100ms |
| 10 | 120ms | 1000ms |
| 50 | 400ms | 5000ms |

`def` 版本并发 50 时 400ms（线程池里排队），`async def` 版本严格串行。

## 一个提醒

**UVicorn 的 worker 数也要配。**

```bash
uvicorn main:app --workers 4
```

4 个进程，每个有自己的事件循环和线程池。单核服务器配 1 个就够（多了反而切换开销）。

CPU 核数 × 1~2 是常见配置。异步框架不需要像同步那样开很多 worker —— 一个 worker 靠事件循环就能处理很多并发。
""",
    标签=["FastAPI", "异步", "性能"],
)

# ══════════════════════ Nginx（现在 2 篇）
加(
    "Nginx 的常见配置错误",
    "nginx",
    "2025-06-26",
    r"""
配过十几次 Nginx，每次都会踩到其中一两个。

## 一、`proxy_pass` 末尾的斜杠

```nginx
location /接口/ {
    proxy_pass http://127.0.0.1:8000/;      # 有斜杠：剥掉 /接口
}

location /接口/ {
    proxy_pass http://127.0.0.1:8000;       # 没斜杠：保留 /接口
}
```

| 请求 | 有斜杠 | 没斜杠 |
|---|---|---|
| `/接口/商品/` | `/商品/` | `/接口/商品/` |

**后端按哪个写的，就按哪个配。** 两边不一致就是 404。

## 二、`root` 和 `alias`

```nginx
location /静态/ {
    root /var/www;           # /静态/a.css → /var/www/静态/a.css
}

location /静态/ {
    alias /var/www/静态/;    # /静态/a.css → /var/www/静态/a.css
}
```

两者结果一样，但路径不同：

```nginx
location /静态/ {
    root /var/www/静态/;     # /静态/a.css → /var/www/静态/静态/a.css  ← 多了一层
}
```

`alias` 是「替换掉 location 那段」，`root` 是「拼在后面」。

## 三、`location` 的优先级

```
1. =      精确匹配，最高
2. ^~     前缀匹配，命中后不再看正则
3. ~ / ~* 正则匹配（区分/不区分大小写）
4. /path  普通前缀匹配，最长优先
```

```nginx
location = /健康检查 { return 200; }         # 只匹配这一个路径
location ^~ /静态/ { ... }                   # 前缀，不检查正则
location ~ \.php$ { ... }                    # 正则
location / { ... }                           # 兜底
```

**坑在这**：`~ \.js$` 会匹配所有 `.js`，包括 `/静态/` 下的。要小心正则把静态文件也拦了。

## 四、`add_header` 会被继承覆盖

```nginx
server {
    add_header X-Frame-Options "DENY";

    location /接口/ {
        add_header X-Custom "x";        # 这里只加了 X-Custom
        proxy_pass ...;
    }
}
```

`location` 里只要写了一个 `add_header`，**server 级的所有 `add_header` 都不继承**了。`X-Frame-Options` 丢了。

修法：

```nginx
location /接口/ {
    add_header X-Frame-Options "DENY";       # 重复写
    add_header X-Custom "x";
    proxy_pass ...;
}
```

或者用 `include` 抽出来：

```nginx
# 安全头.conf
add_header X-Frame-Options "DENY" always;
add_header X-Content-Type-Options "nosniff" always;

# 各处
include 安全头.conf;
```

## 五、`client_max_body_size` 默认 1M

```nginx
client_max_body_size 1m;      # 默认值
```

上传图片超过 1M 就报：

```
413 Request Entity Too Large
```

而且这个错误来自 Nginx，Django 的日志里看不到 —— 容易以为是代码问题。

```nginx
client_max_body_size 20m;
```

## 六、`try_files` 和 SPA 路由

```nginx
location / {
    try_files $uri $uri/ /index.html;
}
```

前端路由 `/商品/123` 在服务器上没有对应文件，回退到 `index.html` 让前端处理。

不配的话，刷新页面就 404。

## 七、gzip 只对特定类型生效

```nginx
gzip on;
gzip_types text/css application/javascript application/json;
```

默认只压 `text/html`。CSS、JS、JSON 要显式列出。

`text/html` 不用写（默认包含），但 `application/json` 必须写 —— 不写接口响应就不压。

## 八、`rewrite` 的 last 和 break

```nginx
rewrite ^/旧地址$ /新地址 last;      # 重写后重新匹配 location
rewrite ^/旧地址$ /新地址 break;     # 重写后在当前 location 继续
```

`last` 会重新走一遍 location 匹配，`break` 不会。用错会有循环重定向（`rewrite or internal redirection cycle`）。

## 九、`proxy_set_header Host`

```nginx
proxy_pass http://127.0.0.1:8000;
# 不写 proxy_set_header Host，后端收到的 Host 是 127.0.0.1:8000
```

Django 的 `ALLOWED_HOSTS` 会拒绝，或者生成的绝对 URL 变成 `http://127.0.0.1:8000/...`。

要写：

```nginx
proxy_set_header Host $host;
proxy_set_header X-Real-IP $remote_addr;
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
proxy_set_header X-Forwarded-Proto $scheme;
```

四个都要，少了任何一个都可能出问题。

## 十、改完一定要测

```bash
sudo nginx -t
```

```
nginx: configuration file /etc/nginx/nginx.conf test is successful
```

有错时：

```
nginx: [emerg] unknown directive "prox_pass" in /etc/nginx/sites-enabled/商店:12
nginx: configuration file /etc/nginx/nginx.conf test failed
```

不测就 reload，Nginx 会拒载新配置但继续用旧的 —— 你以为改生效了，实际没有。

## 十一、`reload` 还是 `restart`

```bash
sudo systemctl reload nginx     # 平滑重载，不断连接
sudo systemctl restart nginx    # 重启，短暂中断
```

改配置用 `reload`。改 systemd unit 或二进制才用 `restart`。

## 一个排查顺序

```
1. nginx -t              配置语法对不对
2. curl -I 直连后端      后端本身通不通
3. curl -I 走 Nginx      代理配得对不对
4. tail error.log        具体错误
5. 看 access.log 状态码   是 404 还是 502
```

第 2 步和第 3 步对比，能立刻分清「后端问题」还是「代理问题」。

## 一个实际的坑

```nginx
location /接口/ {
    proxy_pass http://127.0.0.1:8000/;
    add_header Access-Control-Allow-Origin "*";      # 想加 CORS
}
```

`add_header` 只在**响应状态码是 200/201/204/206/301/302/303/304/307/308** 时生效。500 响应不会加这个头。

要所有状态码都加：

```nginx
add_header Access-Control-Allow-Origin "*" always;
```

`always` 关键字。这个细节文档里有，但容易漏。
""",
    标签=["Nginx", "配置", "排查"],
)

# ══════════════════════ Linux（现在 3 篇）
加(
    "Linux 权限：为什么 sudo 也删不掉文件",
    "linux-ssh",
    "2025-05-28",
    r"""
```bash
$ sudo rm /var/www/商店/上传/图.png
rm: cannot remove '/var/www/商店/上传/图.png': Permission denied
```

`sudo` 是 root，还删不掉？

## 删除文件看的是「目录」的权限

文件的内容由文件权限管，**删除由父目录的写权限管**。

```bash
ls -ld /var/www/商店/上传/
# drwxr-xr-x 2 www-data www-data 4096 Nov 15 10:00 ./
```

`drwxr-xr-x` = 755。其他用户（包括 root 之外的）没有 `w`，不能在这个目录里增删文件。

但 root 应该能绕过... 除非：

1. **文件被 chattr 加了不可变属性**
2. **目录是只读挂载**
3. **SELinux / AppArmor 拦了**

## 检查一：不可变属性

```bash
lsattr /var/www/商店/上传/图.png
# ----i---------e---- /var/www/商店/上传/图.png
```

`i` 表示 immutable —— 连 root 都改不了（谁都不能，除非先去掉这个属性）。

```bash
sudo chattr -i /var/www/商店/上传/图.png
sudo rm /var/www/商店/上传/图.png
```

这个属性常被用来防误删，或者被恶意程序用来藏文件。

## 检查二：只读挂载

```bash
mount | grep /var/www
# /dev/vdb1 on /var/www type ext4 (ro,relatime)
```

`ro` 表示只读。要重新挂载：

```bash
sudo mount -o remount,rw /var/www
```

## 检查三：SELinux

```bash
getenforce
# Enforcing
```

```bash
sudo ausearch -m avc -ts recent | tail
# type=AVC msg=audit(...): avc: denied { unlink } for pid=... name="图.png" ...
```

被拒的操作用 `semanage fcontext` 修上下文，或者临时关掉（不推荐）。

## 更常见的：文件属于别人

```bash
$ ls -l /var/www/商店/上传/
-rw-r--r-- 1 root root 102400 Nov 15 10:00 图.png
```

文件属于 root，但你在用 `www-data` 跑服务，删不了（目录权限不足）。

修：

```bash
sudo chown -R www-data:www-data /var/www/商店/上传
```

## 权限数字怎么看

```bash
ls -l
# -rw-r--r--  1 用户 组  1024 Nov 15 10:00 文件.txt
# drwxr-xr-x  2 用户 组  4096 Nov 15 10:00 目录/
```

十位：

```
-  rw-  r--  r--
↑   ↑    ↑    ↑
类型 所有者 组  其他
```

类型：`-` 文件、`d` 目录、`l` 链接。

三个权限位：`r` 读（4）、`w` 写（2）、`x` 执行（1）。

| 数字 | 权限 | 常见用途 |
|---|---|---|
| 644 | rw-r--r-- | 普通文件 |
| 755 | rwxr-xr-x | 目录、可执行脚本 |
| 600 | rw------- | 私钥、含密码的配置 |
| 700 | rwx------ | 私有的目录（如 `.ssh`） |
| 777 | rwxrwxrwx | **几乎总是错的** |

## 一个常见错误：给 777

```bash
sudo chmod -R 777 /var/www/商店
```

「全开权限就好了」—— 能跑，但：

1. 任何用户都能改你的代码
2. 上传目录可执行，能被上传 webshell
3. 违反了最小权限原则

正确的做法是搞清楚「谁需要什么权限」：

```bash
# 代码：所有者可写，其他人只读
sudo chown -R www-data:www-data /var/www/商店
sudo chmod -R 755 /var/www/商店
sudo chmod -R 644 /var/www/商店/**/*.py

# 上传目录：服务需要写
sudo chmod 755 /var/www/商店/上传

# 配置：只有所有者能读（含密码）
sudo chmod 600 /var/www/商店/.env
```

## 一个实用的排查

删不掉时按顺序：

```bash
# 1. 文件在不在
ls -l 路径

# 2. 父目录的权限和所有者
ls -ld $(dirname 路径)

# 3. 我是谁
id

# 4. 有没有不可变属性
lsattr 路径 2>/dev/null

# 5. 是不是只读挂载
mount | grep $(df --output=target 路径 | tail -1)

# 6. SELinux
getenforce 2>/dev/null
```

前两个能解决 90% 的问题。

## 一个真实的场景

Docker 挂载的目录：

```bash
docker run -v /host/上传:/app/上传 商店
```

容器里的进程用 `www-data`（uid 33），但 `/host/上传` 在宿主机上属于 uid 1000。容器里删文件，宿主机上权限对不上。

修：让容器用宿主机的 uid：

```yaml
user: "1000:1000"
```

或者在宿主机上把目录的属主改成容器用户的 uid。

这是 Docker 挂载权限问题的典型样子。
""",
    标签=["Linux", "权限", "排查"],
)

输出 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_清单_14.json")
with open(输出, "w", encoding="utf-8") as f:
    json.dump(清单, f, ensure_ascii=False, indent=2)

print(f"生成 {输出}  共 {len(清单)} 篇")
总 = 0
for 项 in 清单:
    字 = len(re.sub(r"\s", "", 项["正文"]))
    总 += 字
    print(f"  {项['日期']}  {项['分类']:12} {字:5}字  {项['标题']}")
print(f"\n共 {总} 字")
