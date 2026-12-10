# -*- coding: utf-8 -*-
"""让测试跑在 SQLite 内存库上，不碰线上的 MySQL。

为什么要这个：博客库的用户只有「读写 博客 这一张库」的权限，
建不了 test_博客，`manage.py test` 直接用 settings 里的 MySQL 会报 1044。
测试用内存库最干净 —— 跑完就没了，也绝不会碰到真数据。

用法（测试类的 数据库 属性指向这里）：
    class 某测试(TestCase):
        databases = ...
Django 没有「单个测试类换引擎」的开关，真正换引擎要改 settings，
所以这里走 Django 官方的 settings 覆盖方式，见 测试配置.py。
"""
from 站点.settings import *  # noqa: F401,F403  测试用：继承线上全部配置

# 只把数据库换掉，其余（模板、静态、缓存、中间件）保持和线上一致
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    }
}