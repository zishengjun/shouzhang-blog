# -*- coding: utf-8 -*-
"""后台管理界面。写文章、发草稿、管分类标签都在这儿。

Django 的 admin 是白送的：模型注册一下就有列表、搜索、筛选、批量操作。
自己用 FastAPI 从零画这些东西才是真的费时间。
"""
from django.contrib import admin
from django.utils.html import format_html

from .models import 分类, 友链, 点赞, 推荐视频, 歌曲, 留言, 文章, 标签, 安利分类, 用户等级
from .models import 片外分类, 片外收藏


class 标签内联(admin.TabularInline):
    model = 文章.标签.through
    extra = 0
    verbose_name = "标签"
    verbose_name_plural = "标签"


@admin.register(文章)
class 文章后台(admin.ModelAdmin):
    list_display = ("标题", "分类", "状态标记", "置顶", "发布时间", "浏览量", "读时标记")
    list_filter = ("已发布", "置顶", "分类", "标签", "发布时间")
    list_editable = ("置顶",)
    search_fields = ("标题", "正文", "摘要")
    prepopulated_fields = {}
    date_hierarchy = "发布时间"
    filter_horizontal = ("标签",)
    readonly_fields = ("浏览量", "创建时间", "修改时间")
    ordering = ("-置顶", "-发布时间")

    fieldsets = (
        ("正文", {"fields": ("标题", "别名", "摘要", "正文", "封面")}),
        ("归类", {"fields": ("分类", "标签", "作者")}),
        ("发布", {"fields": ("已发布", "置顶", "发布时间")}),
        ("统计", {"fields": ("浏览量", "创建时间", "修改时间"), "classes": ("collapse",)}),
    )

    def 状态标记(self, 对象):
        if 对象.已发布:
            return format_html('<span style="color:#1a7f37;font-weight:600">已发布</span>')
        return format_html('<span style="color:#9a6700">草稿</span>')

    状态标记.short_description = "状态"

    def 读时标记(self, 对象):
        return "%d 分钟" % 对象.读时()

    读时标记.short_description = "读时"

    def save_model(self, 请求, 对象, 表单, 变更):
        if not 对象.作者:
            对象.作者 = 请求.user
        super().save_model(请求, 对象, 表单, 变更)


@admin.register(分类)
class 分类后台(admin.ModelAdmin):
    list_display = ("名字", "别名", "文章数显示", "排序")
    prepopulated_fields = {"别名": ("名字",)}
    search_fields = ("名字",)

    def 文章数显示(self, 对象):
        return 对象.文章数()

    文章数显示.short_description = "文章数"


@admin.register(标签)
class 标签后台(admin.ModelAdmin):
    list_display = ("名字", "别名", "文章数显示")
    prepopulated_fields = {"别名": ("名字",)}
    search_fields = ("名字",)

    def 文章数显示(self, 对象):
        return 对象.文章数()

    文章数显示.short_description = "文章数"


@admin.register(友链)
class 友链后台(admin.ModelAdmin):
    list_display = ("名字", "种类", "分组", "隐藏", "地址", "已上架", "排序")
    list_editable = ("隐藏", "已上架", "排序")
    list_filter = ("种类", "已上架", "隐藏", "分类夹")


@admin.register(安利分类)
class 安利分类后台(admin.ModelAdmin):
    list_display = ("名字", "说明", "排序", "建组时间")
    list_editable = ("排序",)
    search_fields = ("名字",)


@admin.register(用户等级)
class 用户等级后台(admin.ModelAdmin):
    list_display = ("用户", "等级", "授权人", "备注", "授权时间")
    list_filter = ("等级",)
    search_fields = ("用户__username", "备注")
    list_select_related = ("用户", "授权人")


@admin.register(留言)
class 留言后台(admin.ModelAdmin):
    list_display = ("昵称", "作者", "文章", "内容摘要", "已通过", "创建时间")
    list_filter = ("已通过", "创建时间")
    list_editable = ("已通过",)
    search_fields = ("昵称", "内容", "作者__username")
    readonly_fields = ("创建时间", "来源IP")
    list_select_related = ("作者", "文章")

    def 内容摘要(self, 对象):
        return 对象.内容[:40] + ("…" if len(对象.内容) > 40 else "")

    内容摘要.short_description = "内容"


@admin.register(点赞)
class 点赞后台(admin.ModelAdmin):
    """谁赞了哪篇。只想看数字的话，文章页上就有。"""

    list_display = ("用户", "文章", "时间")
    list_filter = ("时间",)
    search_fields = ("用户__username", "文章__标题")
    list_select_related = ("用户", "文章")


@admin.register(歌曲)
class 歌曲后台(admin.ModelAdmin):
    """emo时间（音乐台）的歌单。"""

    list_display = ("歌名", "歌手", "心情", "来源显示", "已上架", "排序", "添加时间")
    list_filter = ("已上架", "心情")
    list_editable = ("已上架", "排序")
    search_fields = ("歌名", "歌手", "想说的话")
    fieldsets = (
        ("这首歌", {"fields": ("歌名", "歌手", "封面")}),
        ("从哪儿放（二选一）", {"fields": ("网易云编号", "音频")}),
        ("心情", {"fields": ("心情", "想说的话")}),
        ("上架", {"fields": ("已上架", "排序", "添加时间")}),
    )

    def 来源显示(self, 对象):
        return 对象.来源()

    来源显示.short_description = "来源"


@admin.register(推荐视频)
class 推荐视频后台(admin.ModelAdmin):
    """视频推荐（放映室）的片单。"""

    list_display = ("标题", "片单", "推荐指数", "来源显示", "已上架", "排序", "添加时间")
    list_filter = ("已上架", "片单", "推荐指数")
    list_editable = ("已上架", "排序")
    search_fields = ("标题", "推荐语")
    fieldsets = (
        ("这部片子", {"fields": ("标题", "封面", "片单", "片长")}),
        ("从哪儿放（二选一）", {"fields": ("B站号", "视频文件")}),
        ("推荐", {"fields": ("推荐指数", "一句话", "推荐语")}),
        ("上架", {"fields": ("已上架", "排序", "添加时间")}),
    )

    def 来源显示(self, 对象):
        return 对象.来源()

    来源显示.short_description = "来源"


@admin.register(片外分类)
class 片外分类后台(admin.ModelAdmin):
    list_display = ("名字", "排序", "分类收藏数")
    list_editable = ("排序",)
    search_fields = ("名字", "说明")

    def 分类收藏数(self, 对象):
        return 对象.收藏数()

    分类收藏数.short_description = "已上架片外收藏"


@admin.register(片外收藏)
class 片外收藏后台(admin.ModelAdmin):
    list_display = ("标题", "分类", "已上架", "排序", "修改时间")
    list_filter = ("已上架", "分类")
    list_editable = ("已上架", "排序")
    search_fields = ("标题", "简介", "原页面地址")
    readonly_fields = ("添加时间", "修改时间")
    fieldsets = (
        ("收藏内容", {"fields": ("标题", "简介", "分类", "原页面地址", "封面", "封面外链")}),
        ("上架", {"fields": ("已上架", "排序", "添加时间", "修改时间")}),
    )


admin.site.site_header = "子书梦夏 · 写作后台"
admin.site.site_title = "写作后台"
admin.site.index_title = "内容管理"
