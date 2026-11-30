# -*- coding: utf-8 -*-
"""验证：爱情公寓五季全在「爱情公寓」片单里，且能播、能筛、权限对。

用户要求：「爱情公寓2，3，4，5 全放进爱情公寓里」。
所以这条测试的核心是「有没有全」+「原来那几条规矩还成不成立」：
  · 五季集数对不对（20/20/24/24/34 = 122）
  · 每集都有直链、都有真实时长
  · 全部只给一级用户和站长
  · 按片单筛只剩这一组
  · 真浏览器里点开能播（走自家播放器）
"""
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from collections import Counter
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
模式 = r'id="放映清单数据"[^>]*>(.*?)</script>'

期望集数 = {"S01": 20, "S02": 20, "S03": 24, "S04": 24, "S05": 34}
总集数 = sum(期望集数.values())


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
    print("【1】库里五季是不是都在")
    from 文章.models import 推荐视频

    片 = list(推荐视频.objects.filter(片单="爱情公寓"))
    判(len(片) == 总集数, "共 %d 集（期望 %d）" % (len(片), 总集数))

    季们 = Counter(p.集号[:3] for p in 片 if p.集号)
    for 季, 数 in 期望集数.items():
        判(季们.get(季, 0) == 数, "%s 有 %d 集（期望 %d）" % (季, 季们.get(季, 0), 数))

    判(all(p.外站直链 for p in 片), "每集都有外站直链")
    判(all(p.时长秒 > 1200 for p in 片),
       "每集都有真实时长（最短 %d 秒 = %d 分）"
       % (min(p.时长秒 for p in 片), min(p.时长秒 for p in 片) // 60))
    判(all(p.可见范围 == "一级" for p in 片), "全部标成「只给站长和一级用户」")
    判(all(p.已上架 for p in 片), "全部已上架")

    # 排序：同季连续、季间递增
    排好 = sorted(片, key=lambda x: x.排序)
    判(排好[0].集号 == "S01E01", "第一集是 S01E01")
    判(排好[-1].集号 == "S05E34", "最后一集是 S05E34")
    季序 = [p.集号[:3] for p in 排好]
    判(季序 == sorted(季序), "五季按 S01→S05 顺序排，没有交错")

    print("【2】前台按片单筛")
    站 = 登录会话()
    页 = 站.get(基址 + quote("/视频/"), params={"片单": "爱情公寓"}, timeout=30).text
    清单 = 取清单(页)
    判(len(清单) == 总集数, "放映清单 %d 部（期望 %d）" % (len(清单), 总集数))
    判(sorted({x["片单"] for x in 清单}) == ["爱情公寓"], "只有爱情公寓这一组")
    判(any("S05E01" in x["标题"] for x in 清单), "里面有第五季")
    判(re.search(r"爱情公寓\s*<i>\s*%d\s*</i>" % 总集数, 页) is not None,
       "索引贴上写着 %d 部" % 总集数)

    print("【3】匿名访客看不到这一组")
    匿 = requests.get(基址 + quote("/视频/"), params={"片单": "爱情公寓"}, timeout=30).text
    判(len(取清单(匿)) == 0, "匿名筛爱情公寓 = 0 集（符合只给一级用户）")

    print("【4】随机播放能抽到各季")
    见季 = set()
    for _ in range(14):
        抽 = 站.get(基址 + quote("/视频/随机/"),
                   params={"片单": "爱情公寓"}, timeout=30).json()
        if 抽.get("ok"):
            m = re.search(r"S(\d\d)E", 抽.get("标题", ""))
            if m:
                见季.add("S" + m.group(1))
    判(len(见季) >= 3, "抽 14 次覆盖了 %s 等季" % sorted(见季))

    print("【5】真浏览器点开第五季第一集，能播")
    五季一集 = next(p for p in 片 if p.集号 == "S05E01")
    端口 = 找空闲端口()
    目录 = os.path.join(os.environ["TEMP"], "edge-五季-%d" % 端口)
    if os.path.isdir(目录):
        shutil.rmtree(目录, ignore_errors=True)

    址播放 = (基址 + quote("/视频/") + "?" + quote("片单") + "=" + quote("爱情公寓")
              + "&" + quote("部") + "=" + str(五季一集.pk))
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
            "(function(){var v=document.querySelector('video');"
            "var 条=document.querySelector('.院控');"
            "return {有video:!!v, src:v?(v.currentSrc||v.src||''):'',"
            " 当前秒:v?Math.round(v.currentTime||0):-1,"
            " 总秒:(v&&isFinite(v.duration))?Math.round(v.duration):-1,"
            " 有控制条:!!条};})()"
        )
        print("    " + json.dumps({k: (str(v)[:80] if k == "src" else v)
                                  for k, v in 态.items()}, ensure_ascii=False))

        判(态.get("有video") is True, "银幕里是 <video>")
        判(态.get("有控制条") is True, "用的是自家放映机控制条")
        判("bvvvvvvvvv1f" in str(态.get("src")) or "rrcdnbf6" in str(态.get("src")),
           "视频源是外站域名（不走我们带宽）")
        判((态.get("当前秒") or 0) > 0,
           "第五季真的在播（第 %s 秒 / 共 %s 秒）"
           % (态.get("当前秒"), 态.get("总秒")))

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
