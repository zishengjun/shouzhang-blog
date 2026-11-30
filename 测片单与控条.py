# -*- coding: utf-8 -*-
"""验证：按片单筛选（服务端）+ 自家播放器控制条。

用户报的两件事：
  1. 播放器还是浏览器原生那个黑框，不是站里那套「放映机控制条」
  2. 选了「爱情公寓」，别的分类的片还在里面

注意：《爱情公寓》标了「只给站长和一级用户」，所以这条测试**必须以站长身份**跑，
匿名请求本来就应该拿到 0 集 —— 第一版没登录，把「正确地看不到」误判成 bug。
"""
import base64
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
from 文章.models import 推荐视频  # noqa: E402

基址 = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8099"

通过 = 0
失败 = 0
模式 = r'id="放映清单数据"[^>]*>(.*?)</script>'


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


def 取清单(文):
    m = re.search(模式, 文, re.S)
    return json.loads(m.group(1)) if m else []


def 主函数():
    站 = 登录会话()

    print("【1】站长按片单筛：爱情公寓")
    页 = 站.get(基址 + quote("/视频/"), params={"片单": "爱情公寓"}, timeout=30).text
    清单 = 取清单(页)
    # 集数不写死：爱情公寓现在有 1~5 季共 122 集，写死 20 会误报
    应有多少 = 推荐视频.objects.filter(片单="爱情公寓", 已上架=True).count()
    判(len(清单) == 应有多少, "放映清单 %d 集（库里共 %d）" % (len(清单), 应有多少))
    判(sorted({x["片单"] for x in 清单}) == ["爱情公寓"],
       "清单里只有爱情公寓")
    判(all("爱情公寓" in x["标题"] for x in 清单), "标题都是爱情公寓")
    判("速度够快" not in 页 and "白昼与黑夜" not in 页,
       "页面上没有别的片单的片")

    高亮 = re.findall(r'class="帐索引贴[^"]*当前[^"]*"[^>]*>\s*([^<]+)', 页)
    判(any("爱情公寓" in h for h in 高亮),
       "「爱情公寓」那贴高亮了（%s）" % [h.strip()[:10] for h in 高亮])

    print("【2】别的片单的数字没被筛成 0")
    判(re.search(r"闭眼聆听\s*<i>\s*23\s*</i>", 页) is not None,
       "「闭眼聆听」还显示 23（计数基于全量）")
    全量数 = 推荐视频.objects.filter(已上架=True).count()
    判(re.search(r"全部\s*<i>\s*%d\s*</i>" % 全量数, 页) is not None,
       "「全部」还显示 %d（全量）" % 全量数)

    print("【3】翻页链接带着片单")
    # 三个坑叠在一起：
    #   1. 链接是百分号编码的（?%E7%89%87%E5%8D%95=...）→ 要 unquote
    #   2. HTML 里 & 被转义成 &amp; → 要还原
    #   3. 正则里写中文「页=」匹配不到编码后的形式
    # 所以统一「解码 + 还原 &amp;」再判断。
    from urllib.parse import unquote

    全部链接 = [unquote(h).replace("&amp;", "&")
              for h in re.findall(r'href="\?([^"]*)"', 页)]
    翻页链接 = [s for s in 全部链接 if "页=" in s]
    判(bool(翻页链接) and all("片单=" in s for s in 翻页链接),
       "翻页链接都带 片单=（%d 条）" % len(翻页链接))
    if 翻页链接:
        print("      例：?" + 翻页链接[0][:80])

    print("【4】不筛时全部都在")
    全 = 站.get(基址 + quote("/视频/"), timeout=30).text
    判(len(取清单(全)) == 全量数, "不筛时 %d 部（实际 %d）" % (全量数, len(取清单(全))))

    print("【5】匿名访客看不到这一组（这是对的，不是 bug）")
    匿筛 = requests.get(基址 + quote("/视频/"), params={"片单": "爱情公寓"}, timeout=30).text
    判(len(取清单(匿筛)) == 0, "匿名筛爱情公寓 = 0 集")
    匿全 = requests.get(基址 + quote("/视频/"), timeout=30).text
    判(len(取清单(匿全)) == 23, "匿名不筛 = 23 部（只有公开的）")

    # ---------------------------------------------------------------- 播放器
    print("【6】真浏览器：银幕里是自家的放映机控制条")
    端口 = 找空闲端口()
    目录 = os.path.join(os.environ["TEMP"], "edge-控条-%d" % 端口)
    if os.path.isdir(目录):
        shutil.rmtree(目录, ignore_errors=True)

    址播放 = (基址 + quote("/视频/") + "?" + quote("片单") + "=" + quote("爱情公寓")
              + "&" + quote("部") + "=51")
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

        调.命令("Page.navigate", {"url": 址播放})
        time.sleep(5)
        调.求值("(function(){var b=document.querySelector('.院海报');"
               "if(b){b.click();return 1;}return 0;})()")
        time.sleep(8)

        态 = 调.求值(
            "(function(){"
            "var v=document.querySelector('video');"
            "var 条=document.querySelector('.院控');"
            "return {"
            " 有video: !!v,"
            " controls: v?v.controls:null,"
            " 有控制条: !!条,"
            " 播放钮: !!(条&&条.querySelector('.院钮.主')),"
            " 纸飞机: !!(条&&条.querySelector('.院邮路')),"
            " 倍速: !!(条&&条.querySelector('.院钮.速')),"
            " 音量: !!(条&&条.querySelector('.院音条')),"
            " 当前秒: v?Math.round(v.currentTime||0):-1,"
            " 总秒: (v&&isFinite(v.duration))?Math.round(v.duration):-1"
            "};})()"
        )
        print("    " + json.dumps(态, ensure_ascii=False))

        判(态.get("有video") is True, "银幕里是 <video>")
        判(态.get("controls") is False, "原生 controls 已关（%s）" % 态.get("controls"))
        判(态.get("有控制条") is True, "装上了 .院控 放映机控制条")
        判(态.get("播放钮") is True, "有播放钮")
        判(态.get("纸飞机") is True, "有纸飞机进度条")
        判(态.get("倍速") is True, "有倍速卡")
        判(态.get("音量") is True, "有音量滑条")
        判((态.get("当前秒") or 0) > 0,
           "视频在播（第 %s 秒 / 共 %s 秒）" % (态.get("当前秒"), 态.get("总秒")))

        调.求值("(function(){var 院=document.querySelector('.院放映');"
               "if(院)院.scrollIntoView({block:'center'});return 1;})()")
        time.sleep(1.5)
        回 = 调.命令("Page.captureScreenshot",
                     {"format": "png", "captureBeyondViewport": False, "fromSurface": True})
        with open(os.path.join(r"F:\wwwroot\zisheng", "_验_自家控条.png"), "wb") as 文:
            文.write(base64.b64decode(回["result"]["data"]))
        print("\n截图已存 _验_自家控条.png")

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
