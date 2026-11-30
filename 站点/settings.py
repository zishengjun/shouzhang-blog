# -*- coding: utf-8 -*-
"""Django 设置。框架关键字保持英文（Django 只认这些名字），
业务常量全部放 配置.py，因为 Django 只接受全大写属性名，
中文常量放进这里会被 isupper() 判掉，一访问就 AttributeError。"""
import os
import sys
from pathlib import Path

基础目录 = Path(__file__).resolve().parent.parent
项目根 = 基础目录

if str(项目根) not in sys.path:
    系统路径 = sys.path
    系统路径.insert(0, str(项目根))

import 配置 as 本机配置

SECRET_KEY = 本机配置.密钥
DEBUG = os.environ.get("博客调试", "0") == "1"

# 允许访问的 Host。默认只认本机 —— 别人拿自己的域名访问不会被 400 挡掉。
# 站点域名从 配置.py 读（安装时填的那个）；服务器 IP、备用域名这类
# 额外入口写进 配置.py 的 另外允许的主机。
# 为什么不写 "*"：任意 Host 都接受的话，缓存投毒 / 钓鱼链接这类事更容易做。
_站点域名 = (getattr(本机配置, "站点域名", "") or "").strip().strip("/")
ALLOWED_HOSTS = ["127.0.0.1", "localhost"]
if _站点域名 and _站点域名 != "example.com":
    ALLOWED_HOSTS += [_站点域名]
    if not _站点域名.startswith("www."):
        ALLOWED_HOSTS.append("www." + _站点域名)
ALLOWED_HOSTS += [主机 for 主机 in (getattr(本机配置, "另外允许的主机", []) or []) if 主机]
# 空间里「服务」类应用（要跑后端进程那种）对外访问的入口。
# 从前这里在代码里写死过作者的服务器 IP —— 那是私人信息，开源版不该带出去。
# 现在从 配置.py 的 站点公网入口 读；留空 = 这类应用不生成公网地址。
站点公网入口 = (getattr(本机配置, "站点公网入口", "") or "").rstrip("/")


# 每个允许的 Host 都把 http / https 两种来源都登记上：
# 局域网和 IP 直连一般是 http，挂了证书才是 https，少一个 POST 就会被 CSRF 挡掉。
CSRF_TRUSTED_ORIGINS = [
    协议 + "://" + 主机 for 主机 in ALLOWED_HOSTS for 协议 in ("https", "http")
] + [
    "http://127.0.0.1:8090",
    "http://localhost:8090",
    "http://127.0.0.1:8000",
]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
    "文章",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    # 放在最后（最外层）：响应出来以后才轮到它压。见 站点/压缩.py 的说明
    "站点.压缩.压缩中间件",
]

ROOT_URLCONF = "站点.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [基础目录 / "模板"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "站点.上下文.站点信息",
                "站点.上下文.后台角标",
            ],
        },
    },
]

WSGI_APPLICATION = "站点.wsgi.application"

数据库 = 本机配置.数据库
DATABASES = {
    "default": {
        "ENGINE": 数据库["引擎"],
        "NAME": 数据库["名字"],
        "USER": 数据库["用户"],
        "PASSWORD": 数据库["密码"],
        "HOST": 数据库["主机"],
        "PORT": 数据库["端口"],
        "OPTIONS": {
            "charset": "utf8mb4",
            # 让 Django 和自己都说 UTF-8，中文标题/正文才不会乱码
            "init_command": "SET sql_mode='STRICT_TRANS_TABLES'",
        },
    }
}

# SQLite 不认 MySQL 那一套 OPTIONS（charset / init_command），
# 会直接报 TypeError: Connection() got an unexpected keyword argument 'charset'。
# 2026-11-30 开源：一键安装允许选 SQLite，所以这里按引擎把它摘掉。
if DATABASES["default"]["ENGINE"].endswith("sqlite3"):
    DATABASES["default"].pop("OPTIONS", None)

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "zh-hans"
TIME_ZONE = "Asia/Shanghai"
USE_I18N = True
USE_TZ = False

STATIC_URL = "静态/"
STATIC_ROOT = 基础目录 / "收集的静态"
STATICFILES_DIRS = [基础目录 / "静态"]

MEDIA_URL = "上传/"
MEDIA_ROOT = 基础目录 / "上传"

# 服务类空间应用（要跑后端进程的）放哪：配置里没写就用项目旁边的 空间应用/
空间应用目录 = str(getattr(本机配置, "空间应用目录", "") or (基础目录 / "空间应用"))
# 你那套进程守护脚本的目录。留空 = 服务类部署不可用
站点体系目录 = str(getattr(本机配置, "站点体系目录", "") or "")
# 服务类部署要用的脚本名（都在 站点体系目录 里）。留空 = 这一档不可用
部署脚本名 = str(getattr(本机配置, "部署脚本名", "") or "")
启动脚本名 = str(getattr(本机配置, "启动脚本名", "") or "")
删除脚本名 = str(getattr(本机配置, "删除脚本名", "") or "")

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# 自定义鼠标用的 .cur 是「Windows 光标文件」，Python 的 mimetypes 不认识它，
# 开发服务器会按 application/octet-stream 发，有的浏览器就不肯当光标解码了。
# 注册成 image/x-icon：这是 .cur 实际使用的 MIME（和 .ico 同一族），Chrome / Edge / Firefox 都认。
# 线上走 nginx 的话，那边也要有对应配置（见交接说明「部署」一节）。
import mimetypes as _mimetypes  # noqa: E402

_mimetypes.add_type("image/x-icon", ".cur")

# 登录相关：写作后台在 /写/，admin 在 /后台/，两者并存
# 注意：admin 自己会在 /后台/login/ 处理未登录，
# 这里配的 LOGIN_URL 是给「要登录的普通视图」用的。
# 为什么重定向到 /写/ 而不是 /后台/：前台那个登录页写明是「进后台写文章」，
# 用户真正要进的是自写的写作后台，不是 Django admin。
LOGIN_URL = "/登录/"
LOGIN_REDIRECT_URL = "/写/"
LOGOUT_REDIRECT_URL = "/"

# 上传限制：省得一张 40MB 的原图把磁盘塞满
DATA_UPLOAD_MAX_MEMORY_SIZE = 20 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 20 * 1024 * 1024

MESSAGE_STORAGE = "django.contrib.messages.storage.cookie.CookieStorage"

# 缓存：登录/注册/留言的限流计数放在这里。
# 用进程内内存缓存就够（两个实例各自计数，个人站不会因为「分实例算」而被绕过 ——
# 攻击者面对的是每个实例各自的 8 次上限，不是 16 次）。
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "博客限流",
        "TIMEOUT": 3600,
    }
}

# 会话有效期：半个月不用就重新登录
SESSION_COOKIE_AGE = 60 * 60 * 24 * 15
SESSION_SAVE_EVERY_REQUEST = True

# ---------------------------------------------------------------- 安全相关
# 默认都在。单独拎出来是因为「本地用 http、线上用 https」得分开对待。

# 会话 cookie 别让 JS 读到（挡 XSS 偷 cookie）
SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_HTTPONLY = False   # 前端要读 csrftoken 才能放进请求头，这个必须 False

# SameSite=Lax：跨站 POST 不带 cookie，等于多一层 CSRF 防线
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"

# Secure 只在「本次请求确实走 https」时才要求。
# 写死 True 会让本地 http://127.0.0.1:8090 登录不了（浏览器不会存这种 cookie）；
# 写死 False 又会让线上的 cookie 能被明文链路偷走。
# 用环境变量控制：线上启动脚本里设 博客走HTTPS=1。
_走HTTPS = os.environ.get("博客走HTTPS", "0") == "1"
SESSION_COOKIE_SECURE = _走HTTPS
CSRF_COOKIE_SECURE = _走HTTPS

# 反代过来的 https 要认得出来（nginx / frp 给 X-Forwarded-Proto 时）
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
# 只允许本站被 iframe 同源嵌入，别处嵌不了（点劫持）。
# 原来是 DENY —— 连自己嵌自己都禁掉了。网站空间要把小应用装进 iframe
# （贪吃蛇、照片墙……），DENY 会让每个应用都显示成一张「禁止」图标。
# SAMEORIGIN 保留「别家网站嵌不了」这个防护，只放行同源。
X_FRAME_OPTIONS = "SAMEORIGIN"

# 别让浏览器猜内容类型（挡住「把 .png 当 HTML 执行」那一类）
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"

# MIME / 上传：限制单个请求最多多大，避免一个畸形请求把内存吃光
DATA_UPLOAD_MAX_NUMBER_FIELDS = 1000

# 站内搜索用 LIKE，不需要全文索引

# 部署在子路径下时（/zisheng/），必须让 Django 自己知道前缀。
# 为什么：nginx 把 /zisheng 剥掉再转给我们，Django 默认以为自己在根上，
# 于是 {% url %}、static()、302 的 Location 全生成 /写/ 这种绝对路径，
# 浏览器一跟就跳出前缀，样式和后台直接 404。（实测踩过）
# 有两种来源，哪个有就用哪个：
#   1. site-run.py 会设环境变量 SCRIPT_NAME（--prefix /zisheng）
#   2. 万一是别的反向代理，用 SITE_PREFIX 显式指定
_脚本前缀 = (os.environ.get("SITE_PREFIX") or os.environ.get("SCRIPT_NAME") or "").rstrip("/")
if _脚本前缀 and _脚本前缀.startswith("/"):
    FORCE_SCRIPT_NAME = _脚本前缀
    STATIC_URL = _脚本前缀 + "/静态/"
    MEDIA_URL = _脚本前缀 + "/上传/"

# 被反代时的可信来源：CSRF 校验要认得出外部域名
USE_X_FORWARDED_HOST = True

