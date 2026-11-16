# -*- coding: utf-8 -*-
"""第三十三批（上）：补 Linux / React-Next / 构建工具 / Docker。

正文里不出现三个连续引号（改写时已确认）。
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


# ══════════════ Linux（9 → 12）
加(
    "Linux 的定时备份和磁盘管理",
    "linux-ssh",
    "2025-05-30",
    r"""
服务器最怕两件事：数据没了、磁盘满了。

## 一、磁盘满了会发生什么

```
No space left on device
```

- MySQL 写不进去 → 所有写操作失败
- 日志写不进去 → 排查信息丢了
- systemd 起不来新服务
- SSH 有时都连不上（要写 `wtmp`）

**这是最容易被忽略的故障。**

## 二、先看谁占了空间

```bash
df -h
```

```
Filesystem      Size  Used Avail Use% Mounted on
/dev/vda1        40G   38G  2.0G  95% /
```

```bash
# 逐层往下找
du -h --max-depth=1 / 2>/dev/null | sort -rh | head -10
du -h --max-depth=1 /var 2>/dev/null | sort -rh | head -10
du -h --max-depth=1 /var/log 2>/dev/null | sort -rh | head -10
```

常见的「占空间大户」：

| 位置 | 内容 |
|---|---|
| `/var/log` | 日志 |
| `/var/lib/docker` | 镜像和容器层 |
| `/var/lib/mysql` | 数据库 |
| `/var/cache/apt` | 安装包缓存 |
| `~/.npm` `~/.cache/pip` | 包管理器缓存 |
| 上传目录 | 用户文件 |

## 三、`df` 和 `du` 不一致

```bash
df -h /          # 40G 用了 38G
du -sh /         # 只算出 20G
```

差 18G。原因：**文件被删了但进程还持有句柄**。

```bash
sudo lsof +L1 | head -20
```

```
COMMAND   PID  USER   FD   TYPE  SIZE/OFF NLINK   NAME
gunicorn 1234  www   5w   REG  8589934592  0  /var/log/商店.log (deleted)
```

重启那个进程，空间就释放了：

```bash
sudo systemctl restart 商店
```

或者用 `truncate` 清空（不重启）：

```bash
sudo truncate -s 0 /proc/1234/fd/5
```

## 四、日志轮转

`/etc/logrotate.d/商店`：

```
/var/log/商店/*.log {
    daily
    rotate 14
    compress
    delaycompress
    missingok
    notifempty
    copytruncate
}
```

| 参数 | 含义 |
|---|---|
| `daily` | 每天轮转 |
| `rotate 14` | 保留 14 份 |
| `compress` | 压缩旧的 |
| `delaycompress` | 最近一份不压（可能还在写） |
| `missingok` | 文件不存在不报错 |
| `notifempty` | 空文件不轮转 |
| `copytruncate` | 复制后清空原文件（适用于不重开文件的程序） |

```bash
sudo logrotate -d /etc/logrotate.d/商店     # 试运行（-d = debug，不真做）
sudo logrotate -f /etc/logrotate.d/商店     # 强制跑一次
```

## 五、systemd 的日志

```bash
journalctl --disk-usage
# Archived and active journals take up 3.1G in the file system.
```

限制：

```ini
# /etc/systemd/journald.conf
SystemMaxUse=500M
SystemMaxFileSize=50M
MaxRetentionSec=2week
```

```bash
sudo systemctl restart systemd-journald
sudo journalctl --vacuum-size=500M      # 立刻清到 500M
sudo journalctl --vacuum-time=7d        # 只留 7 天
```

## 六、清理 Docker

```bash
docker system df
```

```
TYPE            TOTAL     ACTIVE    SIZE      RECLAIMABLE
Images          24        6         12.4GB    8.2GB (66%)
Containers      8         3         1.2GB     800MB
Build Cache     120       0         4.1GB     4.1GB
```

```bash
# 清掉没用的（谨慎）
docker system prune -a --volumes

# 只清构建缓存
docker builder prune

# 只清没标签的镜像
docker image prune
```

## 七、备份脚本

```bash
#!/bin/bash
set -euo pipefail

备份目录=/var/backups/商店
日期=$(date +%F)
mkdir -p "$备份目录"

echo "=== 数据库 ==="
mysqldump --single-transaction --quick \
    --default-character-set=utf8mb4 \
    商店 | gzip > "$备份目录/数据库-$日期.sql.gz"

echo "=== 上传文件 ==="
tar czf "$备份目录/上传-$日期.tar.gz" -C /var/www/商店 上传

echo "=== 检查 ==="
for 文件 in "$备份目录/数据库-$日期.sql.gz" "$备份目录/上传-$日期.tar.gz"; do
    大小=$(stat -c%s "$文件")
    if [ "$大小" -lt 1024 ]; then
        echo "错误：$文件 只有 $大小 字节" >&2
        exit 1
    fi
    echo "  $(basename "$文件") $((大小 / 1024))KB"
done

echo "=== 清理 ==="
find "$备份目录" -name '数据库-*.sql.gz' -mtime +14 -delete
find "$备份目录" -name '上传-*.tar.gz' -mtime +7 -delete

echo "$(date '+%F %T') 完成"
```

## 八、磁盘告警

```bash
#!/bin/bash
阈值=85
磁盘用=$(df / | tail -1 | awk '{print $5}' | tr -d '%')

if [ "$磁盘用" -gt "$阈值" ]; then
    echo "磁盘使用 ${磁盘用}%，超过阈值" | mail -s "磁盘告警" 我的邮箱
fi
```

```bash
# 每小时检查
0 * * * * /脚本/磁盘告警.sh
```

## 九、几个坑

### 一、`find -delete` 删错目录

```bash
find / -name "*.log" -mtime +30 -delete      # 危险
```

在 `/` 上跑会扫全盘，而且可能删掉系统日志。

**先 `-print` 确认**：

```bash
find /var/log/商店 -name "*.log" -mtime +30 -print
```

### 二、MySQL 的 binlog 吃空间

```bash
du -sh /var/lib/mysql
# 15G
```

里面可能有大量 `binlog.0000xx`。

```sql
-- 看
SHOW BINARY LOGS;

-- 清理 3 天前的
PURGE BINARY LOGS BEFORE DATE_SUB(NOW(), INTERVAL 3 DAY);
```

或者配置自动清理：

```ini
[mysqld]
expire_logs_days = 7
```

### 三、删除大文件后空间没释放

就是前面说的「句柄还被持有」。用 `lsof +L1` 找。

### 四、`inode` 用满

```bash
df -i
# Filesystem   Inodes  IUsed   IFree IUse% Mounted on
# /dev/vda1     2.6M   2.6M      0  100% /
```

`IUse%` 100% 时也报 `No space left on device`，但 `df -h` 显示还有空间。

原因是「文件数量太多」（大量小文件）。

```bash
# 找哪个目录文件最多
find / -xdev -type f 2>/dev/null | cut -d/ -f2-3 | sort | uniq -c | sort -rn | head
```

## 十、一个反思

之前服务器出过两次「磁盘满」：

第一次是日志没配轮转，`应用.log` 涨到 30G。
第二次是 Docker 的构建缓存堆了 12G（`docker system prune` 就清了）。

两次都是「一直没配上限」。**默认没有上限的东西，早晚会出事。**
""",
    标签=["Linux", "磁盘", "备份"],
)

加(
    "Linux 的用户和权限进阶",
    "linux-ssh",
    "2025-06-08",
    r"""
`chmod 755`、`chown www-data` 用得多，`umask`、`setgid`、`sudo` 细则少用。

## 一、用户和组

```bash
# 看当前用户
id
# uid=1000(开发) gid=1000(开发) groups=1000(开发),27(sudo)

# 建用户
sudo useradd -m -s /bin/bash 部署
sudo passwd 部署

# 加到组
sudo usermod -aG www-data 部署

# 看某用户属于哪些组
groups 部署
```

`useradd` 和 `adduser` 的区别：`adduser` 是交互式的（Debian 系），`useradd` 是底层的。

## 二、`umask`：默认权限

```bash
umask
# 0022
```

新建文件的权限 = `666 - umask` = `644`（`rw-r--r--`）
新建目录的权限 = `777 - umask` = `755`（`rwxr-xr-x`）

改：

```bash
umask 0007        # 同组可读写，其他人无权限
```

**用于「团队共享目录」**：

```bash
mkdir /var/www/共享
sudo chgrp www-data /var/www/共享
sudo chmod 2775 /var/www/共享        # 2 是 setgid
```

那个 `2` 是 **setgid** —— 目录下新建的文件/目录会继承目录的组，而不是创建者的主组。

## 三、特殊权限位

```bash
ls -l 文件
# -rwsr-xr-x    suid（s 在属主位）
# -rwxr-sr-x    sgid（s 在组位）
# -rwxr-xr-t    sticky（t 在其他人位）
```

| 位 | 数字 | 作用 |
|---|---|---|
| suid | 4000 | 执行时以文件属主的身份运行 |
| sgid | 2000 | 文件：以属组身份运行<br>目录：新建文件继承目录的组 |
| sticky | 1000 | 只有属主能删（用于 `/tmp`） |

`/tmp` 的权限是 `1777` —— 谁都能写，但删不了别人的文件。

```bash
ls -ld /tmp
# drwxrwxrwt   ← t 就是 sticky
```

## 四、`sudo` 细则

```bash
sudo visudo
```

```
# 允许 部署 用户只重启商店服务
部署 ALL=(root) NOPASSWD: /bin/systemctl restart 商店
部署 ALL=(root) NOPASSWD: /bin/systemctl status 商店

# 允许 www-data 组执行部署脚本
%www-data ALL=(root) NOPASSWD: /var/www/商店/部署.sh
```

**不给 `ALL`。** 只给需要的命令。

`visudo` 会检查语法，别直接编辑 `/etc/sudoers`。

## 五、一个实际场景：部署用户

```bash
sudo useradd -m -s /bin/bash 部署
sudo usermod -aG www-data 部署

# 只允许这几条
sudo visudo -f /etc/sudoers.d/部署
```

```
部署 ALL=(root) NOPASSWD: /bin/systemctl restart 商店
部署 ALL=(root) NOPASSWD: /bin/systemctl reload nginx
部署 ALL=(root) NOPASSWD: /usr/bin/ln -sfn /var/www/商店/releases/* /var/www/商店/current
```

部署脚本用这个用户跑 —— 即使密钥泄露，攻击者也只能重启服务，不能任意操作。

## 六、文件的属主和属组

```bash
sudo chown www-data:www-data 文件
sudo chown -R www-data:www-data 目录
sudo chgrp www-data 文件
```

**PHP/Python 的坑**：apache/nginx/gunicorn 跑在 `www-data`，但文件是你用普通用户创建的。

上传的文件属主是 `www-data`，你（普通用户）改不了 —— 要 `sudo`。

修法：

```bash
# 把开发用户加到 www-data 组
sudo usermod -aG www-data 开发

# 目录设 setgid，新建文件自动继承组
sudo chmod 2775 /var/www/商店/上传
sudo chgrp www-data /var/www/商店/上传
```

之后你新建的文件属组是 `www-data`，服务能读写；你也因为在这个组里，能读写。

## 七、ACL：更细的权限

```bash
# 装（有些系统默认没有）
sudo apt install acl

# 给单个用户读权限
sudo setfacl -m u:张三:r 文件

# 给单个用户读写
sudo setfacl -m u:张三:rw 文件

# 看
getfacl 文件
```

```
# file: 文件
# owner: www-data
# group: www-data
user::rw-
user:张三:rw-
group::r--
other::r--
```

**比「加组」更细** —— 不用为了一个权限建一个组。

## 八、几个坑

### 一、`sudo` 加的组不生效

```bash
sudo usermod -aG www-data 开发
groups          # 还是旧的
```

组的变更只在**新登录**时生效。

```bash
newgrp www-data      # 当前 shell 立即生效
# 或者重新登录
```

### 二、`chmod -R 777` 解决一切

```bash
sudo chmod -R 777 /var/www
```

能跑，但：

- 任何人能改代码
- 上传目录可写可执行 → 能传 webshell
- 审计日志里看不出谁改的

**应该搞清楚「谁需要什么权限」。**

### 三、`su` 和 `sudo -i` 的区别

```bash
su - 用户          # 要对方的密码
sudo -i            # 要自己的密码（自己在 sudo 组）
sudo -u 用户 命令   # 以对方身份执行一条命令
```

`su -` 会加载对方的环境变量，`su`（不带 `-`）不会。

### 四、`umask` 影响 `sudo`

```bash
umask 0022
sudo touch /tmp/文件      # 权限是 644
```

`sudo` 默认保留调用者的 `umask`。要改成 root 的：

```bash
sudo -i
umask                       # 0022（root 的默认）
```

## 九、一个检查清单

```
[ ] 服务用非 root 用户跑
[ ] 上传目录属主是服务用户
[ ] 代码目录对服务用户只读（不需要写）
[ ] .env 权限 600
[ ] SSH 私钥权限 600
[ ] sudo 只给需要的命令
[ ] /tmp 是 1777（有 sticky）
[ ] 没有 777 的目录
```

## 十、一个反思

最早我部署时所有东西都是 `root` 用户，`sudo` 全程。

后来改成「部署用户 + 有限的 sudo 权限」，理由是「万一 SSH 密钥泄露」。

代价是配置稍微麻烦（要 `sudoers.d` 文件），但**「最小权限」这件事本身就是安全的基础**。
""",
    标签=["Linux", "权限", "用户"],
)

加(
    "SSH 端口转发和跳板机",
    "linux-ssh",
    "2025-06-16",
    r"""
数据库不暴露公网，本地又要连。用 SSH 隧道。

## 一、`-L`：本地转发

```bash
ssh -L 3307:127.0.0.1:3306 用户@服务器
```

之后本地连 `127.0.0.1:3307`，就是服务器的 `127.0.0.1:3306`（MySQL）。

```
本地 3307  ──SSH隧道──▶  服务器  ──▶  127.0.0.1:3306
```

**用于**：

- 数据库不暴露公网，本地开发要连
- 内部管理界面（比如 Redis Commander）

```bash
# 后台跑（不占终端）
ssh -f -N -L 3307:127.0.0.1:3306 用户@服务器
```

- `-f`：后台
- `-N`：不执行远程命令（只做转发）

关闭：

```bash
pkill -f "ssh -f -N -L 3307"
```

## 二、`-R`：远程转发

```bash
ssh -R 8080:127.0.0.1:3000 用户@服务器
```

服务器上访问 `127.0.0.1:8080`，就是本地的 `3000`。

```
服务器 8080  ──SSH隧道──▶  本地  ──▶  127.0.0.1:3000
```

**用于**：

- 本地调试，让别人通过服务器访问
- 内网服务临时暴露

**注意**：默认只绑服务器的 `127.0.0.1`，别人访问不到。要绑 `0.0.0.0`：

```bash
ssh -R 0.0.0.0:8080:127.0.0.1:3000 用户@服务器
```

服务器端 `sshd_config` 要允许：

```
GatewayPorts yes
```

## 三、`-D`：动态转发（SOCKS 代理）

```bash
ssh -D 1080 用户@服务器
```

本地起一个 SOCKS5 代理（端口 1080），流量走服务器。

**用途**：让浏览器通过服务器访问网络（比如访问只在服务器网络里能到的地址）。

## 四、配置文件里写死

`~/.ssh/config`：

```
Host 商店数据库
    HostName 123.45.67.89
    User 开发
    LocalForward 3307 127.0.0.1:3306
    LocalForward 6379 127.0.0.1:6379
```

```bash
ssh 商店数据库
```

登录的同时把 MySQL（3307）和 Redis（6379）都转发到本地。

**`LocalForward 3307 127.0.0.1:3306`** 是 `-L 3307:127.0.0.1:3306` 的另一种写法。

## 五、跳板机

内网服务器不能直接连，要先连跳板机：

```
本地 ──▶ 跳板机（公网） ──▶ 内网服务器
```

### 一、手动两跳

```bash
ssh -J 用户@跳板机 用户@内网服务器
```

`-J` 是 `ProxyJump` 的简写。

### 二、配置文件

```
Host 跳板机
    HostName 1.2.3.4
    User 开发

Host 内网数据库
    HostName 192.168.1.10
    User 开发
    ProxyJump 跳板机
    LocalForward 3307 127.0.0.1:3306
```

```bash
ssh 内网数据库
```

一次搞定「跳两跳 + 端口转发」。

### 三、老的写法（ProxyCommand）

```
Host 内网服务器
    HostName 192.168.1.10
    ProxyCommand ssh -W %h:%p 跳板机
```

`-W` 把连接转发过去。`ProxyJump` 是它的新写法。

## 六、一个实际场景

数据库只在服务器的 `127.0.0.1` 监听：

```ini
# my.cnf
bind-address = 127.0.0.1
```

本地要连（用 DBeaver / Navicat 之类）：

```bash
ssh -f -N -L 3307:127.0.0.1:3306 开发@商店服务器
```

DBeaver 里连 `127.0.0.1:3307`，账号密码和服务器上一样。

**好处**：数据库完全不出公网，攻击面小很多。

## 七、几个坑

### 一、端口已被占用

```
bind: Address already in use
```

```bash
# 本地 3307 已被别的隧道占了
pkill -f "L 3307"
```

### 二、`-L` 的 `GatewayPorts`

```bash
ssh -L 3307:127.0.0.1:3306 ...
```

**只绑本地 `127.0.0.1`** —— 同一局域网的其他机器连不到。

要让同事也能用：

```bash
ssh -L 0.0.0.0:3307:127.0.0.1:3306 ...
```

（注意安全风险：等于把数据库暴露到你的局域网）

### 三、隧道断了不自动重连

```bash
while true; do
    ssh -N -L 3307:127.0.0.1:3306 开发@服务器
    echo "断了，3 秒后重连"
    sleep 3
done
```

或者用 `autossh`：

```bash
autossh -M 0 -N -L 3307:127.0.0.1:3306 开发@服务器
```

`-M 0` 关闭监控端口（用 SSH 自己的 keepalive）。

### 四、`ServerAliveInterval`

长时间空闲会断：

```
Write failed: Broken pipe
```

```
Host *
    ServerAliveInterval 60
    ServerAliveCountMax 3
```

## 八、一个检查清单

```
[ ] 数据库不监听 0.0.0.0
[ ] Redis 不监听 0.0.0.0
[ ] 防火墙只开放 22/80/443
[ ] 内网服务用 SSH 隧道访问
[ ] 隧道用 -f -N 后台跑
[ ] 有重连机制（autossh 或循环）
```

## 九、一个反思

最早我把 MySQL 的 3306 开放到公网，方便本地连。

上线一周日志里出现几万次暴力破解尝试 —— 才改成「只监听 127.0.0.1 + SSH 隧道」。

**「方便」和「暴露」是一回事。** 隧道多敲一条命令，能省掉很多风险。
""",
    标签=["SSH", "隧道", "安全"],
)

# ══════════════ React / Next.js（9 → 12）
加(
    "React 的 useMemo 和 useCallback：什么时候真有用",
    "react-next",
    "2024-12-12",
    r"""
给每个函数都套 `useCallback`，反而更慢。

## 一、`useMemo` 缓存计算结果

```jsx
// 每次渲染都重新过滤
const 筛选后 = 商品们.filter(项 => 项.价格 > 最低价)

// 只在依赖变化时才算
const 筛选后 = useMemo(
  () => 商品们.filter(项 => 项.价格 > 最低价),
  [商品们, 最低价],
)
```

`filter` 一万条要 5ms。每次渲染都算一遍，输入框每敲一下就卡。

## 二、`useCallback` 缓存函数

```jsx
// 每次渲染都是新函数
const 处理 = () => 提交(数据)

// 依赖不变时是同一个函数
const 处理 = useCallback(() => 提交(数据), [数据])
```

## 三、什么时候真有用

### 一、传给 `memo` 包裹的子组件

```jsx
const 子组件 = memo(function 子组件({ 值, onChange }) {
  return <input value={值} onChange={onChange} />
})

function 父() {
  const [值, 设值] = useState('')
  const [其他, 设其他] = useState(0)

  // 不加 useCallback：每次父渲染，onChange 是新函数
  // → 子组件被 memo 拦住也失效（props 变了）
  const onChange = useCallback(e => 设值(e.target.value), [])

  return (
    <>
      <子组件 值={值} onChange={onChange} />
      <button onClick={() => 设其他(其他 + 1)}>{其他}</button>
    </>
  )
}
```

**不加 `useCallback` 的话，`memo` 完全失效** —— 每次父组件渲染，`onChange` 都是新引用。

### 二、作为 `useEffect` 的依赖

```jsx
useEffect(() => {
  加载(参数)
}, [参数])      // 如果 加载 是外部函数，ESLint 会要求加进来
```

```jsx
const 加载 = useCallback((参数) => {
  接口.取(参数).then(设数据)
}, [])

useEffect(() => {
  加载(参数)
}, [参数, 加载])
```

### 三、真的昂贵的计算

```jsx
const 统计 = useMemo(() => {
  // 一万条数据做多次遍历
  const 按分类 = {}
  for (const 项 of 商品们) {
    按分类[项.分类] = (按分类[项.分类] || 0) + 1
  }
  return 按分类
}, [商品们])
```

## 四、什么时候没用

### 一、基本类型传子组件

```jsx
<子组件 值={值} />
```

`值` 是字符串/数字，每次渲染引用相同（不可变类型），`memo` 天然生效。

### 二、子组件没包 `memo`

```jsx
const 处理 = useCallback(() => {}, [])
```

子组件不用 `memo` 的话，父组件一渲染子组件就重渲染 —— `useCallback` 不起作用。

### 三、空依赖但用了外部变量

```jsx
const 处理 = useCallback(() => {
  提交(数据)      // 数据 变了，但这个函数还是旧的
}, [])            // 缺 数据
```

这是 bug —— 函数捕获了第一次渲染的 `数据`。

### 四、计算很便宜

```jsx
const 全名 = useMemo(() => 姓 + 名, [姓, 名])
```

字符串拼接比 `useMemo` 本身的开销还小。

## 五、一个实测

给列表加 `useMemo` 前后的渲染时间（1000 项）：

| | 首次 | 每次输入 |
|---|---|---|
| 无 useMemo | 42ms | 48ms |
| 有 useMemo | 42ms | 6ms |

差别只在「重复渲染」时。

但如果只有 10 项：

| | 首次 | 每次输入 |
|---|---|---|
| 无 useMemo | 2ms | 2.1ms |
| 有 useMemo | 2ms | 2.0ms |

**几乎没差别。** 数据量小的时候 `useMemo` 是纯开销。

## 六、React 19 的编译器

React 19 引入 React Compiler，**自动做这些优化**：

```jsx
// 你写普通的
const 筛选后 = 商品们.filter(项 => 项.价格 > 最低价)
const 处理 = () => 提交(数据)
```

编译器分析依赖，自动加等价于 `useMemo` / `useCallback` 的缓存。

**要开的话**：

```bash
npm i -D babel-plugin-react-compiler
```

```js
// babel 配置
plugins: [['babel-plugin-react-compiler', {}]]
```

这意味着「手动加 useMemo」的重要性会下降。但现在的项目大多还是 React 18。

## 七、一个判断流程

```
计算真的很贵（>1ms）？
  → useMemo

函数要传给 memo 的子组件？
  → useCallback

函数是 useEffect 的依赖？
  → useCallback

其它情况？
  → 先别加，等测出问题再说
```

## 八、几个坑

### 一、`useMemo` 的依赖写少了

```jsx
const 结果 = useMemo(() => 算(甲, 乙), [甲])      // 漏了 乙
```

`乙` 变了结果不更新 —— 显示旧数据。

ESLint 的 `exhaustive-deps` 能抓。

### 二、依赖里有对象

```jsx
const 结果 = useMemo(() => 算(配置), [配置])
```

`配置` 如果是每次渲染新建的对象（`{ a: 1 }`），依赖永远在变 → `useMemo` 永远重算。

用 `useMemo` 包住配置，或者把字段拆开。

### 三、`useMemo` 内部有副作用

```jsx
const 结果 = useMemo(() => {
  接口.上报('计算了')      // 副作用！
  return 算(数据)
}, [数据])
```

`useMemo` 可能被 React 丢弃重算（虽然少见），也可能在渲染阶段执行一次。副作用应该放 `useEffect`。

## 九、一个反思

最早我给所有函数都套 `useCallback` —— 「反正没坏处」。

实际上有坏处：每个 `useCallback` 都要存一个缓存、比较依赖数组。函数多的时候反而慢。

**只在「有明确受益方」时加** —— 传给 `memo` 子组件、或者作为 `useEffect` 依赖。其它情况先不加。
""",
    标签=["React", "性能", "useMemo"],
)

加(
    "Next.js 的图片和字体优化",
    "react-next",
    "2024-12-20",
    r"""
`<img>` 换成 `<Image>`，`next/font` 替掉外部字体链接。

## 一、`next/image`

```jsx
import Image from 'next/image'

<Image
  src="/上传/牛奶.jpg"
  alt="牛奶"
  width={240}
  height={180}
/>
```

`Image` 做了这些：

1. **自动转格式** —— 支持的话给 WebP / AVIF
2. **响应式尺寸** —— 按视口给合适的图
3. **懒加载** —— 默认 `loading="lazy"`
4. **防布局偏移** —— 必须写 `width` / `height`，自动算宽高比

## 二、尺寸的三种写法

### 一、固定尺寸

```jsx
<Image src="/图.jpg" width={240} height={180} alt="" />
```

### 二、填充容器

```jsx
<div style={{ position: 'relative', width: 240, height: 180 }}>
  <Image src="/图.jpg" fill style={{ objectFit: 'cover' }} alt="" />
</div>
```

`fill` 让图片铺满父容器 —— 父容器必须 `position: relative`。

### 三、响应式

```jsx
<Image
  src="/图.jpg"
  width={800}
  height={600}
  sizes="(max-width: 768px) 100vw, 50vw"
  alt=""
/>
```

`sizes` 告诉浏览器「在不同视口下图片占多宽」，浏览器据此选合适的图。

## 三、本地图片 vs 远程图片

```jsx
// 本地（放在 public/ 下）
<Image src="/上传/牛奶.jpg" width={240} height={180} alt="" />
```

远程要配白名单：

```js
// next.config.js
module.exports = {
  images: {
    remotePatterns: [
      { protocol: 'https', hostname: 'cdn.example.com' },
      { protocol: 'https', hostname: '*.我的图床.com' },
    ],
  },
}
```

不配会报：

```
Error: Invalid src prop (https://cdn.example.com/x.jpg) on `next/image`,
hostname "cdn.example.com" is not configured under images in your `next.config.js`
```

## 四、`next/font`

```jsx
// app/layout.jsx
import { Noto_Sans_SC } from 'next/font/google'

const 字体 = Noto_Sans_SC({
  subsets: ['latin'],
  weight: ['400', '700'],
  display: 'swap',
})

export default function 布局({ children }) {
  return <html lang="zh-CN" className={字体.className}>{children}</html>
}
```

`next/font` 做了这些：

1. **构建时下载字体** —— 不依赖运行时请求 Google
2. **自动生成 CSS** —— 不用写 `@font-face`
3. **`size-adjust`** —— 减少字体加载后的布局偏移（CLS）

**关键收益**：字体文件和你自己的 JS/CSS 一起托管，不受 Google Fonts 在国内被墙的影响。

## 五、中文的坑：字体文件太大

Noto Sans SC 的完整字体有 8MB 以上。全量加载太慢。

```jsx
// 只加载需要的字重
const 字体 = Noto_Sans_SC({ subsets: ['latin'], weight: ['400', '700'] })
```

但中文的 `subsets` 没有「按需」选项 —— `latin` 只包含拉丁字符 + 常用 CJK 的一部分。

**三个方案**：

### 一、用系统字体

```css
body {
  font-family: -apple-system, 'PingFang SC', 'Microsoft YaHei', sans-serif;
}
```

不下载任何字体，直接用系统的。**中文站最省事的方案。**

### 二、自托管子集字体

用 `fonttools` 按实际用到的字裁剪：

```bash
pip install fonttools brotli
pyftsubset 字体.ttf --text-file=所有字.txt --flavor=woff2 --output-file=子集.woff2
```

把项目里所有中文字收集起来（几千字），裁剪后的字体约 200-500KB。

### 三、用字体 CDN 的分片

有些 CDN 会把中文字体切成上百个小片，按需加载。要引外部服务。

## 六、一个实际的配置

```jsx
// app/layout.jsx
import { Inter } from 'next/font/google'
import './全局.css'

const 拉丁字体 = Inter({
  subsets: ['latin'],
  display: 'swap',
  variable: '--字体-拉丁',
})

export default function 布局({ children }) {
  return (
    <html lang="zh-CN" className={拉丁字体.variable}>
      <body>{children}</body>
    </html>
  )
}
```

```css
/* 全局.css */
:root {
  --字体-中文: -apple-system, 'PingFang SC', 'Microsoft YaHei', 'Noto Sans SC', sans-serif;
}

body {
  font-family: var(--字体-拉丁), var(--字体-中文);
}
```

拉丁字符用 Inter（体积小、好看），中文用系统字体（零下载）。

## 七、图片的完整优化链

```jsx
// app/商品/卡片.jsx
import Image from 'next/image'

export default function 商品卡({ 商品 }) {
  return (
    <div className="卡片">
      <div className="图框">
        <Image
          src={商品.图片}
          alt={商品.名字}
          fill
          sizes="(max-width: 640px) 100vw, (max-width: 1200px) 50vw, 320px"
          style={{ objectFit: 'cover' }}
          placeholder="blur"
          blurDataURL="data:image/svg+xml;base64,..."
        />
      </div>
      <h3>{商品.名字}</h3>
    </div>
  )
}
```

`placeholder="blur"` + `blurDataURL` 显示一个模糊占位图，加载完再换成清晰的。

## 八、几个坑

### 一、`Image` 不写 `width`/`height`

```
Error: Image with src "/图.jpg" is missing required "width" property.
```

必须写（或者用 `fill`）。这是故意的 —— 逼你给尺寸，防布局偏移。

### 二、`fill` 忘了 `position: relative`

图片跑到页面最上层，盖住所有东西。

父容器必须：

```css
.图框 { position: relative; }
```

### 三、开发环境一切正常，生产 404

`next/image` 生产环境通过 `/_next/image?url=...&w=...&q=...` 走优化服务。

如果 Nginx 把 `/_next/` 也代理到后端，图片就 404。

```nginx
location /_next/ {
    proxy_pass http://127.0.0.1:3000;
}
```

### 四、`unoptimized` 的取舍

```jsx
<Image src={动态图片地址} unoptimized width={240} height={180} alt="" />
```

`unoptimized` 跳过优化 —— 用于「图片来自用户上传的任意地址，无法预知」的情况。

代价是丢了响应式尺寸和格式转换。

## 九、一个反思

最早我觉得 `<img>` 就够，`next/image` 是「多余的抽象」。

直到做了 Lighthouse 检查：

| | `<img>` | `<Image>` |
|---|---|---|
| LCP | 3.2s | 1.4s |
| CLS | 0.18 | 0.02 |
| 首屏图片 | 4.5MB | 1.1MB |

CLS 从 0.18 降到 0.02，主要来自「写了 width/height」。

**大部分优化不在「用了什么组件」，在「有没有认真给尺寸」** —— `next/image` 只是逼你这么做。
""",
    标签=["Next.js", "图片", "字体"],
)

加(
    "React 的错误边界和加载状态",
    "react-next",
    "2025-01-08",
    r"""
一个子组件报错，整页白屏。

## 一、问题

```jsx
function 应用() {
  return (
    <div>
      <头 />
      <商品列表 />      {/* 这里抛错 */}
      <脚 />
    </div>
  )
}
```

`商品列表` 抛错 → React 19 之前整棵树卸载 → 白屏。

## 二、错误边界（Error Boundary）

React 只支持**类组件**做错误边界：

```jsx
import { Component } from 'react'

class 错误边界 extends Component {
  state = { 出错: null }

  static getDerivedStateFromError(错) {
    return { 出错: 错 }
  }

  componentDidCatch(错, 信息) {
    console.error('组件出错', 错, 信息.componentStack)
    // 上报
  }

  render() {
    if (this.state.出错) {
      return (
        <div className="错误框">
          <p>这块内容加载失败了</p>
          <button onClick={() => this.setState({ 出错: null })}>重试</button>
        </div>
      )
    }
    return this.props.children
  }
}
```

用：

```jsx
<div>
  <头 />
  <错误边界>
    <商品列表 />
  </错误边界>
  <脚 />
</div>
```

`商品列表` 报错只影响它自己 —— 头和脚还在。

## 三、Next.js 的 `error.jsx`

App Router 里每个路由段可以有 `error.jsx`：

```jsx
// app/商品/error.jsx
'use client'

export default function 出错({ error, reset }) {
  return (
    <div>
      <h2>商品加载失败</h2>
      <p>{error.message}</p>
      <button onClick={reset}>重试</button>
    </div>
  )
}
```

必须是客户端组件（`'use client'`），因为要接 `reset` 回调。

`reset()` 会重新渲染那个路由段 —— 相当于重试。

## 四、`global-error.jsx`

根布局报错时用：

```jsx
// app/global-error.jsx
'use client'

export default function 全局出错({ error, reset }) {
  return (
    <html>
      <body>
        <h1>出了点问题</h1>
        <button onClick={reset}>重试</button>
      </body>
    </html>
  )
}
```

它要自己包含 `<html>` 和 `<body>` —— 因为根布局已经挂了。

## 五、加载状态

### 一、`loading.jsx`

```jsx
// app/商品/loading.jsx
export default function 加载中() {
  return (
    <div className="骨架">
      {Array.from({ length: 6 }).map((_, i) => <div key={i} className="骨架卡" />)}
    </div>
  )
}
```

`app/商品/page.jsx` 在加载数据时自动显示它。

### 二、`Suspense`

```jsx
import { Suspense } from 'react'

export default function 页面() {
  return (
    <div>
      <头 />
      <Suspense fallback={<骨架 />}>
        <商品列表 />      {/* 异步组件 */}
      </Suspense>
      <脚 />
    </div>
  )
}
```

**关键区别**：`Suspense` 的 `fallback` 只在「那一部分准备好之前」显示，其他部分已经渲染出来了。

## 六、一个实际的组合

```jsx
// app/商品/page.jsx
import { Suspense } from 'react'
import { 错误边界 } from '@/组件'

export default function 商品页() {
  return (
    <div>
      <面包屑 />
      <错误边界>
        <Suspense fallback={<骨架 />}>
          <商品列表 />
        </Suspense>
      </错误边界>
      <推荐 />
    </div>
  )
}
```

三层保护：

- `错误边界`：列表报错不影响其他部分
- `Suspense`：加载时显示骨架
- 外面的 `面包屑`、`推荐` 立刻渲染

## 七、错误边界抓不到什么

```jsx
function 组件() {
  return (
    <button onClick={() => {
      throw new Error('事件里的错误')
    }}>
      点我
    </button>
  )
}
```

**事件处理里的错误，错误边界抓不到。**

```jsx
// 要自己 try/catch
const 处理 = () => {
  try {
    可能出错的操作()
  } catch (错) {
    设错误(错)
    上报(错)
  }
}
```

也抓不到：

- 异步代码（`setTimeout`、`Promise`）
- 服务端渲染的错误（要用 `error.jsx`）
- 错误边界自身的错误

## 八、异步数据的错误

```jsx
function 商品列表() {
  const [数据, 设数据] = useState(null)
  const [错误, 设错误] = useState(null)

  useEffect(() => {
    fetch('/接口/商品/')
      .then(r => r.json())
      .then(设数据)
      .catch(设错误)      // 异步错误自己接
  }, [])

  if (错误) return <错误提示 错={错误} />
  if (!数据) return <骨架 />
  return <列表 数据们={数据} />
}
```

**`useEffect` 里的错误不会被错误边界捕获** —— 必须自己处理。

## 九、几个坑

### 一、错误边界包太外层

```jsx
<错误边界>
  <整个应用 />
</错误边界>
```

一错就整页变成「出错了」，等于没有边界。

**要包在「可能出错的最小单元」外面** —— 一个列表、一个侧栏、一个图表。

### 二、`reset` 之后又立刻报错

```jsx
<button onClick={reset}>重试</button>
```

如果「出错的原因」还在（比如接口一直 500），`reset` 后会立刻再报错 —— 用户看到错误框闪一下又回来。

**要区分「临时错误」和「持久错误」** —— 持久错误应该提示「稍后再试」而不是给重试按钮。

### 三、Next 的 `error.jsx` 只在客户端抓

服务端渲染时的错误要用 `global-error.jsx` 或者检查日志。

### 四、开发时 React 会把错误抛出来

开发模式下，即使有错误边界，React 也会在控制台抛出原始错误（方便调试）。

生产模式才「优雅降级」。

## 十、一个反思

最早我只在根节点包了一个错误边界 —— 觉得「有个兜底就行」。

结果一次 `商品列表` 的某个字段是 `undefined`，整个页面白屏，用户连导航都没有。

改成「列表外面包一层」之后，列表挂了其他部分都能用。**错误边界的价值在「缩小影响范围」，不是「有就行」。**
""",
    标签=["React", "错误处理", "Suspense"],
)

输出 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_清单_33a.json")
with open(输出, "w", encoding="utf-8") as f:
    json.dump(清单, f, ensure_ascii=False, indent=2)

print(f"生成 {输出}  共 {len(清单)} 篇")
总 = 0
for 项 in 清单:
    字 = len(re.sub(r"\s", "", 项["正文"]))
    总 += 字
    print(f"  {项['日期']}  {项['分类']:12} {字:5}字  {项['标题']}")
print(f"\n共 {总} 字")
