# -*- coding: utf-8 -*-
"""对比线上(8094)和本地(8099)的照片墙，看是不是同一份代码在跑。

比的不是「长度差多少」，而是几个决定布局的关键点：
    · 有没有 .照片书 /.书页左 /.书页右 这层结构（第五版才有的）
    · 模板给的是 内嵌=True 还是完整基页
    · 照片墙.css / 照片墙拼贴.js 的版本号（{% 版本 %} 按 mtime 算，能看出文件新不新）
"""
import re
import urllib.parse
import urllib.request


def 取(基, 路):
    with urllib.request.urlopen(基 + urllib.parse.quote(路), timeout=30) as 回:
        return 回.read().decode("utf-8", "replace")


def 查(基, 题):
    t = 取(基, "/空间/照片墙/")
    print("=" * 62)
    print(题, "长度 %d" % len(t))
    print("  侧栏:", 'class="侧栏"' in t)
    print("  照片书:", '照片书' in t)
    print("  书页左:", '书页左' in t)
    print("  照片流:", t.count('class="照片流"'))
    print("  照片(张):", t.count('class="照片'))
    # 关键：拿样式和脚本的版本号（?m= 是 mtime）
    样式 = re.findall(r'样式/照片墙\.css\?m=(\d+)', t)
    脚本 = re.findall(r'脚本/照片墙拼贴\.js\?m=(\d+)', t)
    手帐 = re.findall(r'样式/手帐\.css\?m=(\d+)', t)
    print("  照片墙.css 版本:", 样式[:1])
    print("  照片墙拼贴.js 版本:", 脚本[:1])
    print("  手帐.css 版本:", 手帐[:1])
    return t


线上 = 查("http://127.0.0.1:8094", "线上 8094")
本地 = 查("http://127.0.0.1:8099", "本地 8099")

print("=" * 62)
print("两份 HTML 是否一致:", 线上 == 本地)
if 线上 != 本地:
    # 找出第一处不同
    for i in range(min(len(线上), len(本地))):
        if 线上[i] != 本地[i]:
            起 = max(0, i - 60)
            print("第一处不同在第 %d 字：" % i)
            print("  线上:", repr(线上[起:i + 80]))
            print("  本地:", repr(本地[起:i + 80]))
            break
    print("长度：线上 %d / 本地 %d" % (len(线上), len(本地)))