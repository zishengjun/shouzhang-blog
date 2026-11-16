# -*- coding: utf-8 -*-
"""在网站空间的 iframe 里真正点「开始行动」，看游戏能不能进入。

这是嵌入是否成立的分水岭：
  点得动 → 能玩，只是要处理显示细节
  点不动 → iframe 里的 pointer lock / fullscreen 被拦，需要做「单独打开」的出口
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

输出 = r"F:\wwwroot\zisheng\备份\_截图"
端口 = T.找空闲端口()
目录 = os.path.join(os.environ["TEMP"], "edge-游戏2-%d" % 端口)
shutil.rmtree(目录, ignore_errors=True)
进程 = subprocess.Popen(
    [T.浏览器, "--headless=new",
     "--use-gl=swiftshader", "--enable-unsafe-swiftshader",
     "--autoplay-policy=no-user-gesture-required", "--hide-scrollbars",
     "--user-data-dir=" + 目录, "--remote-debugging-port=%d" % 端口,
     "--no-first-run", "--window-size=1440,900",
     "http://127.0.0.1:8094" + urllib.parse.quote("/静态/空间/游戏/几猫3A.html")],
    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
)
try:
    T.等端口(端口)
    time.sleep(4)
    页们 = json.loads(urllib.request.urlopen("http://127.0.0.1:%d/json" % 端口).read().decode("utf-8"))
    候 = [x for x in 页们 if x.get("type") == "page" and "8094" in (x.get("url") or "")]
    调 = T.调试器(候[0]["webSocketDebuggerUrl"])
    调.命令("Emulation.setDeviceMetricsOverride",
         {"width": 1440, "height": 900, "deviceScaleFactor": 1, "mobile": False})
    调.求值("new Promise(function(r){if(document.readyState==='complete')r(1);else addEventListener('load',function(){r(1)})})")
    time.sleep(4)

    print("=== 单独打开时的状态 ===")
    print("  boot 层:", 调.求值("(function(){var b=document.getElementById('boot');return b?b.className||'(无类)':'无'})()"))
    print("  开始按钮:", 调.求值("""(function(){
      var b=[].slice.call(document.querySelectorAll('button')).filter(function(e){
        return e.textContent.indexOf('开始行动')>=0})[0];
      if(!b) return '找不到';
      var r=b.getBoundingClientRect();
      return JSON.stringify({x:Math.round(r.left+r.width/2), y:Math.round(r.top+r.height/2)});})()"""))

    点 = 调.求值("""(function(){
      var b=[].slice.call(document.querySelectorAll('button')).filter(function(e){
        return e.textContent.indexOf('开始行动')>=0})[0];
      if(!b) return null;
      var r=b.getBoundingClientRect();
      return JSON.stringify({x:Math.round(r.left+r.width/2), y:Math.round(r.top+r.height/2)});})()""")
    if 点:
        p = json.loads(点)
        调.命令("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": p["x"], "y": p["y"]})
        time.sleep(0.1)
        调.命令("Input.dispatchMouseEvent", {"type": "mousePressed", "x": p["x"], "y": p["y"], "button": "left", "clickCount": 1})
        调.命令("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": p["x"], "y": p["y"], "button": "left", "clickCount": 1})
        time.sleep(4)

    print("\n=== 点了「开始行动」之后 ===")
    print("  boot 层:", 调.求值("(function(){var b=document.getElementById('boot');return b?('class='+b.className+' opacity='+getComputedStyle(b).opacity):'无'})()"))
    print("  有没有 HUD:", 调.求值("""(function(){
      var 名 = ['hud','hud-root','crosshair','准星'];
      var 有 = 名.filter(function(n){return document.getElementById(n)});
      return 有.length ? 有.join(',') : ('没有；#ui 子节点数=' + (document.getElementById('ui')?document.getElementById('ui').children.length:'无#ui'));})()"""))
    print("  pointer lock:", 调.求值("!!document.pointerLockElement"))
    print("  fullscreen:", 调.求值("!!document.fullscreenElement"))
    print("  fatal:", 调.求值("(function(){var f=document.getElementById('fatal');return f?(f.textContent||'').slice(0,300):'无'})()"))

    数据 = (调.命令("Page.captureScreenshot", {"format": "png", "fromSurface": True}) or {}).get("result", {}).get("data")
    路 = os.path.join(输出, "游戏_点开始后.png")
    with open(路, "wb") as f:
        f.write(base64.b64decode(数据))
    print("  截图:", 路)
finally:
    进程.kill()
    time.sleep(0.4)
    shutil.rmtree(目录, ignore_errors=True)
