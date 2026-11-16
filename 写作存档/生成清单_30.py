# -*- coding: utf-8 -*-
"""第三十批：补 FastAPI / Nginx / Redis-Celery / CI-CD / Git（都在 8-9 篇）。"""
import json
import os
import re

清单 = []


def 加(标题, 分类, 日期, 块, 标签=None):
    清单.append(
        {
            "标题": 标题,
            "分类": 分类,
            "日期": 日期,
            "标签": 标签 or [],
            "摘要": "",
            "正文": 块.strip("\n") + "\n",
        }
    )


# ══════════════ FastAPI（8 → 10）
加(
    "FastAPI 的文件上传和下载",
    "fastapi",
    "2025-08-18",
    r"""
商品图片上传，导出报表下载。

## 一、上传单个文件

```python
from fastapi import FastAPI, File, UploadFile, HTTPException

app = FastAPI()

@app.post('/上传/')
async def 上传图片(文件: UploadFile = File(...)):
    # 检查类型
    if 文件.content_type not in ('image/jpeg', 'image/png', 'image/webp'):
        raise HTTPException(400, '只接受 jpg / png / webp')

    # 读内容
    内容 = await 文件.read()

    # 检查大小（10MB）
    if len(内容) > 10 * 1024 * 1024:
        raise HTTPException(413, '文件太大了')

    # 保存
    名字 = f'{uuid.uuid4().hex}.{文件.filename.rsplit(".", 1)[-1]}'
    路径 = os.path.join(上传目录, 名字)
    with open(路径, 'wb') as f:
        f.write(内容)

    return 成功({'地址': f'/上传/{名字}', '大小': len(内容)})
```

`UploadFile` 有几个有用的属性：

| 属性 | 说明 |
|---|---|
| `filename` | 原始文件名 |
| `content_type` | MIME 类型（来自客户端，不可信） |
| `file` | 底层的 `SpooledTemporaryFile` |
| `size` | 大小（不一定有） |

## 二、流式保存大文件

```python
@app.post('/上传大文件/')
async def 上传大文件(文件: UploadFile = File(...)):
    名字 = f'{uuid.uuid4().hex}.bin'
    路径 = os.path.join(上传目录, 名字)

    总 = 0
    with open(路径, 'wb') as 输出:
        while 块 := await 文件.read(1024 * 1024):      # 每次 1MB
            总 += len(块)
            if 总 > 100 * 1024 * 1024:
                os.remove(路径)
                raise HTTPException(413, '超过 100MB')
            输出.write(块)

    return 成功({'地址': f'/上传/{名字}', '大小': 总})
```

`await 文件.read(大小)` 是流式读 —— 不会把整个文件放进内存。

**上传大文件必须用这个** —— `await 文件.read()` 会全读进内存。

## 三、多个文件

```python
@app.post('/上传多个/')
async def 上传多个(文件们: list[UploadFile] = File(...)):
    if len(文件们) > 9:
        raise HTTPException(400, '一次最多 9 张')

    地址们 = []
    for 文件 in 文件们:
        内容 = await 文件.read()
        名字 = f'{uuid.uuid4().hex}.{文件.filename.rsplit(".", 1)[-1]}'
        with open(os.path.join(上传目录, 名字), 'wb') as f:
            f.write(内容)
        地址们.append(f'/上传/{名字}')

    return 成功({'地址们': 地址们})
```

## 四、和表单一起提交

```python
from fastapi import Form

@app.post('/新建商品/')
async def 新建商品(
    名字: str = Form(...),
    价格分: int = Form(...),
    图片: UploadFile | None = File(None),
):
    if 图片:
        内容 = await 图片.read()
        ...
    ...
```

用 `Form(...)` 接收表单字段，`File(...)` 接收文件。

前端：

```ts
const 表单 = new FormData()
表单.append('名字', '牛奶')
表单.append('价格分', '1050')
表单.append('图片', 文件)

await fetch('/新建商品/', { method: 'POST', body: 表单 })
```

**不要设 `Content-Type`** —— 浏览器会自动加 `multipart/form-data; boundary=...`，手动设会丢掉 boundary。

## 五、检查文件头（不只是后缀）

```python
魔数们 = {
    b'\x89PNG\r\n\x1a\n': 'png',
    b'\xff\xd8\xff': 'jpg',
    b'GIF87a': 'gif',
    b'GIF89a': 'gif',
    b'RIFF': 'webp',        # 后面还有 WEBP 标记，简化了
}

async def 认出图片类型(文件: UploadFile):
    头 = await 文件.read(16)
    await 文件.seek(0)          # 读回来

    for 魔数, 类型 in 魔数们.items():
        if 头.startswith(魔数):
            return 类型
    raise HTTPException(400, '不是支持的图片格式')
```

**只看 `content_type` 不可靠** —— 客户端能随便填。只看后缀更不可靠（`图.png` 里可以是任意内容）。

## 六、下载文件

```python
from fastapi.responses import FileResponse

@app.get('/导出/{文件名}')
async def 下载文件(文件名: str):
    # 防目录穿越
    安全名 = os.path.basename(文件名)
    路径 = os.path.join(导出目录, 安全名)

    if not os.path.exists(路径):
        raise HTTPException(404, '文件不存在')

    return FileResponse(
        路径,
        filename=安全名,
        media_type='application/octet-stream',
    )
```

`FileResponse` 会用流式发送大文件，不占内存。

`filename=` 会设 `Content-Disposition: attachment; filename="..."`，浏览器弹出下载框。

**中文文件名要编码**：

```python
from urllib.parse import quote

return FileResponse(
    路径,
    headers={
        'Content-Disposition': f"attachment; filename*=UTF-8''{quote(安全名)}"
    },
)
```

`filename*` + `UTF-8''` 是 RFC 5987 的写法，能正确处理中文。

## 七、返回内存里的内容

```python
from fastapi.responses import StreamingResponse
import io
import csv

@app.get('/导出订单.csv')
async def 导出订单(请求):
    def 生成():
        yield '\ufeff'          # BOM，Excel 才能正确识别 UTF-8
        输出 = io.StringIO()
        写 = csv.writer(输出)
        写.writerow(['订单号', '状态', '金额'])
        yield 输出.getvalue()

        for 单 in 订单.objects.filter(用户=请求.user).iterator():
            输出 = io.StringIO()
            写 = csv.writer(输出)
            写.writerow([单.订单号, 单.状态, float(单.合计)])
            yield 输出.getvalue()

    return StreamingResponse(
        生成(),
        media_type='text/csv',
        headers={'Content-Disposition': "attachment; filename*=UTF-8''订单.csv"},
    )
```

`StreamingResponse` 边生成边发 —— 一万条订单也不会占满内存。

`\ufeff` 是 UTF-8 BOM。不加的话 Excel 打开中文是乱码。

## 八、一个坑：SpooledTemporaryFile

`UploadFile.file` 是「先存内存，超过阈值转存磁盘」的临时文件。

阈值默认：

```python
from fastapi import FastAPI
# Starlette 的默认是 1MB
```

上传 100MB 的文件，前 1MB 在内存，之后写到磁盘临时文件。

`await 文件.read()` 会把全部内容读进内存 —— 所以大文件必须流式处理。

## 九、Nginx 的限制

```nginx
client_max_body_size 1m;      # 默认 1MB
```

上传超过 1MB 直接返回 413，**请求根本到不了 FastAPI**。

```nginx
client_max_body_size 20m;
```

还要注意超时：

```nginx
proxy_read_timeout 300s;      # 大文件上传慢
proxy_send_timeout 300s;
```

## 十、安全

### 一、别用客户端给的文件名

```python
# 危险
路径 = os.path.join(上传目录, 文件.filename)
```

文件名可能是 `../../etc/passwd`。

```python
# 安全：自己生成
名字 = f'{uuid.uuid4().hex}{后缀}'
```

### 二、上传目录不能执行

Nginx 里：

```nginx
location /上传/ {
    # 不解析任何脚本
    location ~ \.(php|py|sh)$ {
        deny all;
    }
    alias /var/www/商店/上传/;
}
```

### 三、不收 SVG

SVG 能内嵌 `<script>`。用户上传的 SVG 被浏览器直接打开时，脚本会执行（同源）。

**白名单里排除 SVG。**

## 十一、一个检查清单

```
[ ] 白名单类型（不是黑名单）
[ ] 看文件头，不只看 content_type
[ ] 自己生成文件名（不用客户端给的）
[ ] 限制大小（应用层 + Nginx）
[ ] 大文件用流式读写
[ ] 上传目录不可执行
[ ] 中文文件名用 filename*=UTF-8''
[ ] 不回显文件的完整路径
```
""",
    标签=["FastAPI", "上传", "下载"],
)

加(
    "FastAPI 的测试：TestClient 和异步",
    "fastapi",
    "2025-08-24",
    r"""
接口写完要验证。FastAPI 自带 `TestClient`。

## 一、跑起来

```bash
pip install httpx pytest
```

```python
# tests/test_商品.py
from fastapi.testclient import TestClient
from main import app

客户端 = TestClient(app)


def test_商品列表():
    回 = 客户端.get('/商品/')
    assert 回.status_code == 200

    数据 = 回.json()
    assert 数据['成功'] is True
    assert isinstance(数据['数据']['列表'], list)
```

```bash
pytest tests/ -v
```

## 二、准备数据

```python
import pytest
from fastapi.testclient import TestClient
from main import app
from 数据库 import 引擎, 会话工厂, 基类


@pytest.fixture
def 客户端():
    # 用内存 SQLite 做测试库
    基类.metadata.create_all(引擎)
    yield TestClient(app)
    基类.metadata.drop_all(引擎)


@pytest.fixture
def 示例商品(客户端):
    会话 = 会话工厂()
    商品 = 商品表(名字='牛奶', 价格分=1050, 库存=10)
    会话.add(商品)
    会话.commit()
    会话.refresh(商品)
    yield 商品
    会话.close()
```

用：

```python
def test_商品详情(客户端, 示例商品):
    回 = 客户端.get(f'/商品/{示例商品.id}/')
    assert 回.status_code == 200
    数据 = 回.json()['数据']
    assert 数据['名字'] == '牛奶'
    assert 数据['价格分'] == 1050
```

## 三、覆盖依赖

```python
from main import app, 当前用户

def 假的当前用户():
    return 假设用户(id=1, 名字='测试')

app.dependency_overrides[当前用户] = 假的当前用户
```

**这是依赖注入最大的好处** —— 不用造真实令牌。

```python
@pytest.fixture
def 登录客户端(客户端):
    app.dependency_overrides[当前用户] = 假的当前用户
    yield 客户端
    app.dependency_overrides.clear()
```

## 四、测错误情况

```python
def test_商品不存在(客户端):
    回 = 客户端.get('/商品/999999/')
    assert 回.status_code == 404
    assert 回.json()['成功'] is False
    assert '不存在' in 回.json()['错误']['信息']


def test_每页超限(客户端):
    回 = 客户端.get('/商品/?每页=999')
    # 接口把 999 截成 100，所以是 200
    assert 回.status_code == 200
    assert 回.json()['数据']['每页'] == 100


def test_参数类型错(客户端):
    回 = 客户端.get('/商品/?每页=abc')
    assert 回.status_code == 422
```

## 五、测上传

```python
def test_上传图片(客户端, tmp_path):
    内容 = b'\x89PNG\r\n\x1a\n' + b'0' * 100      # 假 PNG
    回 = 客户端.post(
        '/上传/',
        files={'文件': ('图.png', 内容, 'image/png')},
    )
    assert 回.status_code == 200


def test_上传非图片(客户端):
    回 = 客户端.post(
        '/上传/',
        files={'文件': ('恶意.png', b'#!/bin/sh\necho 恶意', 'image/png')},
    )
    assert 回.status_code == 400
```

第二个测的是「文件头检查」—— 后缀是 `.png` 但内容不是图片。

## 六、异步接口

`TestClient` 会自动处理 `async def` 接口 —— 你不用写 `async def test_...`。

但要测「直接调用异步函数」时：

```python
import pytest

@pytest.mark.anyio
async def test_异步函数():
    from 商品.逻辑 import 算价格
    结果 = await 算价格(商品编号=1, 数量=2)
    assert 结果 == 2100
```

要装：

```bash
pip install anyio pytest-anyio
```

## 七、`httpx.AsyncClient`

`TestClient` 是同步的。要测真异步（比如并发）：

```python
import pytest
from httpx import AsyncClient, ASGITransport
from main import app

@pytest.mark.anyio
async def test_并发下单():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url='http://test') as 客户端:
        import asyncio
        结果们 = await asyncio.gather(
            *[客户端.post('/下单/', json={'商品编号': 1, '数量': 1}) for _ in range(5)],
            return_exceptions=True,
        )
        # 库存只有 3，应该有 2-3 个失败
        成功数 = sum(1 for r in 结果们 if getattr(r, 'status_code', 0) == 200)
        assert 成功数 <= 3
```

## 八、一个完整的示例

```python
# tests/test_订单.py
import pytest
from fastapi.testclient import TestClient
from main import app, 当前用户
from 数据库 import 引擎, 会话工厂, 基类
from 商品.模型 import 商品表
from 订单.模型 import 订单表


@pytest.fixture(autouse=True)
def 准备库():
    基类.metadata.create_all(引擎)
    yield
    基类.metadata.drop_all(引擎)


@pytest.fixture
def 客户端():
    app.dependency_overrides[当前用户] = lambda: 假设用户(id=1, 名字='测试')
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def 商品():
    会话 = 会话工厂()
    项 = 商品表(名字='牛奶', 价格分=1050, 库存=3)
    会话.add(项)
    会话.commit()
    会话.refresh(项)
    yield 项
    会话.close()


def test_下单成功(客户端, 商品):
    回 = 客户端.post('/下单/', json={'商品编号': 商品.id, '数量': 2})
    assert 回.status_code == 200

    会话 = 会话工厂()
    更新后 = 会话.get(商品表, 商品.id)
    assert 更新后.库存 == 1

    单 = 会话.query(订单表).filter_by(用户_id=1).first()
    assert 单 is not None
    assert 单.合计分 == 2100
    会话.close()


def test_库存不足(客户端, 商品):
    回 = 客户端.post('/下单/', json={'商品编号': 商品.id, '数量': 5})
    assert 回.status_code == 409
    assert '库存' in 回.json()['错误']['信息']

    # 事务回滚了，库存没变
    会话 = 会话工厂()
    assert 会话.get(商品表, 商品.id).库存 == 3
    会话.close()


def test_未登录(客户端):
    app.dependency_overrides.clear()
    回 = 客户端.post('/下单/', json={'商品编号': 1, '数量': 1})
    assert 回.status_code == 401


def test_数量超限(客户端, 商品):
    回 = 客户端.post('/下单/', json={'商品编号': 商品.id, '数量': 999})
    assert 回.status_code == 422
```

## 九、跑测试

```bash
pytest tests/ -v                          # 详细
pytest tests/ -x                          # 第一个失败就停
pytest tests/ -k "下单"                    # 只跑名字含「下单」的
pytest tests/ --cov=. --cov-report=html   # 覆盖率
```

## 十、几个坑

### 一、`依赖覆盖` 不清会污染

```python
app.dependency_overrides[当前用户] = 假的
# 测试结束
app.dependency_overrides.clear()      # 必须清
```

不清的话，下一个测试文件还用着假用户。

用 fixture 的 `yield` + 清理保证。

### 二、测试之间数据互相影响

```python
@pytest.fixture(autouse=True)
def 准备库():
    基类.metadata.create_all(引擎)
    yield
    基类.metadata.drop_all(引擎)      # 每个测试后清空
```

`autouse=True` 让每个测试自动用这个 fixture。

### 三、忘了 `refresh`

```python
商品 = 商品表(名字='牛奶')
会话.add(商品)
会话.commit()
print(商品.id)          # None
会话.refresh(商品)
print(商品.id)          # 1
```

`commit()` 之后对象不会自动刷新自增 ID。

### 四、异步 fixture

```python
@pytest.fixture
async def 客户端():
    ...
```

pytest 默认不支持 `async` fixture。要装 `pytest-asyncio` 并加 `@pytest_asyncio.fixture`。

## 十一、一个反思

最早我是手工测的：起服务、点页面、看结果。一个改动要测十个接口，五分钟。

写成测试之后，`pytest` 一条命令三秒跑完。而且**改代码之后敢改了** —— 测试会告诉我哪里坏了。

测试的价值不在「第一次写」，在「以后每次改」。
""",
    标签=["FastAPI", "测试", "TestClient"],
)

输出 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_清单_30.json")
with open(输出, "w", encoding="utf-8") as f:
    json.dump(清单, f, ensure_ascii=False, indent=2)

print(f"生成 {输出}  共 {len(清单)} 篇")
总 = 0
for 项 in 清单:
    字 = len(re.sub(r"\s", "", 项["正文"]))
    总 += 字
    print(f"  {项['日期']}  {项['分类']:12} {字:5}字  {项['标题']}")
print(f"\n共 {总} 字")
