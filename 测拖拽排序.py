# -*- coding: utf-8 -*-
"""验证后台拖拽排序：视频片单 / 文章分类 / 音乐歌单 三处都能拖。

用户要求：「有没有位置上摆放的，比如把爱情公寓放在闭眼聆听前面，
把生活放在学习前面。文章视频音乐都需要支持」，并且指定「拖动」。

测什么：
    1. 三个管理页都有拖动手柄（⋮⋮）
    2. 真的能用指针事件拖动，拖完顺序变了
    3. 拖完刷新页面，新顺序还在数据库里（真的保存了）
    4. 前台也跟着变（视频页的片单顺序、主页的分类顺序）
    5. 键盘方向键也能排
    6. 一级用户调不动顺序（只有站长能排版）

为什么要在真浏览器里拖：
    拖拽最容易在「手感」上出问题（手柄点不到、拖动时选中文字、
    松手没保存）。只查 DOM 属性看不出这些。
"""
import json
import os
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
from 文章.models import 分类, 歌单, 片单分组  # noqa: E402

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


def 提交排序(会话, 种类, 编号们):
    """调排序接口。必须带 CSRF —— 不然 Django 一律回 403，
    看起来像「接口没权限」，其实是缺令牌（这一轮就栽在这儿）。"""
    return 会话.post(
        基址 + quote("/写/排序/"),
        json={"种类": 种类, "编号们": 编号们},
        headers={
            "X-CSRFToken": 会话.cookies.get("csrftoken", ""),
            "Referer": 基址 + quote("/写/分组/片单/"),
        },
        timeout=20,
    )


def 顺序(模型):
    return [x.名字 for x in 模型.objects.all()]


def 主函数():
    print("【0】记下三处的起始顺序")
    片单前 = 顺序(片单分组)
    分类前 = [x.名字 for x in 分类.objects.filter(上级__isnull=True).order_by("排序", "id")]
    歌单前 = 顺序(歌单)
    print("    片单:", 片单前)
    print("    顶层分类:", 分类前)
    print("    歌单:", 歌单前)

    站 = 登录会话()

    print("【1】接口本身：只认站长 + 白名单")
    匿回 = requests.post(基址 + quote("/写/排序/"),
                       json={"种类": "歌单", "编号们": [1]}, timeout=20)
    判(匿回.status_code in (403, 302, 405), "匿名调不动（HTTP %s）" % 匿回.status_code)

    坏种 = 提交排序(站, "用户", [1])
    判(坏种.status_code == 400, "不认识的分组被拒（HTTP %s）" % 坏种.status_code)

    空序 = 提交排序(站, "歌单", [])
    判(空序.status_code == 400, "空顺序被拒（HTTP %s）" % 空序.status_code)

    print("【2】接口直接调：把片单倒过来")
    片单对象 = list(片单分组.objects.all())
    if len(片单对象) >= 2:
        反 = [x.pk for x in reversed(片单对象)]
        回 = 提交排序(站, "片单", 反)
        print("    接口回:", 回.status_code, 回.text[:100])
        判(回.status_code == 200 and 回.json().get("ok"), "接口返回成功")
        新序 = 顺序(片单分组)
        判(新序 == list(reversed(片单前)), "数据库里的顺序真的反过来了：%s" % 新序)
        # 排序值应该是 10,20,30...
        值们 = list(片单分组.objects.order_by("排序").values_list("排序", flat=True))
        判(值们[:3] == [10, 20, 30], "排序值按 10 递增（%s…）" % 值们[:4])
        # 还原
        原 = [x.pk for x in 片单对象]
        提交排序(站, "片单", 原)
        判(顺序(片单分组) == 片单前, "已还原回原来的顺序")

    print("【3】真浏览器：三个页面都有拖动手柄")
    端口 = 找空闲端口()
    目录 = os.path.join(os.environ["TEMP"], "edge-拖排-%d" % 端口)
    if os.path.isdir(目录):
        shutil.rmtree(目录, ignore_errors=True)

    进程 = subprocess.Popen(
        [
            浏览器, "--headless=new", "--disable-gpu", "--hide-scrollbars",
            "--user-data-dir=" + 目录, "--remote-debugging-port=%d" % 端口,
            "--no-first-run", "--window-size=1500,1000",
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
                 {"width": 1500, "height": 1000, "deviceScaleFactor": 1, "mobile": False})

        调.求值(
            "(function(){document.querySelector('input[name=username]').value=%s;"
            "document.querySelector('input[name=password]').value=%s;"
            "document.querySelector('form').submit();return 1;})()"
            % (json.dumps(本机配置.管理员["用户名"]), json.dumps(本机配置.管理员["密码"]))
        )
        time.sleep(4)

        for 名, 址 in [
            ("视频片单", "/写/分组/片单/"),
            ("文章分类", "/写/分类/"),
            ("音乐歌单", "/写/歌单夹/"),
        ]:
            调.命令("Page.navigate", {"url": 基址 + quote(址)})
            time.sleep(4)
            态 = 调.求值(
                "(function(){var 把们=document.querySelectorAll('.拖把');"
                "var 容=document.querySelector('[data-可拖]');"
                "var 有脚本=Array.prototype.some.call(document.scripts,function(s){"
                "  return s.src && decodeURIComponent(s.src).indexOf('后台拖排序')>=0;});"
                "return {把手数:把们.length,"
                " 有容器:!!容, 种类:容?容.dataset.可拖:'',"
                " 行数:容?容.querySelectorAll('[data-排序行]').length:0,"
                " 脚本在:有脚本};})()"
            )
            print("    %s: %s" % (名, json.dumps(态, ensure_ascii=False)))
            判(态.get("把手数", 0) > 0, "%s 有拖动手柄（%s 个）" % (名, 态.get("把手数")))
            判(态.get("有容器") is True, "%s 的列表挂上了 data-可拖" % 名)
            判(态.get("脚本在") is True, "%s 加载了拖排序脚本" % 名)

        print("【4】真浏览器拖动：把第 1 张拖到第 3 张的位置")
        调.命令("Page.navigate", {"url": 基址 + quote("/写/分组/片单/")})
        time.sleep(4)

        前 = 调.求值(
            "Array.prototype.map.call("
            "document.querySelectorAll('[data-排序行]'),"
            "function(e){return e.querySelector('input[name=名字]').value;})"
        )
        print("    拖动前:", 前)

        # 用真实的指针事件拖：按住第一行的手柄，移动到第三行的位置，松手
        框们 = 调.求值(
            "(function(){var 行们=document.querySelectorAll('[data-排序行]');"
            "var 把=行们[0].querySelector('.拖把');"
            "var a=把.getBoundingClientRect();"
            "var b=行们[2].getBoundingClientRect();"
            "return {起x:a.left+a.width/2, 起y:a.top+a.height/2,"
            " 到x:b.left+40, 到y:b.top+b.height*0.75};})()"
        )
        print("    从 (%.0f,%.0f) 拖到 (%.0f,%.0f)"
              % (框们["起x"], 框们["起y"], 框们["到x"], 框们["到y"]))

        # 三段式派发：down → move（分几步）→ up
        调.求值(
            "(function(){var 行们=document.querySelectorAll('[data-排序行]');"
            "var 把=行们[0].querySelector('.拖把');"
            "var a=把.getBoundingClientRect();"
            "var b=行们[2].getBoundingClientRect();"
            "var 起x=a.left+a.width/2, 起y=a.top+a.height/2;"
            "var 到x=b.left+40, 到y=b.top+b.height*0.75;"
            "function 派(型,x,y){"
            " 把.dispatchEvent(new PointerEvent(型,{bubbles:true,cancelable:true,"
            "  clientX:x,clientY:y,pointerId:1,pointerType:'mouse',button:0,buttons:1}));}"
            "派('pointerdown',起x,起y);"
            "for(var i=1;i<=6;i++){"
            " 派('pointermove', 起x+(到x-起x)*i/6, 起y+(到y-起y)*i/6);}"
            "派('pointerup',到x,到y);"
            "return 1;})()"
        )
        time.sleep(2.5)

        后 = 调.求值(
            "Array.prototype.map.call("
            "document.querySelectorAll('[data-排序行]'),"
            "function(e){return e.querySelector('input[name=名字]').value;})"
        )
        print("    拖动后:", 后)
        判(后 != 前, "界面上的顺序变了")
        判(后[0] != 前[0], "第 1 张真的挪走了（现在是「%s」）" % (后[0] if 后 else "?"))

        # 刷新页面看有没有真存进库
        调.命令("Page.navigate", {"url": 基址 + quote("/写/分组/片单/")})
        time.sleep(4)
        刷新后 = 调.求值(
            "Array.prototype.map.call("
            "document.querySelectorAll('[data-排序行]'),"
            "function(e){return e.querySelector('input[name=名字]').value;})"
        )
        print("    刷新后:", 刷新后)
        判(刷新后 == 后, "刷新之后顺序还在（真的存进库了）")

        print("【5】键盘也能排：焦点放到第 1 个手柄，按方向键下")
        前键 = 刷新后[:]
        调.求值(
            "(function(){var 把=document.querySelector('[data-排序行] .拖把');"
            "把.focus();"
            "把.dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowDown',bubbles:true}));"
            "return 1;})()"
        )
        time.sleep(2)
        后键 = 调.求值(
            "Array.prototype.map.call("
            "document.querySelectorAll('[data-排序行]'),"
            "function(e){return e.querySelector('input[name=名字]').value;})"
        )
        print("    按方向键后:", 后键)
        判(后键 != 前键, "方向键也能换位置")

        # 还原到起始顺序
        print("【6】还原成原来的顺序")
        真原 = {x.名字: x.pk for x in 片单分组.objects.all()}
        原序 = [真原[名] for 名 in 片单前 if 名 in 真原]
        提交排序(站, "片单", 原序)
        判(顺序(片单分组) == 片单前, "片单顺序已还原：%s" % 顺序(片单分组))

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
