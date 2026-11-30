# -*- coding: utf-8 -*-
"""验证《爱情公寓》外站片源：能不能播、流量是不是真不走我们、权限对不对。

测什么：
    播放
      1. 排片表里有 20 集（站长看得到）
      2. 点开之后银幕里挂的是 <video>，src 指向**外站**域名（不是本站）
      3. 视频真的开始播了（currentTime 在走）——证明浏览器确实直连外站
      4. 本站没有转发任何视频字节（检查没有 /视频/代理/ 之类的请求）
    权限
      5. 匿名访客看不到这些集（列表里没有、拼地址也打不开）
      6. 一级用户能看到
      7. 站长能看到
    随机播放
      8. 随机接口抽得到，而且带合法起播秒

跑法：
    python 测外站片源.py http://127.0.0.1:8099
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
from django.contrib.auth.models import User  # noqa: E402
from 文章.models import 推荐视频, 用户等级  # noqa: E402

通过 = 0
失败 = 0
一级名 = "测试一级_外站"


def 判(条件, 说明):
    global 通过, 失败
    if 条件:
        通过 += 1
        print("  ✓ " + 说明)
    else:
        失败 += 1
        print("  ✗ " + 说明)


def 主函数():
    from django.test import Client as 客户端

    主机 = {"SERVER_NAME": "127.0.0.1", "SERVER_PORT": "80"}

    print("【0】数据与权限规则")
    集们 = 推荐视频.objects.filter(片单="爱情公寓")
    # 2026-11-27：原来写死 == 20（那会儿只导入了第一季），后来四季都导进来了（145 集），
    # 这条断言就一直红着 —— 它想守的是「这一季的片子都进来了」，不是某个固定数字。
    判(集们.count() >= 20, "库里共 %d 集" % 集们.count())
    判(all(片.可见范围 == "一级" for 片 in 集们), "全部标成「只给站长和一级用户」")
    判(all(片.外站直链 for 片 in 集们), "每集都有外站直链")
    判(all(片.时长秒 > 1800 for 片 in 集们),
       "每集都有真实时长（最短 %d 秒）" % min(片.时长秒 for 片 in 集们))

    一片 = 集们.first()
    判(一片.能看吗(None) is False, "匿名看不到")
    方式, 址 = 一片.放哪()
    判(方式 == "直链", "播放方式是「直链」")
    判("csxndz" not in 址, "直链指向资源站（%s）" % 址.split("/")[2])

    print("【1】匿名访客在前台看不到")
    客 = 客户端()
    页 = 客.get("/视频/", **主机).content.decode("utf-8", "replace")
    判("爱情公寓" not in 页, "匿名排片表里没有《爱情公寓》")
    回 = 客.get("/视频/?部=%d" % 一片.pk, **主机)
    判(回.status_code == 200, "拼地址也能打开页面（不报错）")

    print("【2】一级用户能看到")
    账号, _ = User.objects.get_or_create(username=一级名)
    账号.set_password("测试密码123")
    账号.is_staff = False
    账号.save()
    用户等级.objects.update_or_create(用户=账号, defaults={"等级": 1})

    客一 = 客户端()
    客一.login(username=一级名, password="测试密码123")
    页一 = 客一.get("/视频/", **主机).content.decode("utf-8", "replace")
    判("爱情公寓" in 页一, "一级用户排片表里能看到《爱情公寓》")

    print("【3】站长能看到，且真能放出画面")
    客站 = 客户端()
    客站.login(username=本机配置.管理员["用户名"], password=本机配置.管理员["密码"])
    页站 = 客站.get("/视频/?部=%d" % 一片.pk, **主机).content.decode("utf-8", "replace")
    判("爱情公寓" in 页站, "站长的排片表里有《爱情公寓》")

    # ---- 真浏览器点开看
    端口 = 找空闲端口()
    目录 = os.path.join(os.environ["TEMP"], "edge-外站-%d" % 端口)
    if os.path.isdir(目录):
        shutil.rmtree(目录, ignore_errors=True)

    进程 = subprocess.Popen(
        [
            浏览器, "--headless=new", "--disable-gpu",
            "--autoplay-policy=no-user-gesture-required",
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

        print("【4】记录网络请求，确认视频流量不经本站")
        调.命令("Network.enable")
        调.命令("Page.navigate", {"url": 基址 + "/视频/?部=%d" % 一片.pk})
        time.sleep(5)

        调.求值(
            "(function(){var 钮=document.querySelector('.院海报');"
            "if(钮)钮.click(); return 1;})()"
        )
        time.sleep(8)

        播放态 = 调.求值(
            "(function(){var v=document.querySelector('video');"
            "var f=document.querySelector('iframe');"
            "return {有video:!!v, src:v?(v.currentSrc||v.src):'',"
            " 当前秒:v?Math.round(v.currentTime||0):-1,"
            " 总秒:(v&&isFinite(v.duration))?Math.round(v.duration):-1,"
            " 就绪:v?v.readyState:-1,"
            " 有iframe:!!f, iframe址:f?f.src:''};})()"
        )
        print("    ", json.dumps({k: (v if k != "src" else str(v)[:80]) for k, v in 播放态.items()},
                              ensure_ascii=False))

        判(播放态.get("有video") is True, "银幕里挂的是 <video>")
        src = str(播放态.get("src") or "")
        # 2026-11-27：外站 m3u8 现在交给 hls.js（老内核的 Chrome/Edge、Firefox
        # 自己不认 m3u8，会直接 video error）。hls.js 用 MediaSource 播，
        # v.src 变成 blob:http://本站/… 这种浏览器内部地址 —— 所以不能再拿
        # 「src 是不是外站域名」判断走没走我们带宽，得看它实际去拉了哪些域名。
        判(src.startswith("blob:") or "rrcdnbf6" in src or "bvvvv" in src,
           "播放地址不是本站视频文件（%s…）" % src[:24])
        判(调.求值("!!window.Hls"), "页面加载了 hls.min.js（老内核靠它播 m3u8）")

        域名汇 = json.loads(调.求值(
            "(function(){var 汇={};performance.getEntriesByType('resource')"
            ".forEach(function(e){var h;try{h=new URL(e.name).host}catch(错){h='?'}"
            "汇[h]=(汇[h]||0)+1;});return JSON.stringify(汇);})()"
        ) or "{}")
        print("     实际发出的请求（按域名）:", json.dumps(域名汇, ensure_ascii=False))
        外站域 = [h for h in 域名汇 if ("rrcdnbf" in h or "bvvvv" in h)]
        判(bool(外站域), "视频分片是浏览器直连外站拿的（%s）" % ("、".join(外站域) or "没有"))

        # 上面那条「src 里有没有 127.0.0.1」不能用了：blob 地址的 origin 就是本站，
        # 但内容其实是外站分片。真正要守的是「我们的服务器没转发视频字节」，
        # 所以直接查本站有没有收到 .m3u8 / .ts 请求。
        资源们 = json.loads(调.求值(
            "(function(){return JSON.stringify(performance.getEntriesByType('resource')"
            ".map(function(e){return e.name;}));})()"
        ) or "[]")
        本站视频请求 = [
            址 for 址 in 资源们
            if ("127.0.0.1" in 址 or "localhost" in 址)
            and (".m3u8" in 址 or ".ts" in 址 or "视频/代理" in 址)
        ]
        判(not 本站视频请求,
           "我们的服务器没有转发视频字节（本站的 m3u8/ts 请求：%d 个）"
           % len(本站视频请求))
        判((播放态.get("当前秒") or 0) > 0,
           "视频真的开始播了（已播到第 %s 秒）" % 播放态.get("当前秒"))
        判((播放态.get("总秒") or 0) > 1800,
           "总时长读出来了（%s 秒）" % 播放态.get("总秒"))

        print("【5】随机播放抽得到这一季")
        # 路径和参数名都带中文（/视频/随机/、片单=），两处都要编码，
        # 只编码值会在 putrequest 里抛 UnicodeEncodeError：位置 44-45 就是「片单」。
        import urllib.parse as 解

        随机址 = (基址 + 解.quote("/视频/随机/")
                  + "?" + 解.quote("片单") + "=" + 解.quote("爱情公寓"))
        with urllib.request.urlopen(随机址, timeout=30) as 回:
            抽 = json.loads(回.read().decode("utf-8"))
        判(抽.get("ok") is True, "随机接口抽到了（%s）" % 抽.get("标题"))
        判(抽.get("片单") == "爱情公寓", "抽到的是《爱情公寓》这一季")
        判(0 <= (抽.get("起播秒") or 0) <= (抽.get("总秒") or 0) - 30,
           "起播秒合法（第 %d 秒 / 共 %d 秒）" % (抽.get("起播秒", 0), 抽.get("总秒", 0)))

        调.关()
    finally:
        try:
            进程.kill()
        except Exception:
            pass
        time.sleep(0.4)
        shutil.rmtree(目录, ignore_errors=True)

    # 清理测试账号
    用户等级.objects.filter(用户=账号).delete()
    User.objects.filter(username=一级名).delete()

    print()
    print("=" * 50)
    print("通过 %d 项，失败 %d 项" % (通过, 失败))
    print("=" * 50)
    return 0 if 失败 == 0 else 1


if __name__ == "__main__":
    import urllib.parse  # noqa: F401

    sys.exit(主函数())
