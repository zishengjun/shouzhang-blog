# -*- coding: utf-8 -*-
"""给已迁移的文章补两样从旧站还能拿到的数据：封面图、浏览量。

为什么单独一个脚本：
    正文搬迁（搬迁旧博客.py）只搬了正文。列表页要好看，还需要两样东西：
      · 缩略图 —— 优先用正文里的第一张图，原站列表就是这么干的
      · 浏览量 —— 每篇文章的「xxx 阅读」，旧站页面上还在

    这两样是「读旧站 + 补自己库」，和正文迁移是两件事，单独跑更清楚，
    也能单独重跑（幂等：已有封面/浏览量就不覆盖）。

拿不到的：
    评论数（旧站评论区是 JS 异步加载的，静态抓取拿不到）、
    点赞数（同上是 JS）。
    这两个不编造，前台显示真实值（0 就是 0）。

跑法（在 F:\\wwwroot\\zisheng 里）：
    python 补列表数据.py           真补
    python 补列表数据.py 只看      只打印，不写库
"""
import os
import re
import sys
import time
import urllib.error
import urllib.request

import django

根目录 = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, 根目录)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "站点.settings")
django.setup()

from django.core.files import File  # noqa: E402

from 文章.models import 文章  # noqa: E402

旧站 = "http://117.72.40.61"
用户代理 = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"

# 旧站文章编号 → 我们自己库里的标题（用来对应）。顺序按标题认，不按编号。
标题对应 = {
    1: "欢迎来到梦夏的小空间",
    4: "ajax图书管理系统",
    5: "悲喜自渡，他人难悟",
    6: "基础词------与人有关",
    11: "基础词------日常生活",
    17: "XMLHttpRequest(XHR)服务器数据交互",
    18: "node.js",
    19: "处理异步操作的对象:Promise",
    20: "天气小部件",
    21: "野心和实力不必匹配",
    23: "什么是 Addons",
    24: "项目设立",
    25: "自定义物品",
    29: "一个人是不会仅仅被一句话打动的，除非这本就是一句她想要说的话",
    30: "匹诺康尼“静态的完美”与“动态的生命过程”的冲突",
    32: "关于《原神》剧情中尼可哲理台词的赏析与考据",
}


def 取页面(路径, 重试=3):
    for 第几次 in range(重试):
        try:
            请求 = urllib.request.Request(旧站 + 路径, headers={"User-Agent": 用户代理})
            with urllib.request.urlopen(请求, timeout=30) as 回应:
                return 回应.read().decode("utf-8", "replace")
        except (urllib.error.URLError, TimeoutError):
            if 第几次 == 重试 - 1:
                raise
            time.sleep(1.5)
    return ""


def 取阅读数(编号):
    """旧站文章页上的「xxx 阅读」。"""
    页 = 取页面("/index.php/archives/%d/" % 编号)
    命中 = re.search(r'id="Joe_Article_Views">\s*(\d+)\s*阅读', 页)
    if 命中:
        return int(命中.group(1))
    # 换个写法兜底
    命中 = re.search(r"(\d+)\s*阅读", 页)
    return int(命中.group(1)) if 命中 else 0


def 正文首图(篇):
    """拿正文里的第一张本地图，返回相对 上传/ 的路径。"""
    命中 = re.search(r"!\[[^\]]*\]\(上传/([^)]+)\)", 篇.正文)
    return 命中.group(1) if 命中 else None


def 主函数():
    只看 = "只看" in sys.argv
    补了封面 = 0
    补了阅读 = 0
    没图 = []

    for 编号, 标题 in 标题对应.items():
        篇 = 文章.objects.filter(标题=标题).first()
        if not 篇:
            print("[%d] 库里没有《%s》，跳过" % (编号, 标题))
            continue

        改动 = []

        # ---- 封面：用正文首图（原站列表也是取正文第一张图当缩略图）
        if not 篇.封面:
            相对 = 正文首图(篇)
            if 相对:
                全 = os.path.join(根目录, "上传", 相对)
                if os.path.exists(全) and os.path.getsize(全) > 0:
                    if not 只看:
                        with open(全, "rb") as 文件:
                            篇.封面.save(os.path.basename(相对), File(文件), save=False)
                        篇.save(update_fields=["封面"])
                    改动.append("封面")
                    补了封面 += 1
                else:
                    没图.append(标题)
            else:
                没图.append(标题)

        # ---- 浏览量
        阅读 = 取阅读数(编号)
        if 阅读 and 篇.浏览量 < 阅读:
            if not 只看:
                文章.objects.filter(pk=篇.pk).update(浏览量=阅读)
            改动.append("浏览 %d" % 阅读)
            补了阅读 += 1

        print("[%2d] %-38s %s" % (编号, 标题[:36], "、".join(改动) or "无需改动"))

    print("\n" + "=" * 60)
    print("补封面 %d 篇，补浏览量 %d 篇" % (补了封面, 补了阅读))
    if 没图:
        print("没有正文图可当封面的 %d 篇：" % len(没图))
        for 名 in 没图:
            print("  · " + 名)
    print("=" * 60)
    return 0


if __name__ == "__main__":
    sys.exit(主函数())
