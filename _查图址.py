import requests
t = requests.get("http://127.0.0.1:8094/空间/照片墙/", timeout=30).text
import re
print("=== 页面里的 img 地址 ===")
for m in re.finditer(r'<img src="([^"]+)"', t):
    print("  ", m.group(1))
