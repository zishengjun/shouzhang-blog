# -*- coding: utf-8 -*-
"""第二十七批：补 Git / Linux / Docker / FastAPI / HTML-CSS（都在 6-8 篇）。"""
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


# ══════════════ Git（6 → 9）
加(
    "git rebase：把提交整理干净",
    "git",
    "2025-08-10",
    r"""
分支上二十个提交，一半是「修个笔误」「再修一下」。合并前整理一下。

## 一、交互式 rebase

```bash
git rebase -i HEAD~5
```

打开编辑器：

```
pick a1b2c3d 加了优惠券表
pick d4e5f6g 修个笔误
pick 9z8y7x6 加了满减计算
pick 1a2b3c4 再修一下笔误
pick 5d6e7f8 加了折扣计算

# Rebase 789abcd..5d6e7f8 onto 789abcd (5 commands)
#
# Commands:
# p, pick <commit> = use commit
# r, reword <commit> = use commit, but edit the message
# e, edit <commit> = use commit, but stop for amending
# s, squash <commit> = use commit, but meld into previous commit
# f, fixup <commit> = like squash, but discard this commit's message
# d, drop <commit> = remove commit
```

## 二、四种整理

### 一、合并（squash）

把「修笔误」合进上一个提交：

```
pick a1b2c3d 加了优惠券表
squash d4e5f6g 修个笔误
pick 9z8y7x6 加了满减计算
fixup 1a2b3c4 再修一下笔误
pick 5d6e7f8 加了折扣计算
```

- `squash`：合并，但会打开编辑器让你改合并后的信息
- `fixup`：合并，直接丢掉这个提交的信息

结果：

```
pick a1b2c3d 加了优惠券表
pick 9z8y7x6 加了满减计算
pick 5d6e7f8 加了折扣计算
```

三个干净的提交。

### 二、改信息（reword）

```
reword a1b2c3d 加了优惠券表
```

会打开编辑器让你改提交信息。

### 三、删掉（drop）

```
drop 5d6e7f8 调试用的日志
```

### 四、调整顺序

直接改行的顺序就行 —— Git 会按新顺序重放。

**注意**：顺序变了可能冲突（后一个提交依赖前一个的代码）。

## 三、只整理还没推的提交

```bash
git rebase -i origin/main
```

`origin/main` 之后的所有提交。

或者：

```bash
git rebase -i HEAD~3
```

最近三个。

## 四、rebase 到主干

```bash
git checkout 功能/优惠券
git rebase main
```

把功能分支的提交「接到」最新的 main 上。

```
# 之前
main:      A --- B --- C
功能:        \--- D --- E

# 之后
main:      A --- B --- C
功能:                    \--- D' --- E'
```

提交哈希变了（内容是同样的改动，但基底不同）。

## 五、和 merge 的区别

| | rebase | merge |
|---|---|---|
| 历史 | 线性 | 有分叉和合并提交 |
| 提交哈希 | 变 | 不变 |
| 冲突 | 逐个提交解决 | 一次性解决 |
| 适合 | 个人分支 | 共享分支 |

## 六、冲突处理

```bash
git rebase main
# CONFLICT (content): Merge conflict in 购物车.vue
```

```bash
# 1. 解决冲突
vim 购物车.vue

# 2. 标记已解决
git add 购物车.vue

# 3. 继续
git rebase --continue

# 或者跳过这个提交
git rebase --skip

# 或者放弃整个 rebase
git rebase --abort
```

**逐个提交解决冲突** —— 五个提交可能冲突五次。这是 rebase 比较烦的地方。

## 七、一个实际的整理

```bash
# 看这个分支比 main 多了什么
git log --oneline main..HEAD
# a1b2c3d 调试日志
# d4e5f6g 加了优惠券
# 9z8y7x6 再修一下
# 1a2b3c4 修正缩进
# 5d6e7f8 加了折扣

# 整理
git rebase -i main

# 编辑器里改成
# drop a1b2c3d 调试日志
# reword d4e5f6g 加了优惠券
# fixup 9z8y7x6 再修一下
# fixup 1a2b3c4 修正缩进
# pick 5d6e7f8 加了折扣

# 结果
git log --oneline main..HEAD
# f1e2d3c 加了折扣
# b4a3c2d 加了优惠券
```

## 八、几个坑

### 一、别 rebase 共享分支

```bash
git checkout main
git rebase -i HEAD~3      # 改写了 main 的历史
git push --force
```

别人的 main 和你分叉了。再拉下来会有一堆重复提交。

**只 rebase 自己还没合入的分支。**

### 二、rebase 之后要强推

```bash
git push --force-with-lease
```

`--force-with-lease` 比 `--force` 安全 —— 远程被别人更新过就拒绝。

### 三、提交太多时用 autosquash

```bash
# 提交时标记要合到哪个提交
git commit --fixup a1b2c3d

# 之后自动整理
git rebase -i --autosquash main
```

编辑器里 `fixup` 已经排好了。

### 四、reflog 救命

rebase 搞坏了：

```bash
git reflog
# f1e2d3c HEAD@{0}: rebase (finish): returning to refs/heads/功能
# b4a3c2d HEAD@{1}: rebase (pick): 加了优惠券
# ...

git reset --hard HEAD@{5}      # rebase 之前的状态
```

## 九、一个反思

最早我不敢用 rebase —— 「会改写历史，怕出事」。

后来发现它的真正用处是**「整理自己还没给别人看的提交」**：

- 合并「修笔误」
- 改清提交信息
- 删掉调试代码的提交

**推过的分支别 rebase，没推的随便整理。** 这条规则让我用起来没负担。
""",
    标签=["Git", "rebase", "整理"],
)

加(
    "git worktree：同时看两个分支",
    "git",
    "2025-08-18",
    r"""
在功能分支改到一半，要去看 main 上某处代码。`git stash` 再切换，很麻烦。

## 一、以前的做法

```bash
git stash
git checkout main
# 看代码
git checkout 功能/优惠券
git stash pop
```

三个命令，而且 `stash pop` 可能有冲突。

## 二、worktree

```bash
git worktree add ../商店-main main
```

在 `../商店-main` 建一个工作区，检出 `main` 分支。

```bash
ls ..
# 商店/         ← 当前分支
# 商店-main/    ← main 分支
```

两个目录，两个分支，同时存在。可以同时开两个编辑器。

## 三、常用命令

```bash
# 列出所有工作区
git worktree list
# /var/www/商店           a1b2c3d [功能/优惠券]
# /var/www/商店-main       b4a3c2d [main]

# 新建
git worktree add ../商店-修复 b4a3c2d      # 检出某个提交
git worktree add ../商店-main main         # 检出一个已存在的分支
git worktree add -b 功能/新功能 ../商店-新 main    # 新建分支并检出

# 删除
git worktree remove ../商店-修复

# 清理（删掉目录后）
git worktree prune
```

## 四、一个实际的用法

### 一、对比两个分支的行为

```bash
git worktree add /tmp/商店-旧 v1.0.0
git worktree add /tmp/商店-新 main

# 两边各起一个服务
cd /tmp/商店-旧 && python manage.py runserver 8000 &
cd /tmp/商店-新 && python manage.py runserver 8001 &

# 同一批数据，对比输出
curl http://127.0.0.1:8000/商品/ > 旧.json
curl http://127.0.0.1:8001/商品/ > 新.json
diff 旧.json 新.json
```

## 二、紧急修复

```bash
# 正在功能分支改代码
git worktree add ../商店-热修 main
cd ../商店-热修
# 修 bug、测试、提交、推送
cd /var/www/商店
git worktree remove ../商店-热修
```

不用 stash、不用切换分支、当前工作区的改动一点不受影响。

## 五、worktree 和「复制目录」的区别

```bash
cp -r 商店 商店-bak          # 复制
git worktree add ../商店-bak main    # worktree
```

| | cp -r | worktree |
|---|---|---|
| 磁盘占用 | 完整一份 | 只有工作区文件（共享 .git 对象库） |
| 提交互相可见 | 否（独立的 .git） | 是（共享分支和提交） |
| 分支限制 | 无 | 同一个分支不能同时检出 |

**注意最后一条**：同一个分支不能同时在两个 worktree 检出。

```bash
git worktree add ../商店-副本 功能/优惠券
# fatal: '功能/优惠券' is already checked out at '/var/www/商店'
```

这是有意的 —— 防止两个地方同时改同一个分支。

## 六、几个坑

### 一、目录删了要 prune

```bash
rm -rf ../商店-修复

git worktree list
# 还显示着（但目录不存在了）

git worktree prune      # 清理
```

### 二、在 worktree 里 commit 后主目录能看到

```bash
cd ../商店-main
git commit -m "修了 bug"

cd /var/www/商店
git log main --oneline -1      # 能看到那个提交
```

因为它们共享 `.git` 对象库。

### 三、IDE 可能混乱

有的 IDE 打开 worktree 目录时会去找主目录的配置。用不同名字的目录（`商店` 和 `商店-main`）能减少混淆。

### 四、别忘了 `node_modules` / `venv`

每个 worktree 是独立的目录，依赖要重新装。

```bash
cd ../商店-main
npm ci
python -m venv venv
```

**这可能比 stash 更慢** —— 如果只是为了切分支看一眼，`stash` 更快。

## 七、什么时候用 worktree

| 场景 | 用 worktree？ |
|---|---|
| 长时间并行开发两个功能 | 是 |
| 紧急修复但当前有未提交改动 | 是 |
| 对比新旧版本行为 | 是 |
| 只是切一下看几行代码 | 不用，`stash` 更快 |
| 多人协作（每个人有自己的机器） | 不需要 |

## 八、一个替代：`git stash` + `git checkout`

```bash
git stash
git checkout main
# ...
git checkout 功能/优惠券
git stash pop
```

简单场景够用。worktree 适合「长时间并行」。

## 九、一个反思

我最初用 worktree 是因为「改功能时被叫去修 bug」，每次 stash 都担心丢东西。

用 worktree 之后：`git worktree add ../热修 main` → 改 → 推 → `remove`。当前工作区的改动完全不受影响，心理负担小很多。

代价是「多一个目录要管」和「依赖要重装」。频率低的话不值得，一天几次的话很值。
""",
    标签=["Git", "worktree", "并行"],
)

加(
    "Git 的 submodule 和 subtree：两个项目共用一份代码",
    "git",
    "2025-08-26",
    r"""
前端和后端共用一份「类型定义」。两个仓库都要用到。

## 一、最简单的做法：复制

```
商店-前端/类型/商品.ts
商店-后端/类型/商品.ts
```

两个文件内容一样，改了要同步改两处。

**问题**：容易不同步，而且改了一次忘了另一处就是 bug。

## 二、submodule

把「类型定义」单独做成一个仓库，两个项目都引用。

```bash
git submodule add git@github.com:我/商店类型.git 类型
```

生成：

- 一个目录 `类型/`（内容来自独立仓库）
- 一个文件 `.gitmodules`：

```ini
[submodule "类型"]
    path = 类型
    url = git@github.com:我/商店类型.git
```

主仓库里，`类型/` 记录的是**一个特定的提交哈希**，不是分支。

```bash
git submodule status
# b4a3c2d 类型 (v1.0-3-gb4a3c2d)
```

## 三、克隆带 submodule 的仓库

```bash
git clone --recurse-submodules git@github.com:我/商店前端.git

# 忘了加 --recurse-submodules
git submodule update --init --recursive
```

## 四、更新 submodule

```bash
cd 类型
git pull
cd ..
git add 类型
git commit -m "类型定义升到最新"
```

**submodule 不跟随分支** —— 要手动进去 `git pull`，然后主仓库提交新的哈希。

## 五、submodule 的坑

### 一、克隆了但目录是空的

```bash
git clone git@github.com:我/商店前端.git
ls 类型/
# （空）
```

不 `--recurse-submodules` 就是空的。给新人看仓库时容易漏这一步。

### 二、忘了更新

```bash
git pull      # 主仓库更新了，submodule 没变
```

要 `git submodule update`。

配一下让 `pull` 自动更新：

```bash
git config --global submodule.recurse true
```

### 三、在 submodule 里改代码

```bash
cd 类型
vim 商品.ts
git commit -m "加了优惠券类型"
git push
```

然后在主仓库：

```bash
cd ..
git add 类型
git commit -m "类型定义：加了优惠券类型"
```

**两步提交**，容易忘第二步 —— 别人拉下来还是旧版本。

### 四、分支切换时 submodule 不跟着

```bash
git checkout 功能/优惠券
# 类型/ 还是旧的
```

要：

```bash
git submodule update
```

## 六、subtree：把子仓库内容合并进主仓库

```bash
git subtree add --prefix=类型 git@github.com:我/商店类型.git main --squash
```

效果：`类型/` 目录里是那个仓库的文件，但**记录在主仓库的历史里**。

```bash
git subtree pull --prefix=类型 git@github.com:我/商店类型.git main --squash
```

更新。

把主仓库里对 `类型/` 的改动推回子仓库：

```bash
git subtree push --prefix=类型 git@github.com:我/商店类型.git main
```

## 七、submodule vs subtree

| | submodule | subtree |
|---|---|---|
| 克隆 | 要 `--recurse-submodules` | 普通 clone 就行 |
| 历史 | 子仓库独立 | 混在主仓库里 |
| 更新 | `git submodule update` | `git subtree pull` |
| 推回 | 在子目录里 git push | `git subtree push` |
| 学习成本 | 中 | 中（命令更长） |
| 体积 | 小 | 大（历史都进来了） |

**新人友好度：subtree 更好**（普通 clone 就能用）。

**清晰度：submodule 更好**（子仓库边界明确）。

## 八、更简单的替代：私有 npm 包

如果只是共用代码，不一定要用 git 的机制：

```bash
# 类型定义打包成 npm 包
cd 商店类型
npm publish --registry=https://npm.pkg.github.com

# 两个项目里
npm i @我/商店类型
```

升级：

```bash
npm update @我/商店类型
```

**优点**：和普通依赖一样管理，`package.json` 里能看到版本。
**缺点**：要多维护一个发布流程。

## 九、一个实际的判断

| 情况 | 方案 |
|---|---|
| 只是一两个文件 | 复制 + 加注释说明「改要同步」 |
| 十几个文件、两三个项目 | 私有 npm 包 |
| 子项目本身是独立可运行的 | submodule |
| 想简单、能接受历史混在一起 | subtree |

**个人项目我选「复制」或者「npm 包」** —— submodule 的坑（忘了更新、两步提交）在单人项目里不值得。

## 十、一个反思

早期我用 submodule 共享类型定义，结果：

- 改了类型忘了推
- 推了忘了在主仓库更新
- 别人拉下来是旧版本

后来改成把类型定义**直接放在两个仓库里**，加一个脚本检查两边一致：

```bash
diff 商店-前端/类型/接口.ts 商店-后端/类型/接口.ts
```

简单，而且不一致立刻能发现。

**工具是为了省事，如果工具本身带来更多麻烦，就不该用。**
""",
    标签=["Git", "submodule", "复用"],
)

# ══════════════ Linux（7 → 9）
加(
    "Linux 的文件查找和文本处理",
    "linux-ssh",
    "2025-05-16",
    r"""
找文件、找内容、替换 —— 每天都用。

## 一、find：按条件找文件

```bash
# 按名字
find . -name "*.log"
find /var/log -name "商店*"

# 按类型
find . -type f            # 普通文件
find . -type d            # 目录
find . -type l            # 符号链接

# 按时间
find . -mtime -7          # 7 天内修改过
find . -mtime +30         # 30 天前修改过
find . -mmin -60          # 60 分钟内修改过

# 按大小
find . -size +10M         # 大于 10MB
find . -size -1k          # 小于 1KB

# 组合
find . -name "*.log" -size +100M -mtime +7
```

## 二、find 结合操作

```bash
# 删除 30 天前的日志
find /var/log/商店 -name "*.log" -mtime +30 -delete

# 先看看会删什么（重要！）
find /var/log/商店 -name "*.log" -mtime +30 -print

# 对每个文件执行命令
find . -name "*.py" -exec wc -l {} \;

# 更快的写法（批量传参）
find . -name "*.py" -exec wc -l {} +

# 或者用 xargs
find . -name "*.log" -print0 | xargs -0 rm -f
```

`-print0` + `xargs -0` 处理带空格的文件名（`| xargs rm` 遇到空格会出错）。

## 三、grep：找内容

```bash
# 基本
grep "错误" 应用.log

# 递归
grep -r "TODO" src/

# 排除目录
grep -r "TODO" . --exclude-dir=node_modules --exclude-dir=.git

# 只列文件名
grep -rl "TODO" src/

# 显示行号
grep -n "错误" 应用.log

# 显示前后几行
grep -A 3 -B 3 "Error" 应用.log      # 前后各 3 行
grep -C 5 "Error" 应用.log           # 前后各 5 行

# 忽略大小写
grep -i "error" 应用.log

# 正则
grep -E "5[0-9]{2}" access.log

# 取反
grep -v "健康检查" access.log
```

## 四、一个实用的组合

### 找最新修改的 10 个文件

```bash
ls -lt | head -11        # 含标题行
# 或者
find . -type f -printf '%T@ %p\n' | sort -rn | head -10 | cut -d' ' -f2-
```

### 找最大的 10 个文件

```bash
du -ah /var | sort -rh | head -10
```

### 统计代码行数

```bash
find . -name "*.py" -not -path "*/venv/*" | xargs wc -l | tail -1
```

### 找出所有「用了但没定义」的导入（简单版）

```bash
grep -rn "^import" src/ | head -20
```

## 五、sed：替换

```bash
# 只在输出里替换
sed 's/旧/新/' 文件.txt

# 直接改文件（-i）
sed -i 's/旧/新/g' 文件.txt

# macOS 的 sed 要加空参数
sed -i '' 's/旧/新/g' 文件.txt

# 批量改多个文件
sed -i 's/旧域名/新域名/g' *.html

# 只替换第 3 行
sed -i '3s/旧/新/' 文件.txt

# 删除包含某内容的行
sed -i '/调试日志/d' 文件.txt

# 在匹配行后插入
sed -i '/\[Unit\]/a Description=我的服务' 服务.service
```

**`-i` 前先备份**：

```bash
sed -i.bak 's/旧/新/g' 文件.txt      # 生成 文件.txt.bak
```

## 六、awk：按列处理

```bash
# 打印第一列
awk '{print $1}' access.log

# 按空格分割，打印第 1、7、9 列（IP、路径、状态码）
awk '{print $1, $7, $9}' access.log | head

# 指定分隔符
awk -F: '{print $1}' /etc/passwd

# 条件
awk '$9 >= 500 {print $7}' access.log      # 5xx 的路径

# 统计
awk '{和 += $10} END {print 和}' 数据.txt

# 去重计数
awk '{print $7}' access.log | sort | uniq -c | sort -rn | head
```

## 七、一个实战：分析访问日志

```bash
# 请求最多的路径
awk '{print $7}' access.log | sort | uniq -c | sort -rn | head -10

# 5xx 的路径
awk '$9 >= 500 {print $7}' access.log | sort | uniq -c | sort -rn

# 请求最多的 IP
awk '{print $1}' access.log | sort | uniq -c | sort -rn | head -10

# 每小时请求量
awk '{print substr($4, 2, 14)}' access.log | sort | uniq -c

# 平均响应大小
awk '{和 += $10; 数++} END {printf "%.0f KB\n", 和 / 数 / 1024}' access.log
```

## 八、`du` 和 `df` 的区别

```bash
df -h        # 文件系统用了多少
du -sh *     # 当前目录下每项占多少
```

`df` 显示「磁盘用了多少」，`du` 显示「目录占多少」。

**两者不一致**的原因：文件被删了但进程还持有句柄（`du` 不算，`df` 算）。

```bash
lsof +L1 | grep deleted      # 找被删但还占着的文件
```

## 九、一个坑：`find -delete` 要小心

```bash
find . -name "*.log" -delete
```

在错误目录跑就会删错东西。

**先 `-print` 确认**：

```bash
find . -name "*.log" -print      # 看看会删什么
find . -name "*.log" -delete     # 确认后删
```

## 十、一个反思

这些命令单独看都不难，真正有用的是**组合**。

`grep ' 5[0-9][0-9] ' access.log | awk '{print $7}' | sort | uniq -c | sort -rn | head`

这一条能回答「哪些接口在报错、报了多少次」。手写代码分析也行，但这一条命令十秒就出结果。
""",
    标签=["Linux", "find", "文本处理"],
)

加(
    "Linux 的进程和端口排查",
    "linux-ssh",
    "2025-05-22",
    r"""
服务起不来、端口被占、进程杀不掉。

## 一、看进程

```bash
ps aux | grep 商店
ps -ef | grep gunicorn
```

```
www-data  1234  0.5  2.1 800000 120000 ?  S  10:15  0:12 gunicorn 站点.wsgi
```

各列：用户、PID、CPU%、内存%、启动时间、运行时长、命令。

```bash
# 树形（看父子关系）
ps auxf | grep -A 5 gunicorn

# 按 CPU 排序
ps aux --sort=-%cpu | head -10

# 按内存排序
ps aux --sort=-%mem | head -10
```

## 二、`top` / `htop`

```bash
top
```

```
PID USER      PR  NI    VIRT    RES  %CPU  %MEM     TIME+ COMMAND
1234 www-data  20   0  800000 120000  12.5   6.0   0:12.34 gunicorn
```

按键：

- `M` 按内存排序
- `P` 按 CPU 排序
- `c` 显示完整命令
- `1` 显示每个核
- `q` 退出

`htop` 更好用（彩色、可鼠标）：

```bash
sudo apt install htop
htop
```

## 三、看端口

```bash
# 谁占了 8000
sudo ss -tulpn | grep 8000
# 或者
sudo lsof -i :8000
```

```
LISTEN  0  128  127.0.0.1:8000  0.0.0.0:*  users:(("gunicorn",pid=1234,fd=5))
```

`ss` 比老的 `netstat` 快。

```bash
ss -tulpn            # 所有监听的 TCP/UDP
ss -tan              # 所有 TCP 连接
ss -tanp | grep ESTAB     # 已建立的连接
```

Windows 上：

```powershell
netstat -ano | findstr :8000
taskkill /PID 1234 /F
```

## 四、杀进程

```bash
kill 1234          # 发 SIGTERM（优雅退出）
kill -9 1234       # 发 SIGKILL（强杀）
```

**先 `kill` 再 `kill -9`** —— 前者让进程能收尾（关连接、写日志）。

```bash
# 按名字杀
pkill gunicorn
pkill -f "gunicorn 站点.wsgi"      # 匹配完整命令行

# 确认杀干净
pgrep gunicorn      # 还有就再杀
```

## 五、一个真实的排查

服务起不来：

```bash
$ sudo systemctl start 商店
Job for 商店.service failed.

# 1. 看日志
sudo journalctl -u 商店 -n 50 --no-pager

# 2. 看端口
sudo ss -tulpn | grep 8000
# LISTEN ... 1234/gunicorn     ← 旧进程还在占着

# 3. 杀掉旧进程
sudo kill 1234
sudo systemctl start 商店

# 4. 确认
sudo systemctl status 商店
```

## 六、看进程的资源使用

```bash
# 某个进程的详情
cat /proc/1234/status | grep -E "VmRSS|VmSize|Threads"

# 打开的文件
sudo ls -l /proc/1234/fd | head

# 进程的工作目录
sudo ls -l /proc/1234/cwd

# 环境变量
sudo cat /proc/1234/environ | tr '\0' '\n'
```

`/proc/<PID>/` 里的信息很全，调试时很有用。

## 七、看系统资源

```bash
# 内存
free -h
#               total        used        free      shared  buff/cache   available
# Mem:           1.9Gi       1.2Gi       120Mi        10Mi       600Mi       500Mi
# Swap:          2.0Gi        50Mi       1.9Gi
```

看 `available` 才是「还能分配多少」。`free` 少但 `buff/cache` 多是正常的（缓存会释放）。

```bash
# 磁盘
df -h

# CPU 核数
nproc

# 负载
uptime
#  10:15:33 up 5 days,  load average: 0.52, 0.48, 0.45
```

`load average` 三个数：1 分钟、5 分钟、15 分钟的平均负载。

**超过核数说明有排队**（4 核机器上 4.0 是满载）。

## 八、一个排查脚本

```bash
#!/bin/bash
echo "===== 负载 ====="
uptime

echo "===== 内存 ====="
free -h

echo "===== 磁盘 ====="
df -h / /var /tmp 2>/dev/null

echo "===== CPU 前五 ====="
ps aux --sort=-%cpu | head -6

echo "===== 内存前五 ====="
ps aux --sort=-%mem | head -6

echo "===== 监听端口 ====="
sudo ss -tulpn | grep LISTEN

echo "===== 商店相关进程 ====="
ps aux | grep -E '[g]unicorn|[c]elery' || echo "没有"

echo "===== 最近错误日志 ====="
sudo journalctl -u 商店 -n 10 --no-pager 2>/dev/null | tail -10
```

## 九、几个坑

### 一、`ps aux | grep xxx` 会匹配到自己

```bash
ps aux | grep gunicorn
# root  1234  ... grep gunicorn     ← 这是 grep 自己
```

用 `[g]unicorn` 排除自己：

```bash
ps aux | grep '[g]unicorn'
```

### 二、`kill -9` 不留收尾机会

强杀会让进程没机会：
- 关闭数据库连接（连接可能被占着直到超时）
- 写未落盘的日志
- 清理临时文件

**只在 `kill` 无效时用。**

### 三、端口占用但 `ss` 看不到

可能是：
- 权限不足（普通用户看不到别人的进程）
- 容器里的进程（在宿主机 namespace 外）

```bash
sudo ss -tulpn          # 加 sudo
docker ps               # 或者看容器
```

### 四、僵尸进程

```
defunct  1234  0.0  0.0  0  0  ?  Z  10:15  0:00 [gunicorn] <defunct>
```

状态 `Z`，父进程没回收。要杀父进程（或者让它正确处理 `SIGCHLD`）。

## 十、一个反思

排查「服务起不来」时，顺序很重要：

```
1. systemctl status     → 进程在不在
2. journalctl           → 有没有错误日志
3. ss -tulpn            → 端口被占了吗
4. ps aux               → 有残留进程吗
5. 手动跑启动命令         → 排除 systemd 的问题
```

第 3 步最容易被漏 —— 旧进程没退干净，新进程绑不上端口，日志里只有一句「Address already in use」。
""",
    标签=["Linux", "进程", "端口"],
)

输出 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_清单_27.json")
with open(输出, "w", encoding="utf-8") as f:
    json.dump(清单, f, ensure_ascii=False, indent=2)

print(f"生成 {输出}  共 {len(清单)} 篇")
总 = 0
for 项 in 清单:
    字 = len(re.sub(r"\s", "", 项["正文"]))
    总 += 字
    print(f"  {项['日期']}  {项['分类']:12} {字:5}字  {项['标题']}")
print(f"\n共 {总} 字")
