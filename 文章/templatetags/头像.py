# -*- coding: utf-8 -*-
"""模板标签：头像地址。

后台模板（后台基页 / 后台登录）不走 context_processors，拿不到
站点信息里的「头像地址」，所以做成标签，前台后台都能 {% 头像 %}。
"""
from django import template

register = template.Library()


@register.simple_tag
def 头像():
    """当前头像的可访问地址：后台传过就用上传的，否则用静态默认图。"""
    from 站点.上下文 import 头像地址

    return 头像地址()
