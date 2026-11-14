# -*- coding: utf-8 -*-
"""路由表。"""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import path, re_path
from django.views.static import serve

import 文章.后台视图 as 后台
import 文章.账号视图 as 账号
import 文章.写作接口 as 写作接口
import 文章.views as 视图

urlpatterns = [
    # 前台
    path("", 视图.首页, name="首页"),
    path("文章/", 视图.文章列表, name="文章列表"),
    path("动态/", 视图.动态, name="动态"),
    path("关于/", 视图.关于, name="关于"),
    path("友链/", 视图.友链页, name="友链"),
    path("视频/", 视图.视频, name="视频"),
    path("商店/", 视图.商店, name="商店"),
    path("emo/", 视图.emo, name="emo"),
    path("文章/<str:别名>/", 视图.文章页, name="文章页"),
    path("分类/<str:别名>/", 视图.分类页, name="分类页"),
    path("标签/<str:别名>/", 视图.标签页, name="标签页"),
    path("文章/<str:别名>/留言/", 视图.提交留言, name="提交留言"),
    path("文章/<str:别名>/点赞/", 账号.点赞按钮, name="点赞"),
    # 访客账号：注册 / 登录 / 我的账户 / 退出（站长和访客同一个登录入口）
    path("登录/", 账号.登录页, name="登录"),
    path("注册/", 账号.注册, name="注册"),
    path("我的/", 账号.我的账户, name="我的账户"),
    path("退出/", 账号.退出登录, name="退出"),
    # 自己做的写作后台（和前台同风格），入口 /写/
    path("写/登录/", 后台.后台登录, name="后台登录"),
    path("写/退出/", 后台.后台退出, name="后台退出"),
    path("写/", 后台.后台首页, name="后台首页"),
    path("写/文章/", 后台.文章管理, name="后台文章"),
    path("写/文章/新/", 后台.写文章, name="写文章"),
    path("写/文章/<int:编号>/", 后台.写文章, name="写文章改"),
    path("写/文章/<int:编号>/删/", 后台.删除文章, name="删除文章"),
    path("写/文章/<int:编号>/切换/", 后台.切换发布, name="切换发布"),
    path("写/分类/", 后台.分类管理, name="后台分类"),
    path("写/标签/", 后台.标签管理, name="后台标签"),
    path("写/评论/", 后台.评论管理, name="后台评论"),
    path("写/设置/", 后台.网站设置, name="后台设置"),
    path("写/个人/", 后台.个人中心, name="后台个人"),
    # 上传：正文插图 / 附件共用
    path("写/上传/", 后台.上传文件, name="上传文件"),
    path("写/附件/", 后台.附件管理, name="附件管理"),
    # 多媒体：emo时间的歌单、视频推荐的片单
    path("写/歌单/", 后台.歌单管理, name="后台歌单"),
    path("写/歌单/新/", 后台.编辑歌曲, name="后台歌曲新"),
    path("写/歌单/<int:编号>/", 后台.编辑歌曲, name="后台歌曲改"),
    path("写/视频/", 后台.视频管理, name="后台视频"),
    path("写/视频/新/", 后台.编辑视频, name="后台视频新"),
    path("写/视频/<int:编号>/", 后台.编辑视频, name="后台视频改"),
    # Django admin 还留着（/后台/），两者并存
    path("后台/", admin.site.urls),
    # SEO
    path("robots.txt", 视图.robots, name="robots"),
    path("sitemap.xml", 视图.sitemap, name="sitemap"),
    # 给 AI / 外部程序用的写作接口（令牌鉴权，只开写入）
    path("api/", 写作接口.说明, name="接口说明"),
    path("api/文章/", 写作接口.文章接口, name="接口文章"),
    path("api/歌曲/", 写作接口.歌曲接口, name="接口歌曲"),
    path("api/视频/", 写作接口.视频接口, name="接口视频"),
    path("api/标签/", 写作接口.标签接口, name="接口标签"),
    path("api/留言/", 写作接口.留言接口, name="接口留言"),
    path("api/图片/", 写作接口.图片接口, name="接口图片"),
]

# 静态文件：自己发，不依赖 nginx 也不依赖 DEBUG
# 为什么不用 staticfiles 自带的：那个只在 DEBUG=True 下生效，
# 而线上是 DEBUG=False，它会静默 404。
urlpatterns += [
    re_path(
        r"^静态/(?P<path>.*)$",
        serve,
        {"document_root": settings.STATICFILES_DIRS[0]},
    ),
]

# 上传的图片：自己发，不依赖 nginx 配置
urlpatterns += [
    re_path(r"^上传/(?P<path>.*)$", serve, {"document_root": settings.MEDIA_ROOT}),
]
