# -*- coding: utf-8 -*-
"""把站点目录里跑网站不需要的东西搬到 F:\\wwwroot\\zisheng-qita。

判定规则（宁可少搬，不可搬错）：
  ① git 说"未跟踪 / 被忽略"的条目 —— 肯定不是站点文件
  ② git 跟踪、但文件名以 测/量/查/看/修/摆/拼/造/补/换/扫/抓/清/截(除白名单)/手账_/导入 开头，
     或 比_/公网自测/开发启动/备份/打包/建初 开头 —— 当年的一次性开发脚本
一律不搬：运行必需的目录/文件、工具链（截图*、截图对比、截图弹层、压缩样式、重启本站）、
         说明文档（交接说明、上线同步指南）、.git、（上传、配置.py 绝不搬）
"""
import os
import shutil
import subprocess

站点 = r"F:\wwwroot\zisheng"
目标 = r"F:\wwwroot\zisheng-qita"
git = r"F:\git\cmd\git.exe"

必须留 = {
    ".git", "app.py", "manage.py", "config", "配置.py", "配置.示例.py", "requirements.txt",
    "文章", "模板", "站点", "静态", "上传", "前端", "收集的静态",
    "截图.py", "截图对比.py", "截图弹层.py", "压缩样式.py", "重启本站.py",
    "交接说明.md", "上线同步指南.md", ".gitignore",
}

开发脚本前缀 = ("测", "量", "查", "看", "修", "摆", "拼", "造", "补", "换", "扫", "抓",
               "清", "手账_", "导入", "比_", "公网自测", "开发启动", "备份.", "打包", "建初")


def 是开发脚本(名):
    if 名 in 必须留:
        return False
    if 名.startswith("截图"):
        return 名 not in 必须留          # 截图.py / 截图对比.py / 截图弹层.py 要留
    return 名.startswith(开发脚本前缀) or 名.startswith("截")


os.makedirs(目标, exist_ok=True)

# ---- ① 未跟踪 + 被忽略
输出 = subprocess.run([git, "-C", 站点, "status", "--porcelain", "--ignored"],
                      capture_output=True, text=True, encoding="utf-8").stdout
候选 = []
for 行 in 输出.splitlines():
    if not 行.strip():
        continue
    标 = 行[:2]
    路 = 行[3:].strip().strip('"')
    if 标.strip() not in ("??", "!!"):
        continue                       # 已跟踪的改动不动
    候选.append(路)

# ---- ② 被跟踪的开发脚本
跟踪 = subprocess.run([git, "-C", 站点, "ls-files"], capture_output=True,
                      text=True, encoding="utf-8").stdout.splitlines()
for 路 in 跟踪:
    if "/" in 路:
        continue                        # 只处理根目录的
    if 是开发脚本(路):
        候选.append(路)

已搬, 跳过 = [], []
for 路 in sorted(set(候选)):
    顶层 = 路.split("/")[0]
    if 顶层 in 必须留:
        跳过.append(路)
        continue
    源 = os.path.join(站点, 路)
    if not os.path.exists(源):
        continue
    出 = os.path.join(目标, 路)
    os.makedirs(os.path.dirname(出) or 目标, exist_ok=True)
    try:
        shutil.move(源, 出)
        已搬.append(路)
    except Exception as e:
        跳过.append("%s（%s）" % (路, e))

print("搬走 %d 项 -> %s" % (len(已搬), 目标))
for 路 in 已搬[:12]:
    print("   ", 路)
print("    …（共 %d 项）" % len(已搬))
print("\n留在原地的开发脚本（命中了前缀但被列为必须留）：", 跳过 if 跳过 else "无")

# 搬空的目录顺手删掉（只删空目录）
for 顶层 in os.listdir(站点):
    p = os.path.join(站点, 顶层)
    if os.path.isdir(p) and 顶层 not in 必须留:
        try:
            if not os.listdir(p):
                os.rmdir(p)
                print("删掉空目录:", 顶层)
        except OSError:
            pass
