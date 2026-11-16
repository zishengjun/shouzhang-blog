# -*- coding: utf-8 -*-
"""在「有网络延迟」的条件下对比 SPA 换页和整页跳转 —— 这才是用户真实感受到的。

本地测试网络几乎免费，差别被淹没了。这里用 CDP 的 Network 限速模拟：
  · 一座城市的宽带：50ms 往返、2Mbps 下行
整页跳转每次都要把 187KB 样式表 + 3 个 .cur 重新走一遍网络（就算命中缓存也要往返），
SPA 则一次都不用。
"""
import json
import os
import shutil
import statistics
import subprocess
import sys
import time
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import 截图 as T

端口 = T.找空闲端口()
目录 = os.path.join(os.environ["TEMP"], "edge-限速-%d" % 端口)
shutil.rmtree(目录, ignore_errors=True)
进程 = subprocess.Popen(
    [T.浏览器, "--headless=new", "--disable-gpu", "--hide-scrollbars",
     "--user-data-dir=" + 目录, "--remote-debugging-port=%d" % 端口,
     "--no-first-run", "--window-size=1440,900",
     "http://127.0.0.1:8094" + urllib.parse.quote("/文章/")],
    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
)

try:
    T.等端口(端口)
    time.sleep(3)
    页们 = json.loads(urllib.request.urlopen("http://127.0.0.1:%d/json" % 端口).read().decode("utf-8"))
    候 = [x for x in 页们 if x.get("type") == "page" and "8094" in (x.get("url") or "")]
    调 = T.调试器(候[0]["webSocketDebuggerUrl"])
    调.命令("Emulation.setDeviceMetricsOverride",
         {"width": 1440, "height": 900, "deviceScaleFactor": 1, "mobile": False})

    # 限速：50ms 往返、2 Mbps 下行（约等于普通家用宽带 + 一段距离）
    调.命令("Network.enable")
    调.命令("Network.emulateNetworkConditions", {
        "offline": False,
        "latency": 50,
        "downloadThroughput": int(2 * 1024 * 1024 / 8),   # 250 KB/s
        "uploadThroughput": int(1 * 1024 * 1024 / 8),
    })
    print("已限速：50ms 延迟、2Mbps 下行\n")

    def 等首屏(调):
        调.求值("new Promise(function(r){if(document.readyState==='complete')r(1);else addEventListener('load',function(){r(1)})})")

    print("=== A. SPA 换页（点 我的动态）===")
    甲 = []
    for 序 in range(5):
        调.命令("Page.navigate", {"url": "http://127.0.0.1:8094" + urllib.parse.quote("/文章/")})
        等首屏(调)
        time.sleep(1.6)
        起 = time.time()
        调.求值("""(function(){
          var a=[].slice.call(document.querySelectorAll('.导航项')).filter(function(e){
            return e.textContent.indexOf('我的动态')>=0})[0]; a.click(); return 1;})()""")
        for _ in range(400):
            if 调.求值("!!document.querySelector('.帐时间线, .帐足迹')"):
                break
            time.sleep(0.01)
        毫秒 = int((time.time() - 起) * 1000)
        甲.append(毫秒)
        print("  第%d次 %4d ms" % (序 + 1, 毫秒))
        time.sleep(0.5)

    print("\n=== B. 整页跳转（直接导航到 /动态/）===")
    乙 = []
    for 序 in range(5):
        起 = time.time()
        调.命令("Page.navigate", {"url": "http://127.0.0.1:8094" + urllib.parse.quote("/动态/")})
        for _ in range(400):
            if 调.求值("!!document.querySelector('.帐时间线, .帐足迹')"):
                break
            time.sleep(0.01)
        毫秒 = int((time.time() - 起) * 1000)
        乙.append(毫秒)
        print("  第%d次 %4d ms" % (序 + 1, 毫秒))
        time.sleep(0.5)

    if 甲 and 乙:
        中甲 = statistics.median(甲)
        中乙 = statistics.median(乙)
        print("\n=== 对比（中位数，限速 50ms / 2Mbps）===")
        print("  SPA 换页  : %4d ms" % 中甲)
        print("  整页跳转  : %4d ms" % 中乙)
        print("  省下      : %4d ms（约 %.0f%%）" % (中乙 - 中甲, (1 - 中甲 / 中乙) * 100))

    # 再数一次：整页跳转会发出多少个请求
    调.命令("Network.emulateNetworkConditions", {
        "offline": False, "latency": 0,
        "downloadThroughput": -1, "uploadThroughput": -1})
finally:
    进程.kill()
    time.sleep(0.4)
    shutil.rmtree(目录, ignore_errors=True)
