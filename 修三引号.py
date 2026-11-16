# -*- coding: utf-8 -*-
"""检查并修复生成清单脚本里的三引号冲突。

问题：正文用 r\"\"\" ... \"\"\" 包起来，正文内部一旦出现三个连续引号
（Python 的 docstring、pyproject 的 addopts、Lua 脚本等），
就会提前闭合外层字符串，导致 SyntaxError。

策略：
  1. 找出每个正文块（加(...) 里的 r\"\"\" 到 \"\"\",）
  2. 块内部的三引号，按「上下文」决定改法：
     · 形如  x = \"\"\"...\"\"\"  的赋值 → 改成 [ "..." ] 列表
     · 单独一行的 \"\"\" 开 / 闭        → 同上，成对处理
     · 其它                            → 报出来，让人手工改（不自动乱改）
  3. 只动块内部，块边界不碰

跑法：python 修三引号.py 生成清单_XX.py
"""
import io
import re
import sys


def 找块(行们):
    """返回 [(起, 止)]，0 基索引，起是 r\"\"\" 那行，止是 \"\"\", 那行。"""
    块们 = []
    起 = None
    for i, 行 in enumerate(行们):
        s = 行.strip()
        if s.startswith('r"""') or s.startswith('r\'\'\''):
            起 = i
        elif 起 is not None and (s == '""",' or s == "''',"):
            块们.append((起, i))
            起 = None
    return 块们


def 修(路径):
    行们 = io.open(路径, encoding="utf-8").read().split("\n")
    块们 = 找块(行们)
    print(f"{路径}: 找到 {len(块们)} 个正文块")

    总改 = 0
    要人工看 = []

    for 起, 止 in 块们:
        i = 起 + 1
        while i < 止:
            行 = 行们[i]
            if '"""' not in 行 and "'''" not in 行:
                i += 1
                continue

            引 = '"""' if '"""' in 行 else "'''"
            缩进 = 行[: len(行) - len(行.lstrip())]
            去空 = 行.strip()

            # 情况一：赋值式开头，比如  addopts = """  或  脚本 = """
            if 去空.endswith(引) and 去空 != 引 and '=' in 去空:
                左 = 去空[: -len(引)].rstrip()      # 比如 'addopts ='
                # 找配对的闭合
                闭 = None
                for j in range(i + 1, 止):
                    if 行们[j].strip() == 引:
                        闭 = j
                        break
                if 闭 is None:
                    要人工看.append((i + 1, "找不到闭合"))
                    i += 1
                    continue

                行们[i] = f"{缩进}{左} ["
                for k in range(i + 1, 闭):
                    内容 = 行们[k].strip()
                    if not 内容:
                        行们[k] = ""
                        continue
                    # 已经带引号的别再包一层
                    if (内容.startswith('"') and 内容.endswith('"')) or (
                        内容.startswith("'") and 内容.endswith("'")
                    ):
                        行们[k] = f"    {内容},"
                    else:
                        转义 = 内容.replace("\\", "\\\\").replace('"', '\\"')
                        行们[k] = f'    "{转义}",'
                行们[闭] = f"{缩进}]"
                总改 += 1
                i = 闭 + 1
                continue

            # 情况二：不认识的用法，报出来
            要人工看.append((i + 1, 行[:70]))
            i += 1

    io.open(路径, "w", encoding="utf-8").write("\n".join(行们))
    print(f"  自动改了 {总改} 处")
    if 要人工看:
        print(f"  需要人工处理 {len(要人工看)} 处：")
        for 号, 说明 in 要人工看:
            print(f"    第 {号} 行：{说明}")
    return 总改


if __name__ == "__main__":
    路径 = sys.argv[1] if len(sys.argv) > 1 else ""
    if not 路径:
        print("用法：python 修三引号.py <生成清单脚本.py>")
        sys.exit(1)
    修(路径)
