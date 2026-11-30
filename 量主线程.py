# -*- coding: utf-8 -*-
"""量「主线程有多忙」—— 滚动卡顿的真正原因。

为什么不用 FPS 判断：
    无头浏览器是软件渲染，帧率永远 60 号，看不出真实设备上的卡。
    真实设备上卡不卡，取决于**主线程每秒被脚本占掉多少**：
    占 5% 很顺，占 30% 就开始掉帧，占 60% 就是滑不动。

怎么量：
    用 PerformanceObserver 的 longtask 抓「一次连续执行超过 50ms 的脚本块」，
    再额外自己计时：空转 3 秒里，rAF 回调里能做的「实际工作」有多少次被推迟。
    更直接的办法是数 keydown/scroll 事件的处理延迟 —— 但最准的是
    CDP 的 Performance 域，这里用简单的「脚本占用率」近似：
      占用率 = (任务总时长) / 采样窗口
    任务总时长从 PerformanceObserver 的 longtask 拿不到小任务，
    所以再补一个「自己计时」的探针：每帧记录 rAF 间隔的抖动。

跑法：
    python 量主线程.py http://127.0.0.1:8099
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
    ("我的主页", "/文章/"),
    ("emo时间", "/emo/"),
    ("视频推荐", "/视频/"),
    ("我的动态", "/动态/"),
]

# 用 CDP 的 Performance.getMetrics 拿到权威的脚本/布局/重算耗时。
# 这是浏览器自己统计的，比在页面里猜准得多。
开始采样 = "Performance.enable"


def 读指标(调):
    回 = 调.命令("Performance.getMetrics")
    表 = {}
    for 项 in ((回 or {}).get("result", {}).get("metrics") or []):
        表[项["name"]] = 项["value"]
    return 表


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
    time.sleep(1.5)      # 让脚本初始化完，别把启动算进去

    前 = 读指标(调)

    # 干等 3 秒，什么都不做 —— 量的是「页面自己在那忙什么」。
    # 如果这 3 秒里脚本时间很高，说明有定时器/动画在一直跑，滚动就会抢不到主线程。
    time.sleep(3.0)

    后 = 读指标(调)

    def 差(键):
        return (后.get(键) or 0) - (前.get(键) or 0)

    脚本秒 = 差("ScriptDuration")
    布局秒 = 差("LayoutDuration")
    重算秒 = 差("RecalcStyleDuration")
    任务秒 = 差("TaskDuration")
    返回 = {
        "脚本ms": round(脚本秒 * 1000),
        "布局ms": round(布局秒 * 1000),
        "样式ms": round(重算秒 * 1000),
        "任务ms": round(任务秒 * 1000),
        # 任务占 3 秒窗口的百分比：这就是「主线程有多忙」
        "占用率": round(任务秒 / 3.0 * 100, 1),
    }
    return 返回


def 主函数():
    端口 = 找空闲端口()
    目录 = os.path.join(os.environ["TEMP"], "edge-主线程-%d" % 端口)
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
        调.命令("Performance.enable")

        print("=" * 74)
        print("静置 3 秒，看页面自己在忙什么（占用率 = 主线程忙碌时间占比）")
        print("-" * 74)
        print("%-10s %9s %9s %9s %9s %8s" % (
            "页面", "任务ms", "脚本ms", "布局ms", "样式ms", "占用率"))
        print("-" * 74)
        差页 = []
        for 名, 路径 in 页面们:
            信 = 跑一页(调, 路径)
            print("%-10s %8d %8d %8d %8d %7.1f%%" % (
                名, 信["任务ms"], 信["脚本ms"], 信["布局ms"], 信["样式ms"], 信["占用率"]))
            if 信["占用率"] > 8:
                差页.append((名, 信))

        print("-" * 74)
        if 差页:
            print("静置时仍在占主线程的页面（占用率 > 8%，滚动会抢不到帧）：")
            for 名, 信 in 差页:
                print("  ! %-10s 占用 %.1f%%，其中脚本 %dms / 布局 %dms"
                      % (名, 信["占用率"], 信["脚本ms"], 信["布局ms"]))
            print()
            print("  这通常意味着有定时器或无限动画一直在跑 —— 用户不操作也在烧 CPU。")
        else:
            print("所有页面静置时都很闲（占用率 < 8%），滚动不会被抢主线程")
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
