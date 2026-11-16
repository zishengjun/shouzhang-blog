# -*- coding: utf-8 -*-
"""验收第五版网站空间（档案袋 + 索引签切换）：结构、切换、收起、前缀地址，顺手截图。"""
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
os.makedirs(输出目录, exist_ok=True)


def 开(地址, 宽, 高):
    端口 = T.找空闲端口()
    目录 = os.path.join(os.environ["TEMP"], "edge-档案袋-%d" % 端口)
    shutil.rmtree(目录, ignore_errors=True)
    进程 = subprocess.Popen(
        [T.浏览器, "--headless=new", "--disable-gpu", "--hide-scrollbars",
         "--user-data-dir=" + 目录, "--remote-debugging-port=%d" % 端口,
         "--no-first-run", "--window-size=%d,%d" % (宽, 高), 地址],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    T.等端口(端口)
    time.sleep(4)
    with urllib.request.urlopen("http://127.0.0.1:%d/json" % 端口, timeout=10) as 回:
        页们 = json.loads(回.read().decode("utf-8"))
    候选 = [x for x in 页们 if x.get("type") == "page" and "空间" in urllib.parse.unquote(x.get("url") or "")]
    调 = T.调试器((候选 or 页们)[0]["webSocketDebuggerUrl"])
    调.命令("Emulation.setDeviceMetricsOverride", {"width": 宽, "height": 高, "deviceScaleFactor": 1, "mobile": 宽 < 600})
    调.求值("new Promise(function(r){if(document.readyState==='complete')r(1);else addEventListener('load',function(){r(1)})})")
    # 竖屏手机先点掉「横过来看」提示
    调.求值("(function(){var b=document.getElementById('转屏跳过');if(b&&b.offsetParent)b.click();return 1})()")
    time.sleep(2)
    return 进程, 目录, 调


def 关(进程, 目录):
    进程.kill()
    time.sleep(0.4)
    shutil.rmtree(目录, ignore_errors=True)


def 抓(调, 名):
    回 = 调.命令("Page.captureScreenshot", {"format": "png", "fromSurface": True})
    数据 = (回 or {}).get("result", {}).get("data")
    路径 = os.path.join(输出目录, 名 + ".png")
    with open(路径, "wb") as 文件:
        文件.write(base64.b64decode(数据))
    return 路径


状态脚本 = """(function(){
  var 当前签 = document.querySelector('.签.当前');
  var 当前纸 = document.querySelectorAll('.纸.当前');
  var 框 = document.querySelector('#纸-贪吃蛇 iframe');
  var 袋 = document.getElementById('袋面').getBoundingClientRect();
  var 纸 = document.querySelector('.纸.当前');
  var 面 = 纸 ? 纸.querySelector('.纸面').getBoundingClientRect() : null;
  var 签们 = [].slice.call(document.querySelectorAll('.签')).map(function(e){
    var r = e.getBoundingClientRect(); return [e.dataset.纸, Math.round(r.left), Math.round(r.right)];
  });
  return JSON.stringify({
    签数: document.querySelectorAll('.签').length,
    签们: 签们,
    当前签: 当前签 ? 当前签.dataset.纸 : null,
    当前纸数: 当前纸.length,
    袋正: document.getElementById('袋正').textContent,
    蛇地址: 框 ? 框.getAttribute('src') : null,
    袋顶: Math.round(袋.top),
    纸面底: 面 ? Math.round(面.bottom) : null,
    收起: document.getElementById('纸叠').classList.contains('收起'),
    扣: document.getElementById('绕线扣').getAttribute('aria-pressed'),
    横向溢出: document.documentElement.scrollWidth > innerWidth
  });
})()"""

失败 = 0


def 断言(条件, 说明):
    global 失败
    print(("PASS " if 条件 else "FAIL ") + 说明)
    if not 条件:
        失败 += 1


# ---------------------------------------------------------------- 电脑
进程, 目录, 调 = 开("http://127.0.0.1:8094/%E7%A9%BA%E9%97%B4/", 1440, 900)
try:
    # 贪吃蛇不再自带：先从商店装上，再往下测
    调.求值("""(function(){
      var b = document.querySelector('[data-装="贪吃蛇"]');
      if (b) b.click(); return 1;})()""")
    time.sleep(2.5)
    状态 = json.loads(调.求值(状态脚本))
    print(状态)
    断言(状态["当前签"] == "贪吃蛇" and 状态["当前纸数"] == 1, "默认抽出贪吃蛇，且只有一张当前纸")
    断言(urllib.parse.unquote(状态["蛇地址"] or "").endswith("/静态/空间/贪吃蛇.html"), "iframe 地址走 static()")
    断言(状态["纸面底"] is not None and 状态["纸面底"] <= 状态["袋顶"], "纸面内容没被袋子盖住")
    断言(not 状态["横向溢出"], "没有横向溢出")
    print("截图:", 抓(调, "档案袋A_默认"))

    调.求值("document.getElementById('签-商店').click(); 1")
    time.sleep(1.2)
    状态 = json.loads(调.求值(状态脚本))
    断言(状态["当前签"] == "商店" and 状态["当前纸数"] == 1 and "空间商店" in 状态["袋正"], "点签切到商店")
    print("截图:", 抓(调, "档案袋B_商店"))

    # 滚轮在袋子上往下滚 → 循环回第一张
    调.求值("""(function(){var 袋=document.getElementById('袋面');
      袋.dispatchEvent(new WheelEvent('wheel',{deltaY:120,bubbles:true,cancelable:true}));return 1})()""")
    time.sleep(1.0)
    状态 = json.loads(调.求值(状态脚本))
    断言(状态["当前签"] == "贪吃蛇", "滚轮换纸（商店 → 循环回贪吃蛇）")

    调.求值("document.getElementById('绕线扣').click(); 1")
    time.sleep(1.2)
    状态 = json.loads(调.求值(状态脚本))
    断言(状态["收起"] and 状态["扣"] == "true" and 状态["当前纸数"] == 0, "绕线扣收起")
    print("截图:", 抓(调, "档案袋C_收起"))

    调.求值("document.getElementById('签-贪吃蛇').click(); 1")
    time.sleep(1.2)
    状态 = json.loads(调.求值(状态脚本))
    断言(not 状态["收起"] and 状态["当前签"] == "贪吃蛇", "收起后点签又抽出来")

    调.求值("document.getElementById('标换纸').click(); 1")
    time.sleep(0.6)
    print("截图:", 抓(调, "档案袋D_换纸"))
    调.求值("localStorage.removeItem('空间.衬纸'); 1")
finally:
    关(进程, 目录)

# ---------------------------------------------------------------- /zisheng 前缀入口
进程, 目录, 调 = 开("http://127.0.0.1:8090/zisheng/%E7%A9%BA%E9%97%B4/", 1366, 768)
try:
    # 贪吃蛇不再自带：先从商店装上
    调.求值("""(function(){
      var b = document.querySelector('[data-装="贪吃蛇"]');
      if (b) b.click(); return 1;})()""")
    time.sleep(2.5)
    状态 = json.loads(调.求值(状态脚本))
    断言((状态["蛇地址"] or "").startswith("/zisheng/"), "前缀入口 iframe 地址带 /zisheng：%s" % 状态["蛇地址"])
    蛇加载 = 调.求值("(function(){try{return document.querySelector('#纸-贪吃蛇 iframe').contentDocument.title}catch(e){return 'ERR '+e}})()")
    断言(蛇加载 == "贪吃蛇", "前缀入口贪吃蛇真的加载出来了：%s" % 蛇加载)
    print("截图:", 抓(调, "档案袋E_笔记本"))
finally:
    关(进程, 目录)

# ---------------------------------------------------------------- 手机横 / 竖
for 宽, 高, 名 in ((844, 390, "档案袋F_手机横"), (390, 844, "档案袋G_手机竖")):
    进程, 目录, 调 = 开("http://127.0.0.1:8094/%E7%A9%BA%E9%97%B4/", 宽, 高)
    try:
        状态 = json.loads(调.求值(状态脚本))
        断言(not 状态["横向溢出"], "%s 没有横向溢出" % 名)
        print("截图:", 抓(调, 名))
    finally:
        关(进程, 目录)

print("失败", 失败, "项")
sys.exit(1 if 失败 else 0)
