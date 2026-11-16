# -*- coding: utf-8 -*-
"""验收「撕纸」：按住签往上拖够距离松手，纸就被撕掉（应用真停）。

用 CDP 发真实的鼠标按下/移动/抬起，走完整交互，不是直接调函数。
"""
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
目录 = os.path.join(os.environ["TEMP"], "edge-撕-%d" % 端口)
shutil.rmtree(目录, ignore_errors=True)
进程 = subprocess.Popen(
    [T.浏览器, "--headless=new", "--disable-gpu", "--hide-scrollbars",
     "--user-data-dir=" + 目录, "--remote-debugging-port=%d" % 端口,
     "--no-first-run", "--window-size=1440,900",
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
         {"width": 1440, "height": 900, "deviceScaleFactor": 1, "mobile": False})
    调.求值("new Promise(function(r){if(document.readyState==='complete')r(1);"
            "else addEventListener('load',function(){r(1)})})")
    time.sleep(2.5)

    def 鼠(类型, x, y, 按钮="none", 按位=0):
        调.命令("Input.dispatchMouseEvent", {
            "type": 类型, "x": x, "y": y, "button": 按钮,
            "buttons": 按位, "clickCount": 1 if 类型 == "mousePressed" else 0,
            "pointerType": "mouse"})

    def 况():
        return json.loads(调.求值("""(function(){
          var 纸 = document.getElementById('纸-贪吃蛇');
          var 签 = document.getElementById('签-贪吃蛇');
          return JSON.stringify({
            纸显示: 纸 ? getComputedStyle(纸).display : '无',
            纸当前: 纸 ? 纸.classList.contains('当前') : false,
            签hidden: 签 ? 签.hidden : '无',
            签显示: 签 ? getComputedStyle(签).display : '无',
            签变换: 签 ? getComputedStyle(签).transform : '无'
          });})()"""))

    # 先装贪吃蛇（现在不自带）
    调.求值("try{localStorage.removeItem('空间.已装')}catch(e){}; 1")
    调.命令("Page.navigate", {"url": 本机 + urllib.parse.quote("/空间/")})
    调.求值("new Promise(function(r){if(document.readyState==='complete')r(1);"
            "else addEventListener('load',function(){r(1)})})")
    time.sleep(2.5)
    调.求值("""(function(){
      var b = document.querySelector('[data-装="贪吃蛇"]');
      if (b) b.click(); return 1;})()""")
    time.sleep(2.5)

    print("=== 一、撕之前 ===")
    初 = 况()
    print("  ", 初)
    断言(初["纸当前"] is True, "贪吃蛇抽着")

    # 找到签的位置
    位 = json.loads(调.求值("""(function(){
      var 签 = document.getElementById('签-贪吃蛇');
      var r = 签.getBoundingClientRect();
      return JSON.stringify({x: Math.round(r.left + r.width / 2), y: Math.round(r.top + r.height / 2)});})()"""))
    print("  签在:", 位)

    print("\n=== 二、按住往上拖 80px（超过阈值 56）===")
    鼠("mouseMoved", 位["x"], 位["y"])
    time.sleep(0.1)
    鼠("mousePressed", 位["x"], 位["y"], "left", 1)
    time.sleep(0.1)
    # 分几步往上拖，模拟真实拖动
    for 步 in range(1, 9):
        鼠("mouseMoved", 位["x"], 位["y"] - 步 * 10, "left", 1)
        time.sleep(0.05)

    拖中 = json.loads(调.求值("""(function(){
      var 签 = document.getElementById('签-贪吃蛇');
      var 纸 = document.getElementById('纸-贪吃蛇');
      return JSON.stringify({
        在撕: 签.classList.contains('在撕'),
        够撕: 签.classList.contains('够撕'),
        纸要撕: 纸.classList.contains('要撕'),
        签变换: getComputedStyle(签).transform,
        签透明: getComputedStyle(签).opacity
      });})()"""))
    print("  拖动中:", 拖中)
    断言(拖中["在撕"] is True, "★ 签进入「在撕」状态（跟手了）")
    断言(拖中["够撕"] is True, "★ 拖过阈值：签变成「够撕」")
    断言(拖中["纸要撕"] is True, "纸也进入「要被撕」状态")
    断言(拖中["签变换"] != "none", "签真的移动了（transform 不是 none）")

    数据 = (调.命令("Page.captureScreenshot", {"format": "png", "fromSurface": True})
            or {}).get("result", {}).get("data")
    with open(os.path.join(输出, "撕纸_拖到一半.png"), "wb") as f:
        f.write(base64.b64decode(数据))
    print("  截图: 撕纸_拖到一半.png")

    print("\n=== 三、松手 → 应该撕掉 ===")
    鼠("mouseReleased", 位["x"], 位["y"] - 80, "left", 0)
    time.sleep(1.5)

    # 撕掉 = 卸载：纸和签的 DOM 都被删了
    没了 = json.loads(调.求值("""(function(){
      return JSON.stringify({
        纸还在: !!document.getElementById('纸-贪吃蛇'),
        签还在: !!document.getElementById('签-贪吃蛇'),
        已装: localStorage.getItem('空间.已装') || '[]'
      });})()"""))
    print("  ", 没了)
    断言(没了["纸还在"] is False, "★ 纸的 DOM 被删掉了（撕掉 = 卸载）")
    断言(没了["签还在"] is False, "★ 签的 DOM 也被删掉了")
    断言("贪吃蛇" not in (没了["已装"] or ""), "★ 「已装」记录里也删掉了（切走再回来不会复活）")

    print("\n=== 四、拖不够距离 → 不该撕掉 ===")
    # 撕掉是卸载，签已经没了：先从商店重新装回来
    调.求值("""(function(){
      var b = document.querySelector('[data-装="贪吃蛇"]');
      if (b) b.click(); return 1;})()""")
    time.sleep(2.5)
    位2 = json.loads(调.求值("""(function(){
      var 签 = document.getElementById('签-贪吃蛇');
      var r = 签.getBoundingClientRect();
      return JSON.stringify({x: Math.round(r.left + r.width / 2), y: Math.round(r.top + r.height / 2)});})()"""))
    鼠("mouseMoved", 位2["x"], 位2["y"])
    time.sleep(0.1)
    鼠("mousePressed", 位2["x"], 位2["y"], "left", 1)
    time.sleep(0.05)
    for 步 in range(1, 4):
        鼠("mouseMoved", 位2["x"], 位2["y"] - 步 * 8, "left", 1)
        time.sleep(0.05)
    鼠("mouseReleased", 位2["x"], 位2["y"] - 24, "left", 0)
    time.sleep(1)

    没撕 = json.loads(调.求值("""(function(){
      return JSON.stringify({纸还在: !!document.getElementById('纸-贪吃蛇'),
                             签还在: !!document.getElementById('签-贪吃蛇')});})()"""))
    print("  ", 没撕)
    断言(没撕["纸还在"] is True, "★ 拖不够距离：纸还在（不会误撕）")
    断言(没撕["签还在"] is True, "签回到原位")
finally:
    进程.kill()
    time.sleep(0.4)
    shutil.rmtree(目录, ignore_errors=True)

print("\n失败", 失败, "项")
sys.exit(1 if 失败 else 0)
