# -*- coding: utf-8 -*-
"""本机开发用：直接跑 Django 自带服务器（不走 site-run.py）。

用法（在 F:\\wwwroot\\zisheng 里）：
    python 开发启动.py

然后浏览器打开 http://127.0.0.1:8090/
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "站点.settings")
os.environ["博客调试"] = "1"

from django.core.management import execute_from_command_line

if __name__ == "__main__":
    print("=" * 62)
    print("  博客开发服务器")
    print("  首页      http://127.0.0.1:8090/")
    print("  写作后台  http://127.0.0.1:8090/后台/")
    print("=" * 62)
    execute_from_command_line(["manage.py", "runserver", "127.0.0.1:8090", "--noreload"])
