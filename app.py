# -*- coding: utf-8 -*-
"""WSGI 入口。

文件名和模块名必须是纯英文：start-all.ps1 用系统编码读 _site.json，
中文会变成乱码路径，然后报「entry not found」。
真正的应用在 站点/ 里，这里只是一层薄壳。
"""
from 站点.wsgi import application

app = application
