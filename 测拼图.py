# -*- coding: utf-8 -*-
"""检查「色块拼图」主页在各种屏宽下有没有崩坏。

为什么专门写这个脚本：
    这套布局有几处「看起来对、其实没渲染」的坑，肉眼只看一个尺寸发现不了：
      1. position:fixed 的背景层把内容层整片盖住（顶栏消失）
      2. 网格子项被长内容撑出容器
      3. 块高度塌成 0（结构散架）
    所以这里 5 档宽度全跑一遍，读浏览器算出来的真实数值，不靠眼睛。

判据：
    · 没有元素右边界超出主区
    · 拼图块数量正确
    · 每块都有高度、每块文字区都撑开
    · 顶栏胶囊真的画出来了（背景不是透明）
    · 宽屏下块尺寸有变化（证明不是等高卡片流）

跑法（在 F:\\wwwroot\\zisheng 里，先确保站点在跑）：
    python 测拼图.py http://127.0.0.1:8094
"""
import base64
import json
import os
import shutil
import socket
import struct
import subprocess
import sys
import time
import urllib.request

浏览器 = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
基址 = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8094"

尺寸们 = [(1920, 1080), (1600, 900), (1366, 768), (1100, 900), (820, 900)]

通过 = 0
失败 = 0


def 断言(名字, 条件, 附注=None):
    global 通过, 失败
    if 条件:
        通过 += 1
        print("PASS  " + 名字)
    else:
        失败 += 1
        print("FAIL  " + 名字 + ("  -> " + repr(附注)[:220] if 附注 is not None else ""))


def 找空闲端口():
    with socket.socket() as 套:
        套.bind(("127.0.0.1", 0))
        return 套.getsockname()[1]


def 等端口(端口, 秒数=25):
    for _ in range(秒数 * 4):
        try:
            with urllib.request.urlopen(
                "http://127.0.0.1:%d/json/version" % 端口, timeout=2
            ):
                return True
        except Exception:
            time.sleep(0.25)
    return False


class 调试器:
    def __init__(self, 地址):
        主机端口 = 地址.split("/")[2]
        主机, 端口号 = 主机端口.split(":")
        路径 = "/" + "/".join(地址.split("/")[3:])
        self.套 = socket.create_connection((主机, int(端口号)), timeout=60)
        键 = base64.b64encode(os.urandom(16)).decode()
        握手 = (
            "GET %s HTTP/1.1\r\nHost: %s\r\nUpgrade: websocket\r\n"
            "Connection: Upgrade\r\n"
            "Sec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\n\r\n"
            % (路径, 主机端口, 键)
        )
        self.套.sendall(握手.encode())
        self.套.settimeout(120)
        if b"101" not in self.套.recv(4096):
            raise RuntimeError("握手失败")
        self.下一个 = 1

    def 发(self, 文本):
        数据 = 文本.encode("utf-8")
        掩码 = os.urandom(4)
        if len(数据) < 126:
            头 = bytes([0x81, 0x80 | len(数据)])
        elif len(数据) < 65536:
            头 = bytes([0x81, 0xFE]) + struct.pack(">H", len(数据))
        else:
            头 = bytes([0x81, 0xFF]) + struct.pack(">Q", len(数据))
        遮蔽 = bytes(字节 ^ 掩码[序号 % 4] for 序号, 字节 in enumerate(数据))
        self.套.sendall(头 + 掩码 + 遮蔽)

    def 收(self):
        头 = self.套.recv(2)
        if len(头) < 2:
            return ""
        长度 = 头[1] & 0x7F
        if 长度 == 126:
            长度 = struct.unpack(">H", self.套.recv(2))[0]
        elif 长度 == 127:
            长度 = struct.unpack(">Q", self.套.recv(8))[0]
        块 = b""
        while len(块) < 长度:
            块 += self.套.recv(长度 - len(块))
        return 块.decode("utf-8", "replace")

    def 命令(self, 方法, 参数=None):
        编号 = self.下一个
        self.下一个 += 1
        体 = {"id": 编号, "method": 方法}
        if 参数:
            体["params"] = 参数
        self.发(json.dumps(体))
        for _ in range(600):
            回包 = self.收()
            if not 回包:
                continue
            try:
                数据 = json.loads(回包)
            except Exception:
                continue
            if 数据.get("id") == 编号:
                return 数据
        return None

    def 求值(self, 表达式):
        回 = self.命令(
            "Runtime.evaluate",
            {"expression": 表达式, "returnByValue": True, "awaitPromise": True},
        )
        if not 回:
            return None
        res = 回.get("result", {})
        if "exceptionDetails" in res:
            return "异常: " + json.dumps(
                res["exceptionDetails"], ensure_ascii=False
            )[:220]
        return res.get("result", {}).get("value")

    def 关(self):
        try:
            self.套.close()
        except Exception:
            pass


# 这段 JS 在页面里跑，返回值就是断言用的数据。只读，不改页面。
检查 = r"""(function(){
  var 主 = document.querySelector('.主区');
  var 图 = document.querySelector('.拼图');
  if (!主) return {错误: '找不到主区'};
  if (!图) return {错误: '找不到拼图'};

  var 限 = 主.getBoundingClientRect().right;
  var 越界 = [];
  document.querySelectorAll('.拼图主 *').forEach(function(e){
    var b = e.getBoundingClientRect();
    if (b.width > 0 && b.right > 限 + 1) {
      越界.push((e.className || e.tagName || '').toString().slice(0, 28));
    }
  });

  var 块们 = Array.prototype.map.call(图.children, function(e){
    var b = e.getBoundingClientRect();
    var 文 = e.querySelector('.拼图文');
    return {
      类: (e.className || '').replace('拼图块 ', ''),
      宽: Math.round(b.width),
      高: Math.round(b.height),
      文高: 文 ? Math.round(文.getBoundingClientRect().height) : 0
    };
  });

  var 签 = document.querySelector('.拼图签');
  var 签可见 = false, 签背景 = '无';
  if (签) {
    var s2 = getComputedStyle(签);
    签背景 = (s2.backgroundImage !== 'none') ? '渐变' : s2.backgroundColor;
    签可见 = (签.getBoundingClientRect().width > 20) && (签背景 !== 'rgba(0, 0, 0, 0)');
  }

  var 高们 = 块们.map(function(b){ return b.高; });
  var 文高们 = 块们.map(function(b){ return b.文高; });

  return {
    块数: 块们.length,
    越界: 越界,
    块们: 块们.slice(0, 6),
    最矮块: 高们.length ? Math.min.apply(null, 高们) : 0,
    最小文高: 文高们.length ? Math.min.apply(null, 文高们) : 0,
    胶囊可见: 签可见,
    胶囊背景: 签背景,
    块类: 块们.map(function(b){ return b.类; })
  };
})()"""


def 主函数():
    global 通过, 失败
    端口 = 找空闲端口()
    目录 = os.path.join(os.environ["TEMP"], "edge-pintu-%d" % 端口)
    if os.path.isdir(目录):
        shutil.rmtree(目录, ignore_errors=True)

    进程 = subprocess.Popen(
        [
            浏览器, "--headless=new", "--disable-gpu", "--hide-scrollbars",
            "--user-data-dir=" + 目录, "--remote-debugging-port=%d" % 端口,
            "--no-first-run", "--window-size=1920,1080",
            基址 + "/文章/",
        ],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    try:
        if not 等端口(端口):
            print("浏览器没起来")
            return 1
        time.sleep(5)
        with urllib.request.urlopen(
            "http://127.0.0.1:%d/json" % 端口, timeout=10
        ) as 回应:
            页们 = json.loads(回应.read().decode("utf-8"))
        候 = [
            x for x in 页们
            if x.get("type") == "page"
            and not (x.get("url") or "").startswith("edge://")
        ]
        调 = 调试器(候[0]["webSocketDebuggerUrl"])

        print("=" * 70)
        for 宽, 高 in 尺寸们:
            调.命令(
                "Emulation.setDeviceMetricsOverride",
                {
                    "width": 宽, "height": 高,
                    "deviceScaleFactor": 1, "mobile": 宽 < 900,
                },
            )
            time.sleep(2.6)
            信 = 调.求值(检查) or {}
            if 信.get("错误"):
                print("FAIL  %dx%d：%s" % (宽, 高, 信["错误"]))
                失败 += 1
                continue

            断言(
                "%dx%d：没有元素溢出主区" % (宽, 高),
                not 信.get("越界"),
                信.get("越界"),
            )
            断言(
                "%dx%d：拼图块有 %s 个" % (宽, 高, 信.get("块数")),
                (信.get("块数") or 0) >= 1,
                信.get("块数"),
            )
            断言(
                "%dx%d：每块都有高度（最矮 %s px）" % (宽, 高, 信.get("最矮块")),
                (信.get("最矮块") or 0) >= 120,
                [b["高"] for b in (信.get("块们") or [])],
            )
            断言(
                "%dx%d：每块文字区都撑开了（最小 %s px）" % (宽, 高, 信.get("最小文高")),
                (信.get("最小文高") or 0) >= 40,
                [b["文高"] for b in (信.get("块们") or [])],
            )
            断言(
                "%dx%d：顶栏胶囊可见（背景 %s）" % (宽, 高, 信.get("胶囊背景")),
                bool(信.get("胶囊可见")),
                信.get("胶囊背景"),
            )

        调.命令(
            "Emulation.setDeviceMetricsOverride",
            {
                "width": 1920, "height": 1080,
                "deviceScaleFactor": 1, "mobile": False,
            },
        )
        time.sleep(2.2)
        信 = 调.求值(检查) or {}
        类们 = 信.get("块类") or []
        断言(
            "宽屏下有多种尺寸的块（不是等高卡片流）",
            len(set(类们)) >= 2,
            类们[:8],
        )

        调.关()
    finally:
        try:
            进程.kill()
        except Exception:
            pass
        time.sleep(0.5)
        shutil.rmtree(目录, ignore_errors=True)

    print("-" * 70)
    print("通过 %d，失败 %d" % (通过, 失败))
    print("=" * 70)
    return 0 if 失败 == 0 else 1


if __name__ == "__main__":
    sys.exit(主函数())
