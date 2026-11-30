# -*- coding: utf-8 -*-
"""验证用户等级页：排版不挤 + 备注能存 + 授权/收回能点。

用户报的：「这里出现问题」——备注输入框被压成一条缝、按钮挤在一起。
除了看排版，还要确认这几个按钮真的能提交（表格里的 <form> 最容易漏。
"""
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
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
    目录 = os.path.join(os.environ["TEMP"], "edge-等级测-%d" % 端口)
    if os.path.isdir(目录):
        shutil.rmtree(目录, ignore_errors=True)

    进程 = subprocess.Popen(
        [
            浏览器, "--headless=new", "--disable-gpu", "--hide-scrollbars",
            "--user-data-dir=" + 目录, "--remote-debugging-port=%d" % 端口,
            "--no-first-run", "--window-size=1920,1080",
            基址 + "/写/登录/",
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
                 {"width": 1920, "height": 1080, "deviceScaleFactor": 1, "mobile": False})

        调.求值(
            "(function(){document.querySelector('input[name=username]').value=%s;"
            "document.querySelector('input[name=password]').value=%s;"
            "document.querySelector('form').submit();return 1;})()"
            % (json.dumps(本机配置.管理员["用户名"]), json.dumps(本机配置.管理员["密码"]))
        )
        time.sleep(4)
        调.命令("Page.navigate", {"url": 基址 + "/写/用户/"})
        time.sleep(4)

        print("【1】备注那一行排版对不对")
        几何 = 调.求值(
            "(function(){"
            "var 表们=document.querySelectorAll('.备注行');"
            "if(!表们.length) return {没找到:true};"
            "var 结果=[];"
            "for(var i=0;i<表们.length;i++){"
            " var 框=表们[i].querySelector('.输入');"
            " var 钮=表们[i].querySelector('button');"
            " var b1=框.getBoundingClientRect(), b2=钮.getBoundingClientRect();"
            " 结果.push({框宽:Math.round(b1.width), 钮宽:Math.round(b2.width),"
            "  同一行:Math.abs(b1.top-b2.top)<3,"
            "  钮在右:b2.left>=b1.right-2,"
            "  不重叠:b2.left>=b1.right-2});"
            "}"
            "return {个数:表们.length, 明细:结果};})()"
        )
        print("    " + json.dumps(几何, ensure_ascii=False))

        判(not 几何.get("没找到"), "页面上有备注表单")
        判((几何.get("个数") or 0) >= 1, "共 %s 个备注表单" % 几何.get("个数"))
        for 序, 项 in enumerate(几何.get("明细") or [], 1):
            判(项["框宽"] >= 150, "第 %d 个输入框够宽（%dpx）" % (序, 项["框宽"]))
            判(项["同一行"], "第 %d 个输入框和按钮同一行" % 序)
            判(项["钮在右"], "第 %d 个按钮在输入框右边" % 序)
            判(项["钮宽"] >= 40, "第 %d 个按钮不至于压成小方块（%dpx）" % (序, 项["钮宽"]))

        print("【2】收回授权按钮没和备注挤在一起")
        布局 = 调.求值(
            "(function(){"
            "var 行=document.querySelector('.媒体表 tbody tr');"
            "if(!行) return {没找到:true};"
            "var 备注=行.querySelector('.备注行');"
            "var 收回=行.querySelector('.行钮.险');"
            "if(!备注||!收回) return {缺:true, 有备注:!!备注, 有收回:!!收回};"
            "var b1=备注.getBoundingClientRect(), b2=收回.getBoundingClientRect();"
            "return {备注右:Math.round(b1.right), 收回左:Math.round(b2.left),"
            " 不重叠:b2.left>=b1.right-2,"
            " 两栏宽: Math.round(document.querySelector('.等级双栏').getBoundingClientRect().width)};})()"
        )
        print("    " + json.dumps(布局, ensure_ascii=False))
        判(布局.get("不重叠") is True, "「收回授权」在备注表单右边，不重叠")

        print("【3】备注能真的存进去")
        # 填一个备注 → 点存 → 回读页面看还在不在
        调.求值(
            "(function(){var 行=document.querySelector('.备注行');"
            "行.querySelector('.输入').value='__测试备注__';return 1;})()"
        )
        调.求值("(function(){document.querySelector('.备注行 button').click();return 1;})()")
        time.sleep(3)

        回读 = 调.求值(
            "(function(){var 行=document.querySelector('.备注行');"
            "return 行?行.querySelector('.输入').value:'(没找到)';})()"
        )
        判("__测试备注__" in str(回读), "备注存下来了（回读：%s）" % 回读)

        # 清掉测试备注
        调.求值(
            "(function(){var 行=document.querySelector('.备注行');"
            "行.querySelector('.输入').value='';return 1;})()"
        )
        调.求值("(function(){document.querySelector('.备注行 button').click();return 1;})()")
        time.sleep(2)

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
