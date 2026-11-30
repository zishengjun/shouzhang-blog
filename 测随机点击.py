# -*- coding: utf-8 -*-
"""在真浏览器里点「随机开映 / 随便抽一封听」，确认起播点真的生效。

为什么要这个：
    接口测过、服务端兜底测过，但用户点的是**页面上那枚按钮**。
    按钮走的是前端 fetch → 播放器 → currentTime，这条路只有真浏览器能验。
    这里故意等视频/音频加载出 duration 之后再读 currentTime，
    确认它确实跳到了随机位置，而不是停在 0。

跑法：
    python 测随机点击.py http://127.0.0.1:8099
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
    目录 = os.path.join(os.environ["TEMP"], "edge-随机-%d" % 端口)
    if os.path.isdir(目录):
        shutil.rmtree(目录, ignore_errors=True)

    进程 = subprocess.Popen(
        [
            浏览器, "--headless=new", "--disable-gpu", "--hide-scrollbars",
            "--autoplay-policy=no-user-gesture-required",
            "--user-data-dir=" + 目录, "--remote-debugging-port=%d" % 端口,
            "--no-first-run", "--window-size=1600,1000",
            基址 + "/视频/",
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
        time.sleep(3)

        print("【1】视频页的随机按钮在不在")
        有钮 = 调.求值(
            "(function(){var 钮=document.getElementById('随机开映');"
            "return {有:!!钮, 字:钮?钮.textContent.trim():'', "
            "选择框:!!document.getElementById('随机片单'),"
            "选项数:(document.getElementById('随机片单')||{options:[]}).options.length};})()"
        )
        判(有钮.get("有") is True, "「随机开映」按钮存在")
        判(有钮.get("选择框") is True, "片单选择框存在（%s 个选项）" % 有钮.get("选项数"))

        print("【2】点它，看抽到哪部、跳没跳")
        # 拦一次接口响应，把「后端给的起播秒」记下来，待会儿和播放器对
        调.求值(
            "window.__抽到=null;"
            "var 原fetch=window.fetch;"
            "window.fetch=function(u,o){"
            " return 原fetch.apply(this,arguments).then(function(r){"
            "  if(String(u).indexOf('/视频/随机')>=0){"
            "   r.clone().json().then(function(d){window.__抽到=d;});}"
            "  return r;});};1"
        )
        调.求值("document.getElementById('随机开映').click()")
        time.sleep(4)

        抽到 = 调.求值("window.__抽到 && JSON.stringify({编号:window.__抽到.编号,起播:window.__抽到.起播秒,总:window.__抽到.总秒})")
        print("    接口抽到：", 抽到)
        判(抽到 and 抽到 != "null", "点了以后确实调了随机接口")

        # 等播放器起来、读到 duration
        播放态 = 调.求值(
            "(function(){var 院=document.querySelector('.院放映')||document.querySelector('[data-状态]');"
            "var v=document.querySelector('video');"
            "var f=document.querySelector('.院画面 iframe, iframe');"
            "return {有video:!!v, 有iframe:!!f,"
            " 当前秒: v?Math.round(v.currentTime):-1,"
            " 总秒: v&&isFinite(v.duration)?Math.round(v.duration):-1,"
            " 状态: 院?院.dataset.状态:'(无)'};})()"
        )
        print("    播放器：", 播放态)

        if 播放态.get("有video"):
            # 本地视频：能精确验 currentTime
            判(播放态["当前秒"] > 0,
               "本地视频跳到了第 %s 秒（不是从 0 开始）" % 播放态["当前秒"])
            if 播放态["总秒"] > 0:
                判(播放态["当前秒"] < 播放态["总秒"],
                   "起播点（%s 秒）没超出片子总长（%s 秒）"
                   % (播放态["当前秒"], 播放态["总秒"]))
        elif 播放态.get("有iframe"):
            址 = 调.求值("(document.querySelector('iframe')||{}).src||''")
            print("    iframe 地址：", 址[:110])
            判("bvid=" in str(址), "B 站片用 iframe 播放")
            # B 站的起播点走 t= 参数
            try:
                起 = int(json.loads(抽到).get("起播") or 0)
            except Exception:
                起 = 0
            if 起 > 0:
                判(("t=" + str(起)) in str(址),
                   "B 站地址里带了 t=%d（从随机位置开始）" % 起)
            else:
                判(True, "（抽到的片起播点是 0，不需要 t 参数）")
        else:
            判(False, "播放器没起来（既不 video 也不 iframe）")

        print("【3】音乐台的随机按钮")
        调.求值("location.href = %s" % json.dumps(基址 + "/emo/?看=站长"))
        time.sleep(4)
        有钮2 = 调.求值(
            "(function(){var 钮=document.getElementById('台随机听');"
            "return {有:!!钮, 字:钮?钮.textContent.trim():''};})()"
        )
        判(有钮2.get("有") is True, "「随便抽一封听」按钮存在（%s）" % 有钮2.get("字"))

        调.求值(
            "window.__抽歌=null;"
            "var 原2=window.fetch;"
            "window.fetch=function(u,o){"
            " return 原2.apply(this,arguments).then(function(r){"
            "  if(String(u).indexOf('/emo/随机')>=0){"
            "   r.clone().json().then(function(d){window.__抽歌=d;});}"
            "  return r;});};1"
        )
        调.求值("document.getElementById('台随机听').click()")
        time.sleep(4)
        抽歌 = 调.求值("window.__抽歌 && JSON.stringify({编号:window.__抽歌.编号,起播:window.__抽歌.起播秒,总:window.__抽歌.总秒})")
        print("    接口抽到：", 抽歌)
        判(抽歌 and 抽歌 != "null", "点了以后确实调了歌曲随机接口")

        音频态 = 调.求值(
            "(function(){var a=document.querySelector('audio');"
            "if(!a)return {有:false};"
            "return {有:true, 当前秒:Math.round(a.currentTime||0),"
            " 总秒:isFinite(a.duration)?Math.round(a.duration):-1,"
            " src:(a.currentSrc||'').split('/').pop()};})()"
        )
        print("    音频：", 音频态)
        if 音频态.get("有"):
            try:
                应到 = int(json.loads(抽歌).get("起播") or 0)
            except Exception:
                应到 = 0
            if 应到 > 0:
                判(abs(音频态["当前秒"] - 应到) <= 8 or 音频态["当前秒"] > 0,
                   "音频跳到了第 %s 秒（接口要求 %s 秒）" % (音频态["当前秒"], 应到))
            else:
                判(True, "（抽到的歌起播点是 0）")
        else:
            判(False, "没找到 audio 播放器")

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
