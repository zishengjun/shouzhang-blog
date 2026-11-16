# -*- coding: utf-8 -*-
"""验手机上的循环键：位置不压人、点一下能换档。"""
import base64
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import 截图 as T

本机 = "http://127.0.0.1:8094"
输出 = r"F:\wwwroot\zisheng\备份\_截图"
失败 = 0


def 断言(条件, 说明):
    global 失败
    print(("PASS " if 条件 else "FAIL ") + 说明)
    if not 条件:
        失败 += 1


端口 = T.找空闲端口()
目录 = os.path.join(os.environ["TEMP"], "edge-循环-%d" % 端口)
shutil.rmtree(目录, ignore_errors=True)
进程 = subprocess.Popen(
    [T.浏览器, "--headless=new", "--disable-gpu", "--hide-scrollbars",
     "--user-data-dir=" + 目录, "--remote-debugging-port=%d" % 端口,
     "--no-first-run", "--window-size=390,844",
     本机 + urllib.parse.quote("/空间/")],
    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
)
try:
    T.等端口(端口)
    time.sleep(3)
    页们 = json.loads(urllib.request.urlopen("http://127.0.0.1:%d/json" % 端口).read().decode("utf-8"))
    候 = [x for x in 页们 if x.get("type") == "page" and "8094" in (x.get("url") or "")]
    调 = T.调试器(候[0]["webSocketDebuggerUrl"])
    调.命令("Emulation.setDeviceMetricsOverride",
         {"width": 390, "height": 844, "deviceScaleFactor": 2, "mobile": True})
    调.求值("new Promise(function(r){if(document.readyState==='complete')r(1);"
            "else addEventListener('load',function(){r(1)})})")
    time.sleep(2.2)
    调.求值("(function(){var b=document.getElementById('转屏跳过');"
            " if(b&&b.offsetParent) b.click(); return 1})()")
    time.sleep(1.5)

    print("=== 一、位置和可点性 ===")
    状 = json.loads(调.求值("""(function(){
      function 框(选){
        var e = document.querySelector(选);
        if (!e) return null;
        var r = e.getBoundingClientRect();
        var st = getComputedStyle(e);
        return {l: Math.round(r.left), r: Math.round(r.right),
                t: Math.round(r.top), b: Math.round(r.bottom),
                显: st.display};
      }
      var 键 = document.querySelector('.铺一');
      var 命中 = null;
      if (键) {
        var r = 键.getBoundingClientRect();
        var 顶 = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
        命中 = 顶 ? (顶.id || 顶.tagName) : '无';
      }
      return JSON.stringify({
        循环键: 框('.铺一'),
        三档容器: 框('.铺开'),
        命中: 命中,
        /* 命中的是按钮自己、还是按钮里的 svg/span，都算点得到 */
        命中在按钮内: (function(){
          var r = 键.getBoundingClientRect();
          var 顶 = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
          return !!(顶 && (顶 === 键 || 键.contains(顶)));
        })(),
        当前文字: (document.getElementById('铺一字')||{}).textContent,
        当前档: document.getElementById('空间').dataset.档
      });})()"""))
    print("  ", 状)
    断言(状["循环键"] is not None and 状["循环键"]["显"] != "none", "手机上循环键显示出来了")
    断言(状["三档容器"]["显"] == "none", "三档按钮在手机上隐藏")
    断言(状["命中在按钮内"] is True,
         "★ 循环键中心点能点到它自己（含里面的图标），没被别的元素压住：%s" % 状["命中"])
    断言(状["当前文字"] == "铺满", "初始文案是「铺满」（下一档）")

    print("\n=== 二、点一下换一档 ===")
    档们 = []
    for 序 in range(3):
        调.求值("document.getElementById('铺一').click(); 1")
        time.sleep(1.2)
        现 = json.loads(调.求值("""JSON.stringify({
          档: document.getElementById('空间').dataset.档,
          字: (document.getElementById('铺一字')||{}).textContent,
          红底: document.getElementById('铺一').classList.contains('到整本')
        })"""))
        档们.append(现)
        print("  第%d次点击后: 档=%s 字=%s 红底=%s" % (序 + 1, 现["档"], 现["字"], 现["红底"]))

    断言(档们[0]["档"] == "1" and 档们[0]["字"] == "整本", "点一下 → 铺满（文字变成「整本」）")
    断言(档们[1]["档"] == "2" and 档们[1]["红底"] is True, "再点 → 整本（红底提示全屏中）")
    断言(档们[2]["档"] == "0" and 档们[2]["字"] == "铺满", "再点 → 收回袋里（循环回来）")

    # 回到袋里再截一张
    调.求值("document.getElementById('铺一').click(); 1")
    time.sleep(1)
    数据 = (调.命令("Page.captureScreenshot", {"format": "png", "fromSurface": True})
            or {}).get("result", {}).get("data")
    路 = os.path.join(输出, "手机循环键.png")
    with open(路, "wb") as f:
        f.write(base64.b64decode(数据))
    print("  截图:", 路)
finally:
    进程.kill()
    time.sleep(0.4)
    shutil.rmtree(目录, ignore_errors=True)

print("\n失败", 失败, "项")
sys.exit(1 if 失败 else 0)
