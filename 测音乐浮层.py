# -*- coding: utf-8 -*-
"""验证 emo 页歌单卡改成「浮层展开」后的效果。

用户要求：「音乐这里展开不太想要有第二行」。
所以要确认：
    1. 收起时是一行，信插不被压
    2. 展开时**仍然是那一行**（不铺开成第二行），多出来的卡浮在下面
    3. 展开时信插高度不变（浮层不占布局）
    4. 浮层真的看得见（没被信插盖住）
    5. 再点收起、点别处也能收
"""
import base64
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from urllib.parse import quote

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from 截图 import 浏览器, 找空闲端口, 等端口, 调试器  # noqa: E402

import 配置 as 本机配置  # noqa: E402

基址 = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8094"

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
    目录 = os.path.join(os.environ["TEMP"], "edge-浮层-%d" % 端口)
    if os.path.isdir(目录):
        shutil.rmtree(目录, ignore_errors=True)

    进程 = subprocess.Popen(
        [
            浏览器, "--headless=new", "--disable-gpu", "--hide-scrollbars",
            "--user-data-dir=" + 目录, "--remote-debugging-port=%d" % 端口,
            "--no-first-run", "--window-size=1600,1000",
            基址 + quote("/写/登录/"),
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
        调.命令("Emulation.setDeviceMetricsOverride",
                 {"width": 1500, "height": 950, "deviceScaleFactor": 2, "mobile": False})

        调.求值(
            "(function(){document.querySelector('input[name=username]').value=%s;"
            "document.querySelector('input[name=password]').value=%s;"
            "document.querySelector('form').submit();return 1;})()"
            % (json.dumps(本机配置.管理员["用户名"]), json.dumps(本机配置.管理员["密码"]))
        )
        time.sleep(4)
        调.命令("Page.navigate",
                {"url": 基址 + quote("/emo/") + "?" + quote("看") + "=" + quote("站长")})
        time.sleep(5)

        print("【1】塞到 24 个歌单")
        调.求值(
            "(function(){var n=document.querySelector('.台分隔们');"
            "var 卡们=n.querySelectorAll('.台分隔');var 样=卡们[卡们.length-1];"
            "var 词=['深夜电台','雨天钢琴','清晨吉他','老歌合集','爵士小馆','电子氛围',"
            "'民谣集','古典入门','电影原声','古风','说唱','摇滚','R&B','城市流行',"
            "'轻音乐','工作专注','睡前放松','运动跑步','午后咖啡','写作BGM','学习背书'];"
            "for(var i=0;i<词.length;i++){var c=样.cloneNode(true);"
            " c.className='台分隔';c.style.setProperty('--卡',['#96c2f0','#96d6c0','#f4acbc','#c2b0ec','#faba84','#f6da6e'][i % 6]);"
            " c.textContent=词[i];var it=document.createElement('i');"
            " it.textContent=String((i+1)*3);c.appendChild(it);n.appendChild(c);}"
            "return 1;})()"
        )
        time.sleep(1.5)

        def 量(标签):
            结 = 调.求值(
                "(function(){var n=document.querySelector('.台分隔们');"
                "var 插=document.querySelector('.台信插');"
                "var 浮=document.querySelector('.台分隔浮层');"
                "var 更多=n.querySelector('.台分隔更多');"
                "var r=n.getBoundingClientRect();"
                "var 插框=插.getBoundingClientRect();"
                "var 浮框=浮?浮.getBoundingClientRect():null;"
                "var 可见卡=[].filter.call(n.querySelectorAll('.台分隔'),function(e){"
                "  return getComputedStyle(e).display!=='none' && !e.closest('.台分隔浮层');}).length;"
                "return {分隔高:Math.round(r.height),"
                " 分隔行数: Math.round(r.height / 52),"
                " 信插高:Math.round(插框.height), 信插顶:Math.round(插框.top),"
                " 露出卡数:可见卡,"
                " 更多字:更多?更多.textContent.trim():'(无)',"
                " 浮层存在:!!浮,"
                " 浮层display:浮?getComputedStyle(浮).display:'-',"
                " 浮层高:浮框?Math.round(浮框.height):0,"
                " 浮层顶:浮框?Math.round(浮框.top):0};})()"
            )
            print("  %s: %s" % (标签, json.dumps(结, ensure_ascii=False)))
            return 结

        收起 = 量("收起时")

        print("【2】点开「更多」——重点看有没有变成第二行")
        调.求值("(function(){document.querySelector('.台分隔更多').click();return 1;})()")
        time.sleep(1)
        展开 = 量("展开后")

        判(收起.get("分隔高") == 展开.get("分隔高"),
           "展开前后这一排高度一样（%s → %s），没有多出第二行"
           % (收起.get("分隔高"), 展开.get("分隔高")))
        判(展开.get("分隔高", 999) < 70,
           "这一排还是 1 行（高 %spx）" % 展开.get("分隔高"))
        判(收起.get("信插高") == 展开.get("信插高"),
           "信插高度没被推动（%s → %s）"
           % (收起.get("信插高"), 展开.get("信插高")))
        判(展开.get("浮层display") == "block", "浮层出来了（display=block）")
        判((展开.get("浮层高") or 0) > 40, "浮层有内容（高 %spx）" % 展开.get("浮层高"))
        判((展开.get("浮层顶") or 0) >= (收起.get("分隔高", 0) or 0),
           "浮层出现在这排卡的下方（顶 %s）" % 展开.get("浮层顶"))
        判("收起" in str(展开.get("更多字")), "按钮变成「收起」")

        # 截图：展开态
        调.求值(
            "(function(){var n=document.querySelector('.台分隔们');"
            "n.scrollIntoView({block:'start'});return 1;})()"
        )
        time.sleep(0.6)
        回 = 调.命令("Page.captureScreenshot",
                     {"format": "png", "captureBeyondViewport": False, "fromSurface": True})
        路 = os.path.join(r"F:\wwwroot\zisheng", "_验_音乐浮层.png")
        with open(路, "wb") as 文:
            文.write(base64.b64decode(回["result"]["data"]))
        print("\n截图:", os.path.basename(路))

        print("【3】再点收起 / 点别处也能收")
        调.求值("(function(){document.querySelector('.台分隔更多').click();return 1;})()")
        time.sleep(0.6)
        收2 = 量("点收起后")
        判(收2.get("浮层display") == "none", "再点一次浮层收起了")

        调.求值("(function(){document.querySelector('.台分隔更多').click();return 1;})()")
        time.sleep(0.6)
        调.求值(
            "(function(){var 别=document.querySelector('.台信封')||document.querySelector('.台信插');"
            "if(别) 别.click();return 1;})()"
        )
        time.sleep(0.6)
        收3 = 量("点别处后")
        判(收3.get("浮层display") == "none", "点别的地方也能收起")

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
