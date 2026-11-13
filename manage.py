#!/usr/bin/env python
# -*- coding: utf-8 -*-
import os
import sys


def 主函数():
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "站点.settings")
    try:
        from django.core.management import execute_from_command_line
    except ImportError as 异常:
        raise ImportError(
            "Django 没装。这一行能帮你装上：\n"
            "    python -m pip install django"
        ) from 异常
    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    主函数()
