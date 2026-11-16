# -*- coding: utf-8 -*-
"""路由表。"""
import os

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
    path("安利/", 视图.安利, name="安利"),
    path("友链/", 视图.友链页, name="友链"),   # 老地址，跳到安利页的友链那一块
    path("视频/", 视图.视频, name="视频"),
    path("空间/", 视图.空间, name="空间"),
    path("商店/", 视图.商店, name="商店"),   # 老地址，自动跳空间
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
    path("我的/签到/", 账号.签到按钮, name="签到"),
    # 网站空间「装进袋子」：登录用户记到账号里，换设备也在
    path("空间/已装/", 账号.空间已装, name="空间已装"),
    path("空间/装了/", 账号.空间装了, name="空间装了"),
    path("退出/", 账号.退出登录, name="退出"),
    # 自己做的写作后台（和前台同风格），入口 /写/
    path("写/登录/", 后台.后台登录, name="后台登录"),
    path("写/退出/", 后台.后台退出, name="后台退出"),
    path("写/", 后台.后台首页, name="后台首页"),
    path("写/文章/", 后台.文章管理, name="后台文章"),
    path("写/文章/新/", 后台.写文章, name="写文章"),
    path("写/文章/<int:编号>/", 后台.写文章, name="写文章改"),
    # 写文章页右侧的实时预览：复用前台那套渲染，保证所见即最终
    path("写/预览/", 后台.预览正文, name="预览正文"),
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
    # 安利：收藏的网站 + 小伙伴的友链（同一张表，按种类分两栏）
    path("写/安利/", 后台.安利管理, name="后台安利"),
    path("写/安利/新/", 后台.编辑安利, name="后台安利新"),
    path("写/安利/<int:编号>/", 后台.编辑安利, name="后台安利改"),
    # Django admin 还留着（/后台/），两者并存
    path("后台/", admin.site.urls),
    # SEO
    path("robots.txt", 视图.robots, name="robots"),
    path("sitemap.xml", 视图.sitemap, name="sitemap"),
    # 给 AI / 外部程序用的写作接口（令牌鉴权，只开写入）
    path("api/", 写作接口.说明, name="接口说明"),
    path("api/文章/", 写作接口.文章接口, name="接口文章"),
    path("api/分类/", 写作接口.分类接口, name="接口分类"),
    path("api/歌曲/", 写作接口.歌曲接口, name="接口歌曲"),
    path("api/视频/", 写作接口.视频接口, name="接口视频"),
    path("api/标签/", 写作接口.标签接口, name="接口标签"),
    path("api/留言/", 写作接口.留言接口, name="接口留言"),
    path("api/图片/", 写作接口.图片接口, name="接口图片"),
]

# 静态文件：自己发，不依赖 nginx 也不依赖 DEBUG
# 为什么不用 staticfiles 自带的：那个只在 DEBUG=True 下生效，
# 而线上是 DEBUG=False，它会静默 404。
#
# 为什么 .cur 单独一个视图：鼠标光标是每个新页面都要重新解码一遍的东西，
# 每次导航都得先把它拿到手，拿不到的那几十毫秒里浏览器就画系统光标 ——
# 表现就是「跳转那一下鼠标变回自己的」。给它一个长缓存（一年 + immutable），
# 浏览器就一直留着它，不用每次重新下载 / 重新验证。
# 改了图形要换文件名或加 ?v=，否则浏览器不会来拿新的。
#
# 为什么在这里就压 gzip，而不是交给 站点/压缩.py 那个中间件：
#   serve() 返回的是 FileResponse，内容是「边读文件边发」的迭代器。
#   中间件在外层能改响应头，但内容那时候还没产出，读到的一半已经发出去了。
#   所以得在这个视图里先把文件整个读进来、压好、再一次性发出去。
#   静态文件都是几十 KB 的小东西，这样最省事也最快（而且压过的字节有缓存）。
def 静态视图(请求, path):
    from 站点.压缩 import 可压缩Path, 压缩字节

    根 = str(settings.STATICFILES_DIRS[0])
    全路径 = os.path.normpath(os.path.join(根, path.replace("/", os.sep)))

    # 越界检查：别让人用 ../ 摸到项目根目录外面去
    if not 全路径.startswith(os.path.normpath(根) + os.sep):
        return serve(请求, path, document_root=根)

    后缀 = os.path.splitext(path)[1].lower()
    接受压缩 = "gzip" in (请求.META.get("HTTP_ACCEPT_ENCODING") or "").lower()

    if 接受压缩 and 可压缩Path(全路径) and os.path.isfile(全路径):
        try:
            原始 = open(全路径, "rb").read()
            压好 = 压缩字节(全路径, 原始)
            if 压好 is not None:
                from django.http import HttpResponse
                from mimetypes import guess_type

                out = HttpResponse(压好, content_type=guess_type(全路径)[0] or "application/octet-stream")
                out["Content-Encoding"] = "gzip"
                out["Content-Length"] = str(len(压好))
                out["Vary"] = "Accept-Encoding"
                out["Cache-Control"] = "public, max-age=31536000, immutable" \
                    if 后缀 == ".cur" else "public, max-age=604800"
                _加修改时间(out, 全路径)
                return out
        except Exception:
            pass   # 压不了就走原来的 serve，页面不受影响

    回应 = serve(请求, path, document_root=根)
    if 后缀 == ".cur":
        回应["Cache-Control"] = "public, max-age=31536000, immutable"
    return 回应


def _加修改时间(回应, 全路径):
    """带上 Last-Modified：浏览器下次能发 If-Modified-Since，省一次完整下载。"""
    from django.utils.http import http_date

    try:
        回应["Last-Modified"] = http_date(os.path.getmtime(全路径))
    except Exception:
        pass


urlpatterns += [
    re_path(
        r"^静态/(?P<path>.*)$",
        静态视图,
    ),
]

# 上传的图片和附件：自己发，不依赖 nginx 配置
#
# 为什么附件要单独判断：
#   上传目录里有两类东西，性质不同 ——
#     · 封面 / 文内图 / 配图 / 二次元 / 头像 / 旧站图：文章正文要引用，必须公开
#     · 附件：既可能是「想分享给大家的文件」（壁纸、工具、文档），
#             也可能是「自己的存档」（笔记、备份）。原来一律放行，
#             等于私有文件猜到地址就能下（实测未登录能拿走）。
#   现在每个附件单独设门槛（公开 / 登录 / 签到满 N 天 / 仅自己），
#   没设过的老文件按「公开」处理，不会因为加了这套东西突然挂掉。
附件目录 = "附件"


def _是附件(路径):
    第一段 = 路径.replace("\\", "/").split("/")[0]
    return 第一段 == 附件目录


def 上传视图(请求, path):
    if not _是附件(path):
        return serve(请求, path, document_root=settings.MEDIA_ROOT)

    from django.http import HttpResponse

    from 文章.models import 附件权限, 签到天数

    规矩 = 附件权限.objects.filter(路径=path).first()
    if 规矩 is None:
        # 没登记过：当公开。这样老附件不会因为升级而全部 404。
        return serve(请求, path, document_root=settings.MEDIA_ROOT)

    能, 原因 = 规矩.能下吗(请求.user, 签到天数(请求.user))
    if 能:
        return serve(请求, path, document_root=settings.MEDIA_ROOT)

    # 不能下：给一个说明页，而不是冷冰冰的 404 ——
    # 对方是真人（想拿文件的人），告诉他差什么、怎么补，比拒绝更有用。
    前缀 = settings.FORCE_SCRIPT_NAME or ""
    文件名 = path.split("/")[-1]
    页 = [
        "<!doctype html><html lang='zh-CN'><head><meta charset='utf-8'>",
        "<meta name='viewport' content='width=device-width,initial-scale=1'>",
        "<title>%s · 需要权限</title>" % 文件名,
        "<style>body{margin:0;min-height:100vh;display:grid;place-items:center;"
        "background:#f6f0e3;color:#2f2a25;font-family:'KaiTi','Microsoft YaHei',serif}",
        ".卡{max-width:520px;padding:38px 34px;background:#fffdf7;border-radius:4px;"
        "box-shadow:0 12px 28px -14px rgba(70,50,20,.5);text-align:center}",
        "h1{font-size:22px;margin:0 0 10px}p{margin:0 0 18px;line-height:1.9;color:#6c6257}",
        "a{color:#cf4f39;border-bottom:1px solid currentColor;text-decoration:none;margin:0 8px}",
        ".名{font-family:Georgia,serif;font-style:italic;color:#a2977f;word-break:break-all}</style>",
        "</head><body><div class='卡'>",
        "<h1>这个文件要权限</h1>",
        "<p class='名'>%s</p>" % 文件名,
        "<p>%s</p>" % 原因,
        "<p>",
    ]
    if not 请求.user.is_authenticated:
        页.append("<a href='%s/登录/?下一步=%s'>去登录</a>" % (前缀, 请求.path))
        页.append("<a href='%s/注册/'>注册一个</a>" % 前缀)
    else:
        页.append("<a href='%s/我的/'>去我的账户签到</a>" % 前缀)
    页.append("</p></div></body></html>")
    return HttpResponse("".join(页), status=403)


urlpatterns += [
    re_path(r"^上传/(?P<path>.*)$", 上传视图, name="上传文件"),
]
