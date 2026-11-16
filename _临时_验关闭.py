# -*- coding: utf-8 -*-
"""验收「空间里的应用能关掉」。

关键不是按钮能不能点，而是**点了以后应用真的停了**：
  · iframe 的 src 被摘掉（文档销毁）
  · 里面的定时器 / 渲染循环不再跑
验证办法：抽出来 → 在 iframe 里种一个每秒加一的计数器 → 点「塞回」→
等 2 秒 → 计数器应该停在原地（文档都没了）。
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
目录 = os.path.join(os.environ["TEMP"], "edge-关闭-%d" % 端口)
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
    调.求值("new Promise(function(r){if(document.readyState==='complete')r(1);else addEventListener('load',function(){r(1)})})")
    time.sleep(2.5)

    print("=== 一、默认抽出来的那张（贪吃蛇）就有折角按钮 ===")
    有钮 = 调.求值("""(function(){
      var 纸 = document.querySelector('.纸.当前');
      if (!纸) return '没有当前纸';
      var 钮 = 纸.querySelector('.纸塞回');
      if (!钮) return '没有抽走按钮';
      var r = 钮.getBoundingClientRect();
      return JSON.stringify({显示: getComputedStyle(钮).display, 宽: Math.round(r.width),
        标题: 钮.title, 键: 钮.dataset.塞回});})()""")
    print("  " + 有钮)
    断言('"显示":"none"' not in 有钮 and '"键":"贪吃蛇"' in 有钮,
         "当前那张纸上有一枚可见的折角按钮")

    之前的src = 调.求值("""(function(){
      var f = document.querySelector('#纸-贪吃蛇 iframe');
      return f ? (f.getAttribute('src') || '(空)') : '没有 iframe';})()""")
    print("  iframe src:", 之前的src)
    断言(之前的src not in ("(空)", "没有 iframe"), "抽出来时 iframe 确实加载了")

    print("\n=== 二、在 iframe 里种一个计数器，确认它在跑 ===")
    # 因为同源（同一站点），可以直接摸 contentWindow
    种 = 调.求值("""(function(){
      var f = document.querySelector('#纸-贪吃蛇 iframe');
      if (!f || !f.contentWindow) return '摸不到 contentWindow';
      try {
        f.contentWindow.__计数 = 0;
        f.contentWindow.__定时 = setInterval(function(){ f.contentWindow.__计数++; }, 100);
        return '种好了';
      } catch(e) { return 'ERR ' + e.message; }})()""")
    print("  " + 种)
    time.sleep(0.6)
    跑着 = 调.求值("""(function(){
      var f = document.querySelector('#纸-贪吃蛇 iframe');
      try { return f.contentWindow ? f.contentWindow.__计数 : '文档没了'; } catch(e){ return 'ERR'; }})()""")
    print("  计数 =", 跑着)
    断言(isinstance(跑着, (int, float)) and 跑着 > 2, "iframe 里的定时器在跑（计数 %s）" % 跑着)

    print("\n=== 三、点折角 ===")
    点 = 调.求值("""(function(){
      var 钮 = document.querySelector('#纸-贪吃蛇 .纸塞回');
      if (!钮) return '没有按钮';
      钮.click(); return '点了';})()""")
    print("  " + 点)
    time.sleep(1.2)

    后 = 调.求值("""(function(){
      var f = document.querySelector('#纸-贪吃蛇 iframe');
      var 纸 = document.getElementById('纸-贪吃蛇');
      return JSON.stringify({
        src: f ? (f.getAttribute('src') || '(已摘掉)') : '没有 iframe',
        当前: 纸.classList.contains('当前'),
        还有抽走钮可见: 纸.querySelector('.纸塞回') ? getComputedStyle(纸.querySelector('.纸塞回')).display : '无',
        袋正: (document.getElementById('袋正') || {}).textContent
      });})()""")
    print("  " + 后)
    断言('"(已摘掉)"' in 后, "iframe 的 src 被摘掉了（应用文档被销毁）")
    断言('"当前":false' in 后, "这张纸不再是「当前」")
    断言("都收在袋里" in 后, "袋面显示「都收在袋里」")

    # 再等 1.5 秒，确认计数没有再涨（文档没了，定时器自然停）
    time.sleep(1.5)
    停了 = 调.求值("""(function(){
      var f = document.querySelector('#纸-贪吃蛇 iframe');
      try {
        if (!f || !f.contentWindow) return '文档已经没了';
        return f.contentWindow.__计数;
      } catch(e) { return '文档已经没了'; }})()""")
    print("  关掉以后计数 =", 停了)
    # contentWindow 这个对象还在，但里面的 __计数 已经没了 —— 正是文档被重置的证据
    断言(停了 is None or 停了 == "文档已经没了",
         "应用真的停了（原文档被销毁，里面的变量和定时器都没了）")

    print("\n=== 四、再抽出来，应该能重新加载并正常运行 ===")
    调.求值("(function(){var t=document.getElementById('签-贪吃蛇'); if(t) t.click(); return 1})()")
    time.sleep(2)
    重开 = 调.求值("""(function(){
      var f = document.querySelector('#纸-贪吃蛇 iframe');
      return JSON.stringify({
        当前: document.getElementById('纸-贪吃蛇').classList.contains('当前'),
        src: f ? (f.getAttribute('src') ? '有' : '空') : '没有',
        里层标题: (function(){ try { return f.contentDocument.title; } catch(e){ return '读不到'; } })()
      });})()""")
    print("  " + 重开)
    断言('"当前":true' in 重开 and '"src":"有"' in 重开, "再抽出来能重新加载")
    断言("贪吃蛇" in 重开, "里层文档真的打开了")

    数据 = (调.命令("Page.captureScreenshot", {"format": "png", "fromSurface": True}) or {}).get("result", {}).get("data")
    路 = os.path.join(输出, "抽走按钮.png")
    with open(路, "wb") as f:
        f.write(base64.b64decode(数据))
    print("  截图:", 路)
finally:
    进程.kill()
    time.sleep(0.4)
    shutil.rmtree(目录, ignore_errors=True)

print("\n失败", 失败, "项")
sys.exit(1 if 失败 else 0)
