# -*- coding: utf-8 -*-
"""新增独立的片外收藏及分类，不触碰站内推荐视频数据。"""
from django.db import migrations, models
import django.db.models.deletion
import django.utils.timezone


class Migration(migrations.Migration):
    dependencies = [("文章", "0024_桌球观战状态")]

    operations = [
        migrations.CreateModel(
            name="片外分类",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("名字", models.CharField(max_length=40, unique=True, verbose_name="分类名")),
                ("说明", models.CharField(blank=True, default="", max_length=160, verbose_name="一句话说明")),
                ("排序", models.IntegerField(default=0, help_text="数字小的排前面", verbose_name="排序")),
                ("添加时间", models.DateTimeField(default=django.utils.timezone.now, verbose_name="添加时间")),
            ],
            options={"verbose_name": "片外收藏分类", "verbose_name_plural": "片外收藏分类", "ordering": ["排序", "id"]},
        ),
        migrations.CreateModel(
            name="片外收藏",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("标题", models.CharField(max_length=200, verbose_name="标题")),
                ("简介", models.TextField(blank=True, default="", verbose_name="推荐语")),
                ("原页面地址", models.URLField(max_length=500, verbose_name="原页面地址")),
                ("封面", models.ImageField(blank=True, null=True, upload_to="片外收藏/", verbose_name="封面")),
                ("封面外链", models.URLField(blank=True, default="", max_length=500, verbose_name="封面外链")),
                ("已上架", models.BooleanField(default=True, verbose_name="放在片外收藏里")),
                ("排序", models.IntegerField(default=0, help_text="数字小的排前面", verbose_name="排序")),
                ("添加时间", models.DateTimeField(default=django.utils.timezone.now, verbose_name="添加时间")),
                ("修改时间", models.DateTimeField(auto_now=True, verbose_name="修改时间")),
                ("分类", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="收藏们", to="文章.片外分类", verbose_name="分类")),
            ],
            options={"verbose_name": "片外收藏", "verbose_name_plural": "片外收藏", "ordering": ["排序", "-添加时间"]},
        ),
        migrations.AddIndex(
            model_name="片外收藏",
            index=models.Index(fields=["已上架", "排序"], name="片外收藏_上架_排序_idx"),
        ),
    ]
