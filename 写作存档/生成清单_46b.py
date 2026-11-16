# -*- coding: utf-8 -*-
"""第四十六批补：5 篇，凑满 300。

HTML-CSS ×2、Linux ×2、Nginx ×1。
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


# ══════════════ HTML / CSS（14 → 16）
加(
    "CSS 的字体和排版细节",
    "html-css",
    "2024-07-12",
    r"""
`font-size: 16px` 和 `font-size: 1rem` 在用户放大字号时行为不同。

## 一、`px` 和 `rem` 的区别

```css
.a { font-size: 16px; }      /* 不随浏览器字号设置变 */
.b { font-size: 1rem; }      /* 随根字号变 */
```

用户在浏览器里把默认字号从 16px 改成 20px：

- `.a` 还是 16px
- `.b` 变成 20px

**无障碍要求：正文用 `rem`。**

## 二、`rem` 和 `em`

```css
.父 { font-size: 20px; }

.子 { font-size: 1em; }      /* 20px（相对父元素） */
.子2 { font-size: 1rem; }    /* 16px（相对根元素） */
```

`em` 会「层层累积」：

```css
.甲 { font-size: 1.2em; }    /* 19.2px */
.乙 { font-size: 1.2em; }    /* 23.04px（在甲里面） */
.丙 { font-size: 1.2em; }    /* 27.6px（在乙里面） */
```

**嵌套时用 `em` 很难算。** 字号用 `rem`，间距可以用 `em`（相对当前字号更自然）。

## 三、行高

```css
/* 无单位：相对当前字号 */
.段落 { line-height: 1.6; }

/* 有单位：绝对值 */
.段落 { line-height: 25.6px; }
```

**无单位更灵活** —— 改字号时行高自动跟着变。

正文行高 1.5-1.8，标题 1.2-1.3（标题行距太大会散开）。

## 四、中文字体栈

```css
body {
  font-family:
    -apple-system,                    /* macOS / iOS 的系统字体 */
    'PingFang SC',                    /* macOS 中文 */
    'Hiragino Sans GB',               /* 老版本 macOS */
    'Microsoft YaHei',                /* Windows 中文 */
    'Source Han Sans SC',             /* 思源黑体（如果装了） */
    'Noto Sans CJK SC',               /* Linux */
    sans-serif;                       /* 兜底 */
}
```

**顺序**：先用系统字体（零下载、渲染最快），最后兜底。

## 五、字体加载的布局偏移

```css
@font-face {
  font-family: '我的字';
  src: url('/字体.woff2') format('woff2');
  font-display: swap;
}
```

`font-display` 的四个值：

| 值 | 行为 |
|---|---|
| `block` | 等字体（最多 3 秒）—— 白屏 |
| `swap` | 先用后备字体，加载完替换 —— **会跳动** |
| `fallback` | 等 100ms，之后用后备（不再替换） |
| `optional` | 等 100ms，之后用后备（字体可能永远不加载） |

**`swap` 是最常用的** —— 内容立刻可见。

要减少跳动：

```css
@font-face {
  font-family: '我的字';
  src: url('/字体.woff2') format('woff2');
  font-display: swap;
  size-adjust: 95%;              /* 调整字体大小，接近后备字体 */
  ascent-override: 90%;
  descent-override: 10%;
}
```

`size-adjust` 等一系列属性（2021+）能让「后备字体」和「自定义字体」的尺寸接近 —— 替换时不跳。

## 六、中文排版细节

### 一、中英文混排要加空格

```css
.段落 { text-spacing-trim: space-all; }
```

兼容性还不好。**手动在 HTML 里加空格**最可靠：`牛奶 and 面包` → `牛奶 and 面包`（前后各一个空格）。

### 二、标点挤压

```css
.段落 { text-spacing: trim-start allow-end; }
```

中文标点占一个全角宽度 —— 行首的标点会显得空。这个属性（2024 开始支持）能挤压。

### 三、`word-break` 和 `line-break`

```css
/* 中文默认：任意字符之间可以换行 */
.段落 { word-break: normal; }

/* 长英文单词或 URL 不能撑破容器 */
.段落 {
  overflow-wrap: break-word;
  word-break: break-word;
}
```

`overflow-wrap: anywhere` 更激进（任何位置都能断）—— 用于 URL。

## 七、字号层级

```css
:root {
  --字-正文: 1rem;          /* 16px */
  --字-小: 0.875rem;        /* 14px */
  --字-微: 0.75rem;         /* 12px */
  --字-中: 1.125rem;        /* 18px */
  --字-大: 1.5rem;          /* 24px */
  --字-标题: 2rem;          /* 32px */
}
```

**层级不要太多** —— 5-6 级够用。太多会让页面「杂乱」。

## 八、几个坑

### 一、`font-size: 0` 用来看不出文字

```css
.图标 { font-size: 0; }
```

有人用它隐藏文字（让图标居中）。**用 `text-indent: -9999px` 或 `aria-label` 更好。**

### 二、`line-height` 和 `vertical-align`

```css
.图标 {
  display: inline-block;
  vertical-align: middle;
}
```

`vertical-align: middle` 是「相对父元素的中线」—— 有时代码里看到的对齐和预期差一点。

**用 flex 对齐更可靠**：

```css
.行 { display: flex; align-items: center; gap: 8px; }
```

### 三、`rem` 在 `html` 上的设置

```css
html { font-size: 62.5%; }      /* 10px，方便算 1.6rem = 16px */
```

**不推荐** —— 用户改了浏览器字号时，`62.5%` 也跟着变，但「1.6rem = 16px」这个假设就不成立了。

**保持 `html` 的字号是默认（16px）**，直接用 `rem` 值。

### 四、中文字体的字重

```css
粗体 { font-weight: 600; }
```

**不是所有中文字体都有 600 字重。** 「PingFang SC」有 Light/Regular/Medium/Semibold —— 600 会映射到 Semibold 或 Medium（取决于浏览器）。

要精确控制就用「自托管的多字重字体」（文件大）。

## 九、一个反思

最早我用 `px` 写所有字号 —— 「精确可控」。

直到有人反馈「把浏览器字号调大了，你的网站文字还是那么小」。

**`px` 无视用户的字号设置。** 正文用 `rem` 是基本的无障碍要求，而且几乎零成本。
""",
    标签=["CSS", "字体", "排版"],
)

加(
    "CSS 的表格样式：不用 table 也能做表",
    "html-css",
    "2024-07-20",
    r"""
`<table>` 适合「真表格」（数据）。**页面布局不该用 table** —— 那是 2005 年的做法。

## 一、什么时候用 `<table>`

| 场景 | 用 table？ |
|---|---|
| 数据表格（订单列表、报表） | 是 |
| 页面布局（左右分栏） | 不用（flex / grid） |
| 表单对齐 | 不用（grid） |

`<table>` 有语义 —— 屏幕阅读器能识别「这是表格」。

## 二、基本的表格

```html
<table>
  <thead>
    <tr>
      <th scope="col">订单号</th>
      <th scope="col">状态</th>
      <th scope="col" class="右">金额</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td>#A001</td>
      <td>待发货</td>
      <td class="右">105.00</td>
    </tr>
  </tbody>
  <tfoot>
    <tr>
      <th scope="row" colspan="2">合计</th>
      <td class="右">105.00</td>
    </tr>
  </tfoot>
</table>
```

`scope="col"` / `scope="row"` 告诉屏幕阅读器「这行/列的表头是谁」。

## 三、样式重置

浏览器默认的 table 样式很丑（有边框、间距）。

```css
table {
  width: 100%;
  border-collapse: collapse;      /* 合并相邻边框 */
  font-size: 0.875rem;
}

th, td {
  padding: 8px 12px;
  text-align: left;
  border-bottom: 1px solid var(--色-线);
}

th {
  font-weight: 600;
  background: #f8f5ef;
  position: sticky;               /* 表头吸顶 */
  top: 0;
  z-index: 1;
}

tr:hover {
  background: rgba(74, 144, 217, 0.04);
}

.右 { text-align: right; }        /* 数字右对齐 */
```

**`border-collapse: collapse`** 是关键 —— 不设的话每个单元格都有自己的边框（双线）。

## 四、数字右对齐

```css
.数字 {
  text-align: right;
  font-variant-numeric: tabular-nums;      /* 等宽数字 */
}
```

`tabular-nums` 让所有数字宽度一致 —— 列对齐更整齐。

| 效果 | 示例 |
|---|---|
| `proportional-nums`（默认） | 1111 / 8888（宽度不同） |
| `tabular-nums` | 1111 / 8888（宽度相同） |

**金额、计数、ID 都用 `tabular-nums`。**

## 五、横向滚动的表格

```html
<div class="表格框">
  <table>...</table>
</div>
```

```css
.表格框 {
  overflow-x: auto;
  -webkit-overflow-scrolling: touch;      /* iOS 惯性滚动 */
}

table {
  min-width: 640px;      /* 至少这么宽，否则不滚 */
}
```

**窄屏时横向滚，不要把表格压缩到看不清。**

## 六、响应式：小屏变卡片

```css
@media (max-width: 640px) {
  thead { display: none; }

  tr {
    display: block;
    border: 1px solid var(--色-线);
    border-radius: 6px;
    margin-bottom: 12px;
    padding: 8px;
  }

  td {
    display: flex;
    justify-content: space-between;
    border: none;
    padding: 4px 0;
  }

  td::before {
    content: attr(data-标签);
    font-weight: 600;
    color: var(--色-墨浅);
  }
}
```

```html
<td data-标签="订单号">#A001</td>
<td data-标签="状态">待发货</td>
```

**`::before` 显示字段名** —— 因为表头隐藏了，用户要知道「这行是什么」。

## 七、不用 table 的「表格样式」

有时只是「看起来像表格」，实际是列表：

```html
<div class="列表">
  <div class="行">
    <span>订单号</span>
    <span>状态</span>
    <span class="右">金额</span>
  </div>
  <div class="行">...</div>
</div>
```

```css
.列表 { display: grid; gap: 0; }
.行 {
  display: grid;
  grid-template-columns: 2fr 1fr 1fr;
  padding: 8px 12px;
  border-bottom: 1px solid var(--色-线);
}
```

**优点**：布局更灵活（能跨列、能嵌组件）。

**缺点**：没有语义 —— 屏幕阅读器不知道「这是表格」。

**判断**：数据是表格性质（行列有意义）就用 `<table>`；只是「看起来像」就用 grid。

## 八、几个坑

### 一、`table` 里的 `width: 100%` 不生效

```css
table { width: 100%; }
```

如果父容器是 `display: flex` 或者 `grid` —— `table` 的宽度可能按内容算。

```css
.表格框 { width: 100%; overflow-x: auto; }
table { width: 100%; }
```

### 二、`td` 里的 `overflow: hidden` 失效

```css
td { max-width: 200px; overflow: hidden; text-overflow: ellipsis; }
```

`table` 的布局算法会「按内容撑宽」—— `max-width` 不生效。

要：

```css
table { table-layout: fixed; width: 100%; }
td { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
```

`table-layout: fixed` 让列宽由「第一行」或「colgroup」决定，不再按内容。

### 三、`colspan` 和 `rowspan` 混用容易错

```html
<tr>
  <td colspan="2" rowspan="2">合并</td>
  <td>甲</td>
</tr>
```

「跨 2 列 + 跨 2 行」时，后续行的单元格数量要相应减少 —— 很容易算错。

**能不用就不用。** 复杂表格用 grid 更清楚。

### 四、`<tbody>` 忘了

```html
<table>
  <tr><td>...</td></tr>
</table>
```

浏览器会自动补 `<tbody>` —— 但 `table > tr` 的 CSS 选择器就不生效了。

**显式写 `<tbody>`。**

## 九、一个反思

最早我用 `<table>` 做整个页面布局 —— 「能对齐就行」。

后来发现：屏幕阅读器念出来是「表格，3 行 4 列，第 1 行第 2 列：导航」—— 完全没法用。

**`<table>` 的语义是「数据」**，用来布局等于告诉辅助技术「整页都是表格」。
""",
    标签=["CSS", "表格", "语义"],
)

# ══════════════ Linux（14 → 16）
加(
    "Linux 的服务自启和依赖顺序",
    "linux-ssh",
    "2025-07-08",
    r"""
服务器重启后，MySQL 没起来，应用先起来了 —— 连不上数据库。

## 一、`After` 只保证顺序，不保证就绪

```ini
[Unit]
After=network.target mysql.service
```

`After` 的意思是「mysql 的启动脚本跑完再启动我」—— 但 MySQL 的启动脚本返回时，MySQL 可能还没接受连接。

## 二、三种修法

### 一、应用自己重试

```python
# Django 的 settings.py
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.mysql',
        'HOST': '127.0.0.1',
        # ...
        'OPTIONS': {
            'connect_timeout': 10,
        },
    }
}
```

Django 自己不会重试启动时的连接（`migrate` 会直接失败）。

**用 `ExecStartPre` 等待**：

```ini
ExecStartPre=/bin/sh -c 'until mysqladmin ping -h 127.0.0.1 --silent; do sleep 1; done'
ExecStart=/var/www/商店/venv/bin/gunicorn 站点.wsgi:application
```

**`until` 循环** —— 一直等到 MySQL 能 ping 通。

**要加超时**（防止永远等）：

```ini
ExecStartPre=/bin/sh -c 'for i in $(seq 1 30); do mysqladmin ping -h 127.0.0.1 --silent && exit 0; sleep 1; done; exit 1'
```

30 秒还连不上就失败（systemd 会重试，或者标记 failed）。

### 二、用 systemd 的 `Requires` + 就绪通知

```ini
# mysql.service（如果自己写的话）
[Service]
Type=notify
ExecStart=/usr/sbin/mysqld
```

`Type=notify` 表示「服务启动完成后会主动通知 systemd」。

MySQL 的官方包一般用 `Type=notify`，但「接受连接」可能在通知之后 —— 还是要靠 `ExecStartPre`。

### 三、应用里做重试

```python
# 数据库.py
import time
from django.db import connections
from django.db.utils import OperationalError

def 等数据库(最多秒=60):
    起 = time.time()
    while time.time() - 起 < 最多秒:
        try:
            connections['default'].cursor()
            return
        except OperationalError:
            time.sleep(1)
    raise RuntimeError('数据库连接超时')
```

在 `AppConfig.ready()` 里调 —— 但 `ready()` 会被执行多次（每个管理命令都调），要加判断。

## 三、查看依赖关系

```bash
systemctl list-dependencies 商店
```

```
商店.service
● ├─network.target
● └─mysql.service
```

```bash
systemctl list-dependencies --reverse mysql.service
```

```
mysql.service
● ├─商店.service
```

**看「谁依赖我」**。

## 四、启动失败时的排查

```bash
systemctl status 商店
```

```
Active: failed (Result: exit-code)
Process: 1234 ExecStartPre=... (code=exited, status=1/FAILURE)
```

**`ExecStartPre` 失败** —— 说明等待超时了。

```bash
journalctl -u 商店 -n 50
```

```
ExecStartPre=/bin/sh -c for i in $(seq 1 30); ...
商店.service: Control process exited, code=exited status=1
```

## 五、一个完整的三层保护

```ini
# /etc/systemd/system/商店.service
[Unit]
Description=商店 Web
After=network-online.target mysql.service redis.service
Wants=network-online.target

[Service]
Type=simple
User=www-data
WorkingDirectory=/var/www/商店
EnvironmentFile=/var/www/商店/.env

# 1. 等数据库就绪
ExecStartPre=/bin/sh -c 'for i in $(seq 1 30); do mysqladmin ping -h 127.0.0.1 --silent 2>/dev/null && exit 0; sleep 1; done; echo "数据库未就绪" >&2; exit 1'

# 2. 跑迁移（可选，失败则不启动）
ExecStartPre=/var/www/商店/venv/bin/python manage.py migrate --noinput

# 3. 启动
ExecStart=/var/www/商店/venv/bin/gunicorn 站点.wsgi:application \
    --bind 127.0.0.1:8000 --workers 4

Restart=always
RestartSec=5
# 启动阶段给足时间（迁移可能慢）
TimeoutStartSec=120

[Install]
WantedBy=multi-user.target
```

**`network-online.target` 而不是 `network.target`** —— 前者保证「网络真的可用」（有 IP、能路由），后者只是「网卡驱动加载了」。

## 六、`Wants` 和 `Requires`

| 关键字 | 含义 |
|---|---|
| `Wants=` | 想启动它（失败不影响我） |
| `Requires=` | 必须启动它（失败我也失败） |
| `After=` | 启动顺序 |
| `Before=` | 启动顺序（反过来） |

```ini
[Unit]
After=mysql.service
Wants=mysql.service
```

「先启动 mysql，但如果 mysql 失败我也继续」—— 应用会在自己连不上时重试或报错。

```ini
[Unit]
Requires=mysql.service
After=mysql.service
```

「mysql 起不来我就不起」—— 更严格。

**`Wants` 更常见** —— 应用自己应该有重试能力，不该因为数据库临时不可用就整个 failed。

## 七、几个坑

### 一、`After` 写多了不会「并行」

```ini
After=mysql.service redis.service nginx.service
```

三个都要启动完（按顺序）才启动我。

**`After=a b` 只表示「a 和 b 都在我之前」**，它俩之间的顺序不确定。

### 二、`enable` 之后还要 `start`

```bash
sudo systemctl enable 商店      # 只是「下次开机自启」
sudo systemctl start 商店       # 现在启动
```

**`enable --now` 一步搞定**。

### 三、改了 `.service` 要 `daemon-reload`

```bash
sudo systemctl daemon-reload
sudo systemctl restart 商店
```

不 `daemon-reload` 的话，systemd 用的还是旧配置。

### 四、`EnvironmentFile` 路径

```ini
EnvironmentFile=/var/www/商店/.env
```

**必须是绝对路径。** 而且文件不存在时会失败（加 `-` 前缀允许缺失：`EnvironmentFile=-/path`）。

## 八、一个反思

最早我以为「`After=mysql.service` 就保证 MySQL 可用」。

一次服务器重启后应用起不来 —— 日志里「Can't connect to MySQL」，而 MySQL 进程明明在跑（还在初始化数据字典）。

**systemd 的「启动完成」和「服务可用」是两件事** —— 前者是「脚本返回 0」，后者要自己检测。
""",
    标签=["Linux", "systemd", "依赖"],
)

加(
    "Linux 的防火墙和 SELinux",
    "linux-ssh",
    "2025-07-16",
    r"""
服务在跑、端口在监听，外面连不上 —— 多半是防火墙。

## 一、看防火墙

```bash
sudo ufw status
```

```
Status: active

To                 Action      From
--                 ------      ----
22/tcp             ALLOW       Anywhere
80/tcp             ALLOW       Anywhere
443/tcp            ALLOW       Anywhere
```

或者：

```bash
sudo firewall-cmd --list-all     # CentOS / RHEL
```

## 二、`ufw` 基本用法（Ubuntu）

```bash
sudo ufw allow 22                    # 允许 SSH
sudo ufw allow 80                    # HTTP
sudo ufw allow 443                   # HTTPS
sudo ufw allow 3306/tcp
sudo ufw allow from 10.0.0.5 to any port 3306    # 只允许某个 IP

sudo ufw deny 3306                   # 拒绝
sudo ufw delete allow 3306           # 删规则

sudo ufw enable                      # 开启
sudo ufw disable                     # 关闭
sudo ufw status numbered             # 带编号（方便删）
```

**`enable` 之前先 `allow 22`** —— 不然 SSH 断了就锁在外面。

## 三、`firewalld` 基本用法（CentOS）

```bash
sudo firewall-cmd --permanent --add-service=http
sudo firewall-cmd --permanent --add-service=https
sudo firewall-cmd --permanent --add-port=8080/tcp
sudo firewall-cmd --reload
```

`--permanent` 加规则，`--reload` 才生效。

```bash
sudo firewall-cmd --list-all
```

## 四、`iptables`（底层）

`ufw` 和 `firewalld` 都是 `iptables`/`nftables` 的前端。

```bash
sudo iptables -L -n -v
```

```
Chain INPUT (policy ACCEPT)
target     prot opt source      destination
ACCEPT     tcp  --  0.0.0.0/0   0.0.0.0/0   tcp dpt:22
ACCEPT     tcp  --  0.0.0.0/0   0.0.0.0/0   tcp dpt:80
```

**`policy DROP`** 表示「默认拒绝所有」。

## 五、云服务器的「安全组」

阿里云/腾讯云/AWS 等有「安全组」—— **在操作系统防火墙之外还有一层**。

```
用户 → 云安全组 → 服务器防火墙（ufw/iptables）→ 服务
```

**两层都要开放。** 「服务器上 `ufw status` 显示 80 开放，但外面连不上」—— 多半是安全组没配。

## 六、SELinux

```bash
getenforce
# Enforcing（强制）
# Permissive（只记录不拦截）
# Disabled
```

**CentOS / RHEL 默认是 Enforcing** —— 会拦截「不符合策略」的操作。

### 一、看拒绝日志

```bash
sudo ausearch -m avc -ts recent | tail -20
```

```
type=AVC msg=audit(...): avc: denied { name_bind } for pid=1234
    comm="nginx" src=8080 scontext=system_u:system_r:httpd_t:s0
```

**`denied { name_bind }`** —— Nginx 想绑 8080 端口被拒。

### 二、允许端口

```bash
sudo semanage port -a -t http_port_t -p tcp 8080
```

### 三、允许目录访问

```bash
# 看某目录的上下文
ls -Z /var/www/商店

# 标记目录为「web 内容」
sudo semanage fcontext -a -t httpd_sys_content_t "/var/www/商店(/.*)?"
sudo restorecon -Rv /var/www/商店
```

### 四、允许写目录

```bash
sudo semanage fcontext -a -t httpd_sys_rw_content_t "/var/www/商店/上传(/.*)?"
sudo restorecon -Rv /var/www/商店/上传
```

### 五、临时关掉（不推荐）

```bash
sudo setenforce 0                   # 临时，重启后恢复 Enforcing
sudo sed -i 's/SELINUX=enforcing/SELINUX=permissive/' /etc/selinux/config    # 永久
```

## 七、一个排查顺序

```
1. 服务在跑吗？           systemctl status 服务名
2. 端口在监听吗？         ss -tulpn | grep 端口
3. 本地能连吗？           curl 127.0.0.1:端口
4. 服务器防火墙？         ufw status / firewall-cmd --list-all
5. 云安全组？             （在控制台看）
6. SELinux？              getenforce + ausearch
7. 服务只绑了 127.0.0.1？ ss 输出里是 127.0.0.1:还是 0.0.0.0:
```

**第 7 步最容易漏** —— `ss` 显示 `127.0.0.1:8000` 时，外部访问不到（不管防火墙怎么配）。

## 八、几个坑

### 一、`ufw enable` 后 SSH 断了

```bash
sudo ufw allow 22        # 先开 22
sudo ufw enable
```

如果已经断了 —— 云控制台的 VNC 登录，或者重启进救援模式。

### 二、`iptables` 规则重启丢失

```bash
sudo iptables-save > /etc/iptables/rules.v4
sudo netfilter-persistent save
```

或者用 `ufw` / `firewalld`（自带持久化）。

### 三、Docker 会绕过 ufw

```bash
docker run -p 3306:3306 mysql
```

**Docker 直接操作 `iptables`，绕过 `ufw`** —— ufw 里 deny 3306 也没用。

修法：只绑本地

```yaml
ports:
  - "127.0.0.1:3306:3306"
```

或者在 `/etc/docker/daemon.json` 里设：

```json
{
  "iptables": false
}
```

（关掉 Docker 的 iptables 管理 —— 但端口映射也不生效了，要自己配）

### 四、`permissive` 不是「关了」

`setenforce 0` 后 SELinux 还在记录日志（只是不拦截）—— 性能开销还在。

长期关掉要改 `/etc/selinux/config`。

## 九、一个反思

最早我「服务起不来」就改代码 —— 查了半天发现是防火墙。

现在我的排查顺序是「服务 → 端口 → 本地连通 → 防火墙 → 安全组」—— 从内到外。

**「服务正常但外面连不上」一定是「中间某层拦了」，不会是代码问题。**
""",
    标签=["Linux", "防火墙", "SELinux"],
)

# ══════════════ Nginx（14 → 15）
加(
    "Nginx 的常用模块和编译选项",
    "nginx",
    "2025-08-12",
    r"""
装 Nginx 有三种方式，能力不一样。

## 一、包管理器（最省事）

```bash
sudo apt install nginx
```

带这些模块：

```
--with-http_ssl_module
--with-http_v2_module
--with-http_gzip_static_module
--with-http_realip_module
--with-http_stub_status_module
```

**不够的地方**：没有 brotli、没有 cache purge、没有 Lua。

```bash
nginx -V 2>&1 | tr ' ' '\n' | grep with
```

看「实际编译了哪些模块」。

## 二、官方 nginx.org 的源

```bash
# Ubuntu
sudo curl -o /etc/apt/trusted.gpg.d/nginx.asc https://nginx.org/keys/nginx_signing.key
echo "deb https://nginx.org/packages/ubuntu $(lsb_release -cs) nginx" \
    | sudo tee /etc/apt/sources.list.d/nginx.list
sudo apt update && sudo apt install nginx
```

比发行版的版本新，模块多一些。

## 三、自己编译

```bash
./configure \
    --prefix=/etc/nginx \
    --with-http_ssl_module \
    --with-http_v2_module \
    --with-http_realip_module \
    --with-http_stub_status_module \
    --with-http_gzip_static_module \
    --with-http_sub_module \
    --with-http_secure_link_module \
    --with-stream \
    --with-stream_ssl_module \
    --with-threads \
    --add-module=../ngx_brotli \
    --add-module=../ngx_cache_purge

make && sudo make install
```

**价值**：能加第三方模块（brotli、cache purge、headers-more、Lua）。

代价：以后升级要重新编译。

## 四、用 OpenResty

```bash
sudo apt install -y --no-install-recommends wget gnupg ca-certificates
wget -O - https://openresty.org/package/pubkey.gpg | sudo apt-key add -
echo "deb http://openresty.org/package/ubuntu $(lsb_release -cs) main" \
    | sudo tee /etc/apt/sources.list.d/openresty.list
sudo apt update && sudo apt install openresty
```

OpenResty = Nginx + Lua（`ngx_lua`）+ 一批常用模块。

**能写 Lua 做复杂逻辑**：

```lua
location /接口/ {
    access_by_lua_block {
        local 令牌 = ngx.var.cookie_会话
        if not 令牌 then
            ngx.status = 401
            ngx.say('{"成功":false,"错误":{"信息":"未登录"}}')
            return ngx.exit(401)
        end
    }
    proxy_pass http://127.0.0.1:8000;
}
```

**适合**：需要在 Nginx 层做「复杂判断」的场景（鉴权、限流精细控制、响应改写）。

## 五、常用模块的作用

| 模块 | 作用 |
|---|---|
| `http_ssl_module` | HTTPS |
| `http_v2_module` | HTTP/2 |
| `http_realip_module` | 从 `X-Forwarded-For` 恢复真实 IP |
| `http_stub_status_module` | `/nginx_status` 看连接数 |
| `http_gzip_static_module` | 发预压好的 `.gz` 文件 |
| `http_sub_module` | 替换响应内容 |
| `http_secure_link_module` | 签名 URL（防盗链） |
| `stream` | TCP/UDP 代理（不只是 HTTP） |
| ngx_brotli（第三方） | Brotli 压缩 |
| ngx_cache_purge（第三方） | 主动清缓存 |

## 六、`stub_status` 的用法

```nginx
location = /nginx_status {
    stub_status;
    allow 127.0.0.1;
    deny all;
}
```

```bash
curl http://127.0.0.1/nginx_status
```

```
Active connections: 291
server accepts handled requests
 16630948 16630948 31070465
Reading: 6 Writing: 179 Waiting: 106
```

| 字段 | 含义 |
|---|---|
| `Active` | 当前活跃连接 |
| `accepts` | 累计接受 |
| `handled` | 累计处理（和 accepts 差说明被限流丢过） |
| `requests` | 累计请求 |
| `Reading` | 正在读请求头 |
| `Writing` | 正在发响应 |
| `Waiting` | keep-alive 空闲 |

**`Active` 接近 `worker_connections × worker_processes`** → 连接数不够。

## 七、`realip` 的用法

```nginx
set_real_ip_from 10.0.0.0/8;
set_real_ip_from 172.16.0.0/12;
real_ip_header X-Forwarded-For;
real_ip_recursive on;
```

**前面有 CDN / 负载均衡时** —— 让 `$remote_addr` 变成真实客户端 IP（而不是代理的 IP）。

不配的话日志里全是 `10.0.0.5`（CDN 的地址），限流也会「把所有用户当成一个」。

## 八、几个坑

### 一、自己编译后 `systemctl` 不认

```bash
./configure --prefix=/etc/nginx
make && sudo make install
```

**不会生成 systemd unit** —— 要自己写：

```ini
[Unit]
Description=nginx
After=network.target

[Service]
Type=forking
ExecStart=/etc/nginx/sbin/nginx
ExecReload=/etc/nginx/sbin/nginx -s reload
ExecStop=/etc/nginx/sbin/nginx -s quit
PrivateTmp=true

[Install]
WantedBy=multi-user.target
```

### 二、`nginx -V` 和 `nginx -v`

```bash
nginx -v      # 版本
nginx -V      # 版本 + 编译参数 + 模块
```

排查「某个模块有没有」用 `-V`。

### 三、升级后模块丢了

```bash
sudo apt upgrade nginx
```

包管理器的版本升级会**覆盖自编译的二进制** —— 模块全没了。

**自编译的版本要自己管升级**（或者用 Docker 镜像锁版本）。

### 四、Docker 镜像的模块

```yaml
services:
  nginx:
    image: nginx:1.27-alpine
```

官方镜像包含：

```
--with-http_ssl_module
--with-http_v2_module
--with-http_realip_module
--with-http_stub_status_module
--with-http_gzip_static_module
```

**没有 brotli、没有 Lua。**

需要的话用 `openresty/openresty` 镜像，或者自己构建。

## 九、一个判断

| 需求 | 方案 |
|---|---|
| 普通反向代理 + HTTPS | 包管理器 |
| 要 brotli 压缩 | 自己编译 或 openresty |
| 要清缓存 | 自己编译（ngx_cache_purge） |
| 要写复杂逻辑 | openresty |
| 要在多个服务器统一 | Docker 镜像（锁版本） |

## 十、一个反思

最早我不知道「Nginx 有编译选项」—— 以为装了就是全功能。

要用 brotli 时才发现「官方包没有」—— 要么自己编译，要么换 OpenResty。

**装之前先 `nginx -V` 看有什么** —— 比配了半天才发现模块缺失好。
""",
    标签=["Nginx", "模块", "编译"],
)

输出 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_清单_46b.json")
with open(输出, "w", encoding="utf-8") as f:
    json.dump(清单, f, ensure_ascii=False, indent=2)

print(f"生成 {输出}  共 {len(清单)} 篇")
总 = 0
for 项 in 清单:
    字 = len(re.sub(r"\s", "", 项["正文"]))
    总 += 字
    print(f"  {项['日期']}  {项['分类']:12} {字:5}字  {项['标题']}")
print(f"\n共 {总} 字")
