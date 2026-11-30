# -*- coding: utf-8 -*-
"""给「用户等级」页截图，并量出备注表单里各元素的真实几何位置。

为什么要量：只截一张图看不出「挤」到什么程度，
把输入框、按钮的宽高和 top 打出来，才能判断是排成一行还是糊成一团。
"""
import base64
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from 截图 import 浏览器, 找空闲端口, 等端口, 调试器  # noqa: E402

import 配置 as 本机配置  # noqa: E402

基址 = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8099"


def 主函数():
    端口 = 找空闲端口()
    目录 = os.path.join(os.environ["TEMP"], "edge-等级-%d" % 端口)
    if os.path.isdir(目录):
        shutil.rmtree(目录, ignore_errors=True)

    进程 = subprocess.Popen(
        [
            浏览器, "--headless=new", "--disable-gpu", "--hide-scrollbars",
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
            % (json.dumps(本机配置.管理员["用户名"]), json.dumps(本机配置.管理员["密码"]))
        )
        time.sleep(4)

        调.命令("Page.navigate", {"url": 基址 + "/写/用户/"})
        time.sleep(4)

        几何 = 调.求值(
            "(function(){"
            "var 表=document.querySelector('.备注行');"
            "if(!表) return {没找到:'没有 .备注行'};"
            "var 框=表.querySelector('.输入');"
            "var 钮=表.querySelector('button');"
            "function 量(e){ if(!e) return null; var b=e.getBoundingClientRect();"
            " return {上:Math.round(b.top), 左:Math.round(b.left),"
            "  宽:Math.round(b.width), 高:Math.round(b.height)}; }"
            "return {表单:量(表), 输入框:量(框), 按钮:量(钮),"
            " 同一行: 框&&钮?Math.abs(框.getBoundingClientRect().top - 钮.getBoundingClientRect().top)<3:null,"
            " 按钮在右边: 框&&钮?钮.getBoundingClientRect().left > 框.getBoundingClientRect().right-2:null,"
            " 输入框宽度: 框?Math.round(框.getBoundingClientRect().width):0};})()"
        )
        print("=== 备注表单几何 ===")
        print(json.dumps(几何, ensure_ascii=False, indent=1))

        回 = 调.命令("Page.captureScreenshot",
                     {"format": "png", "captureBeyondViewport": False, "fromSurface": True})
        输出 = os.path.join(r"F:\wwwroot\zisheng", "_验_用户等级.png")
        with open(输出, "wb") as 文:
            文.write(base64.b64decode(回["result"]["data"]))
        print("\n截图:", 输出)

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
