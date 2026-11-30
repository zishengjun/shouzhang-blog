# -*- coding: utf-8 -*-
"""抓线上后台侧栏的 HTML 片段，确认实例用的是不是最新模板。

跑法：
    python 抓侧栏.py http://127.0.0.1:8094
"""
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from 截图 import 浏览器, 找空闲端口, 等端口, 调试器  # noqa: E402

import 配置 as 本机配置
用户名 = 本机配置.管理员["用户名"]
密码 = 本机配置.管理员["密码"]

基址 = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8094"


def 主函数():
    端口 = 找空闲端口()
    目录 = os.path.join(os.environ["TEMP"], "edge-抓侧栏-%d" % 端口)
    if os.path.isdir(目录):
        shutil.rmtree(目录, ignore_errors=True)

    进程 = subprocess.Popen(
        [
            浏览器, "--headless=new", "--disable-gpu",
            "--user-data-dir=" + 目录, "--remote-debugging-port=%d" % 端口,
            "--no-first-run", "--window-size=1920,1080",
            基址 + "/写/登录/",
        ],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    try:
        if not 等端口(端口):
            print("浏览器没起来")
            return 1
        time.sleep(4)
        with urllib.request.urlopen("http://127.0.0.1:%d/json" % 端口, timeout=10) as 回应:
            页们 = json.loads(回应.read().decode("utf-8"))
        候 = [x for x in 页们 if x.get("type") == "page" and not (x.get("url") or "").startswith("edge://")]
        调 = 调试器(候[0]["webSocketDebuggerUrl"])
        调.命令("Emulation.setDeviceMetricsOverride",
                 {"width": 1920, "height": 1080, "deviceScaleFactor": 1, "mobile": False})

        调.求值(
            "(function(){document.querySelector('input[name=username]').value=%s;"
            "document.querySelector('input[name=password]').value=%s;"
            "document.querySelector('form').submit();return 1;})()"
            % (json.dumps(用户名), json.dumps(密码))
        )
        time.sleep(4)
        调.求值("location.href = %s" % json.dumps(基址 + "/写/"))
        time.sleep(3.5)

        信息 = 调.求值(
            "(function(){var 导=document.querySelector('.后导航');"
            "return {链接: location.href, 有后导航: !!导,"
            " 组数: document.querySelectorAll('.后导航 .导航组').length,"
            " 有data组: document.querySelectorAll('[data-组]').length,"
            " 标标签名: (document.querySelector('.后导航标')||{}).tagName || '(无)',"
            " 项们: document.querySelectorAll('.导航项们').length,"
            " HTML: 导 ? 导.outerHTML.slice(0, 700) : '(没有 .后导航)'};})()"
        )
        print(json.dumps(信息, ensure_ascii=False, indent=1))
        调.关()
        return 0
    finally:
        try:
            进程.kill()
        except Exception:
            pass
        time.sleep(0.4)
        shutil.rmtree(目录, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(主函数())
