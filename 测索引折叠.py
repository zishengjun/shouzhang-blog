# -*- coding: utf-8 -*-
"""验证索引贴折叠：贴纸多了会收起，点「更多」能展开，当前那枚永远在外。

测四种情况：
    1. 贴纸少（现在的真实数据）→ 不折叠，界面和以前一模一样
    2. 贴纸多（往 DOM 里塞到 30 枚）→ 收起，高度不再失控
    3. 点「更多」→ 全部露出来，再点 → 收起
    4. 当前选中的那枚即使排在很后面，也一定露在外面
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
    目录 = os.path.join(os.environ["TEMP"], "edge-折叠-%d" % 端口)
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
                 {"width": 1600, "height": 1000, "deviceScaleFactor": 1, "mobile": False})

        调.求值(
            "(function(){document.querySelector('input[name=username]').value=%s;"
            "document.querySelector('input[name=password]').value=%s;"
            "document.querySelector('form').submit();return 1;})()"
            % (json.dumps(本机配置.管理员["用户名"]), json.dumps(本机配置.管理员["密码"]))
        )
        time.sleep(4)
        调.命令("Page.navigate", {"url": 基址 + quote("/视频/")})
        time.sleep(5)

        print("【1】贴纸不多时，保持原样（不插「更多」）")
        现状 = 调.求值(
            "(function(){var n=document.querySelector('.帐索引');"
            "return {贴数:n.querySelectorAll('.帐索引贴').length,"
            " 有更多:!!n.querySelector('.帐索引更多'),"
            " 高:Math.round(n.getBoundingClientRect().height)};})()"
        )
        print("    " + json.dumps(现状, ensure_ascii=False))
        判(现状.get("有更多") is False,
           "贴纸只有 %s 枚，没插「更多」" % 现状.get("贴数"))

        print("【2】塞到 30 枚后自动收起")
        塞 = 调.求值(
            "(function(){var n=document.querySelector('.帐索引');"
            "var 原=n.querySelectorAll('.帐索引贴');"
            "var 最后=原[原.length-1];"
            "for(var i=0;i<30;i++){var c=最后.cloneNode(true);"
            " c.textContent='分类'+i+' ';"
            " var it=document.createElement('i');it.textContent=String(i);"
            " c.appendChild(it);n.appendChild(c);}"
            # 触发一次重排：脚本自己盯 DOM 变化，等一下就好
            "return 1;})()"
        )
        time.sleep(1.2)

        收好 = 调.求值(
            "(function(){var n=document.querySelector('.帐索引');"
            "var 更多=n.querySelector('.帐索引更多');"
            "var 盒=n.querySelector('.帐索引余');"
            "return {总贴数:n.querySelectorAll('.帐索引贴').length,"
            " 有更多:!!更多, 更多字:更多?更多.textContent.trim():'',"
            " 有盒:!!盒,"
            " 首display:盒?(function(){var f=盒.querySelector('.帐索引贴')||盒.querySelector('.帐索引格');"
            "   return f?getComputedStyle(f).display:'(空)';})():'(无盒)',"
            " 露在外面的贴数:[].filter.call(n.querySelectorAll('.帐索引贴'),function(e){"
            "   return getComputedStyle(e).display!=='none';}).length,"
            " 高:Math.round(n.getBoundingClientRect().height)};})()"
        )
        print("    " + json.dumps(收好, ensure_ascii=False))
        判(收好.get("有更多") is True, "插进了「更多」按钮")
        判(收好.get("首display") == "none", "收起区默认是隐藏的（display=%s）" % 收好.get("首display"))
        # 露几张是按容器宽度算的（不是写死 6），所以这里不押具体数字，
        # 只要求「明显少于总数」；「索引区还是一行」由下面那条高度断言守。
        总数 = 收好.get("总贴数") or 1
        露出 = 收好.get("露在外面的贴数") or 99
        判(露出 < 总数 / 2,
           "露在外面的只有 %d 枚（总 %d）" % (露出, 总数))
        判((收好.get("高") or 999) < 100,
           "索引区高度回到 %spx（没折叠那次是 148px）" % 收好.get("高"))

        print("【3】点「更多」展开，再点收起")
        调.求值("(function(){document.querySelector('.帐索引更多').click();return 1;})()")
        time.sleep(0.6)
        展开 = 调.求值(
            "(function(){var n=document.querySelector('.帐索引');"
            "var 盒=n.querySelector('.帐索引余');"
            "var 更多=n.querySelector('.帐索引更多');"
            "var f=盒.querySelector('.帐索引贴')||盒.querySelector('.帐索引格');"
            "return {首display:f?getComputedStyle(f).display:'(空)',"
            " 更多字:更多.textContent.trim(),"
            " 首宽:f?Math.round(f.getBoundingClientRect().width):0,"
            " 露在外面: 盒.querySelectorAll('.帐索引贴').length};})()"
        )
        print("    " + json.dumps(展开, ensure_ascii=False))
        判(展开.get("首display") not in ("none", None, "(空)"),
           "点开后收起区露出来了（display=%s）" % 展开.get("首display"))
        判((展开.get("首宽") or 0) > 20,
           "收起区里的贴纸真的有宽度（%spx）" % 展开.get("首宽"))
        判("收起" in str(展开.get("更多字")), "按钮变成「收起」")

        调.求值("(function(){document.querySelector('.帐索引更多').click();return 1;})()")
        time.sleep(0.6)
        再收 = 调.求值(
            "(function(){var n=document.querySelector('.帐索引');"
            "var f=n.querySelector('.帐索引余 .帐索引贴');"
            "return {首display:f?getComputedStyle(f).display:'(空)',"
            " 更多字:n.querySelector('.帐索引更多').textContent.trim()};})()"
        )
        判(再收.get("首display") == "none", "再点一次又收起了（按钮显示 %s）" % 再收.get("更多字"))

        print("【4】当前选中的那枚，即使排在很后面也一定露着")
        调.命令("Page.navigate", {"url": 基址 + quote("/文章/")})
        time.sleep(5)
        排序结果 = 调.求值(
            "(function(){var n=document.querySelector('.帐索引');"
            "if(!n) return {没找到:true};"
            "var 原=n.querySelectorAll('.帐索引贴');"
            "var 最后=原[原.length-1];"
            # 塞 20 枚，然后把最后一枚标成「当前」—— 模拟用户点了一个靠后的分类
            "for(var i=0;i<20;i++){var c=最后.cloneNode(true);"
            " c.className='帐索引贴';"
            " c.textContent='尾巴'+i+' ';"
            " var it=document.createElement('i');it.textContent='1';"
            " c.appendChild(it);n.appendChild(c);}"
            "var 全部=n.querySelectorAll('.帐索引贴');"
            "var 末=全部[全部.length-1];"
            "全部.forEach(function(e){e.classList.remove('当前');});"
            "末.classList.add('当前');"
            "末.dataset.测='是';"
            "return {总:全部.length};})()"
        )
        time.sleep(1.2)

        当前可见 = 调.求值(
            "(function(){var n=document.querySelector('.帐索引');"
            "var 标=n.querySelector('[data-测=是]');"
            "if(!标) return {没找到标记:true};"
            "return {在外面:getComputedStyle(标).display!=='none',"
            " 在收起区:!!标.closest('.帐索引余')};})()"
        )
        print("    " + json.dumps(当前可见, ensure_ascii=False))
        判(当前可见.get("在外面") is True, "选中的那枚露在外面（没被藏进收起区）")

        # 截图：折叠状态 + 展开状态
        调.求值(
            "(function(){var n=document.querySelector('.帐索引');"
            "var 更多=n.querySelector('.帐索引更多');"
            "if(更多 && n.querySelector('.帐索引余').hidden) 更多.click();"
            "n.scrollIntoView({block:'start'});return 1;})()"
        )
        time.sleep(1)
        回 = 调.命令("Page.captureScreenshot",
                     {"format": "png", "captureBeyondViewport": False, "fromSurface": True})
        路 = os.path.join(r"F:\wwwroot\zisheng", "_验_索引折叠.png")
        with open(路, "wb") as 文:
            文.write(base64.b64decode(回["result"]["data"]))
        print("\n截图:", os.path.basename(路))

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
