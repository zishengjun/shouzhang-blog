# -*- coding: utf-8 -*-
"""验收：活页环（位置、换页时开合）+ 全站鼠标（前台 / 写作后台登录页 / 贪吃蛇 / 前缀入口）。"""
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
from PIL import Image

输出目录 = r"F:\wwwroot\zisheng\备份\_截图"
失败 = 0


def 断言(条件, 说明):
    global 失败
    print(("PASS " if 条件 else "FAIL ") + 说明)
    if not 条件:
        失败 += 1


def 开(地址, 宽=1440, 高=900, 手机=False):
    端口 = T.找空闲端口()
    目录 = os.path.join(os.environ["TEMP"], "edge-活页-%d" % 端口)
    shutil.rmtree(目录, ignore_errors=True)
    进程 = subprocess.Popen(
        [T.浏览器, "--headless=new", "--disable-gpu", "--hide-scrollbars",
         "--user-data-dir=" + 目录, "--remote-debugging-port=%d" % 端口,
         "--no-first-run", "--window-size=%d,%d" % (宽, 高), 地址],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    T.等端口(端口)
    主机 = 地址.split("/")[2]
    候选 = []
    for _ in range(60):
        with urllib.request.urlopen("http://127.0.0.1:%d/json" % 端口, timeout=10) as 回:
            页们 = json.loads(回.read().decode("utf-8"))
        # 新配置目录会弹 Edge 的「同步浏览数据」页，只认目标那个标签页
        候选 = [x for x in 页们 if x.get("type") == "page" and 主机 in (x.get("url") or "")]
        if 候选:
            break
        time.sleep(0.25)
    调 = T.调试器(候选[0]["webSocketDebuggerUrl"])
    调.命令("Emulation.setDeviceMetricsOverride", {"width": 宽, "height": 高, "deviceScaleFactor": 1, "mobile": 手机})
    调.求值("new Promise(function(r){if(document.readyState==='complete')r(1);else addEventListener('load',function(){r(1)})})")
    time.sleep(2.2)
    return 进程, 目录, 调


def 关(进程, 目录):
    进程.kill()
    time.sleep(0.4)
    shutil.rmtree(目录, ignore_errors=True)


def 抓(调, 名, 裁=None, 放大=1):
    数据 = (调.命令("Page.captureScreenshot", {"format": "png", "fromSurface": True}) or {}).get("result", {}).get("data")
    路径 = os.path.join(输出目录, 名 + ".png")
    with open(路径, "wb") as 文件:
        文件.write(base64.b64decode(数据))
    if 裁:
        图 = Image.open(路径).crop(裁)
        if 放大 != 1:
            图 = 图.resize((图.width * 放大, 图.height * 放大), Image.LANCZOS)
        图.save(路径)
    return 路径


def 址(前缀, 路径):
    return 前缀 + urllib.parse.quote(路径)


本机 = "http://127.0.0.1:8094"
前缀机 = "http://127.0.0.1:8090/zisheng"

# ================================================================ 一、活页环
进程, 目录, 调 = 开(址(本机, "/文章/"))
try:
    环况 = json.loads(调.求值("""(function(){
      var 活=document.querySelector('.活页'), 侧=document.querySelector('.侧栏').getBoundingClientRect();
      var 环们=[].slice.call(document.querySelectorAll('.活页 .环')), 框=活.getBoundingClientRect();
      var 看得见=环们.filter(function(e){var r=e.getBoundingClientRect();return r.bottom<=框.bottom&&r.top>=框.top}).length;
      var 第一=环们[0].getBoundingClientRect();
      return JSON.stringify({显示:getComputedStyle(活).display, 看得见:看得见,
        环中:Math.round(第一.left+第一.width/2), 侧右:Math.round(侧.right),
        老线圈:getComputedStyle(document.querySelector('.整页'),'::after').display,
        开着:document.documentElement.classList.contains('环开')});})()"""))
    print(环况)
    断言(环况["显示"] == "flex" and 环况["看得见"] >= 15, "活页环显示出来了（看得见 %d 个）" % 环况["看得见"])
    断言(abs(环况["环中"] - 环况["侧右"]) <= 1, "环正好压在侧栏和纸页的接缝上")
    断言(环况["老线圈"] == "none", "老的螺旋线圈让位了")
    断言(环况["开着"] is False, "停在页面上时环是合着的（开书放完也合上了）")
    print("截图:", 抓(调, "活页_合上", (240, 260, 360, 420), 3))

    调.求值("document.documentElement.classList.add('环开'); 1")
    time.sleep(0.6)
    print("截图:", 抓(调, "活页_打开", (240, 260, 360, 420), 3))
    调.求值("document.documentElement.classList.remove('环开'); 1")
    time.sleep(0.6)

    # 点侧栏换页：旧页上环先打开，新页上过渡放完再合上
    调.求值("""(function(){var a=[].slice.call(document.querySelectorAll('.导航项')).filter(function(e){
        return e.textContent.indexOf('我的动态')>=0})[0]; a.click(); return 1})()""")
    time.sleep(0.08)
    断言(调.求值("document.documentElement.classList.contains('环开')") is True, "点了链接：环先打开")
    time.sleep(2.0)
    到了 = 调.求值("decodeURIComponent(location.pathname)")
    断言(到了 == "/动态/", "等一下以后真的跳过去了：%s" % 到了)
    断言(调.求值("document.documentElement.classList.contains('环开')") is False, "新页面铺好以后环合上了")
    断言(调.求值("!!document.querySelector('.活页 .环')") is True, "新页面上也有环")
finally:
    关(进程, 目录)

# ================================================================ 二、鼠标
# 现在是 .cur 方案：箭头.cur 平时、钢笔.cur 能点的、墨水.cur 打字
光标脚本 = """(function(){
  function 取(e){return e?getComputedStyle(e).cursor:'';}
  // 整页所有元素里，还有几个是系统光标（不是 .cur 开头）—— 这就是「来回跳」的来源
  var 系统的 = [].slice.call(document.querySelectorAll('body, body *')).filter(function(e){
    var v = 取(e); return v.indexOf('.cur') < 0 && v !== 'text';
  }).map(function(e){return e.tagName.toLowerCase()+'.'+[].slice.call(e.classList).join('.')+' → '+取(e)});
  var 框 = document.querySelector('input[type=text],input[type=search],input:not([type]),input[type=password],textarea');
  return JSON.stringify({
    根:取(document.documentElement).slice(0,120),
    链: decodeURIComponent(取(document.querySelector('a[href]'))).indexOf('钢笔.cur') >= 0,
    钮: decodeURIComponent(取(document.querySelector('button:not(:disabled)'))).indexOf('钢笔.cur') >= 0,
    钮里的字: decodeURIComponent(取(document.querySelector('button:not(:disabled) *'))).indexOf('钢笔.cur') >= 0,
    框: 框 ? /墨水\.cur/.test(decodeURIComponent(取(框))) : null,
    系统光标数: 系统的.length,
    系统光标例: 系统的.slice(0,5)
  });})()"""

for 名, 地址 in (
    ("前台·我的主页", 址(本机, "/文章/")),
    ("前台·网站空间", 址(本机, "/空间/")),
    ("写作后台登录", 址(本机, "/写/登录/")),
    ("贪吃蛇", 址(本机, "/静态/空间/贪吃蛇.html")),
    ("前缀入口·我的主页", 址(前缀机, "/文章/")),
    ("前缀入口·贪吃蛇", 址(前缀机, "/静态/空间/贪吃蛇.html")),
):
    进程, 目录, 调 = 开(地址)
    try:
        况 = json.loads(调.求值(光标脚本))
        print(名, 况)
        断言("箭头.cur" in urllib.parse.unquote(况["根"]), "%s：平时是星月箭头（.cur）" % 名)
        断言(况["系统光标数"] == 0, "%s：整页没有一处会变回系统光标（%d 处）" % (名, 况["系统光标数"]))
        if 名 != "贪吃蛇" and not 名.endswith("贪吃蛇"):
            断言(况["链"] or 况["钮"], "%s：能点的地方是钢笔尖（.cur）" % 名)
        if 况["框"] is not None:
            断言(况["框"], "%s：输入框是墨水 I 形" % 名)
    finally:
        关(进程, 目录)

# 网站空间商店里「还没做」的灰按钮：原来写死了 cursor: default，是最典型的「跳回系统光标」的地方
进程, 目录, 调 = 开(址(本机, "/空间/"))
try:
    调.求值("document.getElementById('签-商店').click(); 1")
    time.sleep(0.8)
    灰钮 = urllib.parse.unquote(调.求值("getComputedStyle(document.querySelector('.货钮.装过')).cursor") or "")
    断言("箭头.cur" in 灰钮,
         "商店里的灰按钮：是星月箭头（不是系统箭头，也不是钢笔尖 —— 点不了）")
    # 鼠标动效：点一下盖章、侧栏里移动放萤火虫
    调.命令("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": 700, "y": 400})
    调.命令("Input.dispatchMouseEvent", {"type": "mousePressed", "x": 700, "y": 400, "button": "left", "clickCount": 1})
    调.命令("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": 700, "y": 400, "button": "left", "clickCount": 1})
    time.sleep(0.15)
    断言(调.求值("document.querySelectorAll('.鼠标章').length") >= 1, "点一下：盖了一枚「梦」字小红章")
    for 步 in range(12):
        调.命令("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": 60 + 步 * 18, "y": 300 + 步 * 10})
        time.sleep(0.07)
    萤数 = 调.求值("document.querySelectorAll('.鼠标萤').length")
    断言(萤数 >= 3, "侧栏里移动：身后飘起萤火虫（%s 只）" % 萤数)
    print("截图:", 抓(调, "鼠标_萤火虫", (0, 180, 320, 520), 2))
    time.sleep(1.6)
    断言(调.求值("document.querySelectorAll('.鼠标章, .鼠标萤').length") == 0, "动效放完就删干净了，不攒元素")
finally:
    关(进程, 目录)

# ================================================================ 三、手机竖屏：保留横着的老线圈
进程, 目录, 调 = 开(址(本机, "/文章/"), 390, 844, 手机=True)
try:
    况 = json.loads(调.求值("""JSON.stringify({活页:getComputedStyle(document.querySelector('.活页')).display,
        老线圈:getComputedStyle(document.querySelector('.整页'),'::after').display})"""))
    print("手机竖屏", 况)
    断言(况["活页"] == "none" and 况["老线圈"] != "none", "手机竖屏：不用活页环，保留顶条下面横着的线圈")
finally:
    关(进程, 目录)

print("失败", 失败, "项")
sys.exit(1 if 失败 else 0)
