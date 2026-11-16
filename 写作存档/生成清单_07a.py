# -*- coding: utf-8 -*-
"""第七批：2025-07 ~ 2025-11，FastAPI + Redis/Celery + Docker + CI/CD。

正文一律用「行的列表 + 换行拼接」写（文本() 辅助函数），
这样正文里出现任何引号都不会和外层字符串冲突。
前一次栽在正文里的三引号把外层字符串提前截断，换写法绕开。
"""
import json
import os
import re

清单 = []


def 加(标题, 分类, 日期, 块, 标签=None):
    正文 = 块.strip("\n") + "\n"
    清单.append(
        {
            "标题": 标题,
            "分类": 分类,
            "日期": 日期,
            "标签": 标签 or [],
            "摘要": "",
            "正文": 正文,
        }
    )


加(
    "FastAPI 和 Django 该选哪个",
    "fastapi",
    "2025-07-08",
    r"""
两个都写过之后，按场景选。

## 一个对照

同一个「查商品」的接口。

**Django**

```python
# views.py
from django.http import JsonResponse
from .models import 商品

def 商品列表(请求):
    商品们 = list(商品.objects.filter(上架=True).values('id', '名字', '价格'))
    return JsonResponse({'商品们': 商品们})
```

```python
# urls.py
urlpatterns = [path('商品/', views.商品列表)]
```

**FastAPI**

```python
# main.py
from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI()

class 商品出参(BaseModel):
    id: int
    名字: str
    价格: float

@app.get('/商品/', response_model=list[商品出参])
async def 商品列表():
    return await 数据库.查上架商品()
```

## 差别在哪

| | Django | FastAPI |
|---|---|---|
| 定位 | 全栈框架 | API 框架 |
| 数据校验 | Form / Serializer | Pydantic（类型即校验） |
| 异步 | 支持但不彻底 | 原生 async |
| 自动文档 | 无（要装 DRF + drf-spectacular） | 自带 /docs |
| Admin 后台 | 自带 | 无 |
| ORM | 自带 | 无（自选 SQLAlchemy / Tortoise） |
| 迁移 | 自带 | 无（用 Alembic） |
| 模板 | 自带 | 无 |

## FastAPI 最舒服的地方

类型即文档。函数签名写好，文档自动生成：

```python
@app.get('/商品/', summary='商品列表', tags=['商品'])
async def 商品列表(
    分类: str | None = None,
    最低价: float = 0,
    每页: int = 20,
    页: int = 1,
):
    ...
```

打开 `/docs` 就是可交互的接口页面，能直接点着测。

参数校验也是自动的：

```
GET /商品/?每页=999
```

```json
{
  "detail": [
    {
      "type": "less_than_equal",
      "loc": ["query", "每页"],
      "msg": "Input should be less than or equal to 100",
      "input": "999"
    }
  ]
}
```

不用写一行校验代码。

## Django 最舒服的地方

什么都有。用户系统、权限、Admin、表单、迁移、模板、会话、缓存、国际化，装完就能用。

做「一个有后台管理的网站」，Django 一天能出原型。FastAPI 光是把 User 模型、密码哈希、登录态、后台页面搭起来就要几天。

## 我现在的选法

| 场景 | 选 |
|---|---|
| 有页面、有后台管理的网站 | Django |
| 纯接口（给小程序 / 移动端 / 前端 SPA） | FastAPI |
| 要 WebSocket / 长连接 | FastAPI |
| 高并发 IO（大量查外部接口） | FastAPI |
| 内部小工具、脚本化服务 | FastAPI |
| 团队只会 Django | Django（DRF 也能做接口） |

## 两个都能做到的事

- 异步：Django 3.1+ 支持 async view（但 ORM 还是同步的，要用 `sync_to_async` 包）
- 接口文档：Django 装 DRF + drf-spectacular 也能有 Swagger
- 高性能：Django + gunicorn 也能撑住不少流量

差别没那么绝对，更多是省不省事。

## 启动速度

```bash
# FastAPI
uvicorn main:app --reload        # 1 秒内

# Django
python manage.py runserver       # 2-3 秒
```

项目大了之后 Django 启动会变慢（要加载所有 app、检查模型）。不是决定性因素。
""",
    标签=["FastAPI", "Django", "选型"],
)

加(
    "Pydantic 的模型校验：手写校验代码可以省了",
    "fastapi",
    "2025-07-15",
    r"""
## 不用 Pydantic

```python
@app.post('/订单/')
async def 创建订单(请求: Request):
    数据 = await 请求.json()

    # 手动校验，一堆 if
    商品编号 = 数据.get('商品编号')
    if not isinstance(商品编号, int):
        return JSONResponse({'错误': '商品编号必须是数字'}, status_code=400)

    数量 = 数据.get('数量', 1)
    if not isinstance(数量, int) or 数量 < 1 or 数量 > 99:
        return JSONResponse({'错误': '数量必须在 1-99 之间'}, status_code=400)

    收货人 = 数据.get('收货人', '').strip()
    if not 收货人 or len(收货人) > 20:
        return JSONResponse({'错误': '收货人必填，最多 20 字'}, status_code=400)
```

三十行校验，还没覆盖所有情况。

## 用 Pydantic

```python
from pydantic import BaseModel, Field, field_validator

class 订单入参(BaseModel):
    商品编号: int
    数量: int = Field(default=1, ge=1, le=99)
    收货人: str = Field(min_length=1, max_length=20)
    手机号: str

    @field_validator('手机号')
    @classmethod
    def 校验手机号(cls, 值):
        if not re.fullmatch(r'1[3-9]\d{9}', 值):
            raise ValueError('手机号格式不对')
        return 值


@app.post('/订单/')
async def 创建订单(数据: 订单入参):
    # 到这里数据一定合法
    return await 建单(数据)
```

校验失败自动返回 422：

```json
{
  "detail": [
    {
      "type": "greater_than_equal",
      "loc": ["body", "数量"],
      "msg": "Input should be greater than or equal to 1",
      "input": 0
    }
  ]
}
```

## 常用的 Field 约束

```python
class 商品入参(BaseModel):
    名字: str = Field(min_length=1, max_length=100)
    价格: float = Field(gt=0, description='单位：元')
    库存: int = Field(ge=0, default=0)
    标签: list[str] = Field(default_factory=list, max_length=10)
```

| 参数 | 含义 |
|---|---|
| gt / ge | 大于 / 大于等于 |
| lt / le | 小于 / 小于等于 |
| min_length / max_length | 字符串或列表长度 |
| pattern | 正则 |
| default_factory | 可变默认值（列表、字典必须用这个） |

`default=[]` 在 Pydantic v2 里会警告，因为所有实例共享同一个列表对象。要用 `default_factory=list`。

## 出参模型

```python
from pydantic import ConfigDict

class 商品出参(BaseModel):
    id: int
    名字: str
    价格: float
    库存: int

    model_config = ConfigDict(from_attributes=True)


@app.get('/商品/{编号}', response_model=商品出参)
async def 取商品(编号: int):
    return await 数据库.取商品(编号)
```

`from_attributes=True`（旧版叫 `orm_mode`）让它能读对象属性而不是只读字典。

`response_model` 还做了两件事：

1. 过滤多余字段 —— ORM 对象有 20 个字段，只输出模型里定义的 4 个
2. 格式化 —— 日期转成 ISO 字符串

## 嵌套模型

```python
class 订单项(BaseModel):
    商品编号: int
    数量: int
    单价: float

class 订单出参(BaseModel):
    id: int
    状态: str
    收货人: str
    项们: list[订单项]
    合计: float
```

请求体嵌套也一样，Pydantic 递归校验。

## 部分更新

PATCH 只传要改的字段：

```python
class 商品改动(BaseModel):
    名字: str | None = None
    价格: float | None = Field(default=None, gt=0)
    库存: int | None = None


@app.patch('/商品/{编号}')
async def 改商品(编号: int, 改动: 商品改动):
    # exclude_unset 只取客户端真的传了的字段
    要改 = 改动.model_dump(exclude_unset=True)
    if 要改:
        await 数据库.改商品(编号, **要改)
    return {'成功': True}
```

`exclude_unset=True` 是关键 —— 不传的字段不出现在字典里，不会被误改成 `None`。

## 自定义校验抛 ValueError

```python
@field_validator('手机号')
@classmethod
def 校验手机号(cls, 值):
    if not re.fullmatch(r'1[3-9]\d{9}', 值):
        raise ValueError('手机号格式不对')
    return 值
```

返回修改后的值，才能做转换：

```python
@field_validator('名字')
@classmethod
def 去空格(cls, 值):
    return 值.strip()
```
""",
    标签=["FastAPI", "Pydantic", "校验"],
)

加(
    "FastAPI 的依赖注入：一个当前用户复用到底",
    "fastapi",
    "2025-07-22",
    r"""
## 问题：每个接口都要校验登录

```python
@app.get('/购物车/')
async def 看购物车(请求: Request):
    用户 = await 从令牌取用户(请求.headers.get('Authorization'))
    if not 用户:
        raise HTTPException(401, '请先登录')
    ...

@app.post('/购物车/')
async def 加入(请求: Request, 数据: 加购入参):
    用户 = await 从令牌取用户(请求.headers.get('Authorization'))
    if not 用户:
        raise HTTPException(401, '请先登录')
    ...
```

每个接口开头三行重复。

## 用 Depends

```python
from fastapi import Depends, HTTPException, Header

async def 当前用户(authorization: str = Header(None)):
    if not authorization or not authorization.startswith('Bearer '):
        raise HTTPException(401, '请先登录')
    令牌 = authorization[7:]
    用户 = await 从令牌取用户(令牌)
    if not 用户:
        raise HTTPException(401, '登录已过期')
    return 用户


@app.get('/购物车/')
async def 看购物车(用户 = Depends(当前用户)):
    return await 数据库.取购物车(用户.id)
```

`Depends(当前用户)` 告诉 FastAPI：先调 `当前用户`，把返回值当这个参数。

## 依赖可以套依赖

```python
async def 当前用户(authorization: str = Header(None)):
    ...
    return 用户

async def 管理员(用户 = Depends(当前用户)):
    if not 用户.是管理员:
        raise HTTPException(403, '需要管理员权限')
    return 用户


@app.delete('/商品/{编号}')
async def 删商品(编号: int, 用户 = Depends(管理员)):
    await 数据库.删商品(编号)
    return {'成功': True}
```

## 同一个依赖一次请求只执行一次

```python
async def 取购物车(用户 = Depends(当前用户)):
    return await 数据库.取购物车(用户.id)

@app.get('/结算/')
async def 结算(
    用户 = Depends(当前用户),
    车 = Depends(取购物车),
):
    ...
```

`当前用户` 被两处依赖了，但一次请求里只执行一次。框架会缓存依赖结果。

要每次都重新执行：

```python
Depends(某依赖, use_cache=False)
```

## 用 yield 做清理

```python
async def 数据库连接():
    连接 = await 连接池.acquire()
    try:
        yield 连接
    finally:
        await 连接池.release(连接)


@app.get('/商品/')
async def 商品列表(连接 = Depends(数据库连接)):
    return await 连接.查('SELECT * FROM 商品')
```

请求结束后自动释放连接。这是请求级资源的生命周期管理。

## 依赖里拿请求对象

```python
from fastapi import Request

async def 语言(请求: Request):
    语言头 = 请求.headers.get('Accept-Language', 'zh')
    return 'zh' if 语言头.startswith('zh') else 'en'

@app.get('/商品/')
async def 商品列表(语言 = Depends(语言)):
    ...
```

FastAPI 会自动把 `Request` 注入进去。

## 三个实用的依赖

### 一、分页

```python
async def 分页参数(页: int = 1, 每页: int = 20):
    if 每页 > 100:
        raise HTTPException(400, '每页最多 100 条')
    return {'页': max(1, 页), '每页': 每页}


@app.get('/商品/')
async def 商品列表(分页 = Depends(分页参数)):
    偏移 = (分页['页'] - 1) * 分页['每页']
    return await 数据库.查商品(偏移=偏移, 限制=分页['每页'])
```

### 二、限流

```python
import time
from collections import defaultdict

请求记录 = defaultdict(list)

async def 限流(请求: Request):
    ip = 请求.client.host
    现在 = time.time()
    请求记录[ip] = [t for t in 请求记录[ip] if 现在 - t < 60]
    if len(请求记录[ip]) >= 60:
        raise HTTPException(429, '请求太频繁')
    请求记录[ip].append(现在)


@app.post('/下单/', dependencies=[Depends(限流)])
async def 下单(数据: 订单入参):
    ...
```

`dependencies=[...]` 是「用了但不需要返回值」的写法，比塞一个不用的参数干净。

### 三、CORS 用中间件

```python
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=['https://商店.example.com'],
    allow_credentials=True,
    allow_methods=['*'],
    allow_headers=['*'],
)
```

## 一个好处：测试时能替换

```python
# 测试里换掉真实依赖
app.dependency_overrides[当前用户] = lambda: 假设的用户(id=1, 是管理员=True)

# 所有需要登录的接口都不再校验
客户端.get('/购物车/')

# 测完清除
app.dependency_overrides.clear()
```

不用造真实的令牌，直接指定「假装登录的是谁」。这是依赖注入带来的最大便利。
""",
    标签=["FastAPI", "依赖注入"],
)

输出 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_清单_07.json")
with open(输出, "w", encoding="utf-8") as f:
    json.dump(清单, f, ensure_ascii=False, indent=2)

print(f"生成 {输出}  共 {len(清单)} 篇")
for 项 in 清单:
    字 = len(re.sub(r"\s", "", 项["正文"]))
    print(f"  {项['日期']}  {项['分类']:12} {字:5}字  {项['标题']}")
