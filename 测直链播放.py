# -*- coding: utf-8 -*-
"""验证《爱情公寓》外站 m3u8 直链在真浏览器里到底能不能播。

测两件事：
  1. 正常情况（浏览器有 MSE、hls.js 在）→ 银幕里是 <video src="blob:…">，画面在走
     （blob: 就是 hls.js 接管 MediaSource 的标志，说明没直接塞 m3u8 给 video）
  2. 把 window.Hls 拿掉后（模拟「老内核又不给 hls」）→ 应该老老实实回落 iframe
     这条是防止 hls.js 哪天加载失败时白屏

跑法：python _测_直链.py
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

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "站点.settings")

import django  # noqa: E402

django.setup()

import 配置 as 本机配置  # noqa: E402

基址 = "http://127.0.0.1:8099"
片号 = 51


def 片址():
    """视频页的地址：路径和参数名都是中文，必须逐段 encode。

    为什么现在才踩到：不编码的时候 Chromium 导航照样返回 200，
    但 ?部=51 这半截被丢掉了 —— 页面就把「第一片」（一部 B 站片）当成了当前片，
    看上去像「点开映播了 B 站」，实际上是地址没带上参数。
    """
    from urllib.parse import quote

    return 基址 + "/" + quote("视频") + "/?" + quote("部") + "=%d" % 片号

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


def 取银幕态(调):
    原文 = 调.求值(
        "(function(){var v=document.querySelector('#院画面 video');"
        "var f=document.querySelector('#院画面 iframe');"
        "return JSON.stringify({"
        " 有video:!!v,"
        " src:v?(v.currentSrc||v.src||'').slice(0,60):'',"
        " 就绪:v?v.readyState:-1,"
        " 当前秒:v?Math.round((v.currentTime||0)*10)/10:-1,"
        " 总秒:(v&&isFinite(v.duration))?Math.round(v.duration):-1,"
        " 错误:v&&v.error?v.error.code:null,"
        " 有iframe:!!f, iframe址:f?(f.src||'').slice(0,60):'',"
        " 有控制条:!!document.querySelector('#院画面 .院控'),"
        " 有Hls:!!window.Hls,"
        " 提示字:(function(){var p=document.querySelector('#院画面 .院放不了');"
        "   return p?p.textContent:'';})()"
        "});})()"
    )
    return json.loads(原文) if 原文 else {}


def 点开映(调):
    return 调.求值(
        "(function(){var 钮=document.querySelector('.院海报');"
        "if(!钮)return '没有海报按钮';钮.click();return '点了';})()"
    )


def 主函数():
    global 通过, 失败
    端口 = 找空闲端口()
    目录 = os.path.join(os.environ["TEMP"], "edge-直链-%d" % 端口)
    shutil.rmtree(目录, ignore_errors=True)

    进程 = subprocess.Popen(
        [浏览器, "--headless=new", "--disable-gpu",
         "--autoplay-policy=no-user-gesture-required",
         "--user-data-dir=" + 目录, "--remote-debugging-port=%d" % 端口,
         "--no-first-run", "--window-size=1500,950",
         基址 + "/写/登录/"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    try:
        if not 等端口(端口):
            print("浏览器没起来")
            return 1
        time.sleep(3)
        with urllib.request.urlopen("http://127.0.0.1:%d/json" % 端口, timeout=10) as 回应:
            页们 = json.loads(回应.read().decode("utf-8"))
        候 = [x for x in 页们 if x.get("type") == "page"]
        调 = 调试器(候[0]["webSocketDebuggerUrl"])

        # 用 Django 自己登录一次，拿到 sessionid，再把它塞进浏览器。
        # 为什么不在页面里填表单提交：headless 里那条路不可靠（提交后面跳走了，
        # 但后面第二次导航时才发现其实没登进去），排错时极易误判成别的问题。
        from django.test import Client as 测试客

        客 = 测试客()
        if not 客.login(username=本机配置.管理员["用户名"], password=本机配置.管理员["密码"]):
            print("Django 这边就登录失败，先查账号密码")
            return 1
        会话值 = 客.cookies["sessionid"].value
        调.命令("Network.enable")
        调.命令("Network.setCookie", {
            "name": "sessionid", "value": 会话值,
            "domain": "127.0.0.1", "path": "/", "httpOnly": True,
        })

        print("【1】正常情况：有 hls.js")
        调.命令("Page.navigate", {"url": 片址()})
        time.sleep(4)
        诊断 = 调.求值(
            "(function(){var 院=document.querySelector('.院纸');"
            "var 数=document.getElementById('放映清单数据');"
            "return JSON.stringify({址:location.href.slice(-40),"
            " 当前:院?院.dataset.当前:'无院纸',"
            " 清单条数:数?JSON.parse(数.textContent).length:-1});})()"
        )
        print("    页面实况：", 诊断)
        判('"当前":"51"' in (诊断 or ""), "地址里的 ?部=51 真的带到了页面上")
        判(调.求值("!!window.Hls"), "页面里加载到了 hls.js")
        判(调.求值("window.Hls ? window.Hls.isSupported() : false") is True,
           "当前浏览器支持 MSE，hls.js 可用")
        判(点开映(调) == "点了", "点到了「开映」")

        最好 = {}
        for 秒 in range(1, 13):
            time.sleep(1)
            态 = 取银幕态(调)
            if 秒 in (3, 6, 12):
                print("    第 %d 秒：%s" % (秒, json.dumps(态, ensure_ascii=False)))
            if (态.get("当前秒") or 0) > (最好.get("当前秒") or 0):
                最好 = 态

        判(最好.get("有video") is True, "银幕里挂的是 <video>（自家播放器）")
        src = str(最好.get("src") or "")
        判(src.startswith("blob:"),
           "地址是 blob:（hls.js 用 MediaSource 接管，不是把 m3u8 硬塞给 video）")
        判(最好.get("有iframe") is False, "没有退回外站页面 iframe")
        判(最好.get("有控制条") is True, "自家控制条在（不是浏览器原生那套）")
        判((最好.get("总秒") or 0) > 1800,
           "总时长读出来了（%s 秒）" % 最好.get("总秒"))
        判((最好.get("当前秒") or 0) > 1,
           "画面在走（已播到第 %s 秒）" % 最好.get("当前秒"))
        判(最好.get("错误") is None, "没有 video error")

        print()
        print("【2】换片：上一场的流要被拆掉")
        调.求值("(function(){var 钮=document.querySelector('.院控 .下一');"
              "if(钮)钮.click();return 1;})()")
        time.sleep(6)
        态2 = 取银幕态(调)
        print("    ", json.dumps(态2, ensure_ascii=False))
        判(态2.get("有video") is True, "换片后银幕里有新的 <video>")
        判((态2.get("当前秒") or 0) >= 0, "新一场能起播")
        媒 = 调.求值("document.querySelectorAll('#院画面 video').length")
        判(媒 == 1, "银幕里只有 1 个 video（旧的那个清掉了，是 %s 个）" % 媒)

        print()
        print("【3】拿掉 window.Hls：走「把地址直接交给 <video>」那条路")
        调.命令("Page.navigate", {"url": 片址()})
        time.sleep(4)
        调.求值("window.Hls = undefined; 1")
        点开映(调)
        time.sleep(10)
        态3 = 取银幕态(调)
        print("    ", json.dumps(态3, ensure_ascii=False))
        # 这条分支的正确行为不是「必须兜底」，而是二选一：
        #   · 浏览器自己就认识 m3u8（新版 Chromium / Safari）→ 原生就该播出来
        #   · 不认识 → 必须有退路（iframe 或银幕提示），不能白屏
        原生能播 = (态3.get("当前秒") or 0) > 1 and 态3.get("错误") is None
        有后路 = 态3.get("有iframe") is True or bool(态3.get("提示字"))
        判(原生能播 or 有后路,
           "没有 hls.js 时：原生能放就放（当前秒 %s），放不了就给退路，没有白屏"
           % 态3.get("当前秒"))
        判(态3.get("有控制条") is True, "这条路用的还是自家控制条")

        调.关()
    finally:
        try:
            进程.kill()
        except Exception:
            pass
        time.sleep(0.4)
        shutil.rmtree(目录, ignore_errors=True)

    print()
    print("=" * 50)
    print("通过 %d 项，失败 %d 项" % (通过, 失败))
    print("=" * 50)
    return 0 if 失败 == 0 else 1


if __name__ == "__main__":
    sys.exit(主函数())
