# -*- coding: utf-8 -*-
"""第 4 层（可选）：构建期压缩 —— 先只量效果，不动线上任何东西。

做法：一个保守的 CSS 压缩器（纯 Python，不引 node 工具链）：
  1. 去掉 /* 注释 */，但字符串里的东西一律不动（content:"a/*b*/" 不能被吃掉）
  2. 空白折叠成一个
  3. 只删 { } ; , > ~ : 这些符号两边的空格
     ★ 故意不碰 + 和 -：站里大量 calc(100% - 8px)，删掉空格就废了（这是压缩器最常见的坑）
输出到 静态/样式/压缩/ 下，和原文件比原始体积 + gzip 体积。
"""
import glob
import gzip
import os
import re

出目录 = "静态/样式/压缩"
os.makedirs(出目录, exist_ok=True)

切模式 = re.compile(r'(/\*.*?\*/)|("(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\')', re.S)


def 压(文):
    段们 = 切模式.split(文)
    出 = []
    for 段 in 段们:
        if 段 is None:
            continue
        if 段.startswith("/*") and 段.endswith("*/") and len(段) > 3:
            continue                      # 注释：整条扔掉
        if 段[:1] in ("'", '"'):
            出.append(段)                  # 字符串：原样保留
            continue
        段 = re.sub(r"\s+", " ", 段)
        段 = re.sub(r"\s*([{};,:>~])\s*", r"\1", 段)
        出.append(段)
    return "".join(出).strip()


url模式 = re.compile(r'(url\(\s*[\'"]?)([^\'")]+)')


def 补正相对路径(文):
    """压缩副本放在 静态/样式/压缩/ 下，比源文件深一层。

    所以 CSS 里的**相对** url() 必须多跳一层，否则会指错地方。
    实例：鼠标.css 里写 url("../鼠标/箭头.cur")，源文件在 静态/样式/ 下正好指到
    静态/鼠标/箭头.cur；但压缩副本在 静态/样式/压缩/ 下，同样的相对路径就变成
    静态/样式/鼠标/箭头.cur —— 404，自定义光标全废（2026-11-30 实测抓到）。

    绝对路径（/ 开头）、外链、data: 不动，只把相对路径前面补一层 ../
    保留原来的引号写法，避免把带中文的路径弄坏。
    """

    def 换(匹配):
        前缀 = 匹配.group(1)
        址 = 匹配.group(2).strip()
        if 址.startswith(("/", "http://", "https://", "data:", "#")):
            return 匹配.group(0)
        return 前缀 + "../" + 址

    return url模式.sub(换, 文)


原总 = 压总 = 原gz = 压gz = 0
行们 = []
for 源 in sorted(glob.glob("静态/样式/*.css")):
    名 = os.path.basename(源)
    原字节 = open(源, "rb").read()
    压字节 = 补正相对路径(压(原字节.decode("utf-8"))).encode("utf-8")
    出 = os.path.join(出目录, 名.replace(".css", ".min.css"))
    open(出, "wb").write(压字节)
    原gz += len(gzip.compress(原字节, 9))
    压gz += len(gzip.compress(压字节, 9))
    原总 += len(原字节)
    压总 += len(压字节)
    行们.append((名, len(原字节) / 1024, len(压字节) / 1024))

行们.sort(key=lambda x: -x[1])
print("%-18s %8s %8s %7s" % ("文件", "原始", "压缩后", "省"))
for 名, 前, 后 in 行们[:8]:
    print("%-18s %6.1fKB %6.1fKB %6.0f%%" % (名, 前, 后, 100 * (1 - 后 / 前)))
print("-" * 46)
print("合计 原始 %.0fKB → 压缩 %.0fKB（省 %.0f%%）"
      % (原总 / 1024, 压总 / 1024, 100 * (1 - 压总 / 原总)))
print("合计 gzip  %.0fKB → %.0fKB（省 %.0f%%）"
      % (原gz / 1024, 压gz / 1024, 100 * (1 - 压gz / 原gz)))
