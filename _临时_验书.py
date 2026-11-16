# -*- coding: utf-8 -*-
"""验收：网站空间的「铺满 / 整本」两级全屏 + 全站翻书过渡、翻页角、开书。"""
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

输出目录 = r"F:\wwwroot\zisheng\备份\_截图"
根址 = "http://127.0.0.1:8094"
失败 = 0


def 断言(条件, 说明):
    global 失败
    print(("PASS " if 条件 else "FAIL ") + 说明)
    if not 条件:
        失败 += 1


def 开(路径, 宽=1440, 高=900):
    端口 = T.找空闲端口()
    目录 = os.path.join(os.environ["TEMP"], "edge-书-%d" % 端口)
    shutil.rmtree(目录, ignore_errors=True)
    进程 = subprocess.Popen(
        [T.浏览器, "--headless=new", "--disable-gpu", "--hide-scrollbars",
         "--user-data-dir=" + 目录, "--remote-debugging-port=%d" % 端口,
         "--no-first-run", "--window-size=%d,%d" % (宽, 高), 根址 + urllib.parse.quote(路径)],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    T.等端口(端口)
    # 新配置目录会弹 Edge 的「同步浏览数据」页，只认本站那个标签页
    候选 = []
    for _ in range(40):
        with urllib.request.urlopen("http://127.0.0.1:%d/json" % 端口, timeout=10) as 回:
            页们 = json.loads(回.read().decode("utf-8"))
        候选 = [x for x in 页们 if x.get("type") == "page" and "127.0.0.1:8094" in (x.get("url") or "")]
        if 候选:
            break
        time.sleep(0.25)
    调 = T.调试器(候选[0]["webSocketDebuggerUrl"])
    调.命令("Emulation.setDeviceMetricsOverride", {"width": 宽, "height": 高, "deviceScaleFactor": 1, "mobile": False})
    return 进程, 目录, 调


def 等加载(调, 秒=1.5):
    调.求值("new Promise(function(r){if(document.readyState==='complete')r(1);else addEventListener('load',function(){r(1)})})")
    time.sleep(秒)


def 抓(调, 名):
    回 = 调.命令("Page.captureScreenshot", {"format": "png", "fromSurface": True})
    数据 = (回 or {}).get("result", {}).get("data")
    if not 数据:
        return None
    路径 = os.path.join(输出目录, 名 + ".png")
    with open(路径, "wb") as 文件:
        文件.write(base64.b64decode(数据))
    return 路径


def 关(进程, 目录):
    进程.kill()
    time.sleep(0.4)
    shutil.rmtree(目录, ignore_errors=True)


# ================================================================ 一、网站空间两级全屏
进程, 目录, 调 = 开("/空间/")
try:
    等加载(调, 2.2)
    # 开书动画只有 0.6 秒，等加载完再看：会话里记下了「翻开过」，类也已经摘掉
    开书 = 调.求值("sessionStorage.getItem('书.翻开过') === '1'")
    断言(开书 is True, "第一次打开：记下了「翻开过」（开书动画放过）")
    断言(调.求值("document.documentElement.classList.contains('开书')") is False, "开书动画放完类被摘掉")

    量 = """(function(){
      var 袋=document.getElementById('袋面'), 主=document.querySelector('.主区'),
          纸=document.querySelector('.纸.当前'), 侧=document.querySelector('.侧栏');
      var 主r=主.getBoundingClientRect(), 纸r=纸.getBoundingClientRect();
      return JSON.stringify({档:document.getElementById('空间').dataset.档,
        整本:document.documentElement.classList.contains('整本'),
        袋透明:getComputedStyle(袋).opacity, 纸底:Math.round(纸r.bottom), 主底:Math.round(主r.bottom),
        纸左:Math.round(纸r.left), 纸右:Math.round(纸r.right), 主左:Math.round(主r.left), 主右:Math.round(主r.right),
        侧右:Math.round(侧.getBoundingClientRect().right), 宽:innerWidth});
    })()"""
    零 = json.loads(调.求值(量))
    print("袋里:", 零)
    断言(零["档"] == "0" and float(零["袋透明"]) == 1, "默认是「袋里」，袋子在")

    调.求值("document.querySelector('.铺档[data-档=\"1\"]').click(); 1")
    time.sleep(0.25)
    print("截图:", 抓(调, "全屏1_过程中"))
    time.sleep(0.8)
    一 = json.loads(调.求值(量))
    print("铺满:", 一)
    断言(一["档"] == "1" and float(一["袋透明"]) == 0, "铺满：袋子收走")
    断言(abs(一["纸底"] - 一["主底"]) <= 2, "铺满：纸一直铺到主区底边")
    断言(一["侧右"] > 200, "铺满：侧栏还在")
    print("截图:", 抓(调, "全屏2_铺满"))

    调.求值("document.querySelector('.铺档[data-档=\"2\"]').click(); 1")
    time.sleep(0.3)
    print("截图:", 抓(调, "全屏3_过程中"))
    time.sleep(0.8)
    二 = json.loads(调.求值(量))
    print("整本:", 二)
    断言(二["整本"] and 二["侧右"] <= 0, "整本：侧栏滑出屏幕")
    断言(二["纸左"] <= 12 and 二["宽"] - 二["纸右"] <= 12, "整本：纸几乎铺满整个窗口")
    print("截图:", 抓(调, "全屏4_整本"))

    调.求值("document.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true})); 1")
    time.sleep(0.9)
    断言(json.loads(调.求值(量))["档"] == "1", "Esc：整本退回铺满")
    调.求值("document.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true})); 1")
    time.sleep(0.9)
    回零 = json.loads(调.求值(量))
    断言(回零["档"] == "0" and float(回零["袋透明"]) == 1 and 回零["侧右"] > 200, "再 Esc：回到袋里，侧栏回来")
finally:
    关(进程, 目录)

# ================================================================ 二、翻书过渡
进程, 目录, 调 = 开("/文章/")
try:
    等加载(调, 2.4)
    支持 = 调.求值("CSS.supports('selector(:active-view-transition-type(向后))') && 'onpagereveal' in window")
    断言(支持 is True, "浏览器支持跨页面视图过渡 + 过渡类型")
    角 = json.loads(调.求值("""JSON.stringify((function(){var a=document.querySelector('.书角');
        return a?{有:true,去:decodeURIComponent(new URL(a.href).pathname),字:a.textContent}:{有:false}})())"""))
    print("翻页角:", 角)
    断言(角["有"] and 角["去"] == "/动态/", "我的主页右下角有翻页角，指向下一栏「我的动态」")
    print("截图:", 抓(调, "书0_主页"))

    # 向前：点侧栏「我的动态」，在过渡进行中截图
    调.求值("""(function(){var a=[].slice.call(document.querySelectorAll('.导航项')).filter(function(e){
        return e.textContent.indexOf('我的动态')>=0})[0]; a.click(); return 1})()""")
    time.sleep(0.15)
    print("截图(翻页中·向前):", 抓(调, "书1_向前翻页中"))
    time.sleep(1.6)
    地址 = 调.求值("decodeURIComponent(location.pathname)")
    断言(地址 == "/动态/", "跳到了 /动态/")

    # 向后：点「首页」
    调.求值("""(function(){var a=document.querySelectorAll('.导航项')[0]; a.click(); return 1})()""")
    time.sleep(0.15)
    print("截图(翻页中·向后):", 抓(调, "书2_向后翻页中"))
    time.sleep(1.6)
    断言(调.求值("decodeURIComponent(location.pathname)") == "/", "跳回了首页")
    断言(调.求值("document.documentElement.classList.contains('开书')") is False, "同一会话里第二页不再开书")
    print("截图:", 抓(调, "书3_首页"))
finally:
    关(进程, 目录)

print("失败", 失败, "项")
sys.exit(1 if 失败 else 0)
