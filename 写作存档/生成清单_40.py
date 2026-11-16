# -*- coding: utf-8 -*-
"""第四十批：补 HTML-CSS / Linux / Nginx / Node.js / Python（各 12 篇）。"""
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


# ══════════════ HTML / CSS（12 → 14）
加(
    "无障碍（a11y）：不用花哨，做到基本就够",
    "html-css",
    "2024-06-26",
    r"""
不是「给视障用户用」才需要 —— 键盘用户、老人、临时受伤的人都会受益。

## 一、三件最基本的事

### 一、图片有 `alt`

```html
<!-- 有意义的图 -->
<img src="牛奶.jpg" alt="一盒纯牛奶，蓝白包装，250 毫升">

<!-- 纯装饰 -->
<img src="花纹.png" alt="">

<!-- 按钮型的图 -->
<button><img src="关闭.svg" alt="关闭对话框"></button>
```

`alt=""` 表示「装饰图，屏幕阅读器跳过」。**不写 `alt` 会让屏幕阅读器念出文件名。**

### 二、按钮用 `<button>`

```html
<!-- 错：div 假装按钮 -->
<div class="按钮" onclick="提交()">提交</div>

<!-- 对 -->
<button type="submit">提交</button>
```

`<button>` 自带：键盘可达（Tab）、空格/回车触发、屏幕阅读器识别为「按钮」。

`<div>` 要自己补：

```html
<div class="按钮" role="button" tabindex="0"
     onclick="提交()"
     onkeydown="if(event.key==='Enter'||event.key===' '){提交()}">提交</div>
```

麻烦且容易漏。**用原生元素。**

### 三、表单有 `<label>`

```html
<!-- 错：placeholder 当标签 -->
<input placeholder="请输入手机号">

<!-- 对 -->
<label for="手机号">手机号</label>
<input id="手机号" type="tel" name="手机号">
```

`placeholder` 在输入后消失，用户忘了这是什么字段。而且对比度通常太低。

## 二、语义化标签

```html
<!-- 错：全是 div -->
<div class="头">...</div>
<div class="导航">...</div>
<div class="主">...</div>
<div class="脚">...</div>

<!-- 对 -->
<header>...</header>
<nav>...</nav>
<main>...</main>
<footer>...</footer>
```

屏幕阅读器能按「区域」跳转。

## 三、标题层级

```html
<h1>商品详情</h1>
  <h2>基本信息</h2>
  <h2>规格</h2>
    <h3>颜色</h3>
    <h3>尺寸</h3>
  <h2>评价</h2>
```

**不要跳级**（`h1` 之后直接 `h3`）。不要为了字号用 `h3`（用 CSS 改 `h2` 的字号）。

## 四、焦点可见

```css
/* 错：去掉焦点轮廓 */
:focus { outline: none; }

/* 对：自定义但保留 */
:focus-visible {
  outline: 2px solid var(--色-主);
  outline-offset: 2px;
}
```

`outline: none` 让键盘用户不知道焦点在哪 —— **这是最常见的无障碍问题**。

`focus-visible` 只在「键盘操作时」显示（鼠标点击不显示），比 `:focus` 干净。

## 五、对比度

文字和背景的对比度至少 **4.5:1**（正文）、3:1（大字）。

```css
/* 危险 */
.浅色字 { color: #999; background: #fff; }      /* 对比度约 2.8:1 */
```

工具：浏览器 DevTools → 选中元素 → 颜色块旁边的对比度提示（带勾/叉）。

或者 <https://webaim.org/resources/contrastchecker/>。

## 六、不要只靠颜色传达信息

```html
<!-- 错：只说「红色的是错误」 -->
<span class="红">数量不对</span>

<!-- 对：颜色 + 图标 + 文字 -->
<span class="错误">
  <span aria-hidden="true">⚠</span>
  数量不对
</span>
```

色盲用户分不出红绿。

## 七、`aria-*` 的少量用法

### 一、`aria-label`：给无文字的元素加名字

```html
<button aria-label="关闭">
  <svg>...</svg>
</button>
```

### 二、`aria-hidden`：装饰元素对屏幕阅读器隐藏

```html
<span aria-hidden="true">→</span>
```

### 三、`aria-live`：动态内容通知

```html
<div aria-live="polite" class="提示"></div>
```

内容是「已加入购物车」时，屏幕阅读器会念出来。

`polite` 是「等当前朗读完」；`assertive` 是「立刻打断」（只在紧急情况用）。

### 四、`aria-expanded`：折叠状态

```html
<button aria-expanded="false" aria-controls="面板">展开</button>
<div id="面板" hidden>...</div>
```

## 八、跳过导航

```html
<a href="#主内容" class="跳过导航">跳到主内容</a>
<nav>...</nav>
<main id="主内容">...</main>
```

```css
.跳过导航 {
  position: absolute;
  left: -9999px;
}

.跳过导航:focus {
  left: 8px;
  top: 8px;
  z-index: 999;
  padding: 8px 16px;
  background: #fff;
}
```

键盘用户按 Tab 第一个就能跳过导航。

## 九、减少动效

```css
@media (prefers-reduced-motion: reduce) {
  *,
  *::before,
  *::after {
    animation-duration: 0.01ms !important;
    animation-iteration-count: 1 !important;
    transition-duration: 0.01ms !important;
    scroll-behavior: auto !important;
  }
}
```

有些人对动效敏感（会头晕、恶心）—— 系统里开了这个设置时要尊重。

## 十、一个检查清单

```
[ ] 所有 <img> 有 alt（装饰图写 alt=""）
[ ] 按钮用 <button>，链接用 <a>
[ ] 表单有 <label>
[ ] 标题层级不跳级
[ ] 焦点可见（没有 outline: none）
[ ] 正文对比度 ≥ 4.5:1
[ ] 不只靠颜色传达信息
[ ] 有跳过导航链接
[ ] 尊重 prefers-reduced-motion
[ ] 能用 Tab 走完整个流程
```

**最后一条是最好的检验**：拔掉鼠标，只用键盘操作一遍。

## 十一、一个反思

最早我觉得无障碍是「视力障碍者才需要的」。

一次用键盘试了试自己的页面：Tab 到第三个输入框时不知道焦点在哪（`outline: none` 去掉了），而且「提交」按钮是个 `<div>`，Tab 根本到不了。

**这些改动对所有人都好** —— 键盘用户、用触摸板的人、网络卡时看不到鼠标指针的人。
""",
    标签=["CSS", "无障碍", "a11y"],
)

加(
    "CSS 的层叠和优先级：为什么样式不生效",
    "html-css",
    "2024-07-04",
    r"""
「明明写了 `color: red`，为什么还是黑的？」

## 一、优先级（权重）

```css
/* 权重 1 */
p { color: red; }

/* 权重 10 */
.类 { color: green; }

/* 权重 100 */
#编号 { color: blue; }

/* 权重 1000 */
内联 style="color: yellow"
```

规则：**权重高的胜出**。同级时**后写的胜出**。

## 二、具体的计算

| 选择器 | 权重 |
|---|---|
| `*` | 0 |
| `p` | 1 |
| `.类` | 10 |
| `[属性]` | 10 |
| `:hover` | 10 |
| `#编号` | 100 |
| 内联 `style` | 1000 |
| `!important` | 最高 |

**组合相加**：

```css
.商品卡 .名字          /* 10 + 10 = 20 */
.商品卡 p              /* 10 + 1 = 11 */
#商品 .名字            /* 100 + 10 = 110 */
.商品卡 .名字:hover     /* 10 + 10 + 10 = 30 */
```

## 三、`!important` 的代价

```css
.按钮 {
  background: red !important;
}
```

之后想覆盖它，只能再用 `!important`，或者改选择器权重（更高）。

**一次 `!important` 会引发更多 `!important`。**

**只在「覆盖第三方库」时用**：

```css
/* 第三方库写死了颜色 */
.第三方按钮 { background: blue !important; }

/* 我们要改 */
.我家的 .第三方按钮 { background: var(--色-主) !important; }
```

## 四、`@layer`：声明顺序（2022+）

```css
@layer 基础, 组件, 工具;

@layer 基础 {
  .按钮 { background: gray; }
}

@layer 组件 {
  .按钮 { background: var(--色-主); }
}
```

**后面的层覆盖前面的，和权重无关。** `.按钮` 在 `组件` 层永远赢 `基础` 层。

这是解决「第三方库样式冲突」最干净的方式。

## 五、一个排查方法

DevTools → Elements → 选中元素 → Styles 面板：

```css
.按钮 {
  background: red;        /* 被划掉 */
  background: blue;       /* 生效 */
}
```

划掉的是「被覆盖的」，没划的是「生效的」。

右边能看到「来自哪个文件、第几行」。

**Computed 面板**看「最终实际值」（包括继承来的）。

## 六、继承

```css
.父 { color: red; }
.子 { }              /* 子元素的文字是红色（继承） */
```

**能继承的**：`color`、`font-*`、`line-height`、`text-align`、`visibility`、`cursor`

**不能继承的**：`margin`、`padding`、`border`、`background`、`width`、`height`、`display`

```css
/* 强制继承 */
.子 { border: inherit; }

/* 断开继承 */
.子 { color: initial; }      /* 用默认值 */
.子 { color: unset; }        /* 能继承就继承，不能就默认 */
```

## 七、同一元素的多个规则

```css
.按钮 { background: blue; padding: 8px 16px; }
.主要按钮 { background: green; }

/* HTML: <button class="按钮 主要按钮"> */
```

两个都是「权重 10」，**后写的胜出** —— `主要按钮` 在文件后面就赢。

**所以文件顺序很重要** —— 基础样式在前、变体在后。

## 八、`@layer` 的一个实际用法

```css
@layer 重置, 第三方, 基础, 组件, 页面, 工具;

@layer 重置 {
  * { margin: 0; padding: 0; box-sizing: border-box; }
}

@layer 第三方 {
  /* 引入的 UI 库 */
}

@layer 组件 {
  .按钮 { background: var(--色-主); }
}

@layer 页面 {
  /* 页面级覆盖 —— 永远赢组件层 */
}
```

**不管选择器权重如何**，`页面` 层总能覆盖 `组件` 层。

## 九、几个坑

### 一、`id` 选择器把权重拉太高

```css
#应用 .按钮 { background: red; }      /* 权重 110 */
```

之后再想覆盖要 111 —— 很难。

**别用 `id` 做样式选择器**（`id` 用于 JS 和锚点）。

### 二、`!important` 在动画里

```css
@keyframes 淡入 {
  from { opacity: 0 !important; }      /* 无效 */
}
```

动画里的 `!important` 会被忽略。

### 三、`scoped` 的权重

```vue
<style scoped>
.按钮 { background: red; }
</style>
```

编译成：

```css
.按钮[data-v-a1b2c3] { background: red; }      /* 权重 20 */
```

权重比全局的 `.按钮`（10）高 —— 所以组件内样式总能覆盖全局。

但如果全局用了 `!important`，还是覆盖不了。

### 四、`:where()` 权重为 0

```css
:where(.商品卡) .名字 { color: red; }      /* 权重 10（只有 .名字 算） */
```

`:where()` 里的选择器权重为 0 —— 方便做「低权重的默认样式」。

```css
/* 基础样式用 :where() 包住，方便覆盖 */
:where(.文章) h2 { margin-top: 24px; }
```

## 十、一个反思

最早我遇到「样式不生效」就加 `!important`。

结果项目里 `!important` 越来越多，最后改一个颜色要加三个 `!important` 才能盖住。

后来改成「用 `@layer` 声明层级 + 不用 id 做样式」，冲突少了，也不需要 `!important` 了。

**权重的本质是「优先级设计」** —— 设计好了就不需要强行覆盖。
""",
    标签=["CSS", "优先级", "层叠"],
)

# ══════════════ Linux（12 → 14）
加(
    "Linux 的性能排查：从 uptime 到 iostat",
    "linux-ssh",
    "2025-06-24",
    r"""
服务器卡，但不知道卡在哪 —— CPU、内存、磁盘、还是网络。

## 一、先看整体

```bash
uptime
#  10:15:33 up 5 days,  load average: 8.52, 6.48, 4.45
```

**三个数字：1 分钟、5 分钟、15 分钟的平均负载。**

判断：

| 负载 vs 核数 | 含义 |
|---|---|
| < 核数 × 0.7 | 正常 |
| ≈ 核数 | 满载 |
| > 核数 × 2 | 严重拥堵 |

`nproc` 看核数。

**注意**：负载不只看 CPU —— 也包括「等待 IO 的进程」。负载高但 CPU 不高 → IO 瓶颈。

## 二、CPU

```bash
top
```

```
%Cpu(s): 12.5 us,  3.2 sy,  0.0 ni, 78.1 id,  5.8 wa,  0.4 hi,  0.0 si
```

| 字段 | 含义 |
|---|---|
| `us` | 用户态（应用代码） |
| `sy` | 内核态（系统调用） |
| `id` | 空闲 |
| `wa` | **等 IO** |
| `hi` / `si` | 硬/软中断 |

**`wa` 高说明 IO 慢**（不是 CPU 忙）。

```bash
# 哪个进程吃 CPU
ps aux --sort=-%cpu | head -6
```

## 三、内存

```bash
free -h
```

```
              total        used        free      shared  buff/cache   available
Mem:           1.9Gi       1.2Gi       120Mi        10Mi       600Mi       500Mi
Swap:          2.0Gi        50Mi       1.9Gi
```

看 **`available`** —— 这是「还能分配多少」。`free` 少但 `buff/cache` 多是正常的（缓存会释放）。

**`swap` 用了很多** → 内存不够，性能会明显下降（磁盘比内存慢几百倍）。

```bash
# 哪个进程吃内存
ps aux --sort=-%mem | head -6
```

## 四、磁盘 IO

```bash
iostat -x 1 5
```

```
Device   r/s    w/s   rkB/s   wkB/s  await  %util
vda     12.0   45.0  480.0  1800.0   2.1    6.2
```

| 字段 | 含义 |
|---|---|
| `r/s` `w/s` | 每秒读写次数 |
| `await` | 平均等待时间（毫秒） |
| `%util` | 设备利用率 |

**`%util` 接近 100%** → 磁盘是瓶颈。`await` 大（>20ms）也说明慢。

```bash
# 哪个进程在读写
sudo iotop -o
```

## 五、网络

```bash
# 连接数
ss -s

# 按状态统计
ss -tan | awk '{print $1}' | sort | uniq -c

# 谁连得最多
ss -tan | awk '{print $5}' | cut -d: -f1 | sort | uniq -c | sort -rn | head
```

**`TIME_WAIT` 很多** → 短连接太多（没复用）。

**`CLOSE_WAIT` 很多** → 应用没正确关闭连接（代码问题）。

## 六、一个完整的排查脚本

```bash
#!/bin/bash
echo "===== 负载 ====="
uptime
echo "核数：$(nproc)"

echo -e "\n===== CPU / 内存 ====="
free -h
top -b -n1 | head -5 | tail -2

echo -e "\n===== 磁盘 ====="
df -h / /var /tmp 2>/dev/null

echo -e "\n===== 磁盘 IO ====="
iostat -x 1 2 2>/dev/null | tail -5

echo -e "\n===== CPU 前五 ====="
ps aux --sort=-%cpu | head -6

echo -e "\n===== 内存前五 ====="
ps aux --sort=-%mem | head -6

echo -e "\n===== 网络连接数 ====="
ss -s | head -5

echo -e "\n===== TCP 状态 ====="
ss -tan | awk 'NR>1 {print $1}' | sort | uniq -c | sort -rn
```

## 七、一个实际的排查过程

「页面加载慢」：

```
1. uptime → load average 8.5（2 核，严重超标）
2. top → %Cpu: 12 us, 5 sy, 8 id, 74 wa        ← wa 74%！
3. iostat → %util 98%，await 45ms               ← 磁盘瓶颈
4. iotop → mysql 进程持续写入
5. MySQL 慢查询日志 → 一个没索引的 UPDATE 在扫全表
```

根因：慢查询导致大量磁盘读。加索引后 `wa` 降到 5%。

**如果只看 `top` 的 CPU 使用率（12%）会以为「CPU 不忙，不是性能问题」。**

## 八、几个坑

### 一、`buff/cache` 被误认为「内存被占」

```bash
free -h
# used: 1.2Gi, buff/cache: 600Mi
```

`buff/cache` 是「文件缓存」—— 内核用来加速磁盘读的，内存不够时会自动释放。

**看 `available` 才准。**

要手动释放（不推荐）：

```bash
sync
echo 3 | sudo tee /proc/sys/vm/drop_caches
```

### 二、`load average` 高但 CPU 空闲

就是 IO 等待。`top` 里 `wa` 高。

也可能是有进程卡在「不可中断睡眠（`D` 状态）」：

```bash
ps aux | awk '$8 ~ /^D/' 
```

`D` 状态的进程 `kill -9` 都杀不掉（要等 IO 返回）。

### 三、容器里 `top` 看到的是宿主机的数据

```bash
docker exec 容器 top
```

看到的是宿主机的所有进程（因为共享内核）。

容器内的限制：

```yaml
deploy:
  resources:
    limits:
      cpus: '1.0'
```

`top` 看不出来 —— 要用 `docker stats`。

### 四、`iostat` 不在基础镜像里

```bash
apt install sysstat
```

`iostat`、`mpstat`、`sar` 都在 `sysstat` 包里。

## 九、一个判断流程

```
负载高？
  ├─ CPU 使用率高（us + sy > 80%）
  │    → 看哪个进程（ps aux --sort=-%cpu）
  │    → 优化代码 / 加机器
  └─ 负载高但 CPU 不高
       ├─ wa 高 → 磁盘 IO（iostat / iotop）
       └─ 都不高 → 内存不足（swap 在用）

负载不高但慢？
  ├─ 内存不足（available 很小）
  ├─ 网络延迟（ping / curl -w）
  └─ 应用自己的问题（慢查询、锁等待）
```

## 十、一个反思

最早我看性能只看 `top` 的 CPU 使用率 —— 「12% 说明不是 CPU 问题」。

漏了 `wa` 那一列（74%）。查了两小时才发现是磁盘 IO。

**`top` 那一行有七个数字，每个都有含义。** 知道 `wa` 是什么，才能一眼定位到 IO。
""",
    标签=["Linux", "性能", "排查"],
)

加(
    "Linux 的文本处理三剑客实战",
    "linux-ssh",
    "2025-07-02",
    r"""
`grep`、`sed`、`awk` 单独用都会，组合起来能解决大部分日志分析。

## 一、一个真实的需求

「从 Nginx 日志里找出：昨天 10-12 点之间，返回 5xx 且耗时超过 3 秒的请求，按路径统计次数。」

```bash
awk '$4 ~ /15\/Jul\/2025:1[0-2]:/ && $9 >= 500 {
    # 提取 rt
    if (match($0, /rt=([0-9.]+)/, m) && m[1] > 3) {
        print $7
    }
}' access.log | sort | uniq -c | sort -rn
```

一步步拆开：

```bash
# 1. 时间过滤
awk '$4 ~ /15\/Jul\/2025:1[0-2]:/' access.log

# 2. 加状态码
awk '$4 ~ /15\/Jul\/2025:1[0-2]:/ && $9 >= 500' access.log

# 3. 加耗时（gawk 的 match 支持数组）
awk '$4 ~ /15\/Jul\/2025:1[0-2]:/ && $9 >= 500 && match($0, /rt=([0-9.]+)/, m) && m[1] > 3 { print $7 }' access.log

# 4. 统计
... | sort | uniq -c | sort -rn
```

## 二、`grep` 的进阶

```bash
# 前后文
grep -A 5 -B 2 "Error" 应用.log      # 后 5 行、前 2 行
grep -C 3 "Error" 应用.log            # 前后各 3

# 只输出匹配部分
grep -oP 'rt=\K[0-9.]+' access.log

# 反向
grep -v "健康检查" access.log

# 多个模式
grep -e "ERROR" -e "FATAL" 应用.log
grep -E "ERROR|FATAL" 应用.log

# 只列文件
grep -rl "TODO" src/
```

`-oP` 里的 `\K` 是 PCRE 的「丢弃之前匹配的部分」—— 只输出 `rt=` 后面的数字。

## 三、`sed` 的进阶

```bash
# 按行号
sed -n '10,20p' 文件             # 打印 10-20 行
sed '10,20d' 文件                # 删除 10-20 行
sed '5i\新的一行' 文件            # 第 5 行前插入 of
sed '5a\新的一行' 文件            # 第 5 行后

# 按模式
sed -n '/开始/,/结束/p' 文件      # 打印两个模式之间的
sed '/调试/d' 文件                # 删除含「调试」的行

# 替换
sed 's/旧/新/' 文件               # 每行第一个
sed 's/旧/新/g' 文件              # 每行全部
sed 's/旧/新/2' 文件              # 每行第二个
sed 's/^/前缀 /' 文件             # 行首插入
sed 's/$/ 后缀/' 文件             # 行尾追加

# 分组捕获
sed -E 's/([0-9]{4})-([0-9]{2})-([0-9]{2})/\3\/\2\/\1/' 文件
```

## 四、`awk` 的进阶

```bash
# 内置变量
awk '{print NR, NF, $0}' 文件      # 行号、字段数、整行
awk '{print $NF}' 文件             # 最后一个字段
awk '{print $(NF-1)}' 文件         # 倒数第二个

# 分隔符
awk -F: '{print $1}' /etc/passwd
awk -F'\t' '{print $2}' 数据.tsv

# 正则作为条件
awk '/ERROR/ {print $3}' 日志

# 算术
awk '{和 += $2} END {print 和}' 数据
awk '{print $1, $2 * 1.1}' 数据

# 条件分支
awk '{
    if ($3 > 100) print "大", $0
    else print "小", $0
}' 数据

# 去重（保持顺序）
awk '!见过[$1]++' 文件

# 按某列求和分组
awk '{和[$1] += $2} END {for (k in 和) print k, 和[k]}' 数据
```

`awk '!见过[$1]++'` 是个经典技巧 —— 第一次见到时 `见过[$1]` 是 0（`!0` 为真），输出；之后是 1、2...（`!` 为假）。

## 五、一个实用组合：统计各接口的耗时分布

```bash
awk '{
    if (match($0, /"[A-Z]+ ([^ ]+) /, 路径) && match($0, /rt=([0-9.]+)/, 耗时)) {
        键 = 路径[1]
        和[键] += 耗时[1]
        次[键] += 1
        if (耗时[1] > 最大[键]) 最大[键] = 耗时[1]
    }
} END {
    printf "%-30s %8s %10s %10s\n", "路径", "次数", "平均(ms)", "最大(ms)"
    for (键 in 和) {
        printf "%-30s %8d %10.0f %10.0f\n", 键, 次[键], 和[键] / 次[键] * 1000, 最大[键] * 1000
    }
}' access.log | sort -k3 -rn | head -20
```

输出：

```
路径                              次数   平均(ms)   最大(ms)
/接口/商品/                       8420         45        820
/接口/订单/                        420        180       3200
```

## 六、一个坑：`awk` 的 `match` 第三个参数

```bash
awk 'match($0, /rt=([0-9.]+)/, m)' access.log
```

**这是 gawk（GNU awk）的扩展** —— 标准 awk（比如 macOS 自带的）不支持第三个参数。

兼容写法：

```bash
awk '{
    if (match($0, /rt=[0-9.]+/)) {
        值 = substr($0, RSTART + 3, RLENGTH - 3)
    }
}'
```

或者用 `grep -oP` + `sed`：

```bash
grep -oP 'rt=\K[0-9.]+' access.log
```

## 七、处理大文件

```bash
# 10GB 的日志
awk '...' access.log
```

**按时间段切**：

```bash
grep ':15/Jul/2025:1[0-2]:' access.log | awk '...'
```

`grep` 比 `awk` 快（更简单的匹配）—— 先用 `grep` 缩小范围，再用 `awk` 处理。

## 八、几个坑

### 一、`sort` 的数值排序

```bash
sort 数据.txt           # 字典序：10 排在 9 前面
sort -n 数据.txt        # 数值序
sort -rn 数据.txt       # 数值倒序
sort -h 数据.txt        # 人类可读（1K < 1M < 1G）
```

### 二、`uniq` 要先 `sort`

```bash
uniq 文件              # 只能去掉「相邻」的重复
sort 文件 | uniq       # 正确做法
sort 文件 | uniq -c    # 带计数
```

### 三、中文的 `cut` / `awk`

```bash
awk -F'' '{print $1}'      # 按「字符」分割 —— 在 UTF-8 下不可靠
```

用 Python 处理中文字符串更稳：

```bash
python -c "
import sys
for 行 in sys.stdin:
    print(行.strip()[:10])
" < 文件
```

### 四、就地修改前先备份

```bash
sed -i.bak 's/旧/新/g' 文件      # 生成 文件.bak
```

## 九、一个反思

这些命令单独看都不难。真正的门槛是**「把需求拆成几层管道」**。

我现在的习惯：先写出最粗糙的一版（`grep` 抓个大概），看几条结果，再逐步加条件。

**先用一条命令看到部分结果，比想清楚完整命令再执行快得多。**
""",
    标签=["Linux", "grep", "awk"],
)

输出 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_清单_40.json")
with open(输出, "w", encoding="utf-8") as f:
    json.dump(清单, f, ensure_ascii=False, indent=2)

print(f"生成 {输出}  共 {len(清单)} 篇")
总 = 0
for 项 in 清单:
    字 = len(re.sub(r"\s", "", 项["正文"]))
    总 += 字
    print(f"  {项['日期']}  {项['分类']:12} {字:5}字  {项['标题']}")
print(f"\n共 {总} 字")
