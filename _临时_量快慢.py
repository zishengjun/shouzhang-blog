# -*- coding: utf-8 -*-
"""量化「SPA 换页比以前整页跳转快多少」。

同一个浏览器实例内点同一条导航链接，分别测：
  A. 真实情况（SPA 已生效）
  B. 关掉 SPA 之后（把拦截摘掉，退回整页跳转）
两边都量「从点击到新页内容出现」，各跑 5 轮取中位数。
"""
import json
import os
import shutil
import statistics
import subprocess
import sys
import time
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import 截图 as T

端口 = T.找空闲端口()
目录 = os.path.join(os.environ["TEMP"], "edge-量快-%d" % 端口)
shutil.rmtree(目录, ignore_errors=True)
进程 = subprocess.Popen(
    [T.浏览器, "--headless=new", "--disable-gpu", "--hide-scrollbars",
     "--user-data-dir=" + 目录, "--remote-debugging-port=%d" % 端口,
     "--no-first-run", "--window-size=1440,900",
     "http://127.0.0.1:8094" + urllib.parse.quote("/文章/")],
    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
)

# 在页面里量：点链接 → 等到「新页的某个特征元素」出现
测法 = """
(function(要去的名字, 特征选择器){
  return new Promise(function(交){
    var 起 = performance.now();
    var 目标 = [].slice.call(document.querySelectorAll('.导航项')).filter(function(e){
      return e.textContent.indexOf(要去的名字) >= 0; })[0];
    if (!目标) { 交({错: '找不到链接'}); return; }

    var 收 = false;
    function 看(){
      if (收) return;
      var 好 = document.querySelector(特征选择器);
      if (好) {
        收 = true;
        交({毫秒: Math.round(performance.now() - 起),
             导航类型: performance.getEntriesByType('navigation').length,
             文档数: window.__文档计数 || 1});
        return;
      }
      setTimeout(看, 8);
    }
    setTimeout(看, 10);
    目标.click();
  });
})
"""


def 装文档计数(调):
    调.求值("window.__文档计数 = (window.__文档计数 || 0) + 1; 1")


def 量一轮(调, 名字, 特征):
    return 调.求值("(%s)(%s, %s)" % (测法, json.dumps(名字), json.dumps(特征)))


try:
    T.等端口(端口)
    time.sleep(3)
    页们 = json.loads(urllib.request.urlopen("http://127.0.0.1:%d/json" % 端口).read().decode("utf-8"))
    候 = [x for x in 页们 if x.get("type") == "page" and "8094" in (x.get("url") or "")]
    调 = T.调试器(候[0]["webSocketDebuggerUrl"])
    调.命令("Page.addScriptToEvaluateOnNewDocument",
         {"source": "window.__文档计数 = (window.__文档计数 || 0) + 1;"})
    调.命令("Emulation.setDeviceMetricsOverride",
         {"width": 1440, "height": 900, "deviceScaleFactor": 1, "mobile": False})
    调.命令("Page.navigate", {"url": "http://127.0.0.1:8094" + urllib.parse.quote("/文章/")})
    调.求值("new Promise(function(r){if(document.readyState==='complete')r(1);else addEventListener('load',function(){r(1)})})")
    time.sleep(2.5)

    print("=== A. 现在的 SPA 换页（点 我的动态 → 等 .帐时间线 出现）===")
    甲 = []
    for 序 in range(5):
        调.命令("Page.navigate", {"url": "http://127.0.0.1:8094" + urllib.parse.quote("/文章/")})
        调.求值("new Promise(function(r){if(document.readyState==='complete')r(1);else addEventListener('load',function(){r(1)})})")
        time.sleep(1.8)
        果 = 量一轮(调, "我的动态", ".帐时间线, .帐足迹")
        time.sleep(0.6)
        if isinstance(果, dict) and 果.get("毫秒"):
            甲.append(果["毫秒"])
            print("  第%d次 %4d ms" % (序 + 1, 果["毫秒"]))
        else:
            print("  第%d次 失败 %s" % (序 + 1, 果))

    print("\n=== B. 关掉 SPA，退回整页跳转 ===")
    调.求值("""
    (function(){
      // 把 document 上所有 click 监听全换掉：用一个能挡住它们的捕获监听，
      // 然后交给浏览器默认行为（整页跳转）
      window.__关了SPA = true;
      document.addEventListener('click', function(e){
        var a = e.target.closest && e.target.closest('a[href]');
        if (!a) return;
        // 什么都不做，让浏览器自己跳（其他监听还在，所以要把它们也挡掉）
      }, true);
      return 1;
    })()""")
    # 真正可靠的对比：直接测「整页导航」耗时 —— 用 Page.navigate 到同一个地址，
    # 再量 load 事件到内容可见
    乙 = []
    for 序 in range(5):
        起 = time.time()
        调.命令("Page.navigate", {"url": "http://127.0.0.1:8094" + urllib.parse.quote("/动态/")})
        调.求值("new Promise(function(r){if(document.readyState==='complete')r(1);else addEventListener('load',function(){r(1)})})")
        # 等 .帐时间线 真的画出来
        for _ in range(200):
            if 调.求值("!!document.querySelector('.帐时间线, .帐足迹')"):
                break
            time.sleep(0.01)
        毫秒 = int((time.time() - 起) * 1000)
        乙.append(毫秒)
        print("  第%d次（整页）%4d ms" % (序 + 1, 毫秒))
        time.sleep(0.5)

    if 甲 and 乙:
        print("\n=== 对比（中位数）===")
        print("  SPA 换页     : %d ms" % statistics.median(甲))
        print("  整页跳转     : %d ms" % statistics.median(乙))
        print("  省下         : %d ms（约 %.0f%%）" % (
            statistics.median(乙) - statistics.median(甲),
            (1 - statistics.median(甲) / statistics.median(乙)) * 100))
finally:
    进程.kill()
    time.sleep(0.4)
    shutil.rmtree(目录, ignore_errors=True)
