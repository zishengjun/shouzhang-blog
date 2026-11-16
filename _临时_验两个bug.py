# -*- coding: utf-8 -*-
"""验收两个 bug 的修复：
  bug1：撕掉以后切到别的页面再回来，撕掉的应用会自己回来
  bug2：撕掉以后找不到重新打开的入口

正确行为应该是：
  撕掉 = 卸载。从「已装」记录里删掉（内存 + localStorage），
  商店里那格变回「装进袋子」，想再用就重新装。
"""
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
失败 = 0


def 断言(条件, 说明):
    global 失败
    print(("PASS " if 条件 else "FAIL ") + 说明)
    if not 条件:
        失败 += 1


端口 = T.找空闲端口()
目录 = os.path.join(os.environ["TEMP"], "edge-重来-%d" % 端口)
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
            "buttons": 按位, "pointerType": "mouse"})

    def 撕掉(键):
        位 = json.loads(调.求值("""(function(){
          var 签 = document.getElementById('签-%s');
          if (!签) return 'null';
          var r = 签.getBoundingClientRect();
          return JSON.stringify({x: Math.round(r.left + r.width / 2),
                                 y: Math.round(r.top + r.height / 2)});})()""" % 键))
        if 位 == "null":
            return False
        鼠("mouseMoved", 位["x"], 位["y"])
        time.sleep(0.08)
        鼠("mousePressed", 位["x"], 位["y"], "left", 1)
        time.sleep(0.05)
        for 步 in range(1, 9):
            鼠("mouseMoved", 位["x"], 位["y"] - 步 * 10, "left", 1)
            time.sleep(0.04)
        鼠("mouseReleased", 位["x"], 位["y"] - 80, "left", 0)
        time.sleep(1.5)
        return True

    def 商店按钮(键):
        return 调.求值("""(function(){
          var b = document.querySelector('[data-装="%s"]');
          return b ? b.textContent.trim() : '找不到';})()""" % 键)

    # 清干净，从头装
    调.求值("try{localStorage.removeItem('空间.已装')}catch(e){}; 1")
    调.命令("Page.navigate", {"url": 本机 + urllib.parse.quote("/空间/")})
    调.求值("new Promise(function(r){if(document.readyState==='complete')r(1);"
            "else addEventListener('load',function(){r(1)})})")
    time.sleep(2.5)

    print("=== 装上贪吃蛇 ===")
    调.求值("""(function(){
      var b = document.querySelector('[data-装="贪吃蛇"]');
      if (b) b.click(); return 1;})()""")
    time.sleep(2.5)
    print("  已装记录:", 调.求值("localStorage.getItem('空间.已装')"))
    print("  商店按钮:", 商店按钮("贪吃蛇"))
    断言("贪吃蛇" in (调.求值("localStorage.getItem('空间.已装')") or ""), "装上了")

    print("\n=== 撕掉它 ===")
    断言(撕掉("贪吃蛇") is True, "找到签并完成撕纸动作")
    print("  已装记录:", 调.求值("localStorage.getItem('空间.已装')"))
    print("  商店按钮:", 商店按钮("贪吃蛇"))
    print("  签还在吗:", 调.求值("!!document.getElementById('签-贪吃蛇')"))
    print("  纸还在吗:", 调.求值("!!document.getElementById('纸-贪吃蛇')"))

    断言(not (调.求值("localStorage.getItem('空间.已装')") or "").count("贪吃蛇"),
         "★ bug1 修复：撕掉后从「已装」记录里删掉了")
    断言(调.求值("!!document.getElementById('签-贪吃蛇')") is False, "签的 DOM 删掉了")
    断言(调.求值("!!document.getElementById('纸-贪吃蛇')") is False, "纸的 DOM 删掉了")
    断言("装进袋子" in 商店按钮("贪吃蛇"),
         "★ bug2 修复：商店里变回「装进袋子」，这就是重新打开的入口")

    print("\n=== 切到别的页面再回来（bug1 的现场）===")
    调.命令("Page.navigate", {"url": 本机 + urllib.parse.quote("/文章/")})
    调.求值("new Promise(function(r){if(document.readyState==='complete')r(1);"
            "else addEventListener('load',function(){r(1)})})")
    time.sleep(2)
    调.命令("Page.navigate", {"url": 本机 + urllib.parse.quote("/空间/")})
    调.求值("new Promise(function(r){if(document.readyState==='complete')r(1);"
            "else addEventListener('load',function(){r(1)})})")
    time.sleep(2.5)

    print("  回来以后已装:", 调.求值("localStorage.getItem('空间.已装')"))
    print("  回来以后签:", 调.求值("""JSON.stringify([].slice.call(document.querySelectorAll('.签')).map(function(s){return s.dataset.纸;}))"""))
    print("  回来以后商店按钮:", 商店按钮("贪吃蛇"))

    断言(调.求值("!!document.getElementById('签-贪吃蛇')") is False,
         "★ bug1：切走再回来，撕掉的应用没有自己回来")
    断言("装进袋子" in 商店按钮("贪吃蛇"), "商店里还是「装进袋子」")

    print("\n=== 从商店重新装回来（bug2 的出口）===")
    调.求值("""(function(){
      var b = document.querySelector('[data-装="贪吃蛇"]');
      if (b) b.click(); return 1;})()""")
    time.sleep(2.5)
    print("  重装后已装:", 调.求值("localStorage.getItem('空间.已装')"))
    断言(调.求值("!!document.getElementById('签-贪吃蛇')") is True,
         "★ bug2：能重新装回来（签又出现了）")
    断言("贪吃蛇" in (调.求值("localStorage.getItem('空间.已装')") or ""), "记录也回来了")
finally:
    进程.kill()
    time.sleep(0.4)
    shutil.rmtree(目录, ignore_errors=True)

print("\n失败", 失败, "项")
sys.exit(1 if 失败 else 0)
