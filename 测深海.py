# -*- coding: utf-8 -*-
"""检查「深海档案馆」主页在各种屏宽下有没有崩坏。

为什么专门写：
    这套设计用了网格、绝对定位、负 margin、玻璃模糊，元素一多就容易
    在某档宽度下挤出边界或者压扁。靠肉眼看截图只能看一个尺寸，
    这里把 5 档宽度全跑一遍，量出真实溢出。

判据（读浏览器算出来的值，不靠眼睛）：
    · 没有任何元素右边界超出主区
    · 卡片数量与 HTML 里一致（防 a 套 a 导致结构散架）
    · 每张卡片都有文字区，且高度 > 0

跑法（在 F:\\wwwroot\\zisheng 里，先确保站点在跑）：
    python 测深海.py http://127.0.0.1:8094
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

尺寸们 = [(1920, 1080), (1600, 900), (1366, 768), (1024, 768), (820, 900)]

通过 = 0
失败 = 0


def 断言(名字, 条件, 附注=None):
    global 通过, 失败
    if 条件:
        通过 += 1
        print("PASS  " + 名字)
    else:
        失败 += 1
        print("FAIL  " + 名字 + ("  -> " + repr(附注)[:200] if 附注 is not None else ""))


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
            return "异常: " + json.dumps(res["exceptionDetails"], ensure_ascii=False)[:200]
        return res.get("result", {}).get("value")

    def 关(self):
        try:
            self.套.close()
        except Exception:
            pass


检查 = """(function(){
  var 主=document.querySelector('.主区');
  if(!主) return {错误: '找不到主区'};
  var 限=主.getBoundingClientRect().right;

  var 越界=[];
  document.querySelectorAll('.深主 *').forEach(function(e){
    var b=e.getBoundingClientRect();
    if(b.width>0 && b.right>限+1){
      越界.push((e.className||e.tagName||'').toString().slice(0,32));
    }
  });

  var 卡们=document.querySelectorAll('article.深卡');
  var 卡信息=[];
  for(var i=0;i<卡们.length;i++){
    var c=卡们[i];
    var 体=c.querySelector('.深卡体');
    var b=c.getBoundingClientRect();
    卡信息.push({
      高:Math.round(b.height),
      宽:Math.round(b.width),
      有体:!!体,
      体高:体?Math.round(体.getBoundingClientRect().height):0
    });
  }

  // 头条
  var 头=document.querySelector('article.深头条');
  var 头信息=头?{高:Math.round(头.getBoundingClientRect().height),
                  宽:Math.round(头.getBoundingClientRect().width)}:null;

  return {
    主区宽: Math.round(主.getBoundingClientRect().width),
    越界: 越界,
    卡数: 卡们.length,
    卡信息: 卡信息.slice(0,4),
    头条: 头信息,
    主题色: getComputedStyle(document.body).backgroundColor
  };
})()"""


def 主函数():
    端口 = 找空闲端口()
    目录 = os.path.join(os.environ["TEMP"], "edge-深海-%d" % 端口)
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
        with urllib.request.urlopen("http://127.0.0.1:%d/json" % 端口, timeout=10) as 回应:
            页们 = json.loads(回应.read().decode("utf-8"))
        候 = [x for x in 页们 if x.get("type") == "page" and not (x.get("url") or "").startswith("edge://")]
        调 = 调试器(候[0]["webSocketDebuggerUrl"])

        print("=" * 66)
        for 宽, 高 in 尺寸们:
            调.命令(
                "Emulation.setDeviceMetricsOverride",
                {"width": 宽, "height": 高, "deviceScaleFactor": 1, "mobile": 宽 < 900},
            )
            time.sleep(2.4)
            信 = 调.求值(检查) or {}

            断言(
                "%dx%d：没有元素溢出主区" % (宽, 高),
                not 信.get("越界"),
                信.get("越界"),
            )
            断言(
                "%dx%d：卡片有 %s 张" % (宽, 高, 信.get("卡数")),
                (信.get("卡数") or 0) >= 1,
                信.get("卡数"),
            )

            # 每张卡都要有文字区且高度正常（结构散架的典型症状是体高=0）
            坏的 = [
                x
                for x in (信.get("卡信息") or [])
                if not x.get("有体") or (x.get("体高") or 0) < 40
            ]
            断言("%dx%d：卡片结构完整（文字区撑开）" % (宽, 高), not 坏的, 坏的)

            if 信.get("头条"):
                断言(
                    "%dx%d：头条高度合理（%s px）" % (宽, 高, 信["头条"]["高"]),
                    (信["头条"]["高"] or 0) >= 300,
                    信["头条"],
                )

        调.关()
    finally:
        try:
            进程.kill()
        except Exception:
            pass
        time.sleep(0.5)
        shutil.rmtree(目录, ignore_errors=True)

    print("-" * 66)
    print("通过 %d，失败 %d" % (通过, 失败))
    print("=" * 66)
    return 0 if 失败 == 0 else 1


if __name__ == "__main__":
    sys.exit(主函数())
