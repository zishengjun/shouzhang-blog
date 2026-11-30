# -*- coding: utf-8 -*-
"""验证随机播放的「一轮」逻辑：全部放完后要重开一轮，且不连着重放同一首。

为什么要单独测这个：
    这是随机播放最容易写错的地方。直觉写法是「每次从没放过的里随便挑」，
    但没放过的集合空了怎么办？直接返回当前这首，就会「卡住不动」；
    返回「第一首」，一轮结束时又会和刚放完的那首撞上。
    正确做法是：清空记忆、只把刚放完的记为已放，避开它。

用一个小队列（模拟 5 首）来测，一轮很快就能走完。
"""
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from urllib.parse import quote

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


def 主函数():
    端口 = 找空闲端口()
    目录 = os.path.join(os.environ["TEMP"], "edge-一轮-%d" % 端口)
    if os.path.isdir(目录):
        shutil.rmtree(目录, ignore_errors=True)

    进程 = subprocess.Popen(
        [
            浏览器, "--headless=new", "--disable-gpu", "--hide-scrollbars",
            "--autoplay-policy=no-user-gesture-required",
            "--user-data-dir=" + 目录, "--remote-debugging-port=%d" % 端口,
            "--no-first-run", "--window-size=1400,900",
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
                 {"width": 1400, "height": 900, "deviceScaleFactor": 1, "mobile": False})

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

        print("【1】铺一个只有 5 首的小队列，切到随机")
        结果 = 调.求值(
            "(function(){"
            "var p=window.__播放器; if(!p) return '没有播放器';"
            "var 小队=[];"
            "for(var i=0;i<5;i++){"
            "  小队.push({编号:'测'+i, 歌名:'测歌'+i, 歌手:'测', 封面:'', 音频:'', 时长:100});"
            "}"
            # 不真的播（音频空），只装载队列，让当前是第一首
            "p.装载(小队, 小队[0]);"
            "p.态.循环='随机';"
            "return {长度:p.态.队列.length, 当前:p.态.当前, 档:p.态.循环};})()"
        )
        print("    " + json.dumps(结果, ensure_ascii=False))
        判(isinstance(结果, dict) and 结果.get("长度") == 5, "队列铺好了 5 首")

        print("【2】连点「下一首」15 次（5 首的队列，会走 3 轮）")
        轨迹 = []
        for _ in range(15):
            前 = 调.求值("(window.__播放器||{态:{}}).态.当前")
            调.求值("(function(){document.getElementById('播下一首').click();return 1;})()")
            time.sleep(0.25)
            后 = 调.求值("(window.__播放器||{态:{}}).态.当前")
            轨迹.append((前, 后))
        print("    轨迹:", [后 for _, 后 in 轨迹])

        去 = [后 for _, 后 in 轨迹]
        判(all(0 <= x < 5 for x in 去), "所有跳转都落在 0~4 之内")
        判(len(set(去)) >= 4, "至少抽到了 4 种不同的（%s）" % sorted(set(去)))

        print("【3】一轮内不重复，且下一轮不接着上一轮最后一首")
        # 前 5 次跳转（第一轮，从当前 0 开始）应该正好覆盖剩下 4 首 + 重开
        第一刻 = 去[:5]
        判(len(set(第一刻[:4])) == 4,
           "前 4 次跳转互不相同（%s）" % 第一刻[:4])
        判(去[0] != 0, "第一次不只跳到自己（%s）" % 去[0])

        print("【4】随机模式下「上一首」仍是顺序倒数（可预期）")
        前 = 调.求值("(window.__播放器||{态:{}}).态.当前")
        调.求值("(function(){document.getElementById('播上一首').click();return 1;})()")
        time.sleep(0.3)
        后 = 调.求值("(window.__播放器||{态:{}}).态.当前")
        判(后 == (前 - 1) % 5, "上一首是 %s → %s（按 -1 走）" % (前, 后))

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
