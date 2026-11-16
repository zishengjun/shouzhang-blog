# -*- coding: utf-8 -*-
"""验收：跳转时第一时间就有网站光标（不再靠动一下鼠标才生效）。

两件事：
  1. 内联光标样式在 <head> 里、早于任何外链样式表 —— 和 HTML 一起到达就生效
  2. 新页面第一次能查样式的时候，光标就已经是网站的（不是系统光标）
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

失败 = 0


def 断言(条件, 说明):
    global 失败
    print(("PASS " if 条件 else "FAIL ") + 说明)
    if not 条件:
        失败 += 1


def 开(地址="about:blank", 宽=1440, 高=900):
    端口 = T.找空闲端口()
    目录 = os.path.join(os.environ["TEMP"], "edge-光标-%d" % 端口)
    shutil.rmtree(目录, ignore_errors=True)
    进程 = subprocess.Popen(
        [T.浏览器, "--headless=new", "--disable-gpu", "--hide-scrollbars",
         "--user-data-dir=" + 目录, "--remote-debugging-port=%d" % 端口,
         "--no-first-run", "--window-size=%d,%d" % (宽, 高),
         "http://127.0.0.1:8094" + urllib.parse.quote("/文章/")],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    T.等端口(端口)
    候选 = []
    for _ in range(60):
        with urllib.request.urlopen("http://127.0.0.1:%d/json" % 端口, timeout=10) as 回:
            页们 = json.loads(回.read().decode("utf-8"))
        候选 = [x for x in 页们 if x.get("type") == "page" and "127.0.0.1:8094" in (x.get("url") or "")]
        if 候选:
            break
        time.sleep(0.25)
    调 = T.调试器(候选[0]["webSocketDebuggerUrl"])
    调.命令("Emulation.setDeviceMetricsOverride", {"width": 宽, "height": 高, "deviceScaleFactor": 1, "mobile": False})
    return 调, 进程, 目录


def 关(进程, 目录):
    进程.kill()
    time.sleep(0.4)
    shutil.rmtree(目录, ignore_errors=True)


# ---------------------------------------------------------------- 一、内联样式的位置
调, 进程, 目录 = 开("about:blank")
try:
    for 路径 in ("/文章/", "/动态/", "/空间/", "/写/登录/"):
        调.命令("Page.navigate", {"url": "http://127.0.0.1:8094" + urllib.parse.quote(路径)})
        time.sleep(1.8)
        况 = json.loads(调.求值("""(function(){
          var 头们=[].slice.call(document.head.querySelectorAll('style'));
          var 内=头们.filter(function(s){return s.textContent.indexOf('cursor:url(')>=0})[0];
          var 外=document.head.querySelector('link[rel=stylesheet]');
          return JSON.stringify({
            有内联: !!内,
            在所有外链之前: !!(内 && 外 && (内.compareDocumentPosition(外) & Node.DOCUMENT_POSITION_FOLLOWING) > 0),
            是head里第一段样式: !!(内 && 内 === 头们[0]),
            html光标: getComputedStyle(document.documentElement).cursor.slice(0,30)
          });})()"""))
        print(路径, 况)
        断言(况["有内联"], "%s：head 里有内联光标样式" % 路径)
        断言(况["在所有外链之前"], "%s：内联光标排在外链样式之前" % 路径)
        断言(况["html光标"].startswith('url("data:image/svg+xml'), "%s：html 上已经是网站光标" % 路径)
finally:
    关(进程, 目录)

# ---------------------------------------------------------------- 二、跳转后第一次能查样式时，光标已经是网站的了
调, 进程, 目录 = 开("http://127.0.0.1:8094" + urllib.parse.quote("/文章/"))
try:
    调.求值("new Promise(function(r){if(document.readyState==='complete')r(1);else addEventListener('load',function(){r(1)})})")
    time.sleep(2)
    # 每次导航都装上「一能查就记录」的脚本：在 DOMContentLoaded 与第一帧里各记一次
    探测 = """
    window.__光标记录 = window.__光标记录 || [];
    function 记(哪){
      try { window.__光标记录.push([哪, getComputedStyle(document.documentElement).cursor.slice(0, 26)]); } catch(e){}
    }
    document.addEventListener('readystatechange', function(){ if (document.readyState === 'interactive') 记('DOM好'); });
    document.addEventListener('DOMContentLoaded', function(){ 记('DOMContentLoaded'); });
    requestAnimationFrame(function(){ 记('第一帧'); });
    """
    调.命令("Page.addScriptToEvaluateOnNewDocument", {"source": 探测})
    调.命令("Page.enable")
    # 真的点一次链接跳过去（走 书.js 的 0.21 秒延迟 + 视图过渡）
    调.求值("""(function(){var a=[].slice.call(document.querySelectorAll('.导航项')).filter(function(e){
        return e.textContent.indexOf('我的动态')>=0})[0]; a.click(); return 1})()""")
    time.sleep(2.2)
    记录 = 调.求值("JSON.stringify(window.__光标记录)")
    print("新页面上的记录:", 记录)
    断言(调.求值("decodeURIComponent(location.pathname)") == "/动态/", "确实跳到了 /动态/")
    条们 = json.loads(记录 or "[]")
    断言(len(条们) >= 2, "记录到了新页面最早的两个时刻")
    断言(all(v.startswith('url("data:image/svg') for _, v in 条们),
         "新页面从「DOM 就绪」到「第一帧」，光标一直是网站的（不是系统光标）")
finally:
    关(进程, 目录)

print("失败", 失败, "项")
sys.exit(1 if 失败 else 0)
