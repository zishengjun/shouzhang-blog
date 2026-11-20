# -*- coding: utf-8 -*-
"""本机开发用：直接跑 Django 自带服务器（不走 site-run.py）。

用法（在 F:\\wwwroot\\zisheng 里）：
    & 'C:\\Users\\zisheng\\AppData\\Local\\Programs\\Python\\Python315\\python.exe' 开发启动.py
    （裸 python 是 3.8.6，没装 Django，会 ModuleNotFoundError）

⚠️ 默认端口 8090 和线上 /zisheng 实例**冲突**：
   · 要么先停线上（重启本站.py 之后再起）
   · 要么加 --port 换一个：开发启动.py --port 8099
默认用 8099，避免和线上一头撞死。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "站点.settings")
os.environ["博客调试"] = "1"

from django.core.management import execute_from_command_line

if __name__ == "__main__":
    # 端口：命令行给了就用（--port 8099），否则 8099
    # 为什么默认不是 8090：8090 是线上 /zisheng 实例，本地调试会把它顶掉
    端口 = "8099"
    if "--port" in sys.argv:
        端口 = sys.argv[sys.argv.index("--port") + 1]
    elif len(sys.argv) > 1 and sys.argv[1].isdigit():
        端口 = sys.argv[1]

    print("=" * 62)
    print("  博客开发服务器（本地调试，不影响线上）")
    print("  首页      http://127.0.0.1:%s/" % 端口)
    print("  写作后台  http://127.0.0.1:%s/写/" % 端口)
    print("  Django admin  http://127.0.0.1:%s/后台/" % 端口)
    print("  （注意：本站有两个入口，本地只有根路径，没有 /zisheng 前缀）")
    print("=" * 62)
    execute_from_command_line(
        ["manage.py", "runserver", "127.0.0.1:" + 端口, "--noreload"])
