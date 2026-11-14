# -*- coding: utf-8 -*-
"""量侧栏各块的真实高度，找出哪里溢出。

为什么要专门量：
    「一句话」压住「登录」这种重叠，靠眼睛看只能猜。
    这里把每个块的 top/bottom 打在数组里，一眼就能看出是谁挤了谁。

跑法：
    python 量侧栏.py http://127.0.0.1:8094            # 默认 1440x900
    python 量侧栏.py http://127.0.0.1:8094 1920 1080  # 指定尺寸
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
宽 = int(sys.argv[2]) if len(sys.argv) > 2 else 1440
高 = int(sys.argv[3]) if len(sys.argv) > 3 else 900


def 找空闲端口():
    with socket.socket() as 套:
        套.bind(("127.0.0.1", 0))
        return 套.getsockname()[1]


def 等端口(端口, 秒数=25):
    for _ in range(秒数 * 4):
        try:
            with urllib.request.urlopen("http://127.0.0.1:%d/json/version" % 端口, timeout=2):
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
            "GET %s HTTP/1.1\r\nHost: %s\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
            "Sec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\n\r\n" % (路径, 主机端口, 键)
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
            return "异常: " + json.dumps(res["exceptionDetails"], ensure_ascii=False)[:300]
        return res.get("result", {}).get("value")

    def 关(self):
        try:
            self.套.close()
        except Exception:
            pass


测量 = """(function(){
  var 侧 = document.querySelector('.侧栏');
  if (!侧) return {错误: '找不到侧栏'};
  var 列 = [];
  function 记(选择器, 名) {
    var e = document.querySelector(选择器);
    if (!e) { 列.push({块: 名, 缺: true}); return; }
    var b = e.getBoundingClientRect();
    列.push({
      块: 名,
      上: Math.round(b.top),
      下: Math.round(b.bottom),
      高: Math.round(b.height),
      滚高: e.scrollHeight,
      溢: e.scrollHeight > e.clientHeight + 1
    });
  }
  记('.侧栏顶部', '侧栏顶部(含头像)');
  记('.一句话', '一句话');
  记('.导航', '导航');
  记('.导航项', '第一个导航项(登录)');
  记('.侧栏底', '侧栏底');
  记('.侧栏小字', '写作后台');

  // 找出所有重叠的相邻块
  var 重叠 = [];
  var 有位置 = 列.filter(function(x){ return !x.缺; });
  for (var i = 0; i < 有位置.length - 1; i++) {
    var a = 有位置[i], b = 有位置[i+1];
    if (a.下 > b.上 + 1) {
      重叠.push(a.块 + ' 压住 ' + b.块 + '（差 ' + (a.下 - b.上) + 'px）');
    }
  }

  return {
    视口: {宽: window.innerWidth, 高: window.innerHeight},
    侧栏高: 侧.clientHeight,
    侧栏滚高: 侧.scrollHeight,
    侧栏能滚: 侧.scrollHeight > 侧.clientHeight + 1,
    块们: 有位置,
    重叠: 重叠
  };
})()"""


def 主函数():
    端口 = 找空闲端口()
    目录 = os.path.join(os.environ["TEMP"], "edge-量-%d" % 端口)
    if os.path.isdir(目录):
        shutil.rmtree(目录, ignore_errors=True)

    进程 = subprocess.Popen(
        [
            浏览器, "--headless=new", "--disable-gpu", "--hide-scrollbars",
            "--user-data-dir=" + 目录, "--remote-debugging-port=%d" % 端口,
            "--no-first-run", "--window-size=%d,%d" % (宽, 高),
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
                 {"width": 宽, "height": 高, "deviceScaleFactor": 1, "mobile": False})
        time.sleep(2.5)

        信 = 调.求值(测量) or {}
        print("=" * 62)
        print("视口 %sx%s   侧栏可视高 %s   侧栏内容高 %s   能滚: %s" % (
            宽, 高, 信.get("侧栏高"), 信.get("侧栏滚高"), 信.get("侧栏能滚")))
        print("-" * 62)
        for 项 in 信.get("块们") or []:
            print("  %-22s 上%5s 下%5s 高%5s%s" % (
                项["块"], 项["上"], 项["下"], 项["高"], "  ⚠溢出" if 项["溢"] else ""))
        print("-" * 62)
        重叠 = 信.get("重叠") or []
        if 重叠:
            print("重叠：")
            for 行 in 重叠:
                print("  ✗ " + 行)
        else:
            print("没有重叠 ✓")
        print("=" * 62)
        调.关()
        return 0 if not 重叠 else 1
    finally:
        try:
            进程.kill()
        except Exception:
            pass
        time.sleep(0.4)
        shutil.rmtree(目录, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(主函数())
