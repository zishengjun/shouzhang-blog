# 手账小博客

> 一个用 Django 写的开源个人笔记本：文章、动态、安利、歌单、视频索引、留言板、照片墙，再加一间「空间」。

一个用 Django 写的个人笔记本：文章、动态、安利、歌单、视频索引、留言板、照片墙，
再加一间「空间」—— 把上面这些装进一个牛皮纸档案袋里当小应用用。

设计上是一套「纸」的语言：手帐页、拍立得、索引贴、回形针、纸带日志机。
没有前端构建也能跑；需要交互的地方用原生 JS，复杂交互可以挂 React 岛。

---

## 一键安装

### Windows

```bat
安装.bat
```

### Ubuntu / Debian / 任何 Linux

```bash
bash 安装.sh
# MySQL 驱动编译不过的话，先装这几样再重跑：
# sudo apt install -y python3-dev default-libmysqlclient-dev build-essential pkg-config
```

两个脚本做的事一样：建 `.venv` → 装 `requirements.txt` → 交给 `安装.py` 问你几件事。

### 安装.py 会问你什么

```
站长用户名 / 密码 / 邮箱      ← 装完用这个登后台，等于是超级用户
站点名
数据库类型                    ← mysql（默认）或 sqlite（图省事就用它）
数据库名 / 用户 / 密码 / 主机 / 端口
```

然后它依次做：写 `配置.py`（含随机 SECRET_KEY）→ 建库 → `migrate` → 建站长账号。

也可以全用参数跑（适合自动化）：

```bash
python 安装.py --站长=admin --密码='换成强密码' --邮箱=a@b.c \
               --站点名=我的站 --域名=example.com \
               --库引擎=mysql --库名=blog --库用户=blog --库密码='...' \
               --库主机=127.0.0.1 --库端口=3306
```

先看看它会做什么、什么都不改：

```bash
python 安装.py --检查
```

### 装完

```bash
python app.py                       # 或 python manage.py runserver 0.0.0.0:8000
```

- 前台：`http://127.0.0.1:8000/`
- 后台：`http://127.0.0.1:8000/写/`

**装完是空库**：没有示例文章、没有别人的数据、没有图片。
站点名、头像、封面、关于页这些都在后台「网站设置」里改。

---

## 仓库里没有任何人的密码

这个仓库只有代码：**没有**数据库密码、没有 SECRET_KEY、没有管理员密码，
也没有任何人的文章、留言和图片。你部署时 `安装.py` 会在**你自己的机器上**生成一份 `配置.py`。

如果你 fork 之后要提交到自己的仓库，别把这两样推上去（`.gitignore` 里已经默认挡住了）：

- `配置.py` —— 里面有你的数据库密码、SECRET_KEY、管理员账号
- `上传/` —— 你站上的图片，包括别人在你站上发的东西

推上去就很难收回了：密钥得重新生成、数据库密码得改。真要用 `git add -f` 强行加，
先想一下这个仓库是不是要公开。

## 目录

```
app.py  manage.py          启动
配置.py                    你的配置（不进库；由 安装.py 生成）
站点/                      Django 设置与路由
文章/                      模型、视图、后台视图（站点逻辑都在这）
模板/                      HTML
静态/                      CSS / JS / 图片（含 静态/应用/ 下的 React 岛产物）
上传/                      用户上传的图片（不进库）
前端/                      React 岛的源码（esbuild 构建）
安装.py 安装.bat 安装.sh    一键安装
压缩样式.py                把 CSS 压一份 min 版（省一半 gzip）
截图对比.py                改版时逐页截图对比，防止版式被改坏
重启本站.py                生产环境重启（本机两实例）
```

## React 岛（可选）

站点主体是服务端直出，不需要前端构建。只有想用 React 写某一块交互时才需要：

```bash
cd 前端 && pnpm install      # 或者 npm install
node 构建.mjs                # 产物进 静态/应用/
node 构建.mjs --watch        # 开发时用
```

模板里挂载：

```django
<div data-岛="岛示例" data-数据="岛示例数据"></div>
{{ 岛示例数据|json_script:"岛示例数据" }}
<script type="module" src="{% 版本 '应用/启动.js' %}"></script>
```

没有挂载点的页面一个字节都不会下载。

## 常见问题

**`mysqlclient` 装不上**：Linux 上先装上面那几样系统包；Windows 上报 `Microsoft Visual C++ 14.0 required`，
装一下 VS Build Tools，或者干脆用 `--库引擎=sqlite`。

**后台进不去**：`python 安装.py --站长=你的名 --密码=新密码 --邮箱=a@b.c --覆盖` 重设，
或者 `python manage.py createsuperuser`。

**样式改了不生效**：站点静态文件带长缓存，模板里用 `{% 版本 %}` 按文件修改时间自动加版本号；
如果用了压缩副本（`压缩样式.py`），改完 CSS 记得再跑一次。

## 许可

MIT，见 `LICENSE`。

## 实测记录（2026-11-30）

- **Windows + SQLite**：在干净副本里跑 `安装.py` → 45 个迁移全部 OK → 建好站长账号 →
  `manage.py runserver` 首页返回 200（19.9 KB）→ 库里只有 1 个站长账号、0 篇文章、0 个分类（确认是空库）。
- **Windows + MySQL**：未在干净环境验证（本机已装驱动，不代表别人机器上的情况；
  `mysqlclient` 在 Windows 上通常需要先装 Microsoft C++ Build Tools）。
- **Ubuntu**：未验证。本机没有可用的 WSL 发行版，无法实跑 `安装.sh`。
  脚本里已经把需要的 apt 包写在报错提示里：`python3-dev default-libmysqlclient-dev build-essential pkg-config`。

## 实测记录补测（Ubuntu 26.04 / WSL2 / Python 3.14）

在 WSL 的 Ubuntu 26.04 里从零跑了一遍，用的就是 README 里写的命令：

```
apt-get install -y python3 python3-venv python3-dev \
                   default-libmysqlclient-dev build-essential pkg-config
python3 -m venv .venv && ./.venv/bin/pip install -r requirements.txt   # mysqlclient 编译通过
./.venv/bin/python 安装.py --库引擎=sqlite ...                          # 45 个迁移全部 OK
./.venv/bin/python 自测安装.py --起站                                   # 10/10 通过
```

结果：`自测安装.py --起站` **10/10 通过**，首页 HTTP 200（19938 字节），空库。
`mysqlclient` 在 Linux 上编译成功（用的是系统自带的 MySQL 8.4 开发包）。

仍然没验的：**真的连一个 MySQL 服务器**（没有可用实例，只验到驱动能装能导入）。
