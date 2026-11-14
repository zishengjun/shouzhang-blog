# -*- coding: utf-8 -*-
"""把「主区」滚到不同位置分段截图（整页不滚、只有主区滚，普通整页截图截不全）。

跑法：python 截图_分段.py <地址> <输出前缀> <宽> <高> <段数>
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


def 主函数():
    地址, 前缀 = sys.argv[1], sys.argv[2]
    宽, 高, 段数 = int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5])
    端口 = 找空闲端口()
    目录 = os.path.join(os.environ["TEMP"], "edge-分段-%d" % 端口)
    进程 = subprocess.Popen(
        [浏览器, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--user-data-dir=" + 目录,
         "--remote-debugging-port=%d" % 端口, "--no-first-run", "--force-device-scale-factor=1",
         "--window-size=%d,%d" % (宽, 高), 地址],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    try:
        等端口(端口)
        time.sleep(3)
        with urllib.request.urlopen("http://127.0.0.1:%d/json" % 端口, timeout=10) as 回应:
            页们 = [页 for 页 in json.loads(回应.read().decode("utf-8"))
                  if 页.get("type") == "page" and (页.get("url") or "").startswith("http")]
        调 = 调试器(页们[0]["webSocketDebuggerUrl"])
        调.命令("Emulation.setDeviceMetricsOverride",
               {"width": 宽, "height": 高, "deviceScaleFactor": 1, "mobile": 宽 < 600})
        调.求值("new Promise(r=>{if(document.readyState==='complete')r(1);else addEventListener('load',()=>r(1))})")
        time.sleep(1.5)
        总高 = 调.求值("(document.querySelector('.主区')||document.scrollingElement).scrollHeight")
        print("主区总高", 总高)
        for 序 in range(段数):
            调.求值("(()=>{const 区=document.querySelector('.主区');区.scrollTop=%d;"
                   "document.querySelectorAll('img[loading=lazy]').forEach(图=>图.loading='eager');return 1})()" % (序 * (高 - 120)))
            time.sleep(1.6)
            回 = 调.命令("Page.captureScreenshot", {"format": "png"})
            输出 = "%s_%d.png" % (前缀, 序 + 1)
            with open(输出, "wb") as 文件:
                文件.write(base64.b64decode(回["result"]["data"]))
            print("存了", 输出)
        print("溢出检查", 调.求值(
            "JSON.stringify({侧栏滚:document.querySelector('.侧栏').scrollHeight>document.querySelector('.侧栏').clientHeight,"
            "横向溢出:document.querySelector('.主区').scrollWidth>document.querySelector('.主区').clientWidth})"))
        调.关()
    finally:
        进程.kill()
        time.sleep(0.4)
        shutil.rmtree(目录, ignore_errors=True)


if __name__ == "__main__":
    主函数()
