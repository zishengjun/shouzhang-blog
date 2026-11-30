# -*- coding: utf-8 -*-
"""量「滚动时的帧率」—— 用户说的「卡卡的」就是这一项。

为什么必须真浏览器、必须真滚动：
    服务端 57ms 吐完 HTML 不代表不卡。滚动卡不卡，取决于浏览器
    每帧要重算多少样式、重绘多少层：大面积的 blur、backdrop-filter、
    filter、无限动画，都会让每帧的合成变贵 —— 主体内容再快也没用。
    所以这里一边滚一边数帧，量的是「每秒真正画出来几帧」。

怎么看结果：
    60fps 左右 = 顺滑
    30~50     = 能感觉到顿
    < 30      = 明显卡

跑法：
    python 量帧率.py http://127.0.0.1:8099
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

页面们 = [
    ("首页", "/"),
    ("我的主页", "/文章/"),
    ("emo时间", "/emo/"),
    ("视频推荐", "/视频/"),
    ("我的动态", "/动态/"),
]

# 边滚边数帧：用 rAF 的时间戳当帧边界，同时真的去改 scrollTop 触发重绘/合成。
# 为什么不用 PerformanceObserver 的 longtask：长任务只看脚本阻塞，
# 而滚动卡很多是「合成层太重」，脚本根本不长 —— 必须自己数帧。
滚动测帧 = """(function(){
  return new Promise(function(完成){
    var 帧 = [], 上 = 0, 计 = 0;
    var 开始 = performance.now();
    var 总高 = Math.max(
      document.body.scrollHeight, document.documentElement.scrollHeight) - innerHeight;

    function 每帧(t){
      if (上) 帧.push(t - 上);
      上 = t;
      计++;
      // 按时间比例推滚动位置：3 秒滚完整个页面
      var 进度 = Math.min(1, (t - 开始) / 3000);
      window.scrollTo(0, 总高 * 进度);
      if (progress_done(进度)) { 结束(); return; }
      requestAnimationFrame(每帧);
    }
    function progress_done(进度){ return 进度 >= 1 || 计 > 400; }

    function 结束(){
      window.scrollTo(0, 0);
      帧.sort(function(a,b){ return a-b; });
      var 和 = 帧.reduce(function(a,b){ return a+b; }, 0);
      var 秒 = 和 / 1000;
      var 中位 = 帧.length ? 帧[Math.floor(帧.length/2)] : 0;
      var 慢帧 = 帧.filter(function(d){ return d > 33; }).length;   // 掉到 30fps 以下的帧
      var 极慢 = 帧.filter(function(d){ return d > 100; }).length;
      完成({
        帧数: 帧.length,
        FPS: 秒 > 0 ? Math.round(帧.length / 秒) : 0,
        中位帧ms: Math.round(中位 * 10) / 10,
        最慢帧ms: 帧.length ? Math.round(帧[帧.length-1]) : 0,
        慢帧占比: 帧.length ? Math.round(慢帧 / 帧.length * 100) : 0,
        极慢帧: 极慢,
        页面高: Math.round(总高),
        节点: document.getElementsByTagName("*").length
      });
    }

    requestAnimationFrame(每帧);
  });
})()"""


def 跑一页(调, 路径):
    调.命令("Page.navigate", {"url": 基址 + 路径})
    for _ in range(80):
        态 = 调.求值(
            "(function(){return {就绪: document.readyState,"
            " 节点: document.getElementsByTagName('*').length};})()"
        )
        if isinstance(态, dict) and 态.get("就绪") == "complete" and (态.get("节点") or 0) > 200:
            break
        time.sleep(0.25)
    time.sleep(1.0)
    return 调.求值(滚动测帧)


def 主函数():
    端口 = 找空闲端口()
    目录 = os.path.join(os.environ["TEMP"], "edge-帧率-%d" % 端口)
    if os.path.isdir(目录):
        shutil.rmtree(目录, ignore_errors=True)

    进程 = subprocess.Popen(
        [
            浏览器, "--headless=new", "--disable-gpu",
            "--user-data-dir=" + 目录, "--remote-debugging-port=%d" % 端口,
            "--no-first-run", "--window-size=1600,1000",
            基址 + "/",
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

        print("=" * 74)
        print("%-10s %7s %9s %9s %9s %8s" % (
            "页面", "FPS", "中位帧ms", "最慢帧ms", "慢帧占比", "节点"))
        print("-" * 74)
        差 = []
        for 名, 路径 in 页面们:
            信 = 跑一页(调, 路径)
            if not isinstance(信, dict):
                print("%-10s 采集失败：%s" % (名, str(信)[:50]))
                continue
            print("%-10s %6d %8.1f %8d %8d%% %8d" % (
                名, 信["FPS"], 信["中位帧ms"], 信["最慢帧ms"],
                信["慢帧占比"], 信["节点"]))
            if 信["FPS"] and 信["FPS"] < 50:
                差.append((名, 信["FPS"], 信["慢帧占比"]))

        print("-" * 74)
        if 差:
            print("滚动不够顺的页面（FPS < 50）：")
            for 名, fps, 占比 in 差:
                print("  ! %-10s %d fps，%d%% 的帧掉到 30fps 以下" % (名, fps, 占比))
        else:
            print("所有页面滚动都在 50fps 以上")
        print("=" * 74)
        调.关()
        return 0
    finally:
        try:
            进程.kill()
        except Exception:
            pass
        time.sleep(0.4)
        shutil.rmtree(目录, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(主函数())
