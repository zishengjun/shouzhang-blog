# -*- coding: utf-8 -*-
"""验收：光标改用 静态/鼠标/*.cur 以后，按住 / 右键 / 拖选时不再掉回系统光标。

怎么验证「浏览器此刻用的是谁的鼠标」：
    读不到系统光标，只能验证我们这边：
      1. html 上的 cursor 值确实是 url(...箭头.cur)，且 .cur 能真的取到（状态 200 + image/x-icon）
      2. 第 2 号光标是钢笔，输入框是墨水 I 形（墨水.cur）
      3. 按住、右键、拖选以后 cursor 值**没变**（这正是以前 SVG 方案掉链子的地方：
         SVG 方案靠 JS 藏光标；现在不做任何 JS 接管，值本来就该一直不变）
      4. 没有残留的「藏光标」类 —— 说明已经不靠 JS 顶了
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


def 开(路径, 宽=1440, 高=900):
    端口 = T.找空闲端口()
    目录 = os.path.join(os.environ["TEMP"], "edge-真光标-%d" % 端口)
    shutil.rmtree(目录, ignore_errors=True)
    进程 = subprocess.Popen(
        [T.浏览器, "--headless=new", "--disable-gpu", "--hide-scrollbars",
         "--user-data-dir=" + 目录, "--remote-debugging-port=%d" % 端口,
         "--no-first-run", "--window-size=%d,%d" % (宽, 高),
         "http://127.0.0.1:8094" + urllib.parse.quote(路径)],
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
    调.求值("new Promise(function(r){if(document.readyState==='complete')r(1);else addEventListener('load',function(){r(1)})})")
    time.sleep(2)
    return 调, 进程, 目录


def 关(进程, 目录):
    进程.kill()
    time.sleep(0.4)
    shutil.rmtree(目录, ignore_errors=True)


def 鼠(调, 类型, x, y, 按钮="none", 按位=0):
    调.命令("Input.dispatchMouseEvent", {"type": 类型, "x": x, "y": y, "button": 按钮, "buttons": 按位, "clickCount": 1})


def 光标(调, 选择器="document.documentElement"):
    return 调.求值("getComputedStyle(%s).cursor" % 选择器)


# ---------------------------------------------------------------- 一、.cur 文件本身
for 名, 期望 in (("箭头", "箭头.cur"), ("钢笔", "钢笔.cur")):
    址 = "http://127.0.0.1:8094/静态/鼠标/" + 名 + ".cur"
    回 = urllib.request.urlopen(urllib.parse.quote(址, safe=":/"))
    数据 = 回.read()
    断言(回.status == 200 and len(数据) > 1000, "%s.cur 取得到（%d 字节）" % (名, len(数据)))
    断言(回.headers.get("Content-Type") == "image/x-icon",
         "%s.cur 的 Content-Type 是 image/x-icon（浏览器才肯当光标解码）：%s"
         % (名, 回.headers.get("Content-Type")))
    断言(数据[:4] == b"\x00\x00\x02\x00", "%s.cur 文件头正确（类型=2 光标）" % 名)

# ---------------------------------------------------------------- 二、页面上挂的是 .cur
调, 进程, 目录 = 开("/文章/")
try:
    根 = 光标(调)
    print("html 光标:", 根[:120])
    断言("箭头.cur" in urllib.parse.unquote(根), "html 上用的是 箭头.cur")
    断言("!important" not in 根, "cursor 值本身不带 !important（那是 CSS 标记，不该出现在计算值里）")

    链接 = 光标(调, "document.querySelector('.导航项')")
    断言("钢笔.cur" in urllib.parse.unquote(链接), "能点的地方是 钢笔.cur")

    输入 = 调.求值("""(function(){var e=document.querySelector('input[type=search],input[type=text],input:not([type]),textarea');
      return e ? getComputedStyle(e).cursor : 'NOINPUT';})()""")
    断言(输入 == "NOINPUT" or "墨水.cur" in urllib.parse.unquote(输入), "输入框是墨水 I 形：%s" % 输入)

    # 3. 按住 / 右键 / 拖选：值必须一直是同一个（.cur 不会被浏览器丢掉）
    基 = 光标(调)
    鼠(调, "mouseMoved", 700, 400)
    鼠(调, "mousePressed", 700, 400, "left", 1)
    time.sleep(0.25)
    按住中 = 光标(调)
    断言(按住中 == 基, "按住左键：光标值没变（还是 .cur）")

    # 真的拖一段，模拟选字
    for 步 in range(6):
        鼠(调, "mouseMoved", 700 + 步 * 12, 400 + 步 * 6, "left", 1)
        time.sleep(0.04)
    拖动中 = 光标(调)
    断言(拖动中 == 基, "拖选文字时：光标值没变")
    鼠(调, "mouseReleased", 780, 440, "left", 0)

    鼠(调, "mousePressed", 800, 450, "right", 2)
    time.sleep(0.15)
    右键中 = 光标(调)
    断言(右键中 == 基, "按下右键：光标值没变（以前 SVG 方案正是在这里掉回系统光标）")
    鼠(调, "mouseReleased", 800, 450, "right", 0)

    # 4. 不再靠 JS 接管
    断言(调.求值("!document.documentElement.classList.contains('藏光标')") is True,
         "没有「藏光标」这个类 —— 不再靠藏系统光标 + 自绘来兜")
    断言(调.求值("!document.querySelector('.鼠标身')") is True,
         "页面上没有自绘的鼠标元素了（.cur 自己就够了）")

    # 5. 只在有精确指针的设备上生效
    媒体 = 调.求值("""JSON.stringify({
      手机横: matchMedia('(hover: hover) and (pointer: fine)').matches,
      内联有media: !!document.querySelector('head style') && document.querySelector('head style').textContent.indexOf('hover:hover') >= 0
    })""")
    况 = json.loads(媒体)
    print("媒体查询:", 况)
    断言(况["内联有media"], "内联光标样式包在 @media (hover:hover) and (pointer:fine) 里")
finally:
    关(进程, 目录)

# ---------------------------------------------------------------- 三、写作后台、贪吃蛇、前缀入口
for 名, 址 in (
    ("写作后台登录", "/写/登录/"),
    ("网站空间", "/空间/"),
    ("贪吃蛇", "/静态/空间/贪吃蛇.html"),
):
    调, 进程, 目录 = 开(址)
    try:
        值 = 光标(调)
        断言("箭头.cur" in urllib.parse.unquote(值), "%s：箭头.cur 生效" % 名)
    finally:
        关(进程, 目录)

调, 进程, 目录 = 开("/文章/")
try:
    调.命令("Page.navigate", {"url": "http://127.0.0.1:8090/zisheng" + urllib.parse.quote("/文章/")})
    time.sleep(2.5)
    值 = 光标(调)
    解 = urllib.parse.unquote(值)
    断言("箭头.cur" in 解, "前缀入口：箭头.cur 生效")
    断言("/zisheng/静态/鼠标/" in 解, "前缀入口：.cur 地址带 /zisheng 前缀（不然 404）：%s" % 解[:90])
finally:
    关(进程, 目录)

print("失败", 失败, "项")
sys.exit(1 if 失败 else 0)
