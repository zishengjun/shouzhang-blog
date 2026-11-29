# -*- coding: utf-8 -*-
"""临时：手机版把「好友 / 未打印」两个浮层点开再截图 —— 这层样式只有点开才会用上，
    光拍默认状态看不出坏没坏（浮层默认 display:none）。"""
import base64
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request

根目录 = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, 根目录)
import 截图 as 工具  # noqa: E402
import 截图对比 as 对比  # noqa: E402

输出目录 = sys.argv[1] if len(sys.argv) > 1 else "_基准/弹层"
os.makedirs(输出目录, exist_ok=True)

会话键 = 对比.造登录会话()
端口 = 工具.找空闲端口()
影子 = os.path.join(os.environ["TEMP"], "edge-弹层-%d" % 端口)
shutil.rmtree(影子, ignore_errors=True)
进程 = subprocess.Popen(
    [工具.浏览器, "--headless=new", "--disable-gpu", "--hide-scrollbars",
     "--user-data-dir=" + 影子, "--remote-debugging-port=%d" % 端口,
     "--no-first-run", "--no-default-browser-check",
     "--force-device-scale-factor=1", "--window-size=390,844", "about:blank"],
    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    if not 工具.等端口(端口):
        raise SystemExit("浏览器没起来")
    time.sleep(2)
    with urllib.request.urlopen("http://127.0.0.1:%d/json" % 端口, timeout=10) as 回:
        页们 = json.loads(回.read().decode("utf-8"))
    调 = 工具.调试器([x for x in 页们 if x.get("type") == "page"][0]["webSocketDebuggerUrl"])
    调.命令("Network.enable", {})
    调.命令("Network.setCookie", {"name": "sessionid", "value": 会话键,
                                 "domain": "127.0.0.1", "path": "/"})
    调.命令("Emulation.setDeviceMetricsOverride",
            {"width": 390, "height": 844, "deviceScaleFactor": 1, "mobile": True})
    # 定身：停动画、种子随机，和截图对比.py 一致
    调.命令("Page.addScriptToEvaluateOnNewDocument", {"source": 对比.定身脚本})
    调.命令("Page.navigate", {"url": "http://127.0.0.1:8094/空间/聊天/"})
    调.求值("new Promise(r=>{if(document.readyState==='complete')r(1);"
           "else window.addEventListener('load',()=>r(1));})")
    time.sleep(2.0)
    调.求值("(function(){window.requestAnimationFrame=function(){return 0;};return 1;})()")

    for 名, 钮文字 in [("好友弹层", "好友"), ("未打印弹层", "未打印")]:
        # 点手机条上那个按钮
        点击 = 调.求值(
            "(function(){var 钮们=[].slice.call(document.querySelectorAll('#手机条 button'));"
            "var 目=钮们.find(b=>b.textContent.indexOf('%s')>=0);"
            "if(!目) return '没找到按钮'; 目.click(); return '点了';})()" % 钮文字)
        time.sleep(0.5)
        出 = os.path.join(输出目录, "%s.png" % 名)
        回 = 调.命令("Page.captureScreenshot", {"format": "png", "captureBeyondViewport": False})
        数据 = (回 or {}).get("result", {}).get("data")
        if 数据:
            open(出, "wb").write(base64.b64decode(数据))
        print("%s：%s -> %s" % (名, 点击, 出))
        # 关掉浮层（点遮罩）
        调.求值("(function(){var 遮=document.getElementById('手机遮罩');"
               "if(遮) 遮.click(); return 1;})()")
        time.sleep(0.3)
    调.关()
finally:
    try:
        进程.kill()
    except Exception:
        pass
    time.sleep(0.4)
    shutil.rmtree(影子, ignore_errors=True)
