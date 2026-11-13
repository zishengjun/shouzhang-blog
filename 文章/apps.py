# -*- coding: utf-8 -*-
from django.apps import AppConfig


class 文章配置(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "文章"
    verbose_name = "博客内容"
