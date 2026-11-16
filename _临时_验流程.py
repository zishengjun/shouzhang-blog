# -*- coding: utf-8 -*-
"""用户要的效果：进空间页只有「空间商店」一张纸，别的都要从商店装。

走一遍完整流程：
  1. 进页面 → 只有商店一张纸，没有贪吃蛇/几猫的签
  2. 商店里点「装进袋子」贪吃蛇 → 出现签，抽出来能玩
  3. 点折角关掉 → 纸消失、签收走，自动回到商店
  4. 从商店再装回来 → 又能玩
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
目录 = os.path.join(os.environ["TEMP"], "edge-流程-%d" % 端口)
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

    def 签们():
        return json.loads(调.求值("""JSON.stringify([].slice.call(document.querySelectorAll('.签')).map(function(s){
          return s.dataset.纸 + (s.hidden ? '(隐藏)' : '');}))"""))

    def 商店按钮():
        return 调.求值("""(function(){
          var b = document.querySelector('[data-装="贪吃蛇"]');
          return b ? b.textContent.trim() : '找不到';})()""")

    def 截图(名):
        数据 = (调.命令("Page.captureScreenshot", {"format": "png", "fromSurface": True})
                or {}).get("result", {}).get("data")
        路 = os.path.join(输出, 名 + ".png")
        with open(路, "wb") as f:
            f.write(base64.b64decode(数据))
        return 路

    print("=== 一、刚进来：只有商店 ===")
    调.求值("try{localStorage.removeItem('空间.已装')}catch(e){}, 1")
    调.命令("Page.navigate", {"url": 本机 + urllib.parse.quote("/空间/")})
    调.求值("new Promise(function(r){if(document.readyState==='complete')r(1);"
            "else addEventListener('load',function(){r(1)})})")
    time.sleep(2.5)

    初 = 签们()
    print("  签:", 初)
    断言(初 == ["商店"], "★ 只有「空间商店」一张纸（贪吃蛇不再自带）")
    断言(调.求值("(document.getElementById('袋正')||{}).textContent || ''").find("空间商店") >= 0,
         "默认抽出的是空间商店")
    print("  截图:", 截图("流程1_只有商店"))

    print("\n=== 二、从商店装贪吃蛇 ===")
    print("  装之前按钮:", 商店按钮())
    调.求值("""(function(){
      var b = document.querySelector('[data-装="贪吃蛇"]');
      if (b) b.click(); return 1;})()""")
    time.sleep(2.5)
    print("  装之后签:", 签们())
    print("  装之后按钮:", 商店按钮())
    断言("贪吃蛇" in "".join(签们()), "★ 装完以后出现了贪吃蛇的签")
    断言("已在袋里" in 商店按钮(), "商店里显示「已在袋里」")

    print("\n=== 三、抽出来能玩 ===")
    调.求值("(function(){var t=document.getElementById('签-贪吃蛇'); if(t) t.click(); return 1})()")
    time.sleep(2)
    里 = 调.求值("""(function(){
      var f = document.querySelector('#纸-贪吃蛇 iframe');
      if (!f) return '没有 iframe';
      return JSON.stringify({src: !!f.getAttribute('src'),
        标题: (function(){ try { return f.contentDocument.title; } catch(e){ return '读不到'; } })()});})()""")
    print("  ", 里)
    断言("贪吃蛇" in 里, "抽出来以后真的加载了")
    print("  截图:", 截图("流程2_装上贪吃蛇"))

    print("\n=== 四、撕掉它：纸和签都要没（卸载）===")
    # 撕纸：按住签往上拖够距离再松手
    位 = json.loads(调.求值("""(function(){
      var 签 = document.getElementById('签-贪吃蛇');
      var r = 签.getBoundingClientRect();
      return JSON.stringify({x: Math.round(r.left + r.width / 2),
                             y: Math.round(r.top + r.height / 2)});})()"""))

    def 鼠(类型, x, y, 按钮="none", 按位=0):
        调.命令("Input.dispatchMouseEvent", {
            "type": 类型, "x": x, "y": y, "button": 按钮,
            "buttons": 按位, "pointerType": "mouse"})

    鼠("mouseMoved", 位["x"], 位["y"])
    time.sleep(0.1)
    鼠("mousePressed", 位["x"], 位["y"], "left", 1)
    time.sleep(0.05)
    for 步 in range(1, 9):
        鼠("mouseMoved", 位["x"], 位["y"] - 步 * 10, "left", 1)
        time.sleep(0.04)
    鼠("mouseReleased", 位["x"], 位["y"] - 80, "left", 0)
    time.sleep(1.6)
    后 = json.loads(调.求值("""(function(){
      return JSON.stringify({
        纸还在: !!document.getElementById('纸-贪吃蛇'),
        签还在: !!document.getElementById('签-贪吃蛇'),
        当前纸: document.querySelectorAll('.纸.当前').length,
        袋正: (document.getElementById('袋正')||{}).textContent
      });})()"""))
    print("  ", 后)
    断言(后["纸还在"] is False, "★ 纸真的没了（撕掉 = 卸载，不是留一张白纸）")
    断言(后["签还在"] is False, "★ 签也一起删了")
    断言("空间商店" in (后["袋正"] or ""), "自动回到空间商店")
    print("  截图:", 截图("流程3_关掉以后"))

    print("\n=== 五、商店里能重新装回来（撕掉 = 卸载的出口）===")
    print("  按钮:", 商店按钮())
    断言("装进袋子" in 商店按钮(), "★ 商店里变回「装进袋子」（这就是重新打开的入口）")

    调.求值("""(function(){
      var b = document.querySelector('[data-装="贪吃蛇"]');
      if (b) b.click(); return 1;})()""")
    time.sleep(2.5)
    再 = json.loads(调.求值("""(function(){
      var 纸 = document.getElementById('纸-贪吃蛇');
      return JSON.stringify({纸在: !!纸, 当前: 纸 ? 纸.classList.contains('当前') : false});})()"""))
    断言(再["纸在"] is True and 再["当前"] is True, "★ 重装以后又能打开")
finally:
    进程.kill()
    time.sleep(0.4)
    shutil.rmtree(目录, ignore_errors=True)

print("\n失败", 失败, "项")
sys.exit(1 if 失败 else 0)
