from .settings import *

# 专项测试使用内存 SQLite，避免依赖线上 MySQL 创建 test_博客 权限。
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
        "OPTIONS": {"timeout": 20},
    }
}
