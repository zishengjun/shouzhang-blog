# -*- coding: utf-8 -*-
"""按正确参数重启本站两个实例（8094 域名入口 / 8090 前缀入口）。

不用 start-all.ps1 -Restart zishumengxia：那个名字没有对应的 _site.json，
脚本会自己猜出 --prefix /zishumengxia 起一个错误实例抢 8094 端口，全站 404（这次踩过）。
"""
import subprocess
import time
import urllib.parse
import urllib.request

解释器 = r"C:\Users\zisheng\AppData\Local\Programs\Python\Python315\pythonw.exe"
启动器 = r"F:\zishengfuwuqi\frp-blog\site-run.py"
日志目录 = "F:\\zishengfuwuqi\\frp-blog\\"
实例们 = [("zishumengxia", "/", 8094), ("zisheng", "/zisheng", 8090)]


def 结束旧实例():
    命令 = (
        "Get-CimInstance Win32_Process -Filter \"Name='pythonw.exe'\" | Where-Object { $_.CommandLine -like '*site-run.py*' "
        "-and $_.CommandLine -like '*wwwroot\\zisheng*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
    )
    subprocess.run(["powershell", "-NoProfile", "-Command", 命令], check=False)


def 主函数():
    结束旧实例()
    time.sleep(3)
    for 名, 前缀, 端口 in 实例们:
        subprocess.Popen(
            [解释器, 启动器, r"--dir=F:\wwwroot\zisheng", "--entry=app.py", "--app-object=app",
             "--prefix=" + 前缀, "--port=%d" % 端口],
            cwd=r"F:\wwwroot\zisheng",
            stdout=open(日志目录 + "app-%s.log" % 名, "ab"),
            stderr=open(日志目录 + "app-%s.err" % 名, "ab"),
            creationflags=0x00000008 | 0x00000200,  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
        )
    time.sleep(7)
    for 地址 in ["http://127.0.0.1:8094/文章/", "http://127.0.0.1:8094/动态/", "http://127.0.0.1:8094/",
                "http://127.0.0.1:8090/zisheng/文章/", "http://127.0.0.1:8090/zisheng/动态/"]:
        try:
            with urllib.request.urlopen(urllib.parse.quote(地址, safe=":/?=&"), timeout=20) as 回应:
                print(地址, 回应.status)
        except Exception as 错:
            print(地址, "失败", 错)


if __name__ == "__main__":
    主函数()
