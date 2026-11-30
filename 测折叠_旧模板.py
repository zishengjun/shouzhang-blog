# -*- coding: utf-8 -*-
"""验证「旧模板结构」下侧栏折叠是否也生效（线上真实处境）。

为什么专门测这个：
    线上 DEBUG=0，Django 用 cached.Loader，模板缓存在进程内存里。
    改模板不重启进程 → 线上模板永远是旧的，只有 CSS/JS 是新的。
    后台.js 因此写成了「两种结构都认」：没有 .导航项们 / data-组 / <button>
    的旧模板，运行时会自己补齐再折叠。
    这个脚本在真实页面上把侧栏还原成旧结构，再重新跑一遍折叠逻辑。

跑法：
    python 测折叠_旧模板.py http://127.0.0.1:8099
    python 测折叠_旧模板.py http://127.0.0.1:8094   # 线上这种「旧模板」直接测最真实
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

import 配置 as 本机配置
用户名 = 本机配置.管理员["用户名"]
密码 = 本机配置.管理员["密码"]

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


# 把当前侧栏改造成「旧模板」的样子：
#   · 标题从 button 换回 <div class="后导航标">纯文字</div>
#   · 拆掉 .导航项们 包裹层，链接直接挂在组上
#   · 去掉 data-组
改造旧 = """(function(){
  document.querySelectorAll('.后导航 .导航组').forEach(function(组){
    var 标 = 组.querySelector('.后导航标');
    var 包 = 组.querySelector('.导航项们');
    if (!标 || !包) return;
    // 拆包裹：把链接直接挪到组上
    while (包.firstChild) 组.appendChild(包.firstChild);
    包.remove();
    // 标题换回 div，只留文字
    var 新 = document.createElement('div');
    新.className = '后导航标';
    新.textContent = 标.textContent.trim();
    组.replaceChild(新, 标);
    // 去掉 data-组
    组.removeAttribute('data-组');
    // 清掉折叠留下的状态
    组.classList.remove('展开');
  });
  // 记忆也清掉，模拟第一次访问
  try { localStorage.removeItem('后台侧栏展开组'); } catch(e) {}
  return {
    组数: document.querySelectorAll('.后导航 .导航组').length,
    还剩包裹: document.querySelectorAll('.导航项们').length,
    还剩data组: document.querySelectorAll('[data-组]').length,
    标题是DIV: (document.querySelector('.后导航标')||{}).tagName
  };
})()"""

# 重新执行折叠逻辑：JS 只在页面加载时跑一次，改造后要手动再触发。
# 最省事的办法是真的重新加载页面 —— 但那样会把旧结构丢掉。
# 所以这里直接再跑一遍同样的初始化：把 <script> 重新插入一次。
重跑脚本 = """(function(){
  var 旧 = document.querySelector('script[src*="后台.js"]');
  if(!旧) return '找不到 后台.js';
  var 新 = document.createElement('script');
  新.src = 旧.src + '&_r=' + Date.now();   // 加参数破缓存，强制重新拉
  document.body.appendChild(新);
  return '已重新加载 后台.js';
})()"""

读状态 = """(function(){
  var 开 = [], 关 = [];
  document.querySelectorAll('.后导航 .导航组').forEach(function(组){
    var 标 = 组.querySelector('.后导航标');
    var 名 = 组.dataset.组 || (标 ? 标.textContent.trim() : '(无名)');
    if (组.classList.contains('展开')) 开.push(名); else 关.push(名);
  });
  var 侧 = document.querySelector('.后侧栏');
  var 底 = document.querySelector('.后侧底');
  var 视高 = window.innerHeight;
  var db = 底 ? 底.getBoundingClientRect() : null;
  return {
    展开: 开, 收起: 关,
    标题标签: (document.querySelector('.后导航标')||{}).tagName || '(无)',
    有包裹: document.querySelectorAll('.导航项们').length,
    有data组: document.querySelectorAll('[data-组]').length,
    侧滚高: 侧 ? 侧.scrollHeight : 0,
    侧可视: 侧 ? 侧.clientHeight : 0,
    底在屏内: db ? (db.top >= 0 && db.bottom <= 视高 + 1) : null
  };
})()"""


def 主函数():
    端口 = 找空闲端口()
    目录 = os.path.join(os.environ["TEMP"], "edge-旧模板-%d" % 端口)
    if os.path.isdir(目录):
        shutil.rmtree(目录, ignore_errors=True)

    进程 = subprocess.Popen(
        [
            浏览器, "--headless=new", "--disable-gpu", "--hide-scrollbars",
            "--user-data-dir=" + 目录, "--remote-debugging-port=%d" % 端口,
            "--no-first-run", "--window-size=1920,1080",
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
                 {"width": 1920, "height": 1080, "deviceScaleFactor": 1, "mobile": False})

        调.求值(
            "(function(){document.querySelector('input[name=username]').value=%s;"
            "document.querySelector('input[name=password]').value=%s;"
            "document.querySelector('form').submit();return 1;})()"
            % (json.dumps(用户名), json.dumps(密码))
        )
        time.sleep(4)
        调.求值("location.href = %s" % json.dumps(基址 + "/写/"))
        time.sleep(3.5)

        print("【0】先把侧栏还原成旧模板结构（模拟线上缓存未刷新）")
        改 = 调.求值(改造旧)
        print("    改造结果:", 改)
        判(isinstance(改, dict) and 改.get("还剩包裹") == 0, "已拆掉 .导航项们 包裹层")
        判(isinstance(改, dict) and 改.get("还剩data组") == 0, "已去掉 data-组")
        判(isinstance(改, dict) and 改.get("标题是DIV") == "DIV", "标题已换回 DIV")

        print("【1】重新执行 后台.js 的折叠逻辑")
        调.求值(重跑脚本)
        time.sleep(3)   # 等脚本重新下载执行

        态 = 调.求值(读状态)
        print("    状态:", json.dumps(态, ensure_ascii=False))
        判(态.get("有包裹") == 7, "JS 自动补出了 7 个 .导航项们（旧结构→新结构）")
        判(态.get("有data组") == 7, "JS 自动补出了 data-组")
        判(态.get("标题标签") == "BUTTON", "JS 把标题换成了 <button>（可键盘操作）")
        判(len(态.get("展开") or []) == 1, "旧模板下同样只展开一组：%s" % 态.get("展开"))
        判(态.get("底在屏内") is True, "底部按钮在屏内")
        判(态.get("侧滚高", 1) <= 态.get("侧可视", 0) + 1,
           "侧栏不溢出（滚高 %s / 可视 %s）" % (态.get("侧滚高"), 态.get("侧可视")))

        print("【2】旧模板结构下点标题，能否开合")
        调.求值(
            "(function(){var 标=document.querySelectorAll('.后导航标')[3];"
            "if(标)标.click();return 1;})()"
        )
        time.sleep(0.6)
        态 = 调.求值(读状态)
        判(len(态.get("展开") or []) == 1 and 态.get("展开") != ["写作"],
           "点第 4 组后切换成功：%s" % 态.get("展开"))
        判(态.get("底在屏内") is True, "点开后底部按钮仍在屏内")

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
