# -*- coding: utf-8 -*-
"""模板标签：鼠标。

为什么要把光标规则内联到 <head> 最前面：
    光标写在 静态/样式/鼠标.css 里，可那是外链样式表 —— 新页面第一次绘制时，
    这份 CSS 可能还没下载解析完，这几十毫秒里浏览器先画系统光标，等你动一下
    才换成网站的。表现就是「跳转那一下鼠标变回自己的」。

    这里把同一条 cursor 规则直接写死在 <head> 顶上：和 HTML 同一个响应到达，
    解析到第一条样式就生效，不用等外链。规则内容和 鼠标.css 一致，
    但引用 .cur 的方式不同：外链 CSS 用 ../鼠标/xxx.cur（相对 样式/ 目录），
    这里必须用 {% static %} 算出的绝对地址（带 /zisheng 前缀，子路径部署才对）。

外层包 @media (hover:hover) and (pointer:fine)：
    和 鼠标.css 一样，手机上不换光标。
"""
from django import template
from django.templatetags.static import static
from django.utils.safestring import mark_safe

register = template.Library()

能点的 = (
    "a[href],button:not(:disabled),[role=button],[role=tab],summary,label[for],select,"
    "input[type=checkbox],input[type=radio],input[type=submit],input[type=button],"
    "input[type=range],input[type=file]"
)

打字的 = (
    "input:not([type]),input[type=text],input[type=search],input[type=email],"
    "input[type=password],input[type=number],input[type=url],input[type=tel],textarea,"
    "[contenteditable=true],[contenteditable=\"\"]"
)


@register.simple_tag
def 鼠标样式():
    """<head> 最前面那一段内联光标样式。"""
    箭头 = static("鼠标/箭头.cur")
    钢笔 = static("鼠标/钢笔.cur")
    墨水 = static("鼠标/墨水.cur")
    # 必须 mark_safe：simple_tag 的返回值默认会被转义，一段 <style> 会变成页面上的文字
    return mark_safe(
        "<style>@media (hover:hover) and (pointer:fine){"
        "html,html *{cursor:url('%s'),auto!important}"
        "html :is(%s),html :is(%s) *{cursor:url('%s'),pointer!important}"
        "html :is(%s),html :is(%s) *{cursor:url('%s'),text!important}"
        "}</style>"
        % (箭头, 能点的, 能点的, 钢笔, 打字的, 打字的, 墨水)
    )
