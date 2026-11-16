# -*- coding: utf-8 -*-
"""量跳转过程中 .cur 有没有被重新请求 —— 重新请求就有「光标还没到」的空窗期。"""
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

端口 = T.找空闲端口()
目录 = os.path.join(os.environ["TEMP"], "edge-请求-%d" % 端口)
shutil.rmtree(目录, ignore_errors=True)
进程 = subprocess.Popen(
    [T.浏览器, "--headless=new", "--disable-gpu", "--hide-scrollbars",
     "--user-data-dir=" + 目录, "--remote-debugging-port=%d" % 端口,
     "--no-first-run", "--window-size=1440,900",
     "http://127.0.0.1:8094/" + urllib.parse.quote("首页/")],
    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
)
try:
    T.等端口(端口)
    time.sleep(3)
    候选 = []
    for _ in range(60):
        with urllib.request.urlopen("http://127.0.0.1:%d/json" % 端口, timeout=10) as 回:
            页们 = json.loads(回.read().decode("utf-8"))
        候选 = [x for x in 页们 if x.get("type") == "page" and "127.0.0.1:8094" in (x.get("url") or "")]
        if 候选:
            break
        time.sleep(0.25)
    调 = T.调试器(候选[0]["webSocketDebuggerUrl"])
    调.命令("Page.enable")
    调.命令("Network.enable")
    time.sleep(2)

    # 记录跳转以后的网络请求
    调.求值("window.__请求 = []; 1")
    # 用 PerformanceObserver 拿资源时序，比 Network 事件好取
    记录 = """
    window.__curs = [];
    (function(){
      var 观察 = new PerformanceObserver(function(列){
        列.getEntries().forEach(function(e){
          if (e.name.indexOf('.cur') >= 0) window.__curs.push({名:e.name, 类型:e.initiatorType, 传输:e.transferSize, 解码:e.decodedBodySize});
        });
      });
      观察.observe({entryTypes:['resource']});
    })();
    """
    for 路径 in ("/文章/", "/空间/", "/动态/"):
        调.命令("Page.addScriptToEvaluateOnNewDocument", {"source": 记录})
        调.命令("Page.navigate", {"url": "http://127.0.0.1:8094" + urllib.parse.quote(路径)})
        time.sleep(2.5)
        值 = 调.求值("JSON.stringify(window.__curs || [])")
        print(路径, "→ .cur 请求:", 值)

    # 再看缓存头：第二次访问同一个 .cur，浏览器还会不会真的去要
    print("\n=== 直接看响应头 ===")
    回 = urllib.request.urlopen(urllib.parse.quote(
        "http://127.0.0.1:8094/静态/鼠标/箭头.cur", safe=":/"))
    头 = dict(回.headers)
    for k in ("Cache-Control", "Expires", "ETag", "Last-Modified", "Content-Type"):
        print("  %-14s %s" % (k, 头.get(k, "（没有）")))
    print("\n没有 Cache-Control → 浏览器每次导航都可能重新验证这个 4KB 文件，")
    print("在它回来之前，光标就是系统光标。")
finally:
    进程.kill()
    time.sleep(0.4)
    shutil.rmtree(目录, ignore_errors=True)
