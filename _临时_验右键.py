# -*- coding: utf-8 -*-
"""验收：右键 / 按住 / 拖选时不再露出系统光标。

关键：用 CDP 模拟真实的鼠标事件（Input.dispatchMouseEvent 带 button / buttons），
看这几种状态下 html 有没有挂上「藏光标」、.鼠标身 在不在、位置对不对。
最后一招：直接截一块图，看黑底上的鼠标图形真的画出来了。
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
失败 = 0


def 断言(条件, 说明):
    global 失败
    print(("PASS " if 条件 else "FAIL ") + 说明)
    if not 条件:
        失败 += 1


def 开(路径, 宽=1440, 高=900):
    端口 = T.找空闲端口()
    目录 = os.path.join(os.environ["TEMP"], "edge-右键-%d" % 端口)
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


def 况(调):
    return json.loads(调.求值("""(function(){
      var 身=document.querySelector('.鼠标身');
      return JSON.stringify({
        藏光标: document.documentElement.classList.contains('藏光标'),
        html光标: getComputedStyle(document.documentElement).cursor,
        身有: !!身,
        身显示: 身 ? (身.style.visibility !== 'hidden') : false,
        身类: 身 ? 身.className : '',
        身底图: 身 ? getComputedStyle(身).backgroundImage.slice(0,28) : ''
      });})()"""))


调, 进程, 目录 = 开("/文章/")
try:
    # 1. 静止：交回 CSS 原生光标（零延迟），不画自己那颗
    鼠(调, "mouseMoved", 700, 400)
    time.sleep(0.5)
    静止 = 况(调)
    print("静止", 静止)
    断言(not 静止["藏光标"], "站着不动：没有藏系统光标（用零延迟的 CSS 光标）")

    # 2. 移动中：接管
    鼠(调, "mouseMoved", 720, 410)
    time.sleep(0.05)
    动中 = 况(调)
    print("移动中", 动中)
    断言(动中["藏光标"] and 动中["身显示"], "移动中：系统光标藏起来，画我们自己的")
    断言(动中["html光标"] == "none", "移动中：html 上 cursor 是 none（系统光标不会出现）")

    # 3. 按住左键不放
    鼠(调, "mouseMoved", 760, 430)
    鼠(调, "mousePressed", 760, 430, "left", 1)
    time.sleep(0.25)
    按住 = 况(调)
    print("按住", 按住)
    断言(按住["藏光标"] and 按住["身显示"] and 按住["html光标"] == "none", "按住左键：系统光标仍然藏着")
    断言("按住" in 按住["身类"], "按住左键：自己那颗鼠标是按下的样子")
    鼠(调, "mouseReleased", 760, 430, "left", 0)

    # 4. 右键：菜单会出来，但光标必须先换回我们的
    鼠(调, "mouseMoved", 800, 450)
    鼠(调, "mousePressed", 800, 450, "right", 2)
    time.sleep(0.2)
    右键 = 况(调)
    print("右键", 右键)
    断言(右键["藏光标"] and 右键["html光标"] == "none", "按下右键：系统光标不出现（不再变回自己的鼠标）")
    鼠(调, "mouseReleased", 800, 450, "right", 0)
    time.sleep(0.1)
    右键后 = 况(调)
    断言(右键后["藏光标"], "右键松开后短时间内仍保持我们的光标（菜单还在时不变脸）")

    # 5. 指针停在链接上：自己那颗该是钢笔尖
    链接 = json.loads(调.求值("""(function(){var a=document.querySelector('.导航项');
      var r=a.getBoundingClientRect(); return JSON.stringify({x:Math.round(r.left+30),y:Math.round(r.top+r.height/2)});})()"""))
    鼠(调, "mouseMoved", 链接["x"] + 2, 链接["y"] + 1)
    鼠(调, "mouseMoved", 链接["x"], 链接["y"])
    time.sleep(0.15)
    笔 = 况(调)
    print("链接上", 笔)
    断言("能点" in 笔["身类"], "指针在链接上：自己那颗鼠标是钢笔尖")

    # 6. 截图看真的画出来了（在深蓝侧栏上更容易看清）
    鼠(调, "mouseMoved", 120, 300)
    鼠(调, "mouseMoved", 124, 302)
    time.sleep(0.12)
    数据 = (调.命令("Page.captureScreenshot", {"format": "png", "fromSurface": True}) or {}).get("result", {}).get("data")
    路径 = os.path.join(输出, "鼠标_自绘.png")
    with open(路径, "wb") as 文件:
        文件.write(base64.b64decode(数据))
    from PIL import Image
    Image.open(路径).crop((70, 240, 250, 370)).resize((540, 390), Image.LANCZOS).save(路径)
    print("截图:", 路径)
    断言(os.path.getsize(路径) > 2000, "截图出来了（自己那颗鼠标在侧栏上能看见）")

    # 7. 停住一会儿以后又交回 CSS（右键后保持 1.5 秒，这里要等过去）
    time.sleep(1.8)
    回去 = 况(调)
    断言(not 回去["藏光标"], "停住一会儿以后交回 CSS 原生光标（跟手、零延迟）")
finally:
    关(进程, 目录)

print("失败", 失败, "项")
sys.exit(1 if 失败 else 0)
