# -*- coding: utf-8 -*-
"""手机尺寸巡检：逐页分段截图 + 列出横向溢出的元素。

跑法：python 截图_手机.py <输出目录> <宽> <高> <段数> <地址1> [<地址2> ...]
"""
import base64
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from urllib.parse import unquote

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from 截图 import 浏览器, 找空闲端口, 等端口, 调试器  # noqa: E402

查溢出 = r"""(()=>{
const 宽=innerWidth, 结果=[];
document.querySelectorAll('body *').forEach(元=>{
  const 框=元.getBoundingClientRect();
  if(框.width===0||框.height===0)return;
  if(元.closest('.导航,.帐索引'))return;
  if(框.right>宽+1||框.left<-1){
    const 样=getComputedStyle(元);
    if(样.position==='fixed'&&样.visibility==='hidden')return;
    结果.push((元.className||元.tagName)+' L'+Math.round(框.left)+' R'+Math.round(框.right)+' W'+Math.round(框.width));
  }
});
const 区=document.querySelector('.主区')||document.scrollingElement;
return JSON.stringify({主区高:区.scrollHeight,横溢:区.scrollWidth>区.clientWidth,文档横溢:document.documentElement.scrollWidth>宽,列:结果.slice(0,25)});
})()"""


def 主函数():
    目录出, 宽, 高, 段数 = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
    地址们 = sys.argv[5:]
    os.makedirs(目录出, exist_ok=True)
    端口 = 找空闲端口()
    目录 = os.path.join(os.environ["TEMP"], "edge-手机-%d" % 端口)
    进程 = subprocess.Popen(
        [浏览器, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--user-data-dir=" + 目录,
         "--remote-debugging-port=%d" % 端口, "--no-first-run", "--force-device-scale-factor=1",
         "--window-size=%d,%d" % (宽, 高), "about:blank"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    try:
        等端口(端口)
        time.sleep(2)
        with urllib.request.urlopen("http://127.0.0.1:%d/json" % 端口, timeout=10) as 回应:
            页们 = [页 for 页 in json.loads(回应.read().decode("utf-8")) if 页.get("type") == "page"]
        调 = 调试器(页们[0]["webSocketDebuggerUrl"])
        调.命令("Emulation.setDeviceMetricsOverride",
               {"width": 宽, "height": 高, "deviceScaleFactor": 2, "mobile": True})
        调.命令("Emulation.setTouchEmulationEnabled", {"enabled": True})
        调.命令("Page.enable")
        for 地址 in 地址们:
            名 = unquote(地址.rstrip("/").split("/")[-1] or "首页").replace("?", "_").replace("=", "_") or "首页"
            if 地址.rstrip("/").count("/") <= 2:
                名 = "首页"
            调.命令("Page.navigate", {"url": 地址})
            time.sleep(1)
            调.求值("new Promise(r=>{if(document.readyState==='complete')r(1);else addEventListener('load',()=>r(1))})")
            调.求值("(()=>{try{sessionStorage.setItem('代码本_竖屏看过','1')}catch(e){};"
                   "document.documentElement.setAttribute('data-竖屏继续','1');return 1})()")
            time.sleep(1.5)
            print("==", 名, 调.求值(查溢出))
            for 序 in range(段数):
                调.求值("(()=>{const 区=document.querySelector('.主区')||document.scrollingElement;区.scrollTop=%d;"
                       "document.querySelectorAll('img[loading=lazy]').forEach(图=>图.loading='eager');"
                       "document.querySelectorAll('.待贴').forEach(元=>元.classList.add('已贴'));return 1})()" % (序 * (高 - 100)))
                time.sleep(1.2)
                回 = 调.命令("Page.captureScreenshot", {"format": "png"})
                with open(os.path.join(目录出, "%s_%d.png" % (名, 序 + 1)), "wb") as 文件:
                    文件.write(base64.b64decode(回["result"]["data"]))
            if os.environ.get("截抽屉"):
                调.求值("(()=>{document.getElementById('抽屉钮').click();return 1})()")
                time.sleep(0.8)
                回 = 调.命令("Page.captureScreenshot", {"format": "png"})
                with open(os.path.join(目录出, "%s_抽屉.png" % 名), "wb") as 文件:
                    文件.write(base64.b64decode(回["result"]["data"]))
        调.关()
    finally:
        进程.kill()
        time.sleep(0.4)
        shutil.rmtree(目录, ignore_errors=True)


if __name__ == "__main__":
    主函数()
