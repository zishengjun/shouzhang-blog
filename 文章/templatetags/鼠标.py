# -*- coding: utf-8 -*-
"""模板标签：鼠标。

为什么要做成标签、把光标那几行内联到 <head> 最前面：
    光标的样子写在 静态/样式/鼠标.css 里，可那是外链样式表 —— 新页面第一次绘制时，
    这份 CSS 可能还没下载解析完（更别说里面的 SVG 光标要解码），这几十毫秒里浏览器
    先画系统光标，等你动一下鼠标才换成网站的。表现就是「跳转那一下鼠标变回自己的」。

    这里把「一条只有 cursor 规则的极简样式」直接写死在 <head> 顶上：
    和 HTML 同一个响应到达，解析到第一条样式就生效，不用等外链。
    SVG 的内容还是从 鼠标.css 里读（用 生成鼠标.py 生成的同一份），不另外维护一份。

    读不到（比如文件被挪走）就返回空串，页面照旧，只是少了这一层提前量。
"""
import functools
import os
import re

from django import template
from django.conf import settings
from django.utils.safestring import mark_safe

register = template.Library()

_光标图形 = re.compile(r'url\("data:image/svg\+xml,[^"]+"\)')


@functools.lru_cache(maxsize=1)
def _三个光标():
    """从 鼠标.css 里抠出三个光标图：星月箭头、钢笔尖、墨水 I。读不出来返回 None。"""
    根 = settings.STATICFILES_DIRS[0] if settings.STATICFILES_DIRS else os.path.join(settings.BASE_DIR, "静态")
    路径 = os.path.join(str(根), "样式", "鼠标.css")
    try:
        with open(路径, encoding="utf-8") as 文件:
            内容 = 文件.read()
    except OSError:
        return None
    图形们 = _光标图形.findall(内容)
    if len(图形们) < 3:
        return None
    return 图形们[0], 图形们[1], 图形们[2]


@register.simple_tag
def 鼠标样式():
    """<head> 最前面那一段内联光标样式。"""
    三个 = _三个光标()
    if not 三个:
        return ""
    箭头, 钢笔, 墨水I = 三个
    # 必须 mark_safe：simple_tag 的返回值默认会被转义，一段 <style> 会变成页面上的文字
    return mark_safe(
        "<style>html,html *{cursor:%s 3 2,auto}"
        "html :is(a[href],button:not(:disabled),[role=button],[role=tab],summary,label[for],select,"
        "input[type=checkbox],input[type=radio],input[type=submit],input[type=button],"
        "input[type=range],input[type=file]),"
        "html :is(a[href],button:not(:disabled),[role=button],[role=tab],summary,label[for],select,"
        "input[type=checkbox],input[type=radio],input[type=submit],input[type=button],"
        "input[type=range],input[type=file]) *{cursor:%s 3 3,pointer}"
        "html :is(input:not([type]),input[type=text],input[type=search],input[type=email],"
        "input[type=password],input[type=number],input[type=url],input[type=tel],textarea,"
        "[contenteditable=true],[contenteditable=\"\"]),"
        "html :is(input:not([type]),input[type=text],input[type=search],input[type=email],"
        "input[type=password],input[type=number],input[type=url],input[type=tel],textarea,"
        "[contenteditable=true],[contenteditable=\"\"]) *{cursor:%s 16 16,text}</style>"
        % (箭头, 钢笔, 墨水I)
    )
