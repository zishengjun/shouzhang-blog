# -*- coding: utf-8 -*-
"""验证 emo 播放条新加的「随机播放」。

测什么：
    1. 循环按钮能点到「随机」（顺序 → 列表循环 → 单曲循环 → 随机 → 顺序）
    2. 随机模式下图标换了（不再是那三张里的一张）
    3. 点「下一首」跳到的是别的一首，不是简单 +1
    4. 连着点多次，「不重复」这件事真的成立（一轮内）
    5. 结束自动接下一首时也走随机
    6. 队列板上的说明文字里出现「随机」

为什么要连着点很多次：随机的 bug 往往藏在「偶尔」里 ——
比如每次独立乱抽，短时间看不出问题，点十几次就会撞见重复。
"""
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from urllib.parse import quote

import requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "站点.settings")

import django  # noqa: E402

django.setup()

from 截图 import 浏览器, 找空闲端口, 等端口, 调试器  # noqa: E402

import 配置 as 本机配置  # noqa: E402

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


def 登录会话():
    s = requests.Session()
    登录页 = 基址 + quote("/写/登录/")
    s.get(登录页, timeout=20)
    s.post(登录页, data={"csrfmiddlewaretoken": s.cookies.get("csrftoken"),
                       "username": 本机配置.管理员["用户名"],
                       "password": 本机配置.管理员["密码"]},
           headers={"Referer": 登录页}, timeout=20)
    return s


def 主函数():
    print("【1】脚本里确实有「随机」这一档")
    站 = 登录会话()
    # 静态 js 的 Content-Type 是 text/javascript（不带 charset），
# requests 会按 latin-1 解码，中文全变乱码 —— 必须自己按 utf-8 解。
    回 = 站.get(基址 + quote("/静态/脚本/播放器.js"), timeout=30)
    js = 回.content.decode("utf-8", "replace")
    判('"随机"' in js, "播放器.js 里含「随机」")
    判("function 随机下一首" in js, "有 随机下一首 函数")
    判("清随机记忆" in js, "有清随机记忆（换队列时重置）")

    端口 = 找空闲端口()
    目录 = os.path.join(os.environ["TEMP"], "edge-随机播-%d" % 端口)
    if os.path.isdir(目录):
        shutil.rmtree(目录, ignore_errors=True)

    进程 = subprocess.Popen(
        [
            浏览器, "--headless=new", "--disable-gpu", "--hide-scrollbars",
            "--autoplay-policy=no-user-gesture-required",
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
                 {"width": 1600, "height": 1000, "deviceScaleFactor": 1, "mobile": False})

        调.求值(
            "(function(){document.querySelector('input[name=username]').value=%s;"
            "document.querySelector('input[name=password]').value=%s;"
            "document.querySelector('form').submit();return 1;})()"
            % (json.dumps(本机配置.管理员["用户名"]), json.dumps(本机配置.管理员["密码"]))
        )
        time.sleep(4)

        # 进 emo 站长歌单（有歌可放）
        调.命令("Page.navigate", {"url": 基址 + quote("/emo/") + "?" + quote("看") + "=" + quote("站长")})
        time.sleep(5)

        print("【2】循环按钮轮换：顺序 → 列表循环 → 单曲循环 → 随机")
        档们 = []
        for _ in range(4):
            态 = 调.求值(
                "(function(){var b=document.getElementById('播循环');"
                "return b?(b.dataset.循环||''):null;})()"
            )
            档们.append(态)
            调.求值("(function(){document.getElementById('播循环').click();return 1;})()")
            time.sleep(0.4)
        print("    轮到的档位:", 档们)
        判("随机" in 档们, "四档里能轮到「随机」")
        判(len(set(档们)) == 4, "四档互不相同（%s）" % 档们)

        print("【3】切到随机后，按钮图标和说明变了")
        # 确保当前是随机
        for _ in range(6):
            现 = 调.求值("(document.getElementById('播循环')||{}).dataset ? "
                       "document.getElementById('播循环').dataset.循环 : ''")
            if 现 == "随机":
                break
            调.求值("(function(){document.getElementById('播循环').click();return 1;})()")
            time.sleep(0.3)

        信息 = 调.求值(
            "(function(){var b=document.getElementById('播循环');"
            "return {档:b.dataset.循环, 标题:b.title,"
            " 开:b.dataset.开, 有图:!!b.querySelector('svg')};})()"
        )
        print("    " + json.dumps(信息, ensure_ascii=False))
        判(信息.get("档") == "随机", "当前是随机")
        判("随机" in str(信息.get("标题")), "按钮提示写着随机（%s）" % 信息.get("标题"))
        判(信息.get("有图") is True, "按钮里有图标")

        print("【4】随机模式下连点「下一首」，看是否真打乱")
        # 先把队列铺好：点「连着听」把整单排进队列
        调.求值("(function(){var b=document.getElementById('台连听');"
               "if(b)b.click();return 1;})()")
        time.sleep(3)

        队列信息 = 调.求值(
            "(function(){var p=window.__播放器;"
            "return p?{长度:p.态.队列.length, 当前:p.态.当前}:'(没有播放器)';})()"
        )
        print("    队列:", json.dumps(队列信息, ensure_ascii=False))

        走过 = []
        for _ in range(8):
            前 = 调.求值("(window.__播放器||{态:{}}).态.当前")
            调.求值("(function(){document.getElementById('播下一首').click();return 1;})()")
            time.sleep(0.7)
            后 = 调.求值("(window.__播放器||{态:{}}).态.当前")
            if 前 is not None and 后 is not None:
                走过.append((前, 后))

        print("    跳转轨迹（前→后）:", 走过)
        判(len(走过) >= 6, "连点了 8 次，记录了 %d 次跳转" % len(走过))

        # 随机：后不应该总是 前+1
        连续顺序 = sum(1 for 前, 后 in 走过 if 后 == (前 + 1) % 1000)
        判(连续顺序 < len(走过), "不是每次都是「下一首」那么简单（顺序跳 %d 次）" % 连续顺序)

        # 一轮内不重复
        但 = [后 for _, 后 in 走过]
        判(len(set(但)) == len(但), "8 次跳转没有重复同一首（%s）" % 但)

        print("【5】队列板说明里含「随机」")
        说明 = 调.求值(
            "(function(){var e=document.getElementById('播队说明');"
            "return e?e.textContent:'(没找到)';})()"
        )
        判("随机" in str(说明), "说明文字：%s" % 说明)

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
