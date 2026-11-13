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

# 走 frp 隧道，Host 由云服务器转发
ALLOWED_HOSTS = ["*"]

CSRF_TRUSTED_ORIGINS = [
    "https://zishumengxia.xyz",
    "https://www.zishumengxia.xyz",
    "https://47.107.31.94",
    "http://47.107.31.94",
    "http://127.0.0.1",
    "http://localhost",
    "http://127.0.0.1:8090",
    "http://localhost:8090",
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

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# 登录相关：后台在 /后台/，登录页在 /登录/
# 注意：admin 自己会在 /后台/login/ 处理未登录，
# 这里配的 LOGIN_URL 是给「要登录的普通视图」用的。
LOGIN_URL = "/登录/"
LOGIN_REDIRECT_URL = "/后台/"
LOGOUT_REDIRECT_URL = "/"

# 上传限制：省得一张 40MB 的原图把磁盘塞满
DATA_UPLOAD_MAX_MEMORY_SIZE = 20 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 20 * 1024 * 1024

MESSAGE_STORAGE = "django.contrib.messages.storage.cookie.CookieStorage"

# 会话有效期：半个月不用就重新登录
SESSION_COOKIE_AGE = 60 * 60 * 24 * 15
SESSION_SAVE_EVERY_REQUEST = True

# 站内搜索用 LIKE，不需要全文索引
