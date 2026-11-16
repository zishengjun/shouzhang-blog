# -*- coding: utf-8 -*-
"""第四十五批：补 Git / 接口联调 / Docker / FastAPI（各 13-14 篇）。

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


# ══════════════ Git（13 → 15）
加(
    "git rerere：记住冲突怎么解决的",
    "git",
    "2025-09-28",
    r"""
同一个冲突反复出现 —— rebase 一次解决一次，再 rebase 又要解决。

## 一、`rerere` 是什么

`reuse recorded resolution` —— 记住「这个冲突我当时是怎么解决的」，下次遇到同样的冲突自动套用。

```bash
git config --global rerere.enabled true
```

一条配置，之后自动生效。

## 二、典型场景

```bash
git checkout 功能/优惠券
git rebase main
# CONFLICT: 购物车.py
# 手工解决
git add 购物车.py
git rebase --continue
```

之后又改了几次 main，再 rebase：

```bash
git rebase main
```

**同样的冲突自动解决了** —— `rerere` 记住了上次的选择。

日志里会显示：

```
Resolved '购物车.py' using previous resolution.
```

## 三、它记录在哪

```bash
ls .git/rr-cache/
# 8f3a2b1c9d4e5f6a7b8c9d0e1f2a3b4c/
```

每个冲突一个目录，里面存「冲突前的版本」和「解决后的版本」。

**这是本地记录** —— 不会推到远程。

## 四、手动控制

```bash
# 看记录了什么
git rerere status

# 看某个冲突的当前差异
git rerere diff

# 忘记这次的解决（下次不自动套用）
git rerere forget 购物车.py
```

**`forget` 很有用** —— 上次的解决方案这次不适用时，清掉记录。

## 五、一个实际的价值

长期分支（活了两周）每天 rebase 一次主线：

```bash
# 第一天
git rebase main      # 解决 3 个冲突

# 第二天
git rebase main      # 同样 3 个冲突，rerere 自动解决

# 第三天
git rebase main      # 自动
```

没有 `rerere` 的话每天手工解决一遍 —— 十分钟变零秒。

## 六、`rerere` 的风险

**自动套用可能不合适**。

```python
# 上次的解决：保留 main 的版本
def 算合计(项们):
    return sum(项.价格 for 项 in 项们)
```

但这次冲突的上下文变了（比如新增了数量字段），自动套用的结果可能语法正确但逻辑错。

**建议配置**：

```bash
git config --global rerere.enabled true
git config --global rerere.autoupdate false       # 不自动 git add
```

`autoupdate false` 时，`rerere` 会「解决冲突但不暂存」—— 你能看到结果并检查：

```bash
git status
# both modified: 购物车.py

git diff          # 看 rerere 自动解决的结果
git add 购物车.py
```

**默认 `autoupdate` 就是 false** —— 保持默认。

## 七、rebase 之外也生效

```bash
git merge main       # 冲突 → 解决 → 记录
git cherry-pick abc  # 冲突 → 自动套用
git stash pop        # 冲突 → 自动套用
```

任何产生「冲突标记」的操作都会记录。

## 八、几个坑

### 一、`rr-cache` 不会被 gc

```bash
du -sh .git/rr-cache/
# 2.1M
```

长期积累会变大。可以手动清：

```bash
rm -rf .git/rr-cache/*
```

**清掉之后就没记忆了** —— 下次冲突要手工解决。

### 二、多人协作时不共享

A 的 `rerere` 记录只在 A 的机器上。B 遇到同样的冲突还是要自己解决。

### 三、递归 rebase 时可能错乱

```bash
git rebase -i main      # 整理 10 个提交，遇到 5 个冲突
```

`rerere` 会逐个记录 —— 如果前面某个提交的解决方式影响了后面，可能自动套用错。

**`rebase -i` 时留意日志里的 `Resolved ... using previous resolution`。**

### 四、忘了 `rerere.enabled` 的作用范围

```bash
git config rerere.enabled true        # 只当前仓库
git config --global rerere.enabled true   # 全局
```

## 九、一个反思

最早我讨厌 rebase —— 「每次都要解决同样的冲突」。

开了 `rerere` 之后，长期分支的日常 rebase 几乎不需要手工介入。

**这是个「配一次，一直受益」的设置。**
""",
    标签=["Git", "rerere", "冲突"],
)

加(
    "Git 的稀疏检出和部分克隆：大仓库只取需要的",
    "git",
    "2025-10-05",
    r"""
仓库 3GB，但只改其中 5MB 的目录 —— 克隆要好几分钟。

## 一、部分克隆（partial clone）

```bash
git clone --filter=blob:none git@github.com:我/商店.git
```

`--filter=blob:none` 表示「不要文件内容，只要提交和目录结构」。

克隆后：

```bash
cd 商店
git log --oneline | head      # 能看到历史
cat 商品/模型.py               # 首次访问时才下载那个文件
```

**价值**：3GB 的仓库克隆时只下几十 MB，用到哪个文件才下哪个。

| filter | 含义 |
|---|---|
| `blob:none` | 不要任何文件内容 |
| `blob:limit=100k` | 只下 100KB 以下的文件 |
| `tree:0` | 连目录树都不要（更省，但很多操作会慢） |

## 二、稀疏检出（sparse checkout）

只检出某些目录到工作区：

```bash
git sparse-checkout init --cone
git sparse-checkout set 商品 订单 公共
```

之后工作区里只有这三个目录：

```
商店/
├─ 商品/
├─ 订单/
└─ 公共/
```

其他目录在 git 里有，但不在磁盘上。

## 三、两个组合

```bash
# 1. 部分克隆（不下载历史文件内容）
git clone --filter=blob:none --sparse git@github.com:我/商店.git

cd 商店

# 2. 只检出需要的目录
git sparse-checkout set 商品 订单
```

**效果**：3GB 的仓库，磁盘占用 50MB，克隆 20 秒。

## 四、`--cone` 模式和普通模式

```bash
git sparse-checkout init --cone
```

`--cone` 模式只支持「整个目录」粒度：

```bash
git sparse-checkout set 商品 订单
# 工作区：商品/ 订单/（含全部子目录）
```

不加 `--cone` 可以用 glob：

```bash
git sparse-checkout init
git sparse-checkout set '商品/**' '*.md'
```

**`--cone` 更快**（内部实现简化了）。推荐用它。

## 五、加一个目录

```bash
git sparse-checkout add 购物车
```

## 六、关掉稀疏检出

```bash
git sparse-checkout disable
```

工作区恢复成「所有文件」。

## 七、后加稀疏检出（已经有完整克隆）

```bash
cd 已存在的仓库
git sparse-checkout init --cone
git sparse-checkout set 商品 订单
```

`git` 会把其他目录从工作区删掉（但不影响仓库里的内容）。

## 八、一个实际场景

monorepo：

```
商店/
├─ 应用/前端/
├─ 应用/后台/
├─ 应用/移动端/
├─ 包/类型/
├─ 包/工具/
└─ 服务端/         （Python，很大）
```

前端开发者只需要：

```bash
git sparse-checkout set 应用/前端 包/类型 包/工具
```

服务端开发者：

```bash
git sparse-checkout set 服务端 包/类型
```

**各自的磁盘占用从 3GB 降到几百 MB。**

## 九、几个坑

### 一、`--filter` 需要服务端支持

```bash
git clone --filter=blob:none https://github.com/我/商店.git
```

GitHub、GitLab 都支持。自建的 Gitea 要看版本和配置：

```ini
# gitea 的 app.ini
[repository]
UPLOAD_FILE_MAX_SIZE = 0
ENABLE_PUSH_CREATE_USER = true
```

### 二、稀疏检出后 `grep` 找不到别的目录

```bash
grep -r "某个函数" .
```

只搜工作区里的 —— 别的目录不在磁盘上。

要搜整个仓库：

```bash
git grep "某个函数"
```

`git grep` 搜的是 Git 对象库，不是工作区。

### 三、`checkout` 分支后稀疏规则还在

```bash
git checkout 其他分支
```

稀疏检出的配置是**本地设置**，切分支不会重置。

如果那个分支没有 `商品/` 目录，工作区仍是空的（不报错）。

### 四、CI 里也用得上

```yaml
- uses: actions/checkout@v4
  with:
    sparse-checkout: |
      应用/前端
      包/类型
    sparse-checkout-cone-mode: true
    fetch-depth: 1
```

大仓库的 CI 能省几十秒。

## 十、一个反思

最早我不知道这个功能 —— 「仓库大就慢慢等」。

第一次用 `--filter=blob:none --sparse` 克隆一个 3GB 的仓库：20 秒、50MB。

**Git 早就为「大仓库」准备了工具，只是默认不用。**
""",
    标签=["Git", "稀疏检出", "大仓库"],
)

# ══════════════ 接口联调（13 → 15）
加(
    "前后端联调的时间成本：怎么降到最低",
    "接口联调",
    "2026-02-12",
    r"""
一个接口从「后端写完」到「前端能用」平均要来回三四次。

## 一、来回的原因

| 来回 | 原因 |
|---|---|
| 1 | 字段名不一致（`name` vs `名字`） |
| 2 | 类型不对（`"10"` vs `10`） |
| 3 | 边界没约定（空列表返回 `null` 还是 `[]`） |
| 4 | 错误码不统一（有的 400 有的 200） |

每次来回半小时到半天。

## 二、四个具体做法

### 一、先写接口文档（哪怕三行）

```markdown
## GET /商品/{id}/

成功：
{ "成功": true, "数据": { "id": 1, "名字": "牛奶", "价格分": 1050 } }

失败：
404 - 不存在
```

**写这三行只要两分钟**，能省掉三次来回。

### 二、后端先返回假数据

```python
@app.get('/商品/{编号}/')
async def 商品详情(编号: int):
    # TODO: 换成真查询
    return 成功({'id': 编号, '名字': '测试商品', '价格分': 1050})
```

前端立刻能对着它写页面。后端再换成真查询时，前端不用改。

**「先假后真」比「后端写完前端再开始」快一倍。**

### 三、前端用同一份类型

```ts
// types/api.ts —— 和后端文档一一对应
export interface 商品 {
  id: number
  名字: string
  价格分: number
}
```

类型写错时编译报错 —— 不用等联调时才发现。

### 四、写一个冒烟脚本

```bash
#!/bin/bash
# 冒烟.sh

for 路径 in /商品/ /商品/1/ /购物车/; do
    状态=$(curl -s -o /dev/null -w "%{http_code}" "http://127.0.0.1:8000$路径")
    echo "$路径 → $状态"
    if [ "$状态" != "200" ] && [ "$状态" != "401" ]; then
        echo "  异常！"
    fi
done
```

后端改完跑一次 —— 三十秒确认「没把别的接口弄坏」。

## 三、一个实际的对比

同一个功能（商品详情页）：

| 做法 | 耗时 |
|---|---|
| 后端写完 → 前端开始 → 来回 4 次 | 2 天 |
| 先写文档 → 后端假数据 → 并行开发 | 1 天 |

**差别在「并行」** —— 前端不用等后端。

## 四、字段名怎么定

**由「用的人」定，但不能改第二次。**

```python
# 后端 ORM 字段
class 商品(models.Model):
    名字 = models.CharField(...)
    价格 = models.DecimalField(...)
```

```python
# 对外输出
return 成功({
    'id': 商品.id,
    '名字': 商品.名字,
    '价格分': int(商品.价格 * 100),      # 加单位
})
```

**ORM 字段名和对外字段名可以不同** —— 但对外的那份一旦定了就不改。

## 五、类型不对怎么快速发现

```ts
// 开发环境加一个校验
if (import.meta.env.DEV) {
  const 商品 = await 接口.取商品(1)
  for (const [键, 值] of Object.entries(商品)) {
    console.log(`${键}: ${typeof 值} = ${值}`)
  }
}
```

一眼看到「价格分: string = "1050"」—— 类型不对。

## 六、一个团队约定

```markdown
# 接口约定

## 响应格式
所有接口返回：
{ "成功": true|false, "数据": ..., "错误": { "代码": "", "信息": "" } }

## 字段命名
- 中文，不用拼音、不用缩写
- 金额带单位后缀（价格分）
- 时间用 ISO 8601 带时区

## 空值
- 列表为空 → []
- 单个对象不存在 → 404
- 可选字段没值 → null（不要省略字段）

## 错误码
- 400 参数错误
- 401 未登录
- 403 无权限
- 404 不存在
- 409 冲突
- 422 校验失败
- 429 限流
- 500 服务器错误

## 分页
{ "列表": [], "总数": 0, "页": 1, "每页": 20, "总页": 0 }
```

**这份文档放在仓库里**，新人第一天就能看。

## 七、几个坑

### 一、`Content-Type` 不一致

```python
# 后端要 JSON
数据 = json.loads(请求.body)
```
```ts
// 前端没设头
fetch('/接口/', { method: 'POST', body: JSON.stringify(数据) })
```

不带 `Content-Type: application/json` 时，某些框架解析不出来。

**统一在请求封装里设。**

### 二、日期格式

```json
"创建时间": "2026-02-12"
"创建时间": "2026-02-12 10:30:00"
"创建时间": "2026-02-12T02:30:00Z"
```

三种前端都要处理。**统一用 ISO 8601 带时区。**

### 三、数字变字符串

```python
# Django 的 DecimalField 序列化会变成字符串
return {'价格': 商品.价格}       # "10.50"
```

```json
{ "价格": "10.50" }
```

前端 `价格 * 2` 得 `21`（字符串转数字成功了），但 `价格.toFixed(2)` 报错。

**显式转换：`float(商品.价格)` 或 `int(商品.价格 * 100)`。**

### 四、忘了 `credentials`

```ts
fetch('/接口/购物车/')      // 不带头
```

跨域或者同源但没带 cookie 时，后端认为「未登录」。

```ts
fetch('/接口/购物车/', { credentials: 'same-origin' })
```

## 八、一个反思

最早我认为「联调」是「前后端一起调」—— 天然要来回。

实际上**大部分来回是「约定不清」造成的**，不是技术问题。

先写三行文档、后端先给假数据，联调时间能从两天变一天。

**「联调」的问题多半在联调之前就产生了。**
""",
    标签=["联调", "约定", "效率"],
)

加(
    "接口的版本管理：改了怎么不破坏老客户端",
    "接口联调",
    "2026-02-20",
    r"""
移动端发布后用户不升级 —— 旧版本还在调老接口。

## 一、为什么会痛

```
v1.0 App 调 /接口/商品/
我们改了 /接口/商品/ 的返回格式
v1.0 App 的用户看到白屏
```

移动端无法强制升级（用户可能半年不更新）。

**Web 端好一些**（刷新就是新版），但也要考虑「用户开着旧页面」。

## 二、三种做法

### 一、URL 里带版本

```
/接口/v1/商品/
/接口/v2/商品/
```

**最直观**。旧客户端继续用 `v1`，新客户端用 `v2`。

```python
@app.get('/接口/v1/商品/')
async def 商品列表_v1():
    # 旧格式
    return 成功([{'id': 1, 'name': '牛奶', 'price': 10.5}])

@app.get('/接口/v2/商品/')
async def 商品列表_v2():
    # 新格式
    return 成功({'列表': [{'id': 1, '名字': '牛奶', '价格分': 1050}], '总数': 1})
```

**缺点**：两套代码要维护。

### 二、请求头带版本

```
Accept: application/vnd.商店.v2+json
```

或者自定义头：

```
X-API-Version: 2
```

**优点**：URL 干净。
**缺点**：不好调试（浏览器地址栏看不出）、CDN 缓存要配 `Vary`。

### 三、加字段（向后兼容）

```json
// 之前
{ "id": 1, "名字": "牛奶", "价格": 10.5 }

// 之后：加字段，不改旧字段
{ "id": 1, "名字": "牛奶", "价格": 10.5, "价格分": 1050 }
```

**最省事的做法** —— 只要「不改已有字段的含义」，加字段不影响老客户端。

## 三、什么算「破坏性改动」

| 改动 | 破坏性？ |
|---|---|
| 加字段 | 否 |
| 加可选参数 | 否 |
| 加新接口 | 否 |
| 删字段 | **是** |
| 改字段名 | **是** |
| 改字段类型（`number` → `string`） | **是** |
| 改字段单位（元 → 分） | **是**（最隐蔽） |
| 改默认排序 | **是**（用户看不出但结果变了） |
| 改分页默认值 | 是 |

**「改单位」最危险** —— 字段名没变、类型没变，但值差 100 倍。

## 四、一个实际的策略

小项目（个人、内部工具）：**只做向后兼容的改动**。

```python
# 加字段
return 成功({
    'id': 商品.id,
    '名字': 商品.名字,
    '价格': float(商品.价格),
    '价格分': int(商品.价格 * 100),      # 新加
})

# 要「删字段」时：先标记废弃，两个版本后再删
return 成功({
    'id': 商品.id,
    '名字': 商品.名字,
    '价格分': int(商品.价格 * 100),
    # '价格': float(商品.价格),   ← 一周后删
})
```

中大型项目（有移动端）：**URL 版本 + 维护两个版本**。

## 五、废弃字段的流程

```
1. 新字段上线（旧字段保留）
2. 前端改到新字段
3. 监控旧字段的使用（日志里统计）
4. 确认没人用之后删掉
```

**第 3 步很重要** —— 你以为是「没人用了」，实际还有旧客户端在调。

```python
def 商品详情(请求, 编号):
    数据 = {...}
    if '价格' in 请求.GET.get('字段们', ''):
        日志.info('旧字段 价格 被使用')
    return 成功(数据)
```

或者看 Nginx 日志里的 `User-Agent`（旧版 App 的 UA 里有版本号）。

## 六、移动端的特殊情况

```
v1.0 发布   2025-01
v1.1 发布   2025-03   （v1.0 还有 60% 用户）
v1.2 发布   2025-06   （v1.0 还有 20% 用户）
```

**半年后仍有 20% 在用 v1.0** —— 不能删 v1 接口。

**强制升级的做法**：

```python
@app.get('/接口/版本检查/')
async def 版本检查(版本: str):
    if 版本 < '1.2':
        return 成功({
            '必须升级': True,
            '提示': '请升级到最新版本以继续使用',
            '地址': 'https://...',
        })
    return 成功({'必须升级': False})
```

App 启动时调这个接口 —— 老版本弹「必须升级」。

代价是用户体验差（强制跳转应用商店）。

## 七、几个坑

### 一、忘了老的 Web 页面

```
用户开着商品列表页（旧版 JS）
我们部署了新版
用户点「加入购物车」 → 调旧接口 → 404
```

**静态资源要保留旧版本一段时间**（前面「构建产物的 hash」那篇写过）。

### 二、`v1` 和 `v2` 共用一个数据库

```python
@app.get('/接口/v1/商品/')
async def v1():
    # v1 用 DecimalField → 返回字符串
    return [{'price': str(商品.价格)}]

@app.get('/接口/v2/商品/')
async def v2():
    # v2 用分的整数
    return {'价格分': int(商品.价格 * 100)}
```

**数据库只有一份，但输出转换不同。** 这是合理的 —— 别为了 v1 保留「字符串价格」的字段。

### 三、版本号跳跃

```
/接口/v1/
/接口/v3/         ← 没有 v2
```

用户会困惑。**版本号连续**（即使 v2 从没上线）。

### 四、内部接口也加了版本

```python
# 只有前端调，没有第三方
@app.get('/接口/v1/商品/')
```

**内部接口不需要版本** —— 前后端一起部署，同时改。

## 八、一个判断

| 情况 | 要不要版本 |
|---|---|
| 个人项目、Web 端 | 不用（加字段就够） |
| 有移动端 | 要 |
| 有第三方调 | 要 |
| 内部服务之间 | 不用 |

## 九、一个反思

最早我不做版本 —— 「改了前端也一起改，没问题」。

一次移动端用户投诉「打开就白屏」才发现：App 里写死了 `/接口/商品/`，返回格式从数组改成对象后解析崩了。

**「前后端一起部署」只在「只有一个客户端」时成立。** 有 App、有小程序、有第三方，就必须考虑版本。
""",
    标签=["接口", "版本", "兼容"],
)

输出 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_清单_45.json")
with open(输出, "w", encoding="utf-8") as f:
    json.dump(清单, f, ensure_ascii=False, indent=2)

print(f"生成 {输出}  共 {len(清单)} 篇")
总 = 0
for 项 in 清单:
    字 = len(re.sub(r"\s", "", 项["正文"]))
    总 += 字
    print(f"  {项['日期']}  {项['分类']:12} {字:5}字  {项['标题']}")
print(f"\n共 {总} 字")
