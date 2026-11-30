# -*- coding: utf-8 -*-
"""开源中性化：把三处硬编码的 F:\\ 私人路径改成读 配置.py，顺带改项目名。

改完由调用方跑 manage.py check 验证。
"""
import io
import os
import re

组 = os.path.dirname(os.path.abspath(__file__))


def 读(p):
    return io.open(os.path.join(组, p), encoding="utf-8").read()


def 写(p, s):
    io.open(os.path.join(组, p), "w", encoding="utf-8", newline="\n").write(s)


def 换(p, 旧, 新, 必须=True):
    s = 读(p)
    if 旧 not in s:
        if 必须:
            raise SystemExit("× 锚点没找到：" + p + " → " + 旧[:40])
        return False
    写(p, s.replace(旧, 新, 1))
    print("✓", p)
    return True


# ---------------------------------------------------------------- ① 项目名
换("README.md", "# 子书梦夏\n",
  "# paper-notebook · 纸本笔记\n\n> 一个用 Django 写的开源个人笔记本：文章、动态、安利、歌单、"
  "视频索引、留言板、照片墙，再加一间「空间」。\n")
换("配置.示例.py", "站点名 = '你的博客名'", "站点名 = '我的笔记站'")

# ---------------------------------------------------------------- ② 配置项
读配 = 读("配置.示例.py")
if "空间应用目录" not in 读配:
    追加 = '''
# ---------------------------------------------------------------- 服务类空间应用（可选）
# 空间里允许「服务」类应用（要跑后端进程的 Flask/Node 那种）。装到哪由这里定：
#   空间应用目录   留空 = 项目旁边的 空间应用/
#   站点体系目录   这是原作者那套 frp-blog 守护脚本的目录。留空 = 不做服务类部署
#                  （纯静态应用、内置应用照样能用）
空间应用目录 = ''
站点体系目录 = ''
'''
    写("配置.示例.py", 读配 + 追加)
    print("✓ 配置.示例.py 加了两项")

# ---------------------------------------------------------------- ③ settings
读设 = 读("站点/settings.py")
if "空间应用目录" not in 读设:
    换("站点/settings.py", 'MEDIA_ROOT = 基础目录 / "上传"',
      'MEDIA_ROOT = 基础目录 / "上传"\n'
      '\n'
      '# 服务类空间应用（要跑后端进程的）放哪：配置里没写就用项目旁边的 空间应用/\n'
      '空间应用目录 = str(getattr(本机配置, "空间应用目录", "") or (基础目录 / "空间应用"))\n'
      '# 原作者的守护脚本目录（frp-blog 那套）。留空 = 不支持服务类部署\n'
      '站点体系目录 = str(getattr(本机配置, "站点体系目录", "") or "")\n')

# ---------------------------------------------------------------- ④ models
换("文章/models.py",
  '        return os.path.join("F:\\\\空间应用", self.键)',
  '        from django.conf import settings\n\n'
  '        # 2026-11-30 开源：不再写死作者机器上的 F:\\空间应用，改由 配置.py 指定\n'
  '        return os.path.join(settings.空间应用目录, self.键)')

# ---------------------------------------------------------------- ⑤ 空间应用包
换("文章/空间应用包.py",
  '服务根 = "F:\\\\空间应用"',
  'from django.conf import settings as _设置\n'
  '\n'
  '# 2026-11-30 开源：这两个路径原来写死成作者机器上的 F:\\，现在从 配置.py 读。\n'
  '# 留空时服务根落在项目旁边的 空间应用/；站点体系目录留空 = 不支持服务类部署。\n'
  '服务根 = _设置.空间应用目录')
换("文章/空间应用包.py",
  '站点体系目录 = "F:\\\\zishengfuwuqi\\\\frp-blog"',
  '站点体系目录 = _设置.站点体系目录')

print("\n剩下的 F:\\ 出现位置（应只剩说明文字和 重启本站.py）：")
for 根, _, 文件们 in os.walk(组):
    for 件 in 文件们:
        if not 件.endswith((".py", ".html")):
            continue
        全 = os.path.join(根, 件)
        相对 = os.path.relpath(全, 组)
        if 相对.startswith((".git", "前端")):
            continue
        try:
            文 = io.open(全, encoding="utf-8").read()
        except Exception:
            continue
        for i, 行 in enumerate(文.split("\n"), 1):
            if "F:\\" in 行:
                print("  %s:%d  %s" % (相对, i, 行.strip()[:70]))
