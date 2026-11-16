# -*- coding: utf-8 -*-
"""验收：手机上能不能撕纸。

用 CDP 的 Input.dispatchTouchEvent 发真实触摸事件（不是鼠标事件），
模拟手指按住签往上划 —— 这正是用户说"手机上撕不动"的场景。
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


def 开浏览器(宽, 高):
    端口 = T.找空闲端口()
    目录 = os.path.join(os.environ["TEMP"], "edge-触摸-%d" % 端口)
    shutil.rmtree(目录, ignore_errors=True)
    进程 = subprocess.Popen(
        [T.浏览器, "--headless=new", "--disable-gpu", "--hide-scrollbars",
         "--user-data-dir=" + 目录, "--remote-debugging-port=%d" % 端口,
         "--no-first-run", "--window-size=%d,%d" % (宽, 高),
         本机 + urllib.parse.quote("/空间/")],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    T.等端口(端口)
    time.sleep(3)
    页们 = json.loads(urllib.request.urlopen("http://127.0.0.1:%d/json" % 端口).read().decode("utf-8"))
    候 = [x for x in 页们 if x.get("type") == "page" and "8094" in (x.get("url") or "")]
    调 = T.调试器(候[0]["webSocketDebuggerUrl"])
    调.命令("Emulation.setDeviceMetricsOverride",
         {"width": 宽, "height": 高, "deviceScaleFactor": 1, "mobile": True})
    调.命令("Emulation.setTouchEmulationEnabled", {"enabled": True, "maxTouchPoints": 5})
    调.求值("new Promise(function(r){if(document.readyState==='complete')r(1);"
            "else addEventListener('load',function(){r(1)})})")
    time.sleep(2)
    # 点掉「请横过来」
    调.求值("(function(){var b=document.getElementById('转屏跳过');"
            " if(b&&b.offsetParent) b.click(); return 1})()")
    time.sleep(1.5)
    return 调, 进程, 目录


调, 进程, 目录 = 开浏览器(390, 844)
try:
    # 装上贪吃蛇
    调.求值("try{localStorage.removeItem('空间.已装')}catch(e){}; 1")
    调.命令("Page.navigate", {"url": 本机 + urllib.parse.quote("/空间/")})
    调.求值("new Promise(function(r){if(document.readyState==='complete')r(1);"
            "else addEventListener('load',function(){r(1)})})")
    time.sleep(2.5)
    调.求值("""(function(){
      var b = document.querySelector('[data-装="贪吃蛇"]');
      if (b) b.click(); return 1;})()""")
    time.sleep(2.5)

    print("=== 一、手机上的 touch-action ===")
    触 = 调.求值("""(function(){
      var 签 = document.getElementById('签-贪吃蛇');
      var 排 = document.getElementById('签排');
      return JSON.stringify({
        签的touchAction: 签 ? getComputedStyle(签).touchAction : '无',
        排的touchAction: 排 ? getComputedStyle(排).touchAction : '无',
        签的选择: 签 ? getComputedStyle(签).userSelect : '无'
      });})()""")
    print("  ", 触)
    t = json.loads(触)
    断言(t["签的touchAction"] == "none", "★ 签设了 touch-action:none（浏览器不再抢手势）")
    # 签排要能横向滚动，所以是 pan-x（不是 none）；
    # 但每枚签自己是 none，所以撕纸手势在签上优先 —— 这正是想要的分工。
    断言(t["排的touchAction"] == "pan-x", "签排是 pan-x（可横向滚）")

    print("\n=== 二、手指按住签往上划 ===")
    位 = json.loads(调.求值("""(function(){
      var 签 = document.getElementById('签-贪吃蛇');
      var r = 签.getBoundingClientRect();
      return JSON.stringify({x: Math.round(r.left + r.width / 2),
                             y: Math.round(r.top + r.height / 2)});})()"""))
    print("  签在:", 位)

    def 触事件(类型, x, y):
        调.命令("Input.dispatchTouchEvent", {
            "type": 类型,
            "touchPoints": [{"x": x, "y": y, "id": 1}] if 类型 != "touchEnd" else [],
        })

    触事件("touchStart", 位["x"], 位["y"])
    time.sleep(0.1)
    for 步 in range(1, 9):
        触事件("touchMove", 位["x"], 位["y"] - 步 * 10)
        time.sleep(0.05)

    拖中 = json.loads(调.求值("""(function(){
      var 签 = document.getElementById('签-贪吃蛇');
      return JSON.stringify({
        在撕: 签 ? 签.classList.contains('在撕') : '签没了',
        够撕: 签 ? 签.classList.contains('够撕') : '签没了'
      });})()"""))
    print("  拖动中:", 拖中)
    断言(拖中.get("在撕") is True, "★ 手指拖动时进入「在撕」（手机能撕了）")
    断言(拖中.get("够撕") is True, "拖过了阈值")

    触事件("touchEnd", 位["x"], 位["y"] - 80)
    time.sleep(1.6)

    后 = json.loads(调.求值("""(function(){
      return JSON.stringify({
        纸还在: !!document.getElementById('纸-贪吃蛇'),
        签还在: !!document.getElementById('签-贪吃蛇'),
        已装: localStorage.getItem('空间.已装') || '[]'
      });})()"""))
    print("  松手后:", 后)
    断言(后["纸还在"] is False, "★ 手机上真的撕掉了（纸的 DOM 删了）")
    断言(后["签还在"] is False, "签也删了")
    断言("贪吃蛇" not in (后["已装"] or ""), "已装记录也清了")

    print("\n=== 三、新手提示（别人怎么知道能撕）===")
    提示 = 调.求值("""JSON.stringify({
      教过标记: localStorage.getItem('空间.教过撕纸'),
      说明文案: (document.getElementById('空间注')||{}).textContent || ''
    })""")
    print("  ", 提示)
    p = json.loads(提示)
    断言(p["教过标记"] == "1", "第一次来会记下「教过」")
finally:
    进程.kill()
    time.sleep(0.4)
    shutil.rmtree(目录, ignore_errors=True)

# 关键：要复用同一个浏览器 profile 才测得出「第二次」。
# 上面每次 开浏览器() 都是新的临时目录 = 全新访客，localStorage 本来就是空的。
调, 进程, 目录 = 开浏览器(390, 844)
try:
    # 第一趟：全新访客，会看到教学
    调.求值("try{localStorage.removeItem('空间.教过撕纸')}catch(e){}; 1")
    调.命令("Page.navigate", {"url": 本机 + urllib.parse.quote("/空间/")})
    调.求值("new Promise(function(r){if(document.readyState==='complete')r(1);"
            "else addEventListener('load',function(){r(1)})})")
    time.sleep(2)
    调.求值("(function(){var b=document.getElementById('转屏跳过');"
            " if(b&&b.offsetParent) b.click(); return 1})()")
    time.sleep(2.2)
    # 教学提示现在是独立的 .空间教（不再占用 .空间注，免得被操作反馈覆盖）
    第一次 = 调.求值("(document.querySelector('.空间教')||{}).textContent || ''")
    print("\n第一次进（新访客）的教学签名:", repr(第一次))
    断言("撕" in (第一次 or ""), "★ 新访客会看到「怎么撕」的提示")
    断言(调.求值("document.querySelectorAll('.签.教撕').length") >= 1,
         "签上有「可以掀起来」的虚线暗示")

    # 同一个浏览器里再进一次：不该再教
    调.命令("Page.navigate", {"url": 本机 + urllib.parse.quote("/文章/")})
    调.求值("new Promise(function(r){if(document.readyState==='complete')r(1);"
            "else addEventListener('load',function(){r(1)})})")
    time.sleep(1.5)
    调.命令("Page.navigate", {"url": 本机 + urllib.parse.quote("/空间/")})
    调.求值("new Promise(function(r){if(document.readyState==='complete')r(1);"
            "else addEventListener('load',function(){r(1)})})")
    time.sleep(2.2)
    调.求值("(function(){var b=document.getElementById('转屏跳过');"
            " if(b&&b.offsetParent) b.click(); return 1})()")
    time.sleep(2.2)
    第二次 = 调.求值("(document.querySelector('.空间教')||{}).textContent || ''")
    print("第二次进（同一访客）的教学签名:", repr(第二次))
    断言("撕" not in (第二次 or ""), "★ 同一个访客第二次不再弹提示（不烦人）")
    断言(调.求值("document.querySelectorAll('.签.教撕').length") == 0,
         "签上的虚线暗示也不再出现")
finally:
    进程.kill()
    time.sleep(0.4)
    shutil.rmtree(目录, ignore_errors=True)

print("\n失败", 失败, "项")
sys.exit(1 if 失败 else 0)
