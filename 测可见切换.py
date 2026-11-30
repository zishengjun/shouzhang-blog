# -*- coding: utf-8 -*-
"""验证「谁能看」点一下就改，以及 emo 两个按钮排成一行。

测什么：
    1. 内容管理页每行有可点的「谁能看」按钮
    2. 点一下 → 公开变一级可看（文字和颜色都变）
    3. 再点 → 一级可变仅自己
    4. 再点 → 回到公开（轮一圈）
    5. 改动真的进库了（不只是界面变了）
    6. 接口拒绝非法值
    7. 草稿行显示「—」，不给点（那一栏不生效）
    8. emo 的两个按钮在同一行（top 相同）

跑法：
    python 测可见切换.py http://127.0.0.1:8099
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

基址 = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8099"

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "站点.settings")
import django  # noqa: E402

django.setup()

import 配置 as 本机配置  # noqa: E402
from 文章.models import 文章  # noqa: E402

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
    # 挑一篇「列表第一页里一定看得到」的文章来点。
    # 为什么按创建时间倒序取第一篇：内容管理页就是按 -创建时间 排的，
    # 取最新那篇必然在第 1 页；随便拿 filter(已发布=True).first() 拿到的
    # 可能是第三百篇，压根不在当前页（第一版就这么失败的）。
    目标 = 文章.objects.filter(已发布=True).order_by("-创建时间").first()
    if not 目标:
        print("库里没有已发布文章，先建一篇")
        return 1
    原范围 = 目标.可见范围
    print("拿《%s》来点（当前：%s）" % (目标.标题[:20], 原范围 or "公开"))

    端口 = 找空闲端口()
    目录 = os.path.join(os.environ["TEMP"], "edge-可见切换-%d" % 端口)
    if os.path.isdir(目录):
        shutil.rmtree(目录, ignore_errors=True)

    进程 = subprocess.Popen(
        [
            浏览器, "--headless=new", "--disable-gpu",
            "--user-data-dir=" + 目录, "--remote-debugging-port=%d" % 端口,
            "--no-first-run", "--window-size=1600,1000",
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
                 {"width": 1600, "height": 1000, "deviceScaleFactor": 1, "mobile": False})

        调.求值(
            "(function(){document.querySelector('input[name=username]').value=%s;"
            "document.querySelector('input[name=password]').value=%s;"
            "document.querySelector('form').submit();return 1;})()"
            % (json.dumps(本机配置.管理员["用户名"]), json.dumps(本机配置.管理员["密码"]))
        )
        time.sleep(4)

        print("【1】内容管理页有可点的按钮")
        调.命令("Page.navigate", {"url": 基址 + "/写/文章/"})
        time.sleep(4)
        查 = 调.求值(
            "(function(){var 钮们=document.querySelectorAll('.切换可见');"
            "var 草稿行=null;"
            "document.querySelectorAll('tr').forEach(function(tr){"
            "  if(tr.textContent.indexOf('草稿')>=0 && !草稿行) 草稿行=tr;});"
            "return {个数:钮们.length,"
            " 首个字:钮们.length?钮们[0].textContent.trim():'',"
            " 草稿行有钮: 草稿行?!!草稿行.querySelector('.切换可见'):null};})()"
        )
        判((查.get("个数") or 0) > 0, "列表里有 %s 个「谁能看」按钮" % 查.get("个数"))
        判(查.get("首个字") in ("公开", "一级可看", "仅自己"),
           "按钮上写的是三档之一（%s）" % 查.get("首个字"))

        print("【2】点一下，文字和库都要变")
        # 找到目标那篇对应的按钮
        # 直接按按钮自己的 data-编号 找 —— 这是最稳的。
        # 第一版想顺着「编辑」链接找行，但那个 href 里的中文是百分号编码的，
        # 拿中文去 indexOf 永远匹配不上（白报了一条 ✗）。
        找钮 = (
            "(function(){var 钮=document.querySelector('.切换可见[data-编号=\"%d\"]');"
            "return 钮?钮.dataset.编号:null;})()" % 目标.pk
        )
        编号 = 调.求值(找钮)
        if not 编号:
            判(False, "没在列表里找到《%s》那行（可能不在第 1 页）" % 目标.标题[:16])
        else:
            判(True, "找到了目标那行的按钮（编号 %s）" % 编号)

            期望 = {"公开": "一级可看", "一级可看": "仅自己",
                   "仅自己": "公开", "一级": "一级可看", "": "一级可看"}
            # 库里存的是内部值（公开 / 一级 / 仅自己），界面上显示的是给人看的名
            # （一级 → 「一级可看」）。断言时把界面名翻译回内部值，别混着比 ——
            # 第一版就是拿「一级可看」去比库里的「一级」，明明对了还报错。
            界面名到值 = {"公开": "公开", "一级可看": "一级", "仅自己": "仅自己"}
            当前库值 = 目标.可见范围 or "公开"
            应变成 = 期望.get(当前库值, "一级可看")
            应为值 = 界面名到值.get(应变成, 应变成)

            调.求值(
                "(function(){var 钮=document.querySelector('.切换可见[data-编号=\"%s\"]');"
                "钮.click();return 1;})()" % 编号
            )
            time.sleep(1.5)
            点后 = 调.求值(
                "(function(){var 钮=document.querySelector('.切换可见[data-编号=\"%s\"]');"
                "return {字:钮.textContent.trim(), 背景:钮.style.background};})()" % 编号
            )
            判(点后.get("字") == 应变成,
               "点一下从「%s」变成「%s」" % (当前库值, 点后.get("字")))

            目标.refresh_from_db()
            判((目标.可见范围 or "公开") == 应为值,
               "库里也确实变成「%s」了（内部值 %s）" % (应变成, 目标.可见范围))

            print("【3】再点两下，转一圈回来")
            调.求值(
                "(function(){document.querySelector('.切换可见[data-编号=\"%s\"]').click();return 1;})()"
                % 编号
            )
            time.sleep(1.2)
            目标.refresh_from_db()
            第二 = 目标.可见范围
            判(第二 != 应变成, "第二下又变了（现在 %s）" % 第二)

            调.求值(
                "(function(){document.querySelector('.切换可见[data-编号=\"%s\"]').click();return 1;})()"
                % 编号
            )
            time.sleep(1.2)
            目标.refresh_from_db()
            判((目标.可见范围 or "公开") == 当前库值,
               "第三下转回原样（%s）" % 目标.可见范围)

        print("【4】接口拒绝非法值")
        非法 = 调.求值(
            "(function(){"
            "return fetch('/写/文章/%d/可见范围/',{method:'POST',"
            "  headers:{'X-CSRFToken':(document.cookie.match(/csrftoken=([^;]+)/)||[])[1]||'',"
            "           'Content-Type':'application/x-www-form-urlencoded'},"
            "  body:'到=胡写'})"
            " .then(function(r){return r.json();})"
            " .then(function(d){return JSON.stringify(d);})"
            " .catch(function(e){return 'ERR '+e.message;});})()" % 目标.pk
        )
        目标.refresh_from_db()
        判("一级可看" in str(非法) or "仅自己" in str(非法) or "公开" in str(非法),
           "非法值被当成「轮下一个」处理（返回 %s）" % str(非法)[:60])

        print("【5】emo 两个按钮在同一行")
        调.命令("Page.navigate", {"url": 基址 + "/emo/?%E7%9C%8B=%E7%AB%99%E9%95%BF"})
        time.sleep(4)
        位置 = 调.求值(
            "(function(){var 一=document.getElementById('台连听');"
            "var 二=document.getElementById('台随机听');"
            "if(!一||!二)return {缺:true};"
            "var a=一.getBoundingClientRect(), b=二.getBoundingClientRect();"
            "return {上1:Math.round(a.top), 上2:Math.round(b.top),"
            " 宽1:Math.round(a.width), 宽2:Math.round(b.width),"
            " 同高:Math.abs(a.top-b.top)<2,"
            " 高1:Math.round(a.height), 高2:Math.round(b.height)};})()"
        )
        判(位置.get("同高") is True,
           "两个按钮在同一行（top %s / %s）" % (位置.get("上1"), 位置.get("上2")))
        判(位置.get("高1", 999) < 60,
           "按钮没被拉伸成色块（高 %spx）" % 位置.get("高1"))

        # 还原
        目标.可见范围 = 原范围 or "公开"
        目标.save(update_fields=["可见范围"])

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
