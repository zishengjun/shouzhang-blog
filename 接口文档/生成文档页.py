# -*- coding: utf-8 -*-
"""把 写作API文档.md 转成一个可以直接发给别的 AI / 挂到网上的单文件 HTML。

跑法（改了 md 之后重新生成）：
    python 生成文档页.py

为什么自己写转换而不用 markdown 库：
    这台机器装依赖不方便（见 站点/压缩.py 的说明），而这份文档只用了几种
    固定语法（标题/表格/代码块/列表/引用/粗体/行内代码/分隔线），
    一百来行就够，还能把样式做成和博客一样的手帐纸风格。
"""
import html
import os
import re

根 = os.path.dirname(os.path.abspath(__file__))
源 = os.path.join(根, "写作API文档.md")
出 = os.path.join(根, "写作API文档.html")


def 行内(文):
    """行内语法：先转义 HTML，再认 `代码` 和 **粗体**。"""
    文 = html.escape(文, quote=False)
    文 = re.sub(r"`([^`]+)`", r"<code>\1</code>", 文)
    文 = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", 文)
    return 文


def 转块(行们):
    """把一组 markdown 行转成 HTML。够这份文档用就行，不求通用。"""
    出块 = []
    序 = 0
    在表 = False
    在列 = False
    列号 = False

    def 收列():
        nonlocal 在列, 列号
        if 在列:
            出块.append("</ol>" if 列号 else "</ul>")
            在列 = False

    def 收表():
        nonlocal 在表
        if 在表:
            出块.append("</tbody></table>")
            在表 = False

    while 序 < len(行们):
        行 = 行们[序]

        # 代码块
        if 行.startswith("```"):
            收列(); 收表()
            码 = []
            序 += 1
            while 序 < len(行们) and not 行们[序].startswith("```"):
                码.append(行们[序])
                序 += 1
            出块.append("<pre><code>%s</code></pre>" % html.escape("\n".join(码), quote=False))
            序 += 1
            continue

        # 表格
        if 行.startswith("|"):
            收列()
            格 = [格.strip() for 格 in 行.strip("|").split("|")]
            if all(re.fullmatch(r":?-{2,}:?", 格或) for 格或 in 格):
                序 += 1
                continue   # 分隔行
            if not 在表:
                出块.append('<table><thead><tr>%s</tr></thead><tbody>'
                            % "".join("<th>%s</th>" % 行内(格或) for 格或 in 格))
                在表 = True
            else:
                出块.append("<tr>%s</tr>" % "".join("<td>%s</td>" % 行内(格或) for 格或 in 格))
            序 += 1
            continue
        收表()

        # 标题
        命 = re.match(r"^(#{1,4})\s+(.*)$", 行)
        if 命:
            收列()
            层 = len(命.group(1))
            题 = 命.group(2)
            锚 = re.sub(r"[^\w\u4e00-\u9fa5]+", "-", 题).strip("-")
            出块.append('<h%d id="%s">%s</h%d>' % (层, 锚, 行内(题), 层))
            序 += 1
            continue

        # 分隔线
        if re.fullmatch(r"-{3,}", 行.strip()):
            收列()
            出块.append("<hr>")
            序 += 1
            continue

        # 引用
        if 行.startswith(">"):
            收列()
            引 = []
            while 序 < len(行们) and 行们[序].startswith(">"):
                引.append(行们[序].lstrip("> ").rstrip())
                序 += 1
            出块.append("<blockquote>%s</blockquote>" % "<br>".join(行内(句) for 句 in 引 if 句))
            continue

        # 有序 / 无序列表
        命 = re.match(r"^(\d+)\.\s+(.*)$", 行)
        命2 = re.match(r"^[-*]\s+(.*)$", 行)
        if 命 or 命2:
            要号 = bool(命)
            if not 在列 or 列号 != 要号:
                收列()
                出块.append("<ol>" if 要号 else "<ul>")
                在列 = True
                列号 = 要号
            出块.append("<li>%s</li>" % 行内(命.group(2) if 命 else 命2.group(1)))
            序 += 1
            continue
        收列()

        # 空行
        if not 行.strip():
            序 += 1
            continue

        # 普通段落（斜体收尾行 *…* 认一下）
        文 = 行.strip()
        if 文.startswith("*") and 文.endswith("*") and not 文.startswith("**"):
            出块.append("<p><i>%s</i></p>" % 行内(文.strip("*")))
        else:
            出块.append("<p>%s</p>" % 行内(文))
        序 += 1

    收列(); 收表()
    return "\n".join(出块)


样式 = """
:root { --纸:#f6f0e3; --卡:#fffdf7; --墨:#2f2a25; --墨浅:#6c6257; --红:#cf4f39; --线:rgba(110,90,60,.2); }
* { box-sizing:border-box; }
body { margin:0; background:var(--纸); color:var(--墨);
  font:15px/1.85 "PingFang SC","Microsoft YaHei",system-ui,sans-serif; }
.纸 { max-width:880px; margin:0 auto; padding:44px 30px 90px; }
h1 { font-size:27px; line-height:1.4; border-bottom:3px double var(--线); padding-bottom:14px; }
h2 { font-size:21px; margin-top:44px; padding-left:12px; border-left:5px solid var(--红); }
h3 { font-size:17.5px; margin-top:32px; }
h4 { font-size:15.5px; }
p { margin:.7em 0; }
blockquote { margin:14px 0; padding:12px 18px; background:var(--卡);
  border-left:4px solid #f1c96b; border-radius:0 8px 8px 0; color:var(--墨浅); }
code { background:rgba(110,90,60,.1); padding:1px 6px; border-radius:4px;
  font-family:ui-monospace,Consolas,monospace; font-size:.92em; }
pre { background:#282c34; color:#d7dae0; padding:16px 18px; border-radius:10px;
  overflow-x:auto; line-height:1.7; }
pre code { background:none; padding:0; color:inherit; }
table { border-collapse:collapse; width:100%; margin:14px 0; background:var(--卡);
  border-radius:10px; overflow:hidden; box-shadow:0 1px 3px rgba(70,50,20,.12); }
th,td { border:1px solid var(--线); padding:8px 12px; text-align:left; vertical-align:top; }
th { background:rgba(110,90,60,.08); }
hr { border:none; border-top:1.5px dashed var(--线); margin:34px 0; }
li { margin:.35em 0; }
b { color:#1f1b16; }
a { color:var(--红); }
@media (max-width:640px){ .纸{padding:26px 16px 70px;} table{display:block;overflow-x:auto;} }
@media print { body{background:#fff;} pre{white-space:pre-wrap;} }
"""


def 主函数():
    with open(源, "r", encoding="utf-8") as 文件:
        行们 = 文件.read().splitlines()
    正文 = 转块(行们)
    页 = ("<!doctype html><html lang='zh-CN'><head><meta charset='utf-8'>"
          "<meta name='viewport' content='width=device-width,initial-scale=1'>"
          "<meta name='robots' content='noindex,nofollow'>"
          "<title>子书梦夏博客 · 写作 API 文档</title>"
          "<style>%s</style></head><body><div class='纸'>%s</div></body></html>"
          % (样式, 正文))
    with open(出, "w", encoding="utf-8") as 文件:
        文件.write(页)
    print("生成好了：", 出, os.path.getsize(出), "字节")


if __name__ == "__main__":
    主函数()