# -*- coding: utf-8 -*-
"""博客的数据模型：文章、分类、标签、友链、站点设置。"""
from django.contrib.auth.models import User
from django.db import models
from django.urls import reverse
from django.utils import timezone


class 分类(models.Model):
    """文章分类。一层就够，个人博客不需要无限级。"""

    名字 = models.CharField("名字", max_length=40, unique=True)
    别名 = models.SlugField("网址别名", max_length=40, unique=True, allow_unicode=True)
    描述 = models.CharField("描述", max_length=200, blank=True, default="")
    排序 = models.IntegerField("排序", default=0, help_text="数字小的排前面")

    class Meta:
        verbose_name = verbose_name_plural = "分类"
        ordering = ["排序", "id"]

    def __str__(self):
        return self.名字

    def 文章数(self):
        return self.文章集.filter(已发布=True).count()

    def 网址(self):
        return reverse("分类页", args=[self.别名])


class 标签(models.Model):
    名字 = models.CharField("名字", max_length=40, unique=True)
    别名 = models.SlugField("网址别名", max_length=40, unique=True, allow_unicode=True)

    class Meta:
        verbose_name = verbose_name_plural = "标签"
        ordering = ["名字"]

    def __str__(self):
        return self.名字

    def 文章数(self):
        return self.文章集.filter(已发布=True).count()

    def 网址(self):
        return reverse("标签页", args=[self.别名])


class 文章(models.Model):
    """一篇文章。Markdown 存原文，渲染在后台做（带缓存）。"""

    标题 = models.CharField("标题", max_length=200)
    别名 = models.SlugField(
        "网址别名",
        max_length=200,
        unique=True,
        allow_unicode=True,
        help_text="浏览器地址栏里那一截。留空会自动用标题生成。",
    )
    正文 = models.TextField("正文（Markdown）", blank=True, default="")
    摘要 = models.CharField(
        "摘要",
        max_length=300,
        blank=True,
        default="",
        help_text="列表页显示的一句话。留空自动从正文里抠。",
    )
    封面 = models.ImageField("封面图", upload_to="封面/", blank=True, null=True)

    分类 = models.ForeignKey(
        分类,
        verbose_name="分类",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="文章集",
    )
    标签 = models.ManyToManyField(标签, verbose_name="标签", blank=True, related_name="文章集")
    作者 = models.ForeignKey(
        User, verbose_name="作者", on_delete=models.SET_NULL, null=True, blank=True
    )

    已发布 = models.BooleanField("已发布", default=False, help_text="不勾选就是草稿，只有你能看见")
    置顶 = models.BooleanField("置顶", default=False)
    发布时间 = models.DateTimeField("发布时间", default=timezone.now)
    修改时间 = models.DateTimeField("修改时间", auto_now=True)
    创建时间 = models.DateTimeField("创建时间", auto_now_add=True)

    浏览量 = models.IntegerField("浏览量", default=0, editable=False)

    class Meta:
        verbose_name = verbose_name_plural = "文章"
        ordering = ["-置顶", "-发布时间"]
        indexes = [
            models.Index(fields=["-发布时间"]),
            models.Index(fields=["已发布", "-发布时间"]),
        ]

    def __str__(self):
        return self.标题

    def save(self, *args, **kwargs):
        # 别名留空就按标题生成；重名就加序号，别让保存失败
        if not self.别名:
            候选 = self.标题.strip().replace(" ", "-")[:180] or "文章"
            现有 = 文章.objects.exclude(pk=self.pk).filter(别名=候选).exists()
            if 现有:
                序号 = 2
                while 文章.objects.exclude(pk=self.pk).filter(别名=f"{候选}-{序号}").exists():
                    序号 += 1
                候选 = f"{候选}-{序号}"
            self.别名 = 候选
        # 摘要留空就自动抠
        if not self.摘要:
            from 站点.工具 import 做摘要

            self.摘要 = 做摘要(self.正文)
        super().save(*args, **kwargs)

    def 网址(self):
        return reverse("文章页", args=[self.别名])

    def 正文网页(self):
        from 站点.工具 import 渲染

        return 渲染(self.正文)

    def 读时(self):
        from 站点.工具 import 读时

        return 读时(self.正文)

    def 上一篇(self):
        return (
            文章.objects.filter(已发布=True, 发布时间__lt=self.发布时间)
            .order_by("-发布时间")
            .first()
        )

    def 下一篇(self):
        return (
            文章.objects.filter(已发布=True, 发布时间__gt=self.发布时间)
            .order_by("发布时间")
            .first()
        )


class 友链(models.Model):
    名字 = models.CharField("站点名", max_length=60)
    地址 = models.URLField("网址")
    描述 = models.CharField("描述", max_length=120, blank=True, default="")
    排序 = models.IntegerField("排序", default=0)

    class Meta:
        verbose_name = verbose_name_plural = "友链"
        ordering = ["排序", "id"]

    def __str__(self):
        return self.名字


class 留言(models.Model):
    """文章底下的留言。默认要审核：个人站点不做反垃圾会被灌爆。"""

    文章 = models.ForeignKey(
        文章, verbose_name="文章", on_delete=models.CASCADE, related_name="留言集"
    )
    昵称 = models.CharField("昵称", max_length=40)
    邮箱 = models.EmailField("邮箱", blank=True, default="")
    内容 = models.TextField("内容", max_length=2000)
    已通过 = models.BooleanField("已通过审核", default=False)
    创建时间 = models.DateTimeField("时间", auto_now_add=True)
    来源IP = models.GenericIPAddressField("来源IP", null=True, blank=True)

    class Meta:
        verbose_name = verbose_name_plural = "留言"
        ordering = ["创建时间"]

    def __str__(self):
        return "%s 在《%s》" % (self.昵称, self.文章.标题)
