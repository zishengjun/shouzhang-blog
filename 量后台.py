# -*- coding: utf-8 -*-
"""量后台侧栏：每个导航组有多高、整列到底超出去多少。

为什么单独写一个：
    截图只能看出「底部被切掉了」，看不出到底超多少、哪一组最占地方。
    这里把每组的真实高度打出来，优化才有依据。

跑法：
    python 量后台.py http://127.0.0.1:8099
    python 量后台.py http://127.0.0.1:8099 1920 1080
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
基址 = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8099"
宽 = int(sys.argv[2]) if len(sys.argv) > 2 else 1920
高 = int(sys.argv[3]) if len(sys.argv) > 3 else 1080

import 配置 as 本机配置
用户名 = 本机配置.管理员["用户名"]
密码 = 本机配置.管理员["密码"]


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
            return "异常: " + json.dumps(res["exceptionDetails"], ensure_ascii=False)[:400]
        return res.get("result", {}).get("value")

    def 关(self):
        try:
            self.套.close()
        except Exception:
            pass


测量 = """(function(){
  var 侧 = document.querySelector('.后侧栏');
  if (!侧) return {错误: '找不到 .后侧栏'};
  var 导 = document.querySelector('.后导航');
  var 组们 = [];
  document.querySelectorAll('.后导航 .导航组').forEach(function(组, 序){
    var b = 组.getBoundingClientRect();
    var 标 = 组.querySelector('.后导航标');
    组们.push({
      序: 序,
      名: 标 ? 标.textContent.trim() : '(无标题组)',
      项数: 组.querySelectorAll('.后导航项').length,
      高: Math.round(b.height)
    });
  });
  var 项们 = [];
  document.querySelectorAll('.后导航项').forEach(function(项){
    var b = 项.getBoundingClientRect();
    项们.push({字: 项.textContent.replace(/\\s+/g,' ').trim(), 高: Math.round(b.height), 宽: Math.round(b.width)});
  });
  var 侧b = 侧.getBoundingClientRect();
  var 导b = 导 ? 导.getBoundingClientRect() : null;
  return {
    视口: {宽: window.innerWidth, 高: window.innerHeight},
    侧栏: {上: Math.round(侧b.top), 下: Math.round(侧b.bottom), 宽: Math.round(侧b.width),
           可视高: 侧.clientHeight, 内容高: 侧.scrollHeight,
           溢出: 侧.scrollHeight - 侧.clientHeight},
    导航: 导b ? {上: Math.round(导b.top), 下: Math.round(导b.bottom), 高: Math.round(导b.height),
                 可视高: 导.clientHeight, 内容高: 导.scrollHeight,
                 溢出: 导.scrollHeight - 导.clientHeight} : null,
    组们: 组们,
    项高范围: 项们.length ? [Math.min.apply(null, 项们.map(function(x){return x.高})),
                            Math.max.apply(null, 项们.map(function(x){return x.高}))] : [],
    项们: 项们
  };
})()"""


def 主函数():
    端口 = 找空闲端口()
    目录 = os.path.join(os.environ["TEMP"], "edge-量后台-%d" % 端口)
    if os.path.isdir(目录):
        shutil.rmtree(目录, ignore_errors=True)

    进程 = subprocess.Popen(
        [
            浏览器, "--headless=new", "--disable-gpu", "--hide-scrollbars",
            "--user-data-dir=" + 目录, "--remote-debugging-port=%d" % 端口,
            "--no-first-run", "--window-size=%d,%d" % (宽, 高),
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
                 {"width": 宽, "height": 高, "deviceScaleFactor": 1, "mobile": False})

        调.求值(
            "(function(){document.querySelector('input[name=username]').value=%s;"
            "document.querySelector('input[name=password]').value=%s;"
            "document.querySelector('form').submit();return 1;})()"
            % (json.dumps(用户名), json.dumps(密码))
        )
        time.sleep(4)
        调.求值("location.href = %s" % json.dumps(基址 + "/写/"))
        time.sleep(3.5)

        信 = 调.求值(测量)
        print("=" * 70)
        if isinstance(信, str) or not 信 or 信.get("错误"):
            print(信)
            return 1
        print("视口 %dx%d" % (宽, 高))
        侧 = 信["侧栏"]
        print("侧栏：宽 %s  上 %s 下 %s  可视高 %s  内容高 %s  溢出 %s px" % (
            侧["宽"], 侧["上"], 侧["下"], 侧["可视高"], 侧["内容高"], 侧["溢出"]))
        导 = 信["导航"]
        if 导:
            print("导航：上 %s 下 %s  可视高 %s  内容高 %s  溢出 %s px" % (
                导["上"], 导["下"], 导["可视高"], 导["内容高"], 导["溢出"]))
        print("-" * 70)
        print("各组高度：")
        for 组 in 信["组们"]:
            print("  %-12s %2d 项  高 %4d px" % (组["名"], 组["项数"], 组["高"]))
        print("-" * 70)
        print("导航项：共 %d 项，高 %s px" % (len(信["项们"]), 信["项高范围"]))
        if 信["项们"]:
            print("  第一项：%s  高%s 宽%s" % (信["项们"][0]["字"], 信["项们"][0]["高"], 信["项们"][0]["宽"]))
        print("=" * 70)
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
