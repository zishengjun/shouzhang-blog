import requests
网址 = "http://127.0.0.1:8094/上传/%E7%85%A7%E7%89%87%E5%A2%99/2026/%E6%BC%94%E7%A4%BA0_BiVCsZM.jpg"
r = requests.get(网址, timeout=30)
print("状态", r.status_code, "长度", len(r.content), "类型", r.headers.get("Content-Type"))
print("前 12 字节", r.content[:12])
# 看看是不是真的 jpeg
from PIL import Image
import io
try:
    im = Image.open(io.BytesIO(r.content))
    print("能解码：", im.format, im.size, im.mode)
except Exception as e:
    print("解码失败：", e)
