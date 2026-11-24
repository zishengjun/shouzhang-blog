# -*- coding: utf-8 -*-
"""把桌球小游戏加入网站空间货架。"""
from django.db import migrations


def 上架桌球(apps, schema_editor):
    空间应用 = apps.get_model("文章", "空间应用")
    if 空间应用.objects.filter(键="桌球").exists():
        return
    空间应用.objects.create(
        键="桌球", 名="桌球", 符号="球", 色="#315b4b",
        说明="单人人机或双人对战，拖动白球蓄力击球。",
        类型="静态", 来源="登记", 静态路径="空间/桌球.html",
        自带=False, 大=True, 上架=True, 排序=2,
    )


def 下架桌球(apps, schema_editor):
    apps.get_model("文章", "空间应用").objects.filter(键="桌球").delete()


class Migration(migrations.Migration):
    dependencies = [("文章", "0018_空间应用_作者_空间应用_作者链接")]
    operations = [migrations.RunPython(上架桌球, 下架桌球)]
