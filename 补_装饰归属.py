# -*- coding: utf-8 -*-
"""给照片跨页里「独立的顶层装饰」补上 .附 类。

为什么需要：
    筛选是靠给每个元素打 .附（跟着照片一起藏）实现的。
    照片和紧贴它的胶带便签都打了，但这些**独立的顶层装饰**漏了：
      竖条「春雨初歇」、卡其方贴纸、页脚手写、「2026.11-摘」、
      右页的底纸 + 5 张小卡、几处回形针/箭头涂鸦、右下浅灰便签、只露角的小照片。
    结果筛完一类照片后，它们还浮在空白处，看着像排版坏了。

做法：
    按「行首特征」精确定位这些顶层元素，在 class 里补一个「附」。
    只补顶层：像 <div class="手写"> 这种是便签的子元素，父元素藏了它自然跟着藏，
    重复补只会让 CSS 变乱。

跑法：
    python 补_装饰归属.py          # 预览
    python 补_装饰归属.py --执行   # 真改
"""
import io
import re
import sys

路 = r"F:\wwwroot\zisheng\模板\空间照片墙.html"

# 需要补 .附 的顶层装饰：用「行首特征」定位，避免行号漂移后改错
要补 = [
    ('<div class="片" style="left:33%; top:80.6%;', "⑦ 右下浅灰便签"),
    ('<div class="片" style="left:35.2%; top:76.4%;', "⑦ 只露角的小照片"),
    ('<div class="竖条">', "⑧ 竖条「春雨初歇」"),
    ('<div class="片" style="left:4.4%; top:53.6%;', "⑧ 卡其贴纸 1"),
    ('<div class="片" style="left:5.2%; top:61.4%;', "⑧ 卡其贴纸 2"),
    ('<div class="页脚手写">', "⑨ 页脚手写"),
    ('<svg class="涂鸦" style="left:19.6%;', "⑨ 弧线涂鸦"),
    ('<div class="底纸"></div>', "右页底纸"),
    ('<div class="小卡" style="left:73.8%;', "小卡 1 手写笔记"),
    ('<div class="小卡" style="left:79.4%;', "小卡 2 叶标本"),
    ('<div class="小卡" style="left:84.8%;', "小卡 3 天空绿叶"),
    ('<div class="小卡" style="left:75.6%;', "小卡 4 旧木盒"),
    ('<div class="小卡" style="left:81.6%;', "小卡 5 台灯窗景"),
    ('<svg class="涂鸦" style="left:90.6%;', "底纸右侧四角星"),
    ('<svg class="涂鸦" style="left:79.2%;', "底纸下缘回形针"),
    ('<svg class="涂鸦" style="left:61.4%;', "中部回形针"),
    ('<span class="手写" style="position:absolute;left:64.4%;', "中部手写日期"),
    ('<svg class="涂鸦" style="left:63.2%;', "中部两条箭头"),
]


def 主函数():
    执行 = "--执行" in sys.argv
    文 = io.open(路, encoding="utf-8").read()
    行们 = 文.split("\n")

    改了 = 0
    漏了 = []
    for 特征, 说明 in 要补:
        找到 = False
        for i, 行 in enumerate(行们):
            if 特征 not in 行:
                continue
            找到 = True
            头 = 行.split(">")[0]
            # 已经带「附」就跳过
            if re.search(r'class="[^"]*\b附\b[^"]*"', 头):
                print("  已有 .附    %-18s 第 %d 行" % (说明, i + 1))
                break
            # 在 class="xxx" 里补一个「附」
            新 = re.sub(r'class="([^"]*)"',
                        lambda m: 'class="%s 附"' % m.group(1), 行, count=1)
            if 新 == 行:
                print("  ✗ 没匹配到  %s 第 %d 行" % (说明, i + 1))
                break
            print("  补 .附      %-18s 第 %d 行" % (说明, i + 1))
            行们[i] = 新
            改了 += 1
            break
        if not 找到:
            漏了.append(说明)

    print()
    print("补了 %d 处" % 改了)
    if 漏了:
        print("★ 没找到：", "、".join(漏了))
        return 1

    if 执行:
        io.open(路, "w", encoding="utf-8", newline="").write("\n".join(行们))
        print("已写入", 路)
    else:
        print("预览完毕。要真的改，加 --执行")
    return 0


if __name__ == "__main__":
    sys.exit(主函数())