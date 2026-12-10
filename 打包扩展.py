# -*- coding: utf-8 -*-
"""把 静态/空间/梦夏手账扩展/ 打成 .crx（CRX3 格式）和 .zip。

为什么自己打，不用浏览器自带打包：
    浏览器只在「扩展管理页 → 打包扩展程序」里提供，那要人手点，而且每次改都要重来。
    脚本打包能把 .crx 一起进版本库，改完重跑一次就出版本。

CRX3 的文件结构（前 12 字节 + 一段 protobuf + 原封不动的 zip）：
    "Cr24"          4 字节魔数
    3               4 字节小端版本号
    头长度           4 字节小端
    CrxFileHeader   protobuf，见下
    zip 原始字节     直接拼在后面，不再压缩

CrxFileHeader（只用到两个字段）：
    sha256_with_rsa = 2   （可重复）{ public_key = 1, signature = 2 }
    signed_header_data = 10000   { crx_id = 1 }

签名对象不是 zip 本身，而是这一串：
    "CRX3 SignedData\\x00" + 4字节小端(signed_header_data长度) + signed_header_data + zip

crx_id = SHA256(公钥 DER) 的前 16 字节。浏览器靠它认「还是不是同一个扩展」，
换了密钥就等于换了一个扩展 —— 所以私钥存下来复用，不要每次重生成。
"""
import io
import json
import os
import struct
import zipfile

from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa

根目录 = os.path.dirname(os.path.abspath(__file__))
扩展目录 = os.path.join(根目录, "静态", "空间", "梦夏手账扩展")
密钥文件 = os.path.join(根目录, "备份", "梦夏手账_私钥.pem")

# 打进包里的东西。图标目录整个带上；_ 开头的跳过（临时/草稿）
要打的 = [
    "manifest.json",
    "规则.json",
    "打招呼.js",
    "后台.js",
    "弹窗.html",
    "弹窗.js",
    "设置.html",
    "设置.js",
    "图标",
]

魔数 = b"Cr24"
版本 = 3


def 变长整数(值):
    """protobuf 的 varint。"""
    出 = bytearray()
    while True:
        低 = 值 & 0x7F
        值 >>= 7
        if 值:
            出.append(低 | 0x80)
        else:
            出.append(低)
            return bytes(出)


def 字段(号, 内容, 类型=2):
    """一个 protobuf 字段。类型 2 = 长度前缀（bytes / 嵌套消息）。"""
    头 = 变长整数((号 << 3) | 类型)
    if 类型 == 2:
        return 头 + 变长整数(len(内容)) + 内容
    return 头 + 内容


def 取密钥():
    """有私钥就读，没有就现生成一个存下来。

    为什么必须复用：crx_id 是公钥的哈希，换密钥浏览器就当成另一个扩展，
    已经装过的人会同时出现两个「梦夏手账」。
    """
    os.makedirs(os.path.dirname(密钥文件), exist_ok=True)
    if os.path.isfile(密钥文件):
        with open(密钥文件, "rb") as 文件:
            私钥 = serialization.load_pem_private_key(
                文件.read(), password=None, backend=default_backend())
        return 私钥
    # cryptography 3.0 还要求显式传 backend（4.0 以后才可省）
    私钥 = rsa.generate_private_key(public_exponent=65537, key_size=2048,
                                     backend=default_backend())
    with open(密钥文件, "wb") as 文件:
        文件.write(私钥.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        ))
    print("生成新私钥 →", 密钥文件)
    return 私钥


def 打zip(前缀=""):
    """把扩展目录压成 zip（内存里）。返回字节。

    参数 前缀 —— 要不要在包里套一层文件夹。
        给 .crx 打包时必须**空**：清单（manifest.json）必须在包的根上，
        套一层浏览器就找不到清单，直接判成「无效的扩展程序」。
        给「下载下来手动加载」的 .zip 时给「梦夏手账」：解压出来是一个干净的文件夹，
        不会跟下载目录里的其它文件混在一起，选目录时一眼就找得到。

    ★ 为什么 .crx 那条路在这台机器上走不通（实测记录）
        在网页上放一个 <a download="梦夏手账.crx">，点下去下载是**成功的**
        （Edge 的 downloads 表里 state=1 完成、danger_type=0 不危险、
        总长 21041 字节都对），但文件落盘后浏览器立刻把它删掉，
        下载目录里连痕迹都不留。
        这是 Chrome/Edge 的硬策略：从非商店来源下载的 .crx 一律删除，
        防止网页偷偷给用户装扩展。它发生在浏览器内部，
        所以下载记录仍显示「完成」—— 看起来就是「下载了但瞬间消失」。
        结论：面向访客只能走 zip + 「加载解压缩的扩展」，
              .crx 留着给会用的人（从扩展页手动拖入）也只算备选。
    """
    条目列表 = 要打的
    缓 = io.BytesIO()
    with zipfile.ZipFile(缓, "w", zipfile.ZIP_DEFLATED) as 包:
        for 名 in 条目列表:
            全 = os.path.join(扩展目录, 名.replace("/", os.sep))
            if os.path.isfile(全):
                包.write(全, 前缀 + 名)
            elif os.path.isdir(全):
                for 目录, _, 文件们 in os.walk(全):
                    for 文件 in sorted(文件们):
                        if 文件.startswith("_"):
                            continue
                        实 = os.path.join(目录, 文件)
                        相对 = os.path.relpath(实, 扩展目录).replace(os.sep, "/")
                        包.write(实, 前缀 + 相对)
            else:
                raise FileNotFoundError("清单里有、目录里没有：" + 名)
    return 缓.getvalue()


def 打crx():
    私钥 = 取密钥()
    公钥DER = 私钥.public_key().public_bytes(
        encoding=serialization.Encoding.DER,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    crx_id = hashes.Hash(hashes.SHA256(), backend=default_backend())
    crx_id.update(公钥DER)
    crx_id = crx_id.finalize()[:16]

    zip字节 = 打zip()

    # ── SignedData { crx_id = 1 }
    签名数据 = 字段(1, crx_id)

    # ── 签的是 "CRX3 SignedData\0" + 长度 + SignedData + zip
    待签 = b"CRX3 SignedData\x00" + struct.pack("<I", len(签名数据)) + 签名数据 + zip字节
    签名 = 私钥.sign(待签, padding.PKCS1v15(), hashes.SHA256())

    # ── AsymmetricKeyProof { public_key = 1, signature = 2 }
    证明 = 字段(1, 公钥DER) + 字段(2, 签名)

    # ── CrxFileHeader
    头 = 字段(2, 证明) + 字段(10000, 签名数据)

    return 魔数 + struct.pack("<II", 版本, len(头)) + 头 + zip字节, crx_id


def 读变长整数(字节, 位置):
    """读一个 varint，返回 (值, 新位置)。"""
    值 = 0
    移 = 0
    while True:
        当前 = 字节[位置]
        位置 += 1
        值 |= (当前 & 0x7F) << 移
        if not (当前 & 0x80):
            return 值, 位置
        移 += 7


def 拆字段(字节):
    """把一段 protobuf 拆成 [(号, 值), ...]。只认长度前缀类型（本格式只用这个）。"""
    出 = []
    位置 = 0
    while 位置 < len(字节):
        键, 位置 = 读变长整数(字节, 位置)
        号, 类型 = 键 >> 3, 键 & 0x07
        if 类型 != 2:
            raise ValueError("没见过的 protobuf 类型 %d（字段 %d）" % (类型, 号))
        长度, 位置 = 读变长整数(字节, 位置)
        出.append((号, 字节[位置:位置 + 长度]))
        位置 += 长度
    return 出


def 自校验(crx字节, 界面公钥DER=None):
    """把刚打出来的 .crx 反向读一遍，确认浏览器拆得开、签名对得上。

    为什么不嫌麻烦要验一遍：
        格式里全是「小端 4 字节」「长度前缀」这种手写偏移，写错一个字节
        浏览器只会给一句「无法安装」，不说哪儿错。自己先拆一遍，
        错了在这里就报出来，还知道错在哪一步。
    """
    if crx字节[:4] != 魔数:
        raise ValueError("魔数不对：" + repr(crx字节[:4]))
    版本号, 头长 = struct.unpack("<II", crx字节[4:12])
    if 版本号 != 3:
        raise ValueError("版本号不是 3：" + str(版本号))
    头 = crx字节[12:12 + 头长]
    zip字节 = crx字节[12 + 头长:]
    if not zip字节.startswith(b"PK\x03\x04"):
        raise ValueError("zip 起点不对：" + repr(zip字节[:4]))

    证明们 = []
    签名数据 = b""
    for 号, 值 in 拆字段(头):
        if 号 == 2:
            # AsymmetricKeyProof { public_key = 1, signature = 2 }
            子 = dict(拆字段(值))
            证明们.append((子.get(1, b""), 子.get(2, b"")))
        elif 号 == 10000:
            签名数据 = 值
        else:
            raise ValueError("头里多出不认识的字段：" + str(号))

    if not 证明们:
        raise ValueError("头里没有签名证明")
    if not 签名数据:
        raise ValueError("头里没有 signed_header_data")

    公钥DER, 签名 = 证明们[0]
    公钥 = serialization.load_der_public_key(公钥DER, backend=default_backend())

    待验 = b"CRX3 SignedData\x00" + struct.pack("<I", len(签名数据)) + 签名数据 + zip字节
    公钥.verify(签名, 待验, padding.PKCS1v15(), hashes.SHA256())   # 不对会抛异常

    # crx_id 必须等于 SignedData 里的 crx_id，也等于公钥哈希前 16 字节
    内里 = dict(拆字段(签名数据))
    存的id = 内里.get(1, b"")
    哈希 = hashes.Hash(hashes.SHA256(), backend=default_backend())
    哈希.update(公钥DER)
    算的id = 哈希.finalize()[:16]
    if 存的id != 算的id:
        raise ValueError("crx_id 和公钥对不上")

    # zip 得能正常打开，而且清单读得出来
    with zipfile.ZipFile(io.BytesIO(zip字节)) as 包:
        清单 = json.loads(包.read("manifest.json").decode("utf-8"))
    if 清单.get("name") != "梦夏手账":
        raise ValueError("清单里的名字不对：" + repr(清单.get("name")))

    return 算的id.hex(), len(证明们), 清单


def 主():
    crx字节, crx_id = 打crx()
    # .crx 里的 zip 必须让清单在根上，所以不加前缀
    zip字节 = 打zip()
    # 给人下载的那个 .zip 套一层文件夹：解压出来就是「梦夏手账」整个文件夹
    下载zip字节 = 打zip(前缀="梦夏手账/")

    crx路径 = os.path.join(根目录, "静态", "空间", "梦夏手账.crx")
    zip路径 = os.path.join(根目录, "静态", "空间", "梦夏手账.zip")
    with open(crx路径, "wb") as 文件:
        文件.write(crx字节)
    with open(zip路径, "wb") as 文件:
        文件.write(下载zip字节)

    验出的id, 证明数, 清单 = 自校验(crx字节)
    print("自校验通过：签名对得上、zip 能打开、清单名字是「%s」" % 清单.get("name"))
    print("证明数：", 证明数, "（1 = 单密钥签名）")
    print("扩展 ID：", crx_id.hex(), "==", 验出的id, "→", crx_id.hex() == 验出的id)
    print("crx：", crx路径, len(crx字节), "字节")
    print("zip：", zip路径, len(下载zip字节), "字节（带一层「梦夏手账/」文件夹）")

    # 顺手把包里有什么打出来，防呆（漏文件最常见）
    with zipfile.ZipFile(io.BytesIO(下载zip字节)) as 包:
        for 名 in 包.namelist():
            print("   ", 名, 包.getinfo(名).file_size)

    # 下载包必须能独立成为一份合法扩展：解压后直接指着那个文件夹就能加载
    with zipfile.ZipFile(io.BytesIO(下载zip字节)) as 包:
        if "梦夏手账/manifest.json" not in 包.namelist():
            raise ValueError("下载包里没有 梦夏手账/manifest.json，加载会失败")
    print("下载包自校验通过：解压后指向「梦夏手账」文件夹即可加载")

    # ---------------- 顺手同步「版本清单」 ----------------
    # 站里靠 梦夏手账版本.json 判断用户的扩展是不是旧了。
    # 这个文件要是忘了更新，升级提示就永远不触发 —— 等于白做。
    # 所以打包时直接从 manifest 里读版本号写进去，不给「忘了」留机会。
    同步版本清单(清单)


def 同步版本清单(清单):
    """把 manifest 里的 version 写进站里的版本清单。

    为什么这一步必须自动：
        升级提示靠「用户装的版本 vs 清单里的最新版」比较。
        如果打包时改了 manifest 却忘了改清单，用户永远收不到提示，
        而这个 bug **完全静默** —— 没有任何报错，只是不提示。
        所以交给脚本，人不用记。
    """
    import json as _json
    from datetime import date

    路 = os.path.join(根目录, "静态", "空间", "梦夏手账版本.json")
    新 = 清单.get("version") or ""
    if not 新:
        print("⚠ 清单里没有 version，跳过版本清单同步")
        return

    原 = {}
    if os.path.isfile(路):
        try:
            with open(路, encoding="utf-8") as 文件:
                原 = _json.load(文件)
        except Exception:
            原 = {}

    旧 = 原.get("最新版") or ""
    if 旧 and 旧 != 新:
        原["上一版"] = 旧
    原["最新版"] = 新
    原["更新于"] = date.today().isoformat()
    原.setdefault("下载", "梦夏手账.zip")
    原.setdefault(
        "说明",
        "版本清单。站里的页面拿它和用户装的版本比，旧了就提示升级。"
        "这个文件由 打包扩展.py 自动生成，不用手改。")

    with open(路, "w", encoding="utf-8", newline="\n") as 文件:
        _json.dump(原, 文件, ensure_ascii=False, indent=2)
        文件.write("\n")
    print("版本清单：%s → %s（站里的升级提示会据此判断）" % (旧 or "（首版）", 新))


if __name__ == "__main__":
    主()
