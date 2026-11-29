# -*- coding: utf-8 -*-
"""把「聊天」加入网站空间货架。

和 0019_上架桌球 同一套写法：一条记录进库，后台「空间应用」页立刻能看到它，
前台空间的商店里也立刻能装。

为什么类型写「未做」：这是内置页面的约定 —— 留言板、照片墙当初也都是
「未做」上架的（见 空间应用.前台地址 里那段「内置」说明）。真正的地址
由 前台地址() 按「键」认出来，指向站内页面 /空间/聊天/。
"""
from django.db import migrations


def 上架聊天(apps, schema_editor):
    空间应用 = apps.get_model("文章", "空间应用")
    if 空间应用.objects.filter(键="聊天").exists():
        return
    空间应用.objects.create(
        键="聊天", 名="聊天", 符号="聊", 色="#3e7c78",
        说明="登录之后才能进。大厅大家一起聊，点左栏的人名可以单独说；能发图片，只留最近 30 天。",
        类型="未做", 自带=False, 上架=True, 排序=6,
    )


def 下架聊天(apps, schema_editor):
    apps.get_model("文章", "空间应用").objects.filter(键="聊天").delete()


class Migration(migrations.Migration):
    dependencies = [("文章", "0041_聊天在线_聊天消息")]
    operations = [migrations.RunPython(上架聊天, 下架聊天)]
