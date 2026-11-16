# -*- coding: utf-8 -*-
"""第三十八批：补 Git / 接口联调 / Docker / FastAPI / HTML-CSS 收尾。

正文里不出现三个连续引号。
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


# ══════════════ Git（11 → 13）
加(
    "git blame 和 git log -L：查这行代码是谁写的",
    "git",
    "2025-09-05",
    r"""
一段奇怪的代码，想知道为什么这么写。

## 一、基本 blame

```bash
git blame 购物车.py
```

```
a1b2c3d4 (张三 2025-08-10 12:30:00 +0800  42) def 算合计(项们):
d4e5f6g7 (李四 2025-09-01 09:15:00 +0800  43)     总 = 0
9z8y7x6c (张三 2025-09-03 18:20:00 +0800  44)     for 项 in 项们:
b8a7c6d5 (王五 2025-09-04 11:00:00 +0800  45)         总 += 项.价格分 * 项.数量
                                             46)     return 总
```

每行前面是「最后一次改这行的提交、谁、什么时候」。

## 二、看那行的提交

```bash
git show 9z8y7x6c
```

```
commit 9z8y7x6c...
Author: 张三
Date:   2025-09-03 18:20

    修购物车合计没算折扣

diff --git a/购物车.py b/购物车.py
@@ -42,6 +42,7 @@ def 算合计(项们):
     总 = 0
+     for 项 in 项们:
         总 += 项.价格分 * 项.数量
```

**提交信息说明了「为什么」。**

## 三、`-L` 追一个函数的完整历史

```bash
git log -L :算合计:购物车.py
```

只显示 `算合计` 这个函数的历次改动 —— 比翻整个文件的历史清楚。

```
commit a1b2c3d4...
    初始版本

commit 9z8y7x6c...
    修购物车合计没算折扣
```

## 四、`blame` 忽略格式化的提交

```bash
git blame --ignore-rev a1b2c3d4 购物车.py
```

如果某次提交是「全项目格式化」（改了几千行），`blame` 会把它显示成「所有行的作者」。

`:file:.git-blame-ignore-revs` 配置：

```bash
git config blame.ignoreRevsFile .git-blame-ignore-revs
```

```
# 2025-07-01 全项目引入 Prettier
a1b2c3d4e5f6...
```

之后所有 `git blame` 都跳过这些提交。

## 五、`blame` 的常用参数

```bash
# 只看某几行
git blame -L 40,50 购物车.py

# 显示邮箱
git blame -e 购物车.py

# 显示某次提交之前的状态
git blame a1b2c3d4 -- 购物车.py

# 简写（只显示短哈希和时间）
git blame -s 购物车.py
```

## 六、`git log -S`：找「哪次提交引入/删除了这段」

```bash
git log -S "if 项.选中" --oneline
```

找到「新增或删除这段字符串」的提交。

```bash
git log -G "def 算合计" --oneline
```

`-G` 用正则匹配「改动的内容」，`-S` 匹配「出现的次数变化」。

## 七、一个实际的排查

「购物车合计少了 5 块钱」：

```bash
# 1. 找到算合计的函数
git log -L :算合计:购物车.py --oneline
```

```
9z8y7x6c 修改：加折扣
a1b2c3d4 初始
```

```bash
# 2. 看那次改动
git show 9z8y7x6c
```

```diff
-    总 = sum(项.价格分 * 项.数量 for 项 in 项们)
+    总 = sum(项.价格分 * 项.数量 for 项 in 项们 if 项.选中)
```

```bash
# 3. 看提交信息
# 修购物车合计没算折扣
```

**问题找到了**：这次改动加了 `if 项.选中`，导致「没选中的不计入」—— 但购物车页合计应该算全部。

## 八、几个坑

### 一、`blame` 显示的是「最后一次改动」

```bash
git blame 文件
```

那行可能是十次修改的结果，但只显示最后一次。

要完整历史用 `git log -L`。

### 二、大文件 `blame` 很慢

```bash
git blame 一个五千行的文件
```

要遍历所有历史。

```bash
git blame -L 100,150 大文件.py      # 只看一段
```

### 三、`blame` 之后 `git show` 看到的是整个提交

```bash
git show a1b2c3d4
```

可能是几百行改动。只看那个文件：

```bash
git show a1b2c3d4 -- 购物车.py
```

### 四、合并提交的 `blame`

```bash
git blame -M -C -C 文件
```

- `-M`：检测「同一提交内的移动」
- `-C -C`：检测「从别的文件复制过来的」

不加的话，重命名/移动会让 `blame` 显示「都来自那次重构」。

## 九、一个反思

最早我以为 `git blame` 是「追责工具」—— 看谁写错了。

实际用起来发现它的价值是**「理解为什么这么写」**：

- 这行为什么有 `if 项.选中`？→ 看提交信息
- 这个奇怪的判断为什么存在？→ 看它被加进来时解决了什么问题

**代码能看出「怎么做的」，`blame` 能看出「为什么这么做」。**
""",
    标签=["Git", "blame", "排查"],
)

加(
    "Git 的 tag 和 release：版本怎么标",
    "git",
    "2025-09-12",
    r"""
上线了，想知道「线上跑的是哪个版本」。

## 一、两种 tag

```bash
# 轻量标签（只是个引用）
git tag v1.2.0

# 附注标签（有信息、有签名）
git tag -a v1.2.0 -m "优惠券功能"
```

**用附注标签** —— 有日期、作者、说明，`git show` 能看到完整信息。

```bash
git show v1.2.0
```

```
tag v1.2.0
Tagger: 我 <我@example.com>
Date:   Fri Sep 12 15:30:00 2025 +0800

优惠券功能

commit a1b2c3d4...
```

## 二、推标签

```bash
git push origin v1.2.0       # 推一个
git push --tags              # 推所有
```

**`git push` 默认不推标签** —— 忘了推的话别人拉不到。

## 三、打标签的时机

| 方式 | 适合 |
|---|---|
| 在 main 上打 | 「这个版本的代码」 |
| 在某个提交上打 | 补打历史版本（`git tag -a v1.1.0 a1b2c3d4`） |

**在生产部署成功后打** —— 「能跑起来的那份代码」。

## 四、语义化版本

```
v1.2.3
 │ │ └─ 修订：修 bug，向后兼容
 │ └─── 次版本：加功能，向后兼容
 └───── 主版本：破坏性改动
```

| 改了什么 | 版本号 |
|---|---|
| 修 bug | `1.2.3` → `1.2.4` |
| 加功能 | `1.2.4` → `1.3.0` |
| 删接口、改字段 | `1.3.0` → `2.0.0` |

## 五、`v` 前缀

```bash
git tag v1.2.0       # 常见
git tag 1.2.0        # 也可以
```

**选一种并保持一致** —— 混着用会让脚本难写（`${GITHUB_REF#refs/tags/v}` 之后 1.2.0，不带的就成了 `1.2.0` 而不是 `.2.0`）。

## 六、CI 里按 tag 触发

```yaml
on:
  push:
    tags:
      - 'v*'
```

```yaml
jobs:
  构建:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: 取版本号
        id: 版本
        run: echo "值=${GITHUB_REF#refs/tags/v}" >> $GITHUB_OUTPUT

      - name: 构建镜像
        run: |
          docker build \
            -t ghcr.io/${{ github.repository }}:${{ steps.版本.outputs.值 }} \
            -t ghcr.io/${{ github.repository }}:latest \
            .
```

打 `v1.2.0` → 镜像标签 `1.2.0` 和 `latest`。

## 七、`release`（GitHub）

tag 是 Git 的概念，release 是 GitHub 的概念（tag + 说明 + 附件）。

```yaml
- uses: softprops/action-gh-release@v2
  with:
    name: v${{ steps.版本.outputs.值 }}
    body: |
      ## 新增
      - 优惠券（满减、折扣）

      ## 修复
      - 购物车合计没算折扣
    files: |
      dist/前端.zip
      dist/迁移脚本.sql
```

release 页面能看到「这个版本改了什么」，用户可以下载附件。

## 八、打错了怎么删

```bash
# 本地删
git tag -d v1.2.0

# 远程删
git push origin :refs/tags/v1.2.0
# 或者
git push --delete origin v1.2.0
```

**如果 tag 触发了部署，要立刻回滚生产。**

## 九、一个实际的记录

```markdown
# 发布记录

## v1.3.0  2026-03-12
- feat: 优惠券（满减、折扣）
- fix: 购物车合计没算折扣
- 迁移：新增 优惠券 表，商品 加 可用券 字段
- 回滚：v1.2.5（迁移不可回滚，如需回滚先恢复备份）

## v1.2.5  2026-02-20
- fix: 商品列表分页越界

## v1.2.0  2026-01-15
- feat: 订单状态机
```

**「回滚到哪个版本」和「迁移能不能回滚」要写清。**

## 十、几个坑

### 一、tag 和 `package.json` 版本不一致

```json
{ "version": "1.2.0" }
```

```bash
git tag v1.3.0        # 忘了改 package.json
```

CI 里检查：

```yaml
- name: 版本一致性
  run: |
    包里=$(node -p "require('./package.json').version")
    标签=${GITHUB_REF#refs/tags/v}
    if [ "$包里" != "$标签" ]; then
      echo "版本不一致：package.json 是 $包里，tag 是 $标签"
      exit 1
    fi
```

### 二、从错误的分支打 tag

```bash
git checkout 功能/优惠券
git tag -a v1.2.0 -m "..."      # 打在了功能分支上
```

**先切到 main 并 pull 到最新**：

```bash
git checkout main
git pull
git tag -a v1.2.0 -m "优惠券功能"
git push origin v1.2.0
```

### 三、tag 指向的提交不是「部署的那个」

如果部署时是「拉 main 的某个提交 + 手工改了一个文件」，tag 就对不上了。

**部署的代码必须是某个 tag** —— 或者至少「部署后立刻打 tag」。

### 四、`--tags` 推了一堆旧的

```bash
git push --tags      # 把本地所有 tag 都推上去
```

**推具体的那个**，或者先 `git tag` 看看本地有多少。

## 十一、一个反思

最早我不打 tag —— 「反正 git log 里有记录」。

一次线上出问题想回到「上周那版」，翻了半天提交，凭日期猜了一个，回滚后发现有 bug 修复没包含进去。

打 tag 之后：**「上周那版」就是 `v1.2.5`，明确、可复现。**
""",
    标签=["Git", "tag", "版本"],
)

# ══════════════ 接口联调（11 → 13）
加(
    "接口超时和重试：前端该怎么配",
    "接口联调",
    "2026-01-22",
    r"""
网络不稳时，一次失败就报错太重，无限重试又会把服务器压垮。

## 一、三种超时

| 类型 | 含义 | 常见值 |
|---|---|---|
| 连接超时 | TCP 握手多久放弃 | 3-5 秒 |
| 读取超时 | 等待响应数据多久 | 10-30 秒 |
| 总超时 | 整次请求多久放弃 | 30-60 秒 |

`fetch` 没有内置超时 —— 要自己加：

```ts
async function 请求<T>(路径: string, 选项: RequestInit = {}, 超时毫秒 = 15000): Promise<T> {
  const 控制器 = new AbortController()
  const 定时 = setTimeout(() => 控制器.abort(), 超时毫秒)

  try {
    const 回 = await fetch(路径, { ...选项, signal: 控制器.signal })
    if (!回.ok) throw new Error(`HTTP ${回.status}`)
    return await 回.json()
  } catch (错) {
    if ((错 as Error).name === 'AbortError') {
      throw new Error(`请求超时（${超时毫秒 / 1000} 秒）`)
    }
    throw 错
  } finally {
    clearTimeout(定时)
  }
}
```

## 二、重试：只重试「可能成功」的

```ts
class 网络错误 extends Error {
  constructor(public 可重试: boolean, 消息: string) {
    super(消息)
  }
}

async function 带重试<T>(
  函数: () => Promise<T>,
  次数 = 3,
  基础间隔 = 500,
): Promise<T> {
  let 上次错: unknown

  for (let 第 = 0; 第 < 次数; 第++) {
    try {
      return await 函数()
    } catch (错) {
      上次错 = 错

      // 不可重试的错误立刻抛
      if (错 instanceof 网络错误 && !错.可重试) throw 错

      // 最后一次不再等
      if (第 === 次数 - 1) break

      // 指数退避 + 抖动
      const 等待 = 基础间隔 * 2 ** 第 + Math.random() * 200
      await new Promise(r => setTimeout(r, 等待))
    }
  }

  throw 上次错
}
```

## 三、哪些能重试

| 情况 | 重试？ | 原因 |
|---|---|---|
| 网络断开 | 是 | 可能恢复 |
| 超时 | 看接口 | 查询可以，下单不行 |
| 500 / 502 / 503 / 504 | 是 | 服务端临时问题 |
| 429（限流） | 是（看 `Retry-After`） | 等一下就好 |
| 400 / 422 | **否** | 参数错了，重试还是错 |
| 401 | **否**（跳登录） | 未登录 |
| 403 | **否** | 无权限 |
| 404 | **否** | 资源不存在 |
| 409 | **否** | 冲突，要用户处理 |

```ts
function 该重试(状态: number): boolean {
  return 状态 === 429 || (状态 >= 500 && 状态 <= 599)
}
```

## 四、非幂等接口不能重试

```ts
// 危险：重试可能生成两个订单
await 带重试(() => 接口.下单(数据), 3)
```

第一次请求成功了但响应丢了 → 重试 → 两个订单。

**要重试就必须有幂等键**（前面写过），或者干脆不重试。

```ts
// 幂等键相同的重试是安全的
await 带重试(() => 接口.下单({ ...数据, 幂等键: 本次幂等键 }), 3)
```

## 五、尊重 `Retry-After`

```ts
if (回.status === 429) {
  const 等待 = Number(回.headers.get('Retry-After') || '5')
  await new Promise(r => setTimeout(r, 等待 * 1000))
  // 重试
}
```

`Retry-After` 可能是秒数，也可能是 HTTP 日期。简化处理只认秒数。

## 六、抖动（jitter）为什么必要

不加抖动时，100 个客户端同时失败，重试间隔都是 500ms → 500ms 后 100 个请求同时到达 → 又都失败。

```ts
// 错：固定间隔
await new Promise(r => setTimeout(r, 1000))

// 对：加随机抖动
await new Promise(r => setTimeout(r, 1000 + Math.random() * 500))
```

把重试时间打散，避免「重试风暴」。

## 七、一个完整的请求封装

```ts
interface 请求选项 extends RequestInit {
  超时?: number
  重试次数?: number
}

async function 请求<T>(路径: string, 选项: 请求选项 = {}): Promise<T> {
  const { 超时 = 15000, 重试次数 = 2, ...剩余 } = 选项

  return 带重试(async () => {
    const 控制器 = new AbortController()
    const 定时 = setTimeout(() => 控制器.abort(), 超时)

    try {
      const 回 = await fetch(路径, { ...剩余, signal: 控制器.signal })

      if (回.status === 401) {
        location.href = '/登录/?下次=' + encodeURIComponent(location.pathname)
        throw new 网络错误(false, '未登录')
      }

      if (!回.ok) {
        throw new 网络错误(该重试(回.status), `HTTP ${回.status}`)
      }

      const 结果 = await 回.json()
      if (!结果.成功) {
        throw new 网络错误(false, 结果.错误?.信息 || '请求失败')
      }
      return 结果.数据 as T
    } catch (错) {
      if ((错 as Error).name === 'AbortError') {
        throw new 网络错误(true, '请求超时')
      }
      if (错 instanceof TypeError) {
        throw new 网络错误(true, '网络异常')
      }
      throw 错
    } finally {
      clearTimeout(定时)
    }
  }, 重试次数)
}
```

## 八、几个坑

### 一、`AbortController` 没清理

```ts
const 控制器 = new AbortController()
```

`setTimeout` 没 `clearTimeout` 的话，定时器一直挂着（内存泄漏）。

### 二、重试放大服务器压力

```ts
重试次数 = 5
```

正常 100 QPS 的接口，出问题时变成 500 QPS —— 把本来只是「慢」的服务打挂。

**重试次数 2-3 次就够。**

### 三、重试和用户操作混在一起

```ts
用户点「提交」→ 失败 → 自动重试 3 次 → 都失败 → 提示「失败了」
```

用户不知道系统重试了三次。如果第一次其实成功了（响应丢了），用户再点一次就重复了。

**关键操作要有明确的反馈**（「正在重试 2/3」）。

### 四、`fetch` 的网络错误是 `TypeError`

```ts
catch (错) {
  // 网络断开时 错 是 TypeError: Failed to fetch
  // 不是自定义错误
}
```

要判断 `错 instanceof TypeError`。

## 九、一个反思

最早我在 `fetch` 外面套了个「失败就再试 3 次」的循环 —— 不区分状态码。

结果 404 也重试三次、400 也重试三次 —— 白白多打了六次请求，而且用户等待时间从 0.2 秒变 2 秒。

**重试要「有条件的」**：只重试临时性的失败。
""",
    标签=["接口", "超时", "重试"],
)

加(
    "前端怎么处理接口的「部分成功」",
    "接口联调",
    "2026-02-02",
    r"""
批量下架十个商品，一个失败 —— 提示「操作失败」还是「成功 9 个，失败 1 个」？

## 一、三种设计

### 一、全成功或全失败（事务）

```json
// 全部成功
{ "成功": true, "数据": { "处理了": 10 } }

// 有一个失败 → 全部回滚
{ "成功": false, "错误": { "信息": "商品 5 有未完成订单，全部未下架" } }
```

**适合**：必须整体一致的场景（转账、扣库存）。

**缺点**：一个有问题就全白干，用户要一个个排查。

### 二、逐个处理，返回明细

```json
{
  "成功": true,
  "数据": {
    "成功": [1, 2, 3, 4, 6, 7, 8, 9, 10],
    "失败": [{ "编号": 5, "原因": "有未完成订单" }]
  }
}
```

**适合**：批量操作，每个独立。

**优点**：能处理的部分先处理了。

### 三、返回 207（Multi-Status）

```json
{
  "结果们": [
    { "编号": 1, "状态": 200 },
    { "编号": 5, "状态": 409, "信息": "有未完成订单" }
  ]
}
```

WebDAV 的语义。实际项目少用。

## 二、前端怎么展示

```vue
<script setup lang="ts">
const 结果 = ref<{ 成功: number[]; 失败: { 编号: number; 原因: string }[] } | null>(null)

async function 批量下架(编号们: number[]) {
  结果.value = null
  try {
    const 数据 = await 接口.批量下架(编号们)
    结果.value = 数据
    if (数据.失败.length === 0) {
      提示(`全部下架成功（${数据.成功.length} 个）`)
    } else {
      提示(`成功 ${数据.成功.length} 个，失败 ${数据.失败.length} 个`)
    }
  } catch (错) {
    提示(String(错))
  }
}
</script>

<template>
  <div v-if="结果 && 结果.失败.length" class="失败明细">
    <h4>以下商品未下架</h4>
    <ul>
      <li v-for="项 in 结果.失败" :key="项.编号">
        商品 #{{ 项.编号 }}：{{ 项.原因 }}
      </li>
    </ul>
  </div>
</template>
```

**关键是「让用户知道哪些没成功、为什么」** —— 只提示「部分失败」等于没提示。

## 三、后端的实现

```python
@要角色('管理员')
def 批量下架(请求):
    编号们 = json.loads(请求.body).get('编号们', [])
    if not 编号们 or len(编号们) > 100:
        return 失败('一次最多处理 100 个', '参数错误')

    成功们 = []
    失败们 = []

    for 编号 in 编号们:
        try:
            with transaction.atomic():
                影响 = 商品.objects.filter(pk=编号, 上架=True).update(上架=False)
                if 影响 == 0:
                    raise ValueError('商品不存在或已下架')
                成功们.append(编号)
        except Exception as e:
            失败们.append({'编号': 编号, '原因': str(e)[:100]})

    return 成功({'成功': 成功们, '失败': 失败们})
```

**每个商品独立事务** —— 一个失败不影响其他。

如果整体一个事务，一个失败就全回滚（那是「方案一」）。

## 四、两种语义要区分清楚

| 语义 | 接口名 | 失败时 |
|---|---|---|
| 全或无 | `批量下架` | 全部回滚，返回错误 |
| 尽力而为 | `逐个下架` / `批量下架（部分成功）` | 返回明细 |

**接口文档里必须写清是哪种。** 前端据此决定「提示什么」。

## 五、一个实际的取舍

「批量导入商品」：

```python
# 全或无：一万条里有一条格式错，全部不导入
# → 用户改一条再传，又发现另一条错 → 反复十次

# 尽力而为：导入 9990 条，10 条失败
# → 用户看到失败明细，只改那 10 条
```

**导入类操作几乎总是「尽力而为」。**

「批量删除订单」：

```python
# 全或无：有一个订单已发货，全部不删
# → 用户得到明确反馈「第 3 个已发货，无法删除」
```

**删除类可以「全或无」**（用户能理解「有依赖所以不能删」）。

## 六、前端的一个细节：乐观更新

```ts
async function 批量下架(编号们: number[]) {
  // 先乐观地更新界面
  const 原状态 = new Map(商品们.value.map(项 => [项.id, 项.上架]))
  商品们.value = 商品们.value.map(项 =>
    编号们.includes(项.id) ? { ...项, 上架: false } : 项
  )

  try {
    const 数据 = await 接口.批量下架(编号们)

    // 失败的恢复原状
    const 失败编号 = new Set(数据.失败.map(项 => 项.编号))
    if (失败编号.size) {
      商品们.value = 商品们.value.map(项 =>
        失败编号.has(项.id) ? { ...项, 上架: 原状态.get(项.id)! } : 项
      )
    }
  } catch (错) {
    // 整体失败，全部恢复
    商品们.value = 商品们.value.map(项 => ({
      ...项,
      上架: 原状态.get(项.id) ?? 项.上架,
    }))
    提示(String(错))
  }
}
```

**要记住原状态** —— 否则恢复不回去。

## 七、几个坑

### 一、后端返回 200 但前端当成失败

```json
{ "成功": true, "数据": { "成功": [], "失败": [{...}] } }
```

`成功: true` 表示「请求处理完了」，不代表「全部操作成功」。

前端要检查 `数据.失败.length`。

### 二、失败明细太长

```json
{ "失败": [ /* 一万条 */ ] }
```

响应几 MB。

**限制返回条数**：

```python
return 成功({
    '成功数': len(成功们),
    '失败数': len(失败们),
    '失败': 失败们[:50],          # 只返回前 50 条
    '提示': '失败明细只显示前 50 条' if len(失败们) > 50 else None,
})
```

### 三、部分成功后用户重复操作

```ts
// 用户看到「成功 9 个，失败 1 个」
// 然后点「重试」→ 前端把 10 个都发一遍
```

已经成功的 9 个会怎样？如果接口是「改成上架=false」，重复执行无害（幂等）。

如果接口是「数量 +1」，重复执行就错了。

**重试时要只发失败的**：

```ts
async function 重试失败() {
  const 失败编号 = 结果.value?.失败.map(项 => 项.编号) ?? []
  if (失败编号.length) await 批量下架(失败编号)
}
```

### 四、没有「部分成功」的提示样式

```ts
提示('成功 9 个，失败 1 个')      // 一条 snacbar 一闪而过
```

用户还没看清就消失了。

**失败明细要留在页面上**，不是一闪而过的提示。

## 八、一个反思

最早我的批量接口都是「一个失败返回 500」—— 觉得「简单」。

一次用户导入 500 条商品，有一条分类不存在，全部失败。用户改了分类再传，又有一条价格格式错 —— 反复七次。

改成「返回明细」之后，用户一次就改完了。

**用户要的是「知道哪里错了」，不是「要么全对要么全错」。**
""",
    标签=["接口", "批量", "体验"],
)

输出 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_清单_38.json")
with open(输出, "w", encoding="utf-8") as f:
    json.dump(清单, f, ensure_ascii=False, indent=2)

print(f"生成 {输出}  共 {len(清单)} 篇")
总 = 0
for 项 in 清单:
    字 = len(re.sub(r"\s", "", 项["正文"]))
    总 += 字
    print(f"  {项['日期']}  {项['分类']:12} {字:5}字  {项['标题']}")
print(f"\n共 {总} 字")
