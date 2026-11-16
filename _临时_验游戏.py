# -*- coding: utf-8 -*-
"""实测：把 几猫3A 放进网站空间的纸里（iframe）到底能不能跑。

重点看三件事：
  1. 有没有报错（WebGL 上下文、AudioContext、资源加载）
  2. 画面是不是真的出来了（canvas 有没有非黑内容）
  3. 键盘 / 鼠标能不能控制（iframe 里收不收得到事件）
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
目录 = os.path.join(os.environ["TEMP"], "edge-游戏-%d" % 端口)
shutil.rmtree(目录, ignore_errors=True)
进程 = subprocess.Popen(
    [T.浏览器, "--headless=new", "--disable-gpu=false",
     "--use-gl=swiftshader", "--enable-unsafe-swiftshader",
     "--autoplay-policy=no-user-gesture-required",
     "--hide-scrollbars",
     "--user-data-dir=" + 目录, "--remote-debugging-port=%d" % 端口,
     "--no-first-run", "--window-size=1440,900",
     "http://127.0.0.1:8094" + urllib.parse.quote("/空间/")],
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
    time.sleep(2.5)

    # 商店里有没有这只猫
    print("=== 商店货架上有没有它 ===")
    print(调.求值("""(function(){
      var 货 = [].slice.call(document.querySelectorAll('.货名')).map(function(e){return e.textContent.trim()});
      return JSON.stringify(货);})()"""))

    # 点签 → 商店 → 装进袋子
    print("\n=== 装进袋子 ===")
    调.求值("document.getElementById('签-商店').click(); 1")
    time.sleep(1)
    装 = 调.求值("""(function(){
      var 钮 = document.querySelector('[data-装="几猫3A"]');
      if (!钮) return '找不到装进袋子按钮';
      var 文字 = 钮.textContent;
      钮.click();
      return '点了：' + 文字;})()""")
    print("  " + str(装))
    time.sleep(2)

    # 抽出来（iframe 的 src 这时才会设上）
    print("\n=== 抽出来，看纸里发生了什么 ===")
    调.求值("(function(){var t=document.getElementById('签-几猫3A'); if(t) t.click(); return 1})()")
    time.sleep(6)

    print("  签在不在:", 调.求值("!!document.getElementById('签-几猫3A')"))
    print("  纸在不在:", 调.求值("!!document.getElementById('纸-几猫3A')"))
    print("  iframe src:", 调.求值("""(function(){
      var f = document.querySelector('#纸-几猫3A iframe');
      return f ? decodeURIComponent(f.getAttribute('src') || '(还没设)') : '没有 iframe';})()"""))

    # 截一张看画面
    数据 = (调.命令("Page.captureScreenshot", {"format": "png", "fromSurface": True}) or {}).get("result", {}).get("data")
    路 = os.path.join(输出, "游戏_空间里.png")
    with open(路, "wb") as f:
        f.write(base64.b64decode(数据))
    print("  截图:", 路)

    # 直接用浏览器打开那个地址，排除 iframe 因素
    print("\n=== 单独打开这个 html（不经 iframe）===")
    调.命令("Page.navigate", {"url": "http://127.0.0.1:8094" + urllib.parse.quote("/静态/空间/游戏/几猫3A.html")})
    time.sleep(7)
    print("  标题:", 调.求值("document.title"))
    print("  canvas 数量:", 调.求值("document.querySelectorAll('canvas').length"))
    print("  boot 层:", 调.求值("""(function(){
      var b = document.getElementById('boot');
      return b ? ('class=' + b.className + ' opacity=' + getComputedStyle(b).opacity) : '没有 #boot';})()"""))
    print("  fatal 提示:", 调.求值("""(function(){
      var f = document.getElementById('fatal');
      return f ? (f.textContent || '').slice(0, 200) : '没有 #fatal';})()"""))
    print("  WebGL:", 调.求值("""(function(){
      try { var c = document.createElement('canvas');
        return !!(c.getContext('webgl2') || c.getContext('webgl')); } catch(e){ return 'ERR ' + e.message; }})()"""))

    数据 = (调.命令("Page.captureScreenshot", {"format": "png", "fromSurface": True}) or {}).get("result", {}).get("data")
    路2 = os.path.join(输出, "游戏_单独打开.png")
    with open(路2, "wb") as f:
        f.write(base64.b64decode(数据))
    print("  截图:", 路2)
finally:
    进程.kill()
    time.sleep(0.4)
    shutil.rmtree(目录, ignore_errors=True)
