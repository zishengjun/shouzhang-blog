# -*- coding: utf-8 -*-
"""验证 Markdown 渲染：媒体指令、代码块、行内代码、表格。

跑法（在 F:\\wwwroot\\zisheng 里）：
    python 测渲染.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "站点.settings")

import django

django.setup()

from 站点.工具 import 渲染  # noqa: E402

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


围栏 = "```"

# ---------------------------------------------------------------- 媒体指令
结果 = 渲染("前\n\n@[bilibili](BV1jUAKeLEbG)\n\n后")
断言("bilibili 指令变成 iframe", "player.bilibili.com" in 结果, 结果)
断言("  BV 号带对了", "bvid=BV1jUAKeLEbG" in 结果, 结果)
断言("  指令本身不残留", "@[bilibili]" not in 结果, 结果)

结果 = 渲染("@[网易云](2136278792)")
断言("网易云指令变成播放器", "music.163.com" in 结果, 结果)

结果 = 渲染("@[视频](上传/附件/a.mp4)")
断言("本地视频变成 <video>", "<video" in 结果 and "a.mp4" in 结果, 结果)

结果 = 渲染("@[音频](上传/附件/b.mp3)")
断言("本地音频变成 <audio>", "<audio" in 结果 and "b.mp3" in 结果, 结果)

# 多条混排
结果 = 渲染("a\n\n@[bilibili](BV1jUAKeLEbG)\n\n中\n\n@[网易云](2136278792)\n\n尾")
断言("多条媒体都渲染了", 结果.count("媒体框") == 2, 结果)

# ---------------------------------------------------------------- 安全
结果 = 渲染("@[bilibili](javascript:alert(1))")
断言("javascript: 不会被当成播放器", "player.bilibili.com" not in 结果, 结果)
断言("  也不会变成可点链接", 'href="javascript:' not in 结果, 结果)

结果 = 渲染("@[视频](上传/附件/x.html)")
断言("html 后缀不允许当视频", "<video" not in 结果, 结果)

结果 = 渲染("@[视频](http://evil.com/x.mp4)")
断言("外站视频不渲染（只认 上传/）", "<video" not in 结果, 结果)

# ---------------------------------------------------------------- 代码块不被误伤
代码块文 = "说明：\n\n" + 围栏 + "\n@[bilibili](BV1jUAKeLEbG)\n" + 围栏 + "\n\n结束"
结果 = 渲染(代码块文)
断言("围栏代码块里的指令不渲染", "player.bilibili.com" not in 结果, 结果)
断言("  指令原样保留在代码块里", "@[bilibili]" in 结果, 结果)

代码块2 = 围栏 + "python\nprint('@[bilibili](BV1xxx)')\n" + 围栏
结果 = 渲染(代码块2)
断言("带语言的围栏代码块里的指令不渲染", "player.bilibili.com" not in 结果, 结果)

行内文 = "写作 " + chr(96) + "@[bilibili](BV1jUAKeLEbG)" + chr(96) + " 这样"
结果 = 渲染(行内文)
断言("行内代码里的指令不渲染", "player.bilibili.com" not in 结果, 结果)

# ---------------------------------------------------------------- 基础语法没坏
结果 = 渲染("[文字](https://a.com)")
断言("普通链接正常", 'href="https://a.com"' in 结果, 结果)

结果 = 渲染("**粗体** 和 *斜体*")
断言("粗体正常", "<strong>粗体</strong>" in 结果, 结果)
断言("斜体正常", "<em>斜体</em>" in 结果, 结果)

结果 = 渲染("| A | B |\n| --- | --- |\n| 1 | 2 |")
断言("表格正常", "<table>" in 结果 and "<td>1</td>" in 结果, 结果)

结果 = 渲染(围栏 + "python\nprint(1)\n" + 围栏)
断言("代码块高亮生效", "代码块" in 结果 and "print" in 结果, 结果)

结果 = 渲染("> 引用")
断言("引用正常", "<blockquote>" in 结果, 结果)

结果 = 渲染("- 一\n- 二")
断言("列表正常", "<li>一</li>" in 结果, 结果)

# ---------------------------------------------------------------- 图片
结果 = 渲染("![说明](上传/文内图/x.png)")
断言("正文图片补成可访问地址", 'src="/上传/文内图/x.png"' in 结果, 结果)

结果 = 渲染("![外站](https://example.com/a.png)")
断言("外站图片不改", 'src="https://example.com/a.png"' in 结果, 结果)

结果 = 渲染("![绝对]( /上传/已带前缀.png )")
断言("已经带前导斜号的不重复补", "//上传" not in 结果.replace("http", ""), 结果)

结果 = 渲染("@[视频](上传/附件/v.mp4)")
断言("本地视频地址也补前缀", 'src="/上传/附件/v.mp4"' in 结果, 结果)

print("-" * 60)
print("通过 %d，失败 %d" % (通过, 失败))
print("=" * 60)
sys.exit(0 if 失败 == 0 else 1)
