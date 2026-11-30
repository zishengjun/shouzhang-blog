# -*- coding: utf-8 -*-
"""实测：索引贴变多时会怎么排。

为什么要测这个：
    用户问「分类满了怎么办」。现在片单 8 个、顶级分类 6 个，
    还看不出问题；但贴纸是 flex-wrap 的，一旦多到换行，
    第二行会贴到内容上还是继续往下撑？手机上能不能滑？
    这些光看代码判断不准，直接往页面里塞几十张贴纸看实际效果。

做法：不碰数据库，用 JS 克隆 DOM 里的索引贴，模拟「分类很多」的情况。
"""
import base64
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from urllib.parse import quote

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from 截图 import 浏览器, 找空闲端口, 等端口, 调试器  # noqa: E402

import 配置 as 本机配置  # noqa: E402

基址 = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8094"


def 主函数():
    端口 = 找空闲端口()
    目录 = os.path.join(os.environ["TEMP"], "edge-索引满-%d" % 端口)
    if os.path.isdir(目录):
        shutil.rmtree(目录, ignore_errors=True)

    进程 = subprocess.Popen(
        [
            浏览器, "--headless=new", "--disable-gpu", "--hide-scrollbars",
            "--user-data-dir=" + 目录, "--remote-debugging-port=%d" % 端口,
            "--no-first-run", "--window-size=1600,1000",
            基址 + quote("/写/登录/"),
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
                 {"width": 1600, "height": 1000, "deviceScaleFactor": 1, "mobile": False})
        调.求值(
            "(function(){document.querySelector('input[name=username]').value=%s;"
            "document.querySelector('input[name=password]').value=%s;"
            "document.querySelector('form').submit();return 1;})()"
            % (json.dumps(本机配置.管理员["用户名"]), json.dumps(本机配置.管理员["密码"]))
        )
        time.sleep(4)

        # 分别测首页索引区和视频页索引区
        for 名, 址 in [
            ("列表页", 基址 + quote("/文章/")),
            ("视频页", 基址 + quote("/视频/")),
        ]:
            print("=" * 60)
            print(名)
            调.命令("Page.navigate", {"url": 址})
            time.sleep(4)

            现状 = 调.求值(
                "(function(){var n=document.querySelector('.帐索引');"
                "if(!n) return {没找到:true};"
                "var r=n.getBoundingClientRect();"
                "var 贴们=n.querySelectorAll('.帐索引贴');"
                "return {贴数:贴们.length, 高:Math.round(r.height),"
                " 宽:Math.round(r.width),"
                " 滚动宽:n.scrollWidth, 可视宽:n.clientWidth,"
                " 能横滑:n.scrollWidth>n.clientWidth+2,"
                " 换行了:n.scrollHeight>n.clientHeight+2};})()"
            )
            print("  现在:", json.dumps(现状, ensure_ascii=False))

            # 模拟塞到 30 个
            塞后 = 调.求值(
                "(function(){var n=document.querySelector('.帐索引');"
                "if(!n) return {没找到:true};"
                "var 原=n.querySelectorAll('.帐索引贴');"
                "if(!原.length) return {没有贴};"
                "var 最后=原[原.length-1];"
                "for(var i=0;i<30;i++){"
                "  var c=最后.cloneNode(true);"
                "  c.textContent='分类'+i+' ';"
                "  var it=document.createElement('i');"
                "  it.textContent=String(i*3);"
                "  c.appendChild(it);"
                "  n.appendChild(c);"
                "}"
                "var r=n.getBoundingClientRect();"
                "return {贴数:n.querySelectorAll('.帐索引贴').length,"
                " 高:Math.round(r.height), 滚动宽:n.scrollWidth,"
                " 可视宽:n.clientWidth,"
                " 能横滑:n.scrollWidth>n.clientWidth+2,"
                " 换行了:n.scrollHeight>n.clientHeight+2,"
                " 底边:Math.round(r.bottom)};})()"
            )
            print("  塞到 30 个后:", json.dumps(塞后, ensure_ascii=False))

            # 看下一块内容有没有被压到
            压到 = 调.求值(
                "(function(){var n=document.querySelector('.帐索引');"
                "if(!n) return null;"
                "var 下=n.nextElementSibling;"
                "if(!下) return {没有下一块:true};"
                "var a=n.getBoundingClientRect(), b=下.getBoundingClientRect();"
                "return {索引底:Math.round(a.bottom), 下块顶:Math.round(b.top),"
                " 重叠: b.top < a.bottom - 2};})()"
            )
            print("  和下一块的关系:", json.dumps(压到, ensure_ascii=False))

            回 = 调.命令("Page.captureScreenshot",
                         {"format": "png", "captureBeyondViewport": False, "fromSurface": True})
            路 = os.path.join(r"F:\wwwroot\zisheng", "_验_索引满_%s.png" % 名)
            with open(路, "wb") as 文:
                文.write(base64.b64decode(回["result"]["data"]))
            print("  截图:", os.path.basename(路))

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
