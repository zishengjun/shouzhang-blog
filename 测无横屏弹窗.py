# -*- coding: utf-8 -*-
"""验证「建议横屏浏览」全屏弹窗已经彻底去掉。

测什么：
    1. 手机上打开首页，DOM 里根本没有那个遮罩层
    2. 屏幕上第一眼就是内容（封面、标题真的可见），不是深色弹窗
    3. 页面上没有 .全站横屏提示 这块，也没有请求 横屏.css / 全站横屏.js
    4. 后台页面（/写/）同样没有
    5. 顺手确认转屏.js 的抽屉还能用（那是另一套东西，不能误伤）

跑法：
    python 测无横屏弹窗.py http://127.0.0.1:8099
"""
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from 截图 import 浏览器, 找空闲端口, 等端口, 调试器  # noqa: E402

import 配置 as 本机配置
用户名 = 本机配置.管理员["用户名"]
密码 = 本机配置.管理员["密码"]

基址 = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8099"

通过 = 0
失败 = 0


def 判(条件, 说明):
    global 通过, 失败
    if 条件:
        通过 += 1
        print("  ✓ " + 说明)
    else:
        失败 += 1
        print("  ✗ " + 说明)


def 主函数():
    端口 = 找空闲端口()
    目录 = os.path.join(os.environ["TEMP"], "edge-无弹窗-%d" % 端口)
    if os.path.isdir(目录):
        shutil.rmtree(目录, ignore_errors=True)

    进程 = subprocess.Popen(
        [
            浏览器, "--headless=new", "--disable-gpu", "--hide-scrollbars",
            "--user-data-dir=" + 目录, "--remote-debugging-port=%d" % 端口,
            "--no-first-run", "--window-size=390,844",
            基址 + "/",
        ],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    try:
        if not 等端口(端口):
            print("浏览器没起来")
            return 1
        time.sleep(4)
        with urllib.request.urlopen("http://127.0.0.1:%d/json" % 端口, timeout=10) as 回应:
            页们 = json.loads(回应.read().decode("utf-8"))
        候 = [x for x in 页们 if x.get("type") == "page" and not (x.get("url") or "").startswith("edge://")]
        调 = 调试器(候[0]["webSocketDebuggerUrl"])

        # 手机竖屏：这正是原来会弹窗的那种条件
        调.命令("Emulation.setDeviceMetricsOverride",
                 {"width": 390, "height": 844, "deviceScaleFactor": 2, "mobile": True})
        调.求值("location.reload()")
        time.sleep(4)

        print("【1】手机竖屏打开首页（原来是必定弹窗的场景）")
        查 = 调.求值(
            "(function(){"
            "var 弹=document.querySelector('.全站横屏提示');"
            "var 首=document.querySelector('.首屏');"
            "var 图=document.querySelector('.首屏图');"
            "var 欢迎=document.querySelector('.欢迎');"
            "function 看得见(e){if(!e)return false;"
            "  var b=e.getBoundingClientRect();var s=getComputedStyle(e);"
            "  return b.width>0&&b.height>0&&s.display!=='none'&&s.visibility!=='hidden'&&+s.opacity!==0;}"
            # 屏幕正中那一点，命中的是不是遮罩层
            "var 中点=document.elementFromPoint(innerWidth/2, innerHeight/2);"
            "return {"
            " 有弹窗: !!弹,"
            " 弹窗可见: 弹?getComputedStyle(弹).display!=='none':false,"
            " 首屏在: !!首, 首屏可见: 看得见(首),"
            " 封面可见: 看得见(图), 欢迎语可见: 看得见(欢迎),"
            " 中点标签: 中点?中点.tagName+'.'+(中点.className||''):'(空)',"
            " 脚本清单: Array.prototype.map.call(document.scripts,function(s){return s.src;})"
            "   .filter(function(u){return u;}).map(function(u){return u.split('/').pop();})"
            "};})()"
        )
        判(查.get("有弹窗") is False, "DOM 里没有 .全站横屏提示 这个遮罩层")
        判(查.get("弹窗可见") is False, "遮罩层没有显示出来")
        判(查.get("首屏可见") is True, "封面区块第一眼就可见")
        判(查.get("封面可见") is True, "背景大图渲染出来了")
        判(查.get("欢迎语可见") is True, "「欢迎来访」文字可见")
        判("全站横屏" not in str(查.get("中点标签")),
           "屏幕正中命中的是内容，不是遮罩（实际 %s）" % 查.get("中点标签"))

        脚本们 = 查.get("脚本清单") or []
        判(not any("全站横屏" in str(x) for x in 脚本们),
           "不再加载 全站横屏.js（实际加载 %d 个脚本）" % len(脚本们))
        调.求值("1")
        样式们 = 调.求值(
            "Array.prototype.map.call(document.querySelectorAll('link[rel=stylesheet]'),"
            "function(l){return l.href.split('/').pop();})"
        )
        判(not any("横屏" in str(x) for x in (样式们 or [])),
           "不再加载 横屏.css")

        print("【2】确认没误伤：转屏.js 的抽屉还在")
        调.求值("location.href = %s" % json.dumps(基址 + "/文章/"))
        time.sleep(3.5)
        抽屉 = 调.求值(
            "(function(){var 钮=document.getElementById('抽屉钮');"
            "if(!钮)return {有钮:false};"
            "钮.click();"
            "var 开=document.documentElement.classList.contains('抽屉开');"
            "return {有钮:true, 能开抽屉:开};})()"
        )
        判(抽屉.get("有钮") is True, "手机上顶栏的抽屉按钮还在")
        判(抽屉.get("能开抽屉") is True, "点一下能拉开侧栏抽屉（转屏.js 正常）")

        print("【3】后台 /写/ 也不能有那个弹窗")
        调.求值("location.href = %s" % json.dumps(基址 + "/写/登录/"))
        time.sleep(3.5)
        后台查 = 调.求值(
            "(function(){return {有弹窗: !!document.querySelector('.全站横屏提示'),"
            " 有脚本: Array.prototype.some.call(document.scripts,function(s){"
            "   return (s.src||'').indexOf('全站横屏')>=0;})};})()"
        )
        判(后台查.get("有弹窗") is False, "后台登录页没有遮罩弹窗")
        判(后台查.get("有脚本") is False, "后台不加载 全站横屏.js")

        调.关()
        print()
        print("=" * 50)
        print("通过 %d 项，失败 %d 项" % (通过, 失败))
        print("=" * 50)
        return 0 if 失败 == 0 else 1
    finally:
        try:
            进程.kill()
        except Exception:
            pass
        time.sleep(0.4)
        shutil.rmtree(目录, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(主函数())
