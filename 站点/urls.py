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
import 文章.桌球联网 as 桌球
import 文章.滑雪排行 as 滑雪
import 文章.views as 视图
import 文章.哔哩取流 as 哔哩取流

urlpatterns = [
    # 前台
    path("", 视图.首页, name="首页"),
    path("文章/", 视图.文章列表, name="文章列表"),
    path("动态/", 视图.动态, name="动态"),
    path("关于/", 视图.关于, name="关于"),
    # React 岛的自测页（只有站长能打开）：验证「服务端数据 → 挂载 → 接口」整条链路
    path("岛/", 视图.岛测试, name="岛测试"),
    path("安利/", 视图.安利, name="安利"),
    # 换友链的申请（2026-12-05）：安利页「交换友链」那张卡底下的表单递到这里。
    # 落到 友链申请 表里等站长审，通过才变成真的友链 —— 访客递的东西不能直接上墙。
    path("安利/申请友链/", 视图.申请友链, name="申请友链"),
    path("友链/", 视图.友链页, name="友链"),   # 老地址，跳到安利页的友链那一块
    path("视频/", 视图.视频, name="视频"),
    path("空间/", 视图.空间, name="空间"),
    # 空间里的两个内置应用（2026-11-26）：不是 iframe 里的第三方文件，
    # 而是站内真页面 —— 留言要审核、照片只有站长能传，这两件事必须在服务端做。
    path("空间/留言板/", 视图.留言板, name="留言板"),
    path("空间/照片墙/", 视图.照片墙, name="照片墙"),
    # 聊天（2026-11-29）：同样是站内真页面 —— 只有登录的人能说话，
    # 消息要落库、要按 30 天清，静态文件做不到。
    # 页面 + 两个 JSON 接口：一个拉消息（轮询）、一个发消息（文字/图片）。
    path("空间/聊天/", 视图.聊天, name="聊天"),
    path("空间/聊天/消息/", 视图.聊天消息接口, name="聊天消息"),
    path("空间/聊天/发/", 视图.聊天发送, name="聊天发送"),
    # 存根（收藏一句话）/ 好友（＋ 加人）/ 找人（加好友面板里的名单）
    path("空间/聊天/存根/", 视图.聊天存根, name="聊天存根"),
    path("空间/聊天/好友/", 视图.聊天好友, name="聊天好友"),
    path("空间/聊天/好友申请/", 视图.聊天好友申请, name="聊天好友申请"),
    path("空间/聊天/找人/", 视图.聊天找人, name="聊天找人"),
    path("空间/桌球/", 桌球.桌球游戏, name="桌球游戏"),
    path("空间/桌球/联网/", 桌球.桌球联网, name="桌球联网"),
    # 滑雪手账的排行榜（2026-12-07）：游戏本体是装进「空间应用」的纯前端单页，
    # iframe 同源跑着，它 fetch 这边取榜单、交成绩。只有登录账号能进榜。
    path("空间/滑雪/排行/", 滑雪.滑雪排行, name="滑雪排行"),
    path("商店/", 视图.商店, name="商店"),   # 老地址，自动跳空间
    path("emo/", 视图.emo, name="emo"),
    # 歌词按需取：列表页只放一首词的量，其余点哪首取哪首（见 视图.歌词接口）
    path("emo/词/<int:编号>/", 视图.歌词接口, name="歌词接口"),
    # 随机播放：抽一个 + 在它的时长里随机取起播点（像看电视那样从中间接上）
    # 用 /随机/ 这种不带参数的短路径，前端直接 fetch 加查询串即可
    path("emo/随机/", 视图.随机歌曲接口, name="随机歌"),
    path("视频/随机/", 视图.随机视频接口, name="随机片"),
    # 放映室的高清取流：前端每次开映调一次（B 站给的是带时限的地址，不能存死）
    path("视频/取流/<str:号>/", 哔哩取流.取视频流, name="视频取流"),
    path("视频/代理/", 哔哩取流.代理流, name="视频代理"),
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
    # 编辑页那个「拉信息」：填了网易云 ID / B 站 BV 号，点一下把歌名歌手封面等填进来
    path("写/拉信息/", 后台.拉信息, name="拉信息"),
    path("写/文章/<int:编号>/删/", 后台.删除文章, name="删除文章"),
    path("写/文章/<int:编号>/切换/", 后台.切换发布, name="切换发布"),
    # 「谁能看」点一下就换一档（2026-11-25）
    path("写/文章/<int:编号>/可见范围/", 后台.切换可见范围, name="切换可见范围"),
    # 拖拽排序（2026-11-25）：歌单 / 片单 / 分类 / 安利分类 / 片外分类
    # 一张口子收所有「一排可排序的分组」——拖完整排提交，后台重写 排序。
    path("写/排序/", 后台.批量排序, name="批量排序"),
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
    # 心情 / 片单分组：能自己建、改名、排序、删（和「歌单夹」是同一套思路）
    path("写/分组/<str:种>/", 后台.分组管理, name="后台分组"),
    # 歌单「夹」本身（建 / 改名 / 删 / 排序）——和上面那个管歌的页不同，见视图注释
    path("写/歌单夹/", 后台.歌单夹管理, name="后台歌单夹"),
    path("写/歌单/新/", 后台.编辑歌曲, name="后台歌曲新"),
    path("写/歌单/<int:编号>/", 后台.编辑歌曲, name="后台歌曲改"),
    path("写/视频/", 后台.视频管理, name="后台视频"),
    path("写/视频/新/", 后台.编辑视频, name="后台视频新"),
    path("写/视频/<int:编号>/", 后台.编辑视频, name="后台视频改"),
    path("写/片外收藏/", 后台.片外收藏管理, name="后台片外收藏"),
    path("写/片外收藏/新/", 后台.编辑片外收藏, name="后台片外收藏新"),
    path("写/片外收藏/<int:编号>/", 后台.编辑片外收藏, name="后台片外收藏改"),
    path("写/片外分类/", 后台.片外分类管理, name="后台片外分类"),
    # 安利：收藏的网站 + 小伙伴的友链（同一张表，按种类分两栏）
    # 这三页一级用户（站长授权）也能进，视图里用 要登录一级 把关
    path("写/安利/", 后台.安利管理, name="后台安利"),
    path("写/安利/新/", 后台.编辑安利, name="后台安利新"),
    path("写/安利/<int:编号>/", 后台.编辑安利, name="后台安利改"),
    # 安利分类：收藏网站的抽屉（工具 / 学习 / 素材……），一级用户也能管
    path("写/安利分类/", 后台.安利分类管理, name="安利分类管理"),
    # 用户等级：站长给注册用户授权「一级」（能看隐藏收藏）的地方
    path("写/用户/", 后台.用户等级管理, name="用户等级管理"),
    # 写作接口：领限时令牌 + 拿「给 AI 看的网址」
    path("写/接口/", 后台.写作接口管理, name="写作接口管理"),
    # 空间应用：商店货架的管理（仅站长）。上架/下架/传包/服务启停
    path("写/空间应用/", 后台.空间应用管理, name="空间应用管理"),
    # 空间里的两个内置应用（2026-11-26）：留言审核 + 照片墙上传
    path("写/留言审核/", 后台.留言审核, name="后台留言审核"),
    # 换友链的申请审核（2026-12-05）：安利页那张「交换友链」卡收上来的名片。
    # 和留言审核分开放，因为通过以后要做的事不一样（要建一条真友链）。
    path("写/友链审核/", 后台.友链审核, name="后台友链审核"),
    path("写/照片墙/", 后台.照片墙管理, name="后台照片墙"),
    # 手账自由排版：把跨页上的图片框、文字框、胶带、便签拖到任意位置（只有站长）
    path("写/手账/", 后台.手账排版, name="后台手账"),
    path("写/空间应用/新/", 后台.编辑空间应用, name="新建空间应用"),
    path("写/空间应用/<int:编号>/", 后台.编辑空间应用, name="编辑空间应用"),
    path("写/空间应用/<int:编号>/传包/", 后台.空间应用传包, name="空间应用传包"),
    path("写/空间应用/<int:编号>/服务/", 后台.空间应用服务, name="空间应用服务"),
    path("写/空间应用/<int:编号>/服务状态/", 后台.空间应用服务状态, name="空间应用服务状态"),
    # Django admin 还留着（/后台/），两者并存
    path("后台/", admin.site.urls),
    # SEO
    path("robots.txt", 视图.robots, name="robots"),
    path("sitemap.xml", 视图.sitemap, name="sitemap"),
    # 给 AI / 外部程序用的写作接口（令牌鉴权：读 + 写 + 改，见 写作接口.py 的安全边界）
    path("api/", 写作接口.说明, name="接口说明"),
    # 说明书：**故意不要令牌**。对方第一次来手上什么都没有，
    # 文档也要令牌的话它就看不了 → 不知道该怎么要令牌 → 死循环。
    # 页面里明写「令牌请向站长索取」，于是它会回头问人 —— 这正是想要的顺序。
    path("api/文档/", 写作接口.文档页, name="接口文档页"),
    path("api/文章/", 写作接口.文章接口, name="接口文章"),
    path("api/分类/", 写作接口.分类接口, name="接口分类"),
    path("api/歌曲/", 写作接口.歌曲接口, name="接口歌曲"),
    path("api/歌单/", 写作接口.歌单接口, name="接口歌单"),
    path("api/心情分组/", 写作接口.心情分组接口, name="接口心情分组"),
    path("api/视频/", 写作接口.视频接口, name="接口视频"),
    path("api/片单分组/", 写作接口.片单分组接口, name="接口片单分组"),
    path("api/片外收藏/", 写作接口.片外收藏接口, name="接口片外收藏"),
    path("api/片外分类/", 写作接口.片外分类接口, name="接口片外分类"),
    path("api/安利/", 写作接口.安利接口, name="接口安利"),
    path("api/安利分类/", 写作接口.安利分类接口, name="接口安利分类"),
    path("api/拉信息/", 写作接口.拉信息接口, name="接口拉信息"),
    path("api/标签/", 写作接口.标签接口, name="接口标签"),
    path("api/留言/", 写作接口.留言接口, name="接口留言"),
    path("api/图片/", 写作接口.图片接口, name="接口图片"),
    path("api/上传/", 写作接口.上传接口, name="接口上传"),
    path("api/空间应用/", 写作接口.空间应用接口, name="接口空间应用"),
    path("api/空间应用包/", 写作接口.空间应用包接口, name="接口空间应用包"),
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

    # ---- 扩展包：单独伺候，因为它跟别的静态文件规矩不一样
    #
    # 为什么不能交给 serve() 自己猜 MIME：
    #   .crx 在 Python 的 mimetypes 里**根本没有登记**（实测 guess_type 返回 None），
    #   serve() 于是发 application/octet-stream。浏览器看到这个类型，
    #   有的会当普通文件存下来（这倒没问题），但 Chrome/Edge 的扩展安装流程
    #   认的是 application/x-chrome-extension —— 给对了，拖进扩展页才不会被当成
    #   「损坏的压缩包」。
    #
    # 为什么不加 Content-Disposition: attachment 让它强制下载：
    #   加了以后地址栏直接打开那个 .crx 会变成下载而不是安装，而我们要的正是安装。
    #   站里的下载入口是那个 JSON 里的 download 属性 + 空间页的按钮，已经够明确了。
    #
    # 为什么 .crx/.zip 的缓存只给 1 小时：
    #   这两个是「改了就要让大家拿到新的」的东西。给一年缓存的话，
    #   我修一版扩展、换了个文件名都不变（就叫 梦夏手账.crx），
    #   老访客会一直拿到旧包。1 小时既省流量，又不至于卡住更新。
    if 后缀 in (".crx", ".zip") and "空间" in path and os.path.isfile(全路径):
        from django.http import FileResponse

        类型 = "application/x-chrome-extension" if 后缀 == ".crx" else "application/zip"
        回应 = FileResponse(open(全路径, "rb"), content_type=类型)
        回应["Content-Length"] = str(os.path.getsize(全路径))
        回应["Cache-Control"] = "public, max-age=3600"
        _加修改时间(回应, 全路径)
        return 回应

    接受压缩 = "gzip" in (请求.META.get("HTTP_ACCEPT_ENCODING") or "").lower()

    if 接受压缩 and 可压缩Path(全路径) and os.path.isfile(全路径):
        try:
            原始 = open(全路径, "rb").read()
            压好 = 压缩字节(全路径, 原始)
            if 压好 is not None:
                from django.http import HttpResponse
                from mimetypes import guess_type

                out = HttpResponse(压好, content_type=_类型(全路径))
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
    # serve() 给的 Content-Type 是干巴巴的 "text/html"，没有 charset。
    # 浏览器能靠页面里的 <meta charset> 自救，但 curl / 编辑器预览 / 阅读器
    # 不看 meta，中文就成了乱码。这里补上，只动头不动内容。
    if 回应.get("Content-Type", "").startswith("text/") and \
            "charset" not in 回应.get("Content-Type", ""):
        回应["Content-Type"] = _类型(全路径)
    return 回应


def _类型(全路径):
    """猜 MIME，并且给 HTML 补上 charset。

    为什么要补：
        serve() 和 guess_type() 给出的都是干巴巴的 "text/html"，
        没有 charset。浏览器只能靠 <meta charset> 自救 ——
        本站的静态页都有那一行，所以平时看不出区别。
        但这个头会漏给别的工具（curl、编辑器预览、某些阅读器），
        它们不看 meta，中文就成了乱码。补上只有好处。
    """
    from mimetypes import guess_type

    类型 = guess_type(全路径)[0] or "application/octet-stream"
    if 类型.startswith("text/") and "charset" not in 类型:
        类型 += "; charset=utf-8"
    return 类型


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


def _带范围发文件(请求, path, 根):
    """发文件，并且**支持 Range 请求**（音频/视频拖进度条靠它）。

    为什么不能直接用 django.views.static.serve：
        Django 5.2 的 serve() 不认 HTTP_RANGE，永远回 200 + 整个文件。
        浏览器这边表现就是：
          · audio.currentTime = 100 设不进去（设了立刻弹回 0）
          · 进度条拖不动，歌词永远停在第 0 句
          · 8MB 的歌每次都要从头下完才能开始放
        实测确认过：请求带 Range 仍然回 200、没有 Content-Range。

    只对「可能是音视频」的文件走这条路，别的（图片、附件）维持原样 ——
    那些没必要多这几行判断，而且它们有各自的缓存/权限逻辑。
    """
    import mimetypes

    全路径 = os.path.join(根, path.replace("/", os.sep))
    if not os.path.isfile(全路径):
        return serve(请求, path, document_root=根)

    范围 = 请求.META.get("HTTP_RANGE") or ""
    后缀 = os.path.splitext(path)[1].lower()
    if not 范围 or 后缀 not in {".mp3", ".m4a", ".aac", ".ogg", ".wav", ".flac",
                                ".mp4", ".webm", ".ogv", ".mov", ".m4v"}:
        回应 = serve(请求, path, document_root=根)
        # 即使是整份发送，也得告诉浏览器「我支持范围请求」，
        # 否则 Safari 这类浏览器会直接判定「不能 seek」。
        if 后缀 in {".mp3", ".m4a", ".aac", ".ogg", ".wav", ".flac",
                    ".mp4", ".webm", ".ogv", ".mov", ".m4v"}:
            回应["Accept-Ranges"] = "bytes"
        return 回应

    # ---- 解析 "bytes=start-end"
    import re

    总长 = os.path.getsize(全路径)
    匹配 = re.match(r"bytes=(\d*)-(\d*)$", 范围.strip())
    if not 匹配:
        from django.http import HttpResponse

        回应 = HttpResponse(status=416)
        回应["Content-Range"] = "bytes */%d" % 总长
        return 回应

    起文, 止文 = 匹配.group(1), 匹配.group(2)
    if 起文:
        起 = int(起文)
        止 = int(止文) if 止文 else 总长 - 1
    elif 止文:
        # "bytes=-500" = 最后 500 字节
        起 = max(0, 总长 - int(止文))
        止 = 总长 - 1
    else:
        from django.http import HttpResponse

        return HttpResponse(status=416)

    止 = min(止, 总长 - 1)
    if 起 > 止 or 起 >= 总长:
        from django.http import HttpResponse

        回应 = HttpResponse(status=416)
        回应["Content-Range"] = "bytes */%d" % 总长
        return 回应

    长度 = 止 - 起 + 1

    def 片():
        with open(全路径, "rb") as 文件:
            文件.seek(起)
            剩 = 长度
            while 剩 > 0:
                块 = 文件.read(min(64 * 1024, 剩))
                if not 块:
                    break
                剩 -= len(块)
                yield 块

    from django.http import StreamingHttpResponse

    回应 = StreamingHttpResponse(
        片(), status=206,
        content_type=mimetypes.guess_type(全路径)[0] or "application/octet-stream",
    )
    回应["Content-Length"] = str(长度)
    回应["Content-Range"] = "bytes %d-%d/%d" % (起, 止, 总长)
    回应["Accept-Ranges"] = "bytes"
    return 回应


def 上传视图(请求, path):
    if not _是附件(path):
        return _带范围发文件(请求, path, settings.MEDIA_ROOT)

    from django.http import HttpResponse

    from 文章.models import 附件权限, 签到天数

    规矩 = 附件权限.objects.filter(路径=path).first()
    if 规矩 is None:
        # 没登记过：当公开。这样老附件不会因为升级而全部 404。
        return _带范围发文件(请求, path, settings.MEDIA_ROOT)

    能, 原因 = 规矩.能下吗(请求.user, 签到天数(请求.user))
    if 能:
        return _带范围发文件(请求, path, settings.MEDIA_ROOT)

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


# ---------------------------------------------------------------- 空间应用包托管
# 后台传上来的应用包解压在 上传/空间应用/<键>/，iframe 指向这里。
# 为什么不直接走下面的 上传视图：
#   · 应用要「下架即消失」：这里查库，应用不在了 / 下架了直接 404，
#     文件留在磁盘上也没用（重新上架又能访问，安装记录同理）
#   · 缓存策略不同：包带 ?v=包版本，可以放心给长缓存；传新包版本号变了
#     地址就变了，浏览器自然拿新的
# **必须注册在 ^上传/ 那条前面**：urlpatterns 按顺序匹配，放后面的话
# 请求全被 上传视图 接走，这里永远轮不到（实测踩过：下架了还能 200）。
def 空间包视图(请求, 键, path):
    from django.http import Http404, HttpResponse

    from 文章.models import 空间应用

    应用 = 空间应用.objects.filter(键=键, 上架=True, 类型="静态", 来源="包").first()
    if 应用 is None:
        raise Http404("应用不存在或已下架")

    根 = 应用.包目录()
    全路径 = os.path.normpath(os.path.join(根, path.replace("/", os.sep)))
    if not 全路径.startswith(os.path.normpath(根) + os.sep) or not os.path.isfile(全路径):
        raise Http404("没有这个文件")

    后缀 = os.path.splitext(path)[1].lower()

    # .crx/.zip：应用包里也可能带扩展安装包（梦夏手账那种），MIME 要给对
    if 后缀 in (".crx", ".zip"):
        from django.http import FileResponse

        回应 = FileResponse(
            open(全路径, "rb"),
            content_type="application/x-chrome-extension"
            if 后缀 == ".crx" else "application/zip")
    else:
        # 整读整发，不用 serve() 的 FileResponse：那个句柄要等 GC 才关，
        # Windows 上站长紧接着传新包（rmtree 旧目录）会撞 WinError 32（实测踩过）。
        # 应用包里的文件都不大（大包整体也就几 MB），整读没有内存压力。
        with open(全路径, "rb") as 读:
            回应 = HttpResponse(读.read(), content_type=_类型(全路径))

    回应["Cache-Control"] = "public, max-age=604800"
    _加修改时间(回应, 全路径)
    return 回应


urlpatterns += [
    re_path(r"^上传/空间应用/(?P<键>[^/]+)/(?P<path>.*)$", 空间包视图),
]

urlpatterns += [
    re_path(r"^上传/(?P<path>.*)$", 上传视图, name="上传文件"),
]
