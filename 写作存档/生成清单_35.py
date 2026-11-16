# -*- coding: utf-8 -*-
"""第三十五批：补 FastAPI / HTML-CSS / Nginx / Node.js（各 10 篇）。

正文里不出现三个连续引号。
"""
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


# ══════════════ FastAPI（10 → 12）
加(
    "FastAPI 的数据库：SQLAlchemy 异步怎么写",
    "fastapi",
    "2025-09-10",
    r"""
FastAPI 是异步的，但很多人配的是同步 SQLAlchemy —— 等于白折腾。

## 一、同步版本的问题

```python
from sqlalchemy.orm import Session

@app.get('/商品/')
async def 商品列表(会话: Session = Depends(取会话)):
    return 会话.query(商品表).all()      # 同步查询，阻塞事件循环
```

`async def` 里做同步数据库操作 —— 整个事件循环被卡住，其他请求都等着。

## 二、异步版本

```bash
pip install sqlalchemy[asyncio] aiomysql
```

```python
# 数据库.py
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession

引擎 = create_async_engine(
    'mysql+aiomysql://商店:密码@127.0.0.1:3306/商店',
    echo=False,
    pool_size=20,
    max_overflow=10,
    pool_pre_ping=True,
    pool_recycle=3600,
)

会话工厂 = async_sessionmaker(引擎, expire_on_commit=False)


async def 取会话():
    async with 会话工厂() as 会话:
        yield 会话
```

```python
@app.get('/商品/')
async def 商品列表(会话: AsyncSession = Depends(取会话)):
    结果 = await 会话.execute(select(商品表).where(商品表.上架 == True))
    return 结果.scalars().all()
```

**关键**：`await 会话.execute(...)` —— 真异步。

## 三、模型定义

```python
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy import String, Integer, Numeric, Boolean, ForeignKey
from decimal import Decimal


class 基类(DeclarativeBase):
    pass


class 商品表(基类):
    __tablename__ = '商品'

    id: Mapped[int] = mapped_column(primary_key=True)
    名字: Mapped[str] = mapped_column(String(100), index=True)
    价格: Mapped[Decimal] = mapped_column(Numeric(8, 2))
    库存: Mapped[int] = mapped_column(Integer, default=0)
    上架: Mapped[bool] = mapped_column(Boolean, default=True)
    分类: Mapped[str] = mapped_column(String(20), index=True)


class 订单表(基类):
    __tablename__ = '订单'

    id: Mapped[int] = mapped_column(primary_key=True)
    商品_id: Mapped[int] = mapped_column(ForeignKey('商品.id'))
    数量: Mapped[int] = mapped_column(Integer, default=1)
    状态: Mapped[str] = mapped_column(String(10), default='待付款')
```

`Mapped[...]` 是 SQLAlchemy 2.0 的新写法 —— 类型注解即字段类型。

## 四、事务

```python
@app.post('/下单/')
async def 下单(数据: 订单入参, 会话: AsyncSession = Depends(取会话)):
    try:
        # 扣库存（带条件，防超卖）
        结果 = await 会话.execute(
            update(商品表)
            .where(商品表.id == 数据.商品编号, 商品表.库存 >= 数据.数量)
            .values(库存=商品表.库存 - 数据.数量)
        )
        if 结果.rowcount == 0:
            raise HTTPException(409, '库存不足')

        单 = 订单表(商品_id=数据.商品编号, 数量=数据.数量)
        会话.add(单)
        await 会话.commit()
        await 会话.refresh(单)
        return 成功({'订单号': 单.id})
    except HTTPException:
        await 会话.rollback()
        raise
    except Exception:
        await 会话.rollback()
        raise
```

**`await 会话.commit()`** —— 不 commit 的话数据不会落库。

## 五、一个自动提交的依赖

```python
async def 取会话():
    async with 会话工厂() as 会话:
        try:
            yield 会话
            await 会话.commit()          # 正常结束自动提交
        except Exception:
            await 会话.rollback()        # 出错自动回滚
            raise
```

这样接口里只写 `会话.add(...)`，不用手动 commit。

**但要注意**：只读接口也会 commit（无害，就是多一次往返）。要省的话分开两个依赖。

## 六、避免 N+1

```python
from sqlalchemy.orm import selectinload

# 差：每条查一次分类
结果 = await 会话.execute(select(商品表))
for 项 in 结果.scalars():
    print(项.分类.名字)      # 触发额外查询

# 好
结果 = await 会话.execute(
    select(商品表).options(selectinload(商品表.分类))
)
```

`selectinload` 是「额外发一条 IN 查询」，`joinedload` 是「JOIN」。

对一对多关系用 `selectinload` 更安全（避免 JOIN 产生重复行）。

## 七、迁移：用 Alembic

```bash
pip install alembic
alembic init 迁移
```

```ini
# alembic.ini
sqlalchemy.url = mysql+aiomysql://商店:密码@127.0.0.1:3306/商店
```

```python
# 迁移/env.py
from 数据库 import 基类
target_metadata = 基类.metadata
```

```bash
alembic revision --autogenerate -m "加商品表"
alembic upgrade head
```

## 八、几个坑

### 一、`async with` 之外用会话

```python
async def 取会话():
    async with 会话工厂() as 会话:
        yield 会话

@app.get('/商品/')
async def 商品列表(会话 = Depends(取会话)):
    return 会话.query(...)      # 依赖已经退出，会话已关
```

用 `yield` 依赖时，`yield` 之后的清理在响应发送后执行 —— 但接口函数体在 `yield` 期间，会话是活的。

如果用了 `BackgroundTasks` 在响应后跑，那时会话已关。

### 二、`expire_on_commit=True`（默认）

```python
单 = 订单表(...)
会话.add(单)
await 会话.commit()
print(单.id)      # AttributeError: 对象已过期
```

`commit` 之后对象属性会失效，访问时触发新查询（但会话可能已关）。

```python
会话工厂 = async_sessionmaker(引擎, expire_on_commit=False)
```

### 三、只读接口忘了 rollback

```python
async def 取会话():
    async with 会话工厂() as 会话:
        yield 会话
        await 会话.commit()
```

只读接口也 commit —— 会开启一个事务然后提交（无害但多一次往返）。

### 四、连接池耗尽

```python
引擎 = create_async_engine(url, pool_size=20)
```

20 个并发请求后就排队。`pool_size × worker 数 ≤ 数据库 max_connections × 0.8`。

## 九、一个完整的项目结构

```
应用/
├─ 数据库.py          引擎、会话工厂、基类
├─ 依赖.py            取会话、当前用户
├─ 商品/
│  ├─ 模型.py
│  ├─ 出参.py         Pydantic
│  └─ 路由.py
├─ 订单/
└─ 主.py             FastAPI 实例
```

## 十、一个反思

最早我用「FastAPI + 同步 SQLAlchemy」，压测时 100 并发只有 20 RPS。

改成异步之后到了 850 RPS —— 但也踩了 `expire_on_commit` 和「只读也 commit」这些坑。

**异步不是加个 `async` 就行，整条链（驱动、会话、查询）都得是异步的。**
""",
    标签=["FastAPI", "SQLAlchemy", "异步"],
)

加(
    "FastAPI 的配置和启动：lifespan 和 settings",
    "fastapi",
    "2025-09-16",
    r"""
数据库连接在启动时建立、关闭时释放 —— 用 `lifespan`。

## 一、`@app.on_event` 已废弃

```python
@app.on_event('startup')
async def 启动():
    连接池 = await 建池()

@app.on_event('shutdown')
async def 关闭():
    await 连接池.close()
```

FastAPI 0.93 之后不推荐，改用 `lifespan`。

## 二、`lifespan`

```python
from contextlib import asynccontextmanager
from fastapi import FastAPI

@asynccontextmanager
async def 生命周期(app: FastAPI):
    # 启动时
    引擎 = create_async_engine(配置.数据库地址)
    app.state.引擎 = 引擎
    print('数据库连接已建立')

    yield          # 应用运行中

    # 关闭时
    await 引擎.dispose()
    print('数据库连接已释放')


app = FastAPI(lifespan=生命周期)
```

用 `app.state.xxx` 存共享资源，接口里通过 `request.app.state.xxx` 访问。

## 三、配置：pydantic-settings

```bash
pip install pydantic-settings
```

```python
# 配置.py
from pydantic_settings import BaseSettings, SettingsConfigDict


class 配置类(BaseSettings):
    model_config = SettingsConfigDict(
        env_file='.env',
        env_file_encoding='utf-8',
        环境前缀='',
    )

    环境: str = 'dev'
    调试: bool = False

    数据库地址: str = 'mysql+aiomysql://商店:密码@127.0.0.1:3306/商店'
    数据库回声: bool = False

    缓存地址: str = 'redis://127.0.0.1:6379/0'

    令牌密钥: str = ''
    令牌有效期分钟: int = 60 * 24

    @property
    def 是生产(self) -> bool:
        return self.环境 == 'prod'


配置 = 配置类()
```

`.env`：

```
环境=prod
调试=false
数据库地址=mysql+aiomysql://商店:密码@数据库/商店
令牌密钥=一串随机字符
```

**类型自动转换**：`.env` 里 `调试=false` 会转成 `bool`，`令牌有效期分钟=1440` 转成 `int`。

## 四、生产环境必须校验

```python
from pydantic import field_validator


class 配置类(BaseSettings):
    ...
    令牌密钥: str = ''

    @field_validator('令牌密钥')
    @classmethod
    def 密钥不能为空(cls, 值, 信息):
        if 信息.data.get('环境') == 'prod' and not 值:
            raise ValueError('生产环境必须设置令牌密钥')
        return 值
```

启动时校验 —— 配置错了立刻退出，不会「跑起来但行为异常」。

## 五、一个完整的入口

```python
# 主.py
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker

from 配置 import 配置
from 商品.路由 import 路由 as 商品路由
from 订单.路由 import 路由 as 订单路由


@asynccontextmanager
async def 生命周期(app: FastAPI):
    引擎 = create_async_engine(
        配置.数据库地址,
        echo=配置.数据库回声,
        pool_size=20,
        max_overflow=10,
        pool_pre_ping=True,
    )
    app.state.引擎 = 引擎
    app.state.会话工厂 = async_sessionmaker(引擎, expire_on_commit=False)

    yield

    await 引擎.dispose()


app = FastAPI(
    title='超市购物 APP 接口',
    version='1.0.0',
    lifespan=生命周期,
    docs_url='/文档' if 配置.调试 else None,      # 生产关掉
    redoc_url=None,
)

if 配置.调试:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=['http://127.0.0.1:5173'],
        allow_credentials=True,
        allow_methods=['*'],
        allow_headers=['*'],
    )

app.include_router(商品路由, prefix='/商品', tags=['商品'])
app.include_router(订单路由, prefix='/订单', tags=['订单'])


@app.get('/健康检查')
async def 健康检查(请求: Request):
    try:
        async with 请求.app.state.会话工厂() as 会话:
            await 会话.execute(text('SELECT 1'))
    except Exception as e:
        return JSONResponse({'状态': '异常', '错误': str(e)}, status_code=503)
    return {'状态': 'ok'}
```

**`docs_url=None` 生产关掉** —— 接口文档不该公开。

## 六、依赖里拿 app.state

```python
from fastapi import Request

async def 取会话(请求: Request):
    async with 请求.app.state.会话工厂() as 会话:
        try:
            yield 会话
            await 会话.commit()
        except Exception:
            await 会话.rollback()
            raise
```

不用全局变量，通过 `request.app.state` 拿 —— 测试时能替换。

## 七、启动命令

```bash
# 开发
uvicorn 主:app --reload --port 8000

# 生产
gunicorn 主:app \
    --worker-class uvicorn.workers.UvicornWorker \
    --workers 4 \
    --bind 0.0.0.0:8000 \
    --timeout 60 \
    --access-logfile - \
    --error-logfile -
```

**`UvicornWorker`** —— gunicorn 默认的 worker 是同步的，要指定 uvicorn 的 worker 才能跑异步应用。

## 八、几个坑

### 一、`--reload` 用到生产

```bash
uvicorn 主:app --reload
```

`--reload` 会监视文件变化重启 —— 生产环境不该用（占 CPU、可能重启到一半的状态）。

### 二、`workers` 和 `lifespan`

```bash
uvicorn 主:app --workers 4
```

**每个 worker 独立执行 lifespan** —— 4 个 worker 就建 4 个连接池。

`pool_size × workers ≤ 数据库上限 × 0.8`。

### 三、`app.state` 在多 worker 下不共享

```python
app.state.计数器 = 0
```

4 个 worker 各有各的 `计数器`。需要共享就用 Redis 或数据库。

### 四、`.env` 的路径

```python
model_config = SettingsConfigDict(env_file='.env')
```

相对于**工作目录**，不是文件所在目录。

```bash
cd /tmp
uvicorn 应用.主:app      # 找 /tmp/.env，找不到
```

用绝对路径：

```python
from pathlib import Path
model_config = SettingsConfigDict(env_file=Path(__file__).parent / '.env')
```

## 九、一个反思

最早我用 `@app.on_event('startup')`，某次升级 FastAPI 后收到废弃警告。

改成 `lifespan` 之后发现更清晰 —— 「启动、运行、关闭」在一个函数里，不用在两个地方找。

**配置用 pydantic 校验**也是同样的道理：启动时就报错，比运行到一半才发现「数据库地址为空」好。
""",
    标签=["FastAPI", "lifespan", "配置"],
)

# ══════════════ HTML / CSS（10 → 12）
加(
    "CSS 的布局陷阱：高度、溢出、层叠上下文",
    "html-css",
    "2024-06-10",
    r"""
几个「明明设置了却不生效」的情况。

## 一、`height: 100%` 不生效

```css
.子 {
  height: 100%;      /* 父元素没有明确高度时无效 */
}
```

`100%` 是「父元素高度的 100%」。父元素高度是 `auto`（由内容决定）时，没有可参照的值。

修法一，父元素也给高度：

```css
html, body { height: 100%; }
.父 { height: 100%; }
.子 { height: 100%; }
```

修法二，用 `100vh`：

```css
.子 { height: 100vh; }
```

修法三，用 flex 撑满：

```css
.父 { display: flex; flex-direction: column; height: 100vh; }
.子 { flex: 1; min-height: 0; }
```

第三种最稳 —— `min-height: 0` 是关键（flex 项默认 `min-height: auto`，不会小于内容高度）。

## 二、`overflow: hidden` 不生效

```css
.父 {
  height: 100px;
  overflow: hidden;
}
.子 { height: 300px; }
```

如果 `.子` 是**绝对定位**：

```css
.子 { position: absolute; }
```

`overflow` 对绝对定位的子元素**不裁剪** —— 除非 `.父` 有 `position: relative`（形成包含块）。

**`overflow: hidden` 生效的前提是「父元素是子元素的包含块」。**

## 三、`z-index` 不生效

```css
.甲 { position: relative; z-index: 1; }
.乙 { position: relative; z-index: 2; }
```

如果 `.乙` 在另一个「层叠上下文」里：

```css
.容器 { position: relative; z-index: 0; }    /* 创建了层叠上下文 */
.乙 { position: relative; z-index: 9999; }   /* 只在容器内比较 */
```

`.乙` 的 `9999` 只在 `.容器` 内部有效 —— 和 `.甲` 比较时，比的是 `.容器` 的 `0` 和 `.甲` 的 `1`。

**会创建层叠上下文的属性**：

- `position` 不是 `static` 且 `z-index` 不是 `auto`
- `opacity` 小于 1
- `transform`、`filter`、`perspective` 不是 `none`
- `will-change` 指定了上述属性
- `contain: layout` / `paint`
- `isolation: isolate`

## 四、`margin` 合并

```css
.甲 { margin-bottom: 20px; }
.乙 { margin-top: 30px; }
```

垂直间距是 **30px**，不是 50px —— 取较大值（margin collapse）。

三种情况：

1. 相邻兄弟
2. 父子的 `margin-top`（父无 border/padding 时）
3. 空元素自身的上下 margin

**修法**：

- 用 `gap`（flex / grid）
- 或用 `padding`
- 或者给父元素加 `overflow: hidden`（创建 BFC）

## 五、`position: fixed` 相对的不是视口

```css
.卡片 { transform: rotate(-1deg); }
.弹窗 { position: fixed; top: 0; }      /* 相对 .卡片，不是视口 */
```

祖先有 `transform` / `filter` / `perspective` 时，`fixed` 改以那个祖先为参照。

**修法**：把弹窗渲染到 `body`（Vue 的 `<Teleport>`、React 的 `createPortal`）。

## 六、`flex` 子元素被内容撑开

```css
.行 { display: flex; }
.文字 { flex: 1; }
```

长文本不换行，把容器撑破。

```css
.文字 {
  flex: 1;
  min-width: 0;        /* 关键 */
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
```

**`min-width: 0` 是 flex 布局最常见的坑。**

## 七、`grid` 的 `1fr` 也会被撑开

```css
grid-template-columns: 200px 1fr;
```

`1fr` 那列有超长内容（URL、代码）时会把整列撑宽。

```css
.主 { min-width: 0; }
```

## 八、`100vh` 在手机上不对

移动浏览器的 `100vh` 包含地址栏区域 —— 页面比可视区高，出现滚动条。

```css
/* 用 dvh（动态视口高度，2022+ 浏览器支持） */
.整页 { min-height: 100dvh; }

/* 兜底 */
.整页 {
  min-height: 100vh;
  min-height: 100dvh;
}
```

## 九、一个排查方法

DevTools → Elements → 选中元素：

1. **Computed 面板**：看「实际生效的值」
2. **Styles 面板**：看哪条规则被划掉了（被覆盖）
3. **Layout 面板**：看 flex / grid 的实际行为

「设置了不生效」通常三种原因：

- 被更高优先级的规则覆盖
- 选择器没匹配上（拼错、大小写）
- 属性对那个元素不适用（比如 `height` 对 `inline` 元素）

## 十、一个反思

这几个坑的共同点：**CSS 的某些属性依赖「上下文」**（父元素高度、层叠上下文、包含块）。

不知道这些规则时，只能靠试；知道了就能推断「为什么不生效」。

遇到不生效时，我的顺序是：Computed 看一眼实际值 → Styles 看被谁覆盖 → 检查祖先有没有 `transform` / `overflow` / `position`。
""",
    标签=["CSS", "布局", "排查"],
)

加(
    "CSS 变量和响应式：一套设计系统怎么做",
    "html-css",
    "2024-06-18",
    r"""
颜色、间距、字号散落在两千行 CSS 里，改主题要全局搜索。

## 一、先定义变量

```css
:root {
  /* 颜色 */
  --色-主: #4a90d9;
  --色-主深: #357ab8;
  --色-危险: #cf4f39;
  --色-成功: #46a05a;
  --色-警示: #d99a2b;

  --色-纸: #fdf8ee;
  --色-墨: #36312b;
  --色-墨浅: #6b6459;
  --色-墨淡: #9a938a;
  --色-线: rgba(110, 90, 60, 0.2);

  /* 间距 */
  --距-1: 4px;
  --距-2: 8px;
  --距-3: 12px;
  --距-4: 16px;
  --距-5: 24px;
  --距-6: 32px;

  /* 字号 */
  --字-小: 12px;
  --字-常: 14px;
  --字-中: 16px;
  --字-大: 20px;
  --字-标题: 28px;

  /* 圆角、阴影 */
  --圆: 4px;
  --圆大: 8px;
  --影: 0 2px 8px rgba(0, 0, 0, 0.08);
}
```

## 二、用法

```css
.按钮 {
  padding: var(--距-2) var(--距-4);
  font-size: var(--字-常);
  color: #fff;
  background: var(--色-主);
  border-radius: var(--圆);
}

.按钮:hover {
  background: var(--色-主深);
}

.按钮.危险 {
  background: var(--色-危险);
}
```

## 三、暗色主题

```css
@media (prefers-color-scheme: dark) {
  :root {
    --色-纸: #1c1a17;
    --色-墨: #e8e2d6;
    --色-墨浅: #a8a196;
    --色-墨淡: #6f6a62;
    --色-线: rgba(200, 180, 150, 0.18);
  }
}
```

**只改颜色变量，其余样式不动。**

手动切换：

```css
:root[data-主题='暗'] {
  --色-纸: #1c1a17;
  --色-墨: #e8e2d6;
}
```

```js
document.documentElement.dataset.主题 = '暗'
```

## 四、响应式：先定断点

```css
/* 移动优先：基础样式是移动端，媒体查询往上加 */
.商品墙 {
  display: grid;
  grid-template-columns: 1fr;
  gap: var(--距-4);
}

@media (min-width: 640px) {
  .商品墙 { grid-template-columns: repeat(2, 1fr); }
}

@media (min-width: 1024px) {
  .商品墙 { grid-template-columns: repeat(3, 1fr); }
}

@media (min-width: 1400px) {
  .商品墙 { grid-template-columns: repeat(4, 1fr); }
}
```

**断点取内容「该换行」的位置，不是取设备宽度**（768 / 1024 这些数字来自老设备，现在意义不大）。

## 五、更省事的写法

```css
.商品墙 {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(240px, 1fr));
  gap: var(--距-4);
}
```

**一行搞定所有断点** —— 容器多宽就放几个 240px 的卡片。

只有「布局结构变化」（比如侧栏从隐藏变成显示）时才需要媒体查询。

## 六、`clamp()` 做流式字号

```css
h1 {
  font-size: clamp(24px, 4vw, 40px);
}
```

`clamp(最小, 理想, 最大)` —— 视口小时用 24px，大时 40px，中间按 4vw 平滑变化。

```css
.容器 {
  padding-inline: clamp(16px, 5vw, 64px);
}
```

**不用写媒体查询就有过渡效果。**

## 七、`@container` 查询（2023+）

```css
.卡片容器 {
  container-type: inline-size;
}

@container (min-width: 400px) {
  .卡片 {
    display: flex;
  }
}
```

**按「容器宽度」而不是「视口宽度」** —— 同一个组件放在侧栏和主区能有不同布局。

## 八、一个完整的结构

```
静态/样式/
├─ 主.css              入口，只 @import
├─ 变量.css            :root 的定义
├─ 基础.css            重置、body、a
├─ 布局.css            容器、栅格
├─ 组件/
│  ├─ 按钮.css
│  ├─ 表单.css
│  └─ 卡片.css
├─ 页面/
│  └─ 商品列表.css
└─ 响应式.css          媒体查询（或分散在各文件）
```

`变量.css` 里只放 `:root`：

```css
:root {
  --色-主: #4a90d9;
  /* ... */
}
```

**改主题只改这一个文件。**

## 九、几个坑

### 一、变量名不统一

```css
--主色
--color-primary
--primary-color
```

三种风格混用 —— 记不住哪个是哪个。

**定一套命名规则并写进文档**：

```markdown
## 命名
--色-*      颜色
--距-*      间距
--字-*      字号
--圆-*      圆角
--影-*      阴影
```

### 二、变量定义在 `scoped` 里

```vue
<style scoped>
:root { --主色: red; }
</style>
```

`scoped` 会加属性选择器，`:root` 匹配不上。要用 `:global()` 或放在全局文件。

### 三、`calc()` 里变量类型不清

```css
--宽: 100px;
.元素 { width: calc(var(--宽) * 2); }      /* 200px，对 */

--比例: 1.5;
.元素 { width: calc(100px * var(--比例)); }  /* 150px，对 */

--奇怪: 10px + 5;
.元素 { width: calc(var(--奇怪) * 2); }    /* 可能出错，变量里不要放表达式 */
```

### 四、CSS 变量的回退

```css
.元素 {
  color: var(--色-不存在的, #333);
}
```

第二个参数是回退值。**变量拼错时不会整条规则失效**，只是用回退值。

## 十、一个反思

最早我不用变量 —— 「颜色直接写 `#4a90d9` 多清楚」。

后来做暗色主题，要改两百多处颜色 —— 花了半天，还漏了几处。

改成变量之后，暗色主题只改 `变量.css` 里的十几个值。

**「一开始就上变量」的成本很低，「后期再重构」的成本很高。**
""",
    标签=["CSS", "变量", "响应式"],
)

# ══════════════ Nginx（10 → 12）
加(
    "Nginx 的静态文件和 Gzip",
    "nginx",
    "2025-07-15",
    r"""
一个 800KB 的 JS 文件，gzip 后 240KB，brotli 后 200KB。

## 一、静态文件的基本配置

```nginx
server {
    location /静态/ {
        alias /var/www/商店/静态收集/;
        expires 30d;
        add_header Cache-Control "public";
        access_log off;
    }

    # 前端构建产物（带 hash）
    location /assets/ {
        alias /var/www/商店/前端/dist/assets/;
        expires 1y;
        add_header Cache-Control "public, immutable";
    }
}
```

| 文件类型 | 缓存时长 | 理由 |
|---|---|---|
| 带 hash 的 JS/CSS（`index-a1b2c3.js`） | 1 年 + `immutable` | 内容变了文件名就变 |
| 不带 hash 的（`主.css`） | 7-30 天 | 内容变了文件名不变 |
| 图片 | 7-30 天 | 同上 |
| HTML | **不缓存** | 要拿到最新的资源引用 |

```nginx
location ~* \.html$ {
    add_header Cache-Control "no-cache";
}
```

`no-cache` 不是「不缓存」，是「每次都向服务器确认」（用 304 省流量）。

## 二、Gzip

```nginx
gzip on;
gzip_types text/plain text/css application/javascript application/json image/svg+xml;
gzip_min_length 1024;
gzip_comp_level 6;
gzip_vary on;
```

| 参数 | 含义 |
|---|---|
| `gzip_types` | 压哪些类型（默认只有 `text/html`） |
| `gzip_min_length` | 小于这个就不压（压了反而大） |
| `gzip_comp_level` | 1-9，越高压得越小但越耗 CPU |
| `gzip_vary` | 加 `Vary: Accept-Encoding`（让 CDN 正确缓存） |

**`gzip_comp_level 6` 是平衡点** —— 9 只比 6 小 2%，但 CPU 翻倍。

**必须加 `application/json`** —— 不写的话接口响应不压。

## 三、Brotli（更好）

```nginx
brotli on;
brotli_types text/plain text/css application/javascript application/json image/svg+xml;
brotli_comp_level 6;
brotli_min_length 1024;
```

需要编译 `ngx_brotli` 模块（官方镜像没有，要自己编或用第三方镜像）。

| | Gzip | Brotli |
|---|---|---|
| 800KB JS | 240KB | 200KB |
| 压缩速度 | 快 | 慢 |
| 浏览器支持 | 全部 | 现代浏览器 |

**同时开两个** —— 支持 brotli 的用 brotli，其他回落到 gzip。

## 四、实测对比

商品列表页，主 JS 812KB：

| | 传输大小 | 加载时间（4G） |
|---|---|---|
| 不压缩 | 812KB | 6.2s |
| Gzip 6 | 240KB | 1.9s |
| Brotli 6 | 200KB | 1.6s |

## 五、静态文件的其它优化

### 一、关掉 access_log

```nginx
location /静态/ {
    access_log off;
}
```

静态文件请求量大但没什么排查价值 —— 日志能小一半。

### 二、`sendfile`

```nginx
server {
    sendfile on;
    tcp_nopush on;
}
```

`sendfile` 让 Nginx 用内核的零拷贝（不经过用户空间）。

### 三、`open_file_cache`

```nginx
open_file_cache max=1000 inactive=20s;
open_file_cache_valid 30s;
open_file_cache_min_uses 2;
open_file_cache_errors on;
```

缓存「文件描述符」—— 少掉 `open()` 系统调用。

### 四、预压缩

```bash
gzip -k -9 dist/*.js dist/*.css
```

生成 `index-a1b2c3.js.gz`。Nginx 直接发预压好的：

```nginx
location /assets/ {
    gzip_static on;
    alias /var/www/商店/前端/dist/assets/;
}
```

**省掉每次请求的压缩开销** —— 静态文件压缩一次就够了。

## 六、MIME 类型

```nginx
include /etc/nginx/mime.types;

# 补充（有些系统缺）
types {
    application/manifest+json  webmanifest;
    font/woff2                 woff2;
    image/avif                 avif;
}
```

**缺 MIME 的后果**：

- `.js` 被当成 `text/plain` → 浏览器拒绝执行（`X-Content-Type-Options: nosniff` 时）
- `.woff2` 类型不对 → 字体不加载

## 七、一个完整的配置

```nginx
server {
    listen 443 ssl;
    http2 on;
    server_name 商店.example.com;

    ssl_certificate     /etc/ssl/商店/fullchain.pem;
    ssl_certificate_key /etc/ssl/商店/privkey.pem;

    sendfile on;
    tcp_nopush on;
    tcp_nodelay on;

    open_file_cache max=1000 inactive=20s;
    open_file_cache_valid 30s;

    gzip on;
    gzip_types text/plain text/css application/javascript application/json image/svg+xml;
    gzip_min_length 1024;
    gzip_comp_level 6;
    gzip_vary on;

    # 带 hash 的构建产物
    location /assets/ {
        alias /var/www/商店/前端/dist/assets/;
        expires 1y;
        add_header Cache-Control "public, immutable";
        gzip_static on;
        access_log off;
    }

    # 其它静态文件
    location /静态/ {
        alias /var/www/商店/静态收集/;
        expires 30d;
        add_header Cache-Control "public";
        access_log off;
    }

    # 上传的文件
    location /上传/ {
        alias /var/www/商店/上传/;
        expires 7d;
        access_log off;

        # 不解析脚本
        location ~ \.(php|py|sh|cgi)$ {
            deny all;
        }
    }

    # HTML 不缓存
    location ~* \.html$ {
        add_header Cache-Control "no-cache";
    }

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

## 八、几个坑

### 一、`alias` 末尾的斜杠

```nginx
location /静态/ {
    alias /var/www/静态;       # 少了斜杠
}
```

`/静态/a.css` → `/var/www/静态a.css` —— 404。

**`location` 和 `alias` 的斜杠要一致。**

### 二、Gzip 对已压缩格式没意义

```nginx
gzip_types image/jpeg image/png application/zip;
```

JPEG / PNG 本身已压缩，再 gzip 可能更大，而且浪费 CPU。

**不要压**：`image/jpeg`、`image/png`、`image/webp`、`application/zip`、`application/gzip`、`video/*`。

### 三、`expires` 和 `Cache-Control` 同时写

```nginx
expires 30d;
add_header Cache-Control "public";
```

`expires` 会自动生成 `Cache-Control: max-age=2592000`。再加一条 `add_header` 会有**两个** `Cache-Control` —— 浏览器行为不确定。

**用 `expires` 就别再加 `Cache-Control`**，除非要加 `immutable`：

```nginx
expires 1y;
add_header Cache-Control "public, immutable";
```

这种「覆盖」是有效的（Nginx 用 `add_header` 时会替换掉 `expires` 生成的）。

### 四、`if-modified-since` 和 `expires`

`expires` 是「强缓存」（不与服务器通信）；`ETag` / `Last-Modified` 是「协商缓存」（会发请求）。

两者可以共存：过期之后发请求，服务器返回 304。

## 九、验证

```bash
# 看 gzip 是否生效
curl -I -H "Accept-Encoding: gzip" https://商店.example.com/assets/index.js
# Content-Encoding: gzip

# 看缓存头
curl -I https://商店.example.com/assets/index.js
# Cache-Control: public, max-age=31536000, immutable

# 对比大小
curl -o /dev/null -s -w "%{size_download}\n" -H "Accept-Encoding: gzip" https://商店.example.com/assets/index.js
```

## 十、一个反思

最早我的配置是「`gzip on;` 一行」。

后来用 DevTools 看 Network，发现 JSON 响应没压、CSS 也没压 —— 因为 `gzip_types` 默认只有 `text/html`。

补上类型之后，接口响应从 180KB 变 26KB。

**Nginx 的默认值往往「安全但不最优」，要一项项核对。**
""",
    标签=["Nginx", "静态文件", "Gzip"],
)

加(
    "Nginx 的日志分析：用 GoAccess 看流量",
    "nginx",
    "2025-07-22",
    r"""
访问日志两千行，用 `awk` 数一数能看出大概，但不够。

## 一、GoAccess

```bash
sudo apt install goaccess
```

生成 HTML 报告：

```bash
goaccess /var/log/nginx/access.log \
    --log-format=COMBINED \
    --output=报告.html \
    --html-title="商店访问统计"
```

打开 `报告.html` 能看到：

- 总请求数、独立访客、流量
- 按小时/日的趋势
- 访问最多的 URL
- 404 / 500 的列表
- 来源（Referer）
- 浏览器 / 操作系统
- 访问最多的 IP
- 地理位置（需要 GeoIP 库）

实时看：

```bash
goaccess /var/log/nginx/access.log --log-format=COMBINED
```

终端里出交互界面。

## 二、自定义日志格式

Nginx 配了自定义格式时，GoAccess 也要对应：

```nginx
log_format 详细 '$remote_addr - $remote_user [$time_local] '
                 '"$request" $status $body_bytes_sent '
                 '"$http_referer" "$http_user_agent" '
                 'rt=$request_time urt=$upstream_response_time';
```

```bash
goaccess /var/log/nginx/access.log \
    --log-format='%h - %^ [%d:%t %^] "%r" %s %b "%R" "%u" rt=%T urt=%^' \
    --date-format='%d/%b/%Y' \
    --time-format='%H:%M:%S' \
    --output=报告.html
```

`%^` 是「跳过这个字段」。

## 三、不加任何工具也能看

```bash
# 请求最多的 20 个路径
awk '{print $7}' access.log | sort | uniq -c | sort -rn | head -20

# 5xx 最多的路径
awk '$9 >= 500 {print $7}' access.log | sort | uniq -c | sort -rn | head

# 状态码分布
awk '{print $9}' access.log | sort | uniq -c | sort -rn

# 请求最多的 IP
awk '{print $1}' access.log | sort | uniq -c | sort -rn | head -10

# 每小时请求量
awk '{print substr($4, 2, 14)}' access.log | sort | uniq -c

# 平均响应大小
awk '{和 += $10; 数++} END {printf "%.1f KB\n", 和 / 数 / 1024}' access.log

# 慢请求（rt 字段）
grep -oP 'rt=\K[0-9.]+' access.log | sort -rn | head -10

# 只看 POST
awk '$6 == "\"POST"' access.log | wc -l
```

## 四、一个实际的分析

「用户反映慢」：

```bash
# 1. 有多少 5xx
grep -c ' 5[0-9][0-9] ' access.log

# 2. 哪些路径
grep ' 5[0-9][0-9] ' access.log | awk '{print $7}' | sort | uniq -c | sort -rn
```

```
   42 /接口/订单/
    8 /接口/商品/
```

```bash
# 3. 那个接口的耗时分布
grep ' /接口/订单/ ' access.log | grep -oP 'rt=\K[0-9.]+' | sort -n
```

```
0.021
0.035
0.042
...
5.821
8.234
```

少数请求 5-8 秒，多数 40ms —— 找出那些慢的。

## 五、`$request_time` 和 `$upstream_response_time` 的对比

```bash
# 总耗时大的
awk -F'rt=| urt=' '{if ($2 > 2) print $2, $3, $1}' access.log | head

# 总耗时大但后端不慢 → 慢在 Nginx 或网络
# 后端耗时大 → 慢在应用
```

```nginx
log_format 详细 '... rt=$request_time urt=$upstream_response_time';
```

`urt` 可能是 `-`（没走后端，比如静态文件）。

## 六、按小时看流量

```bash
awk '{print substr($4, 2, 14)}' access.log | sort | uniq -c | sort -k2
```

```
   120 [15/Jul/2025:09
   890 [15/Jul/2025:10
  1230 [15/Jul/2025:11
   430 [15/Jul/2025:12
```

## 七、找爬虫

```bash
# 请求最多的 IP 里，UA 是什么
for ip in $(awk '{print $1}' access.log | sort | uniq -c | sort -rn | head -5 | awk '{print $2}'); do
    echo "=== $ip ==="
    grep "^$ip " access.log | tail -1 | grep -oP '"[^"]*"$'
done
```

或者：

```bash
# 按 UA 统计
awk -F'"' '{print $6}' access.log | sort | uniq -c | sort -rn | head -10
```

看到 `curl`、`python-requests`、`bot` 就是脚本。

## 八、封掉恶意 IP

```bash
# 找「请求多、状态码是 404/403」的
awk '$9 == 404 {print $1}' access.log | sort | uniq -c | sort -rn | head -20
```

```nginx
# 手动封
deny 45.12.34.56;
```

或者用 `fail2ban` 自动封。

## 九、几个坑

### 一、日志太大 awk 很慢

```bash
awk '...' access.log      # 10GB 的文件
```

先按时间段切：

```bash
# 只看今天 10 点
grep ':15/Jul/2025:10:' access.log | awk '...'
```

### 二、`$7` 不总是路径

如果 URL 里有空格（虽然不合法），`$7` 会错位。

用 `awk -F'"' '{print $2}'` 取完整的 request line 更稳。

### 三、`$request_time` 精度

Nginx 的默认精度是毫秒（`0.042`）。但它只统计「从收到请求到发完响应」，不含客户端接收时间。

### 四、日志轮转后的分析

```bash
# 看最近 7 天的合并分析
zcat /var/log/nginx/access.log.*.gz | goaccess - --log-format=COMBINED
```

## 十、一个反思

日志里有很多信息，但**不加工就是一堆文本**。

最早我只在出问题时 `grep` 一下 —— 不知道「平时有多少 404」「流量高峰在哪」「多少是爬虫」。

用 GoAccess 出了第一份报告之后才发现：

- 40% 的请求是 404（有人在扫路径）
- 某个图片被外部网站盗链，占了 30% 流量
- 晚上 9 点流量是白天的三倍

**这些从「一行行日志」里看不出来，从「统计报表」里一眼就能看到。**
""",
    标签=["Nginx", "日志", "分析"],
)

输出 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_清单_35.json")
with open(输出, "w", encoding="utf-8") as f:
    json.dump(清单, f, ensure_ascii=False, indent=2)

print(f"生成 {输出}  共 {len(清单)} 篇")
总 = 0
for 项 in 清单:
    字 = len(re.sub(r"\s", "", 项["正文"]))
    总 += 字
    print(f"  {项['日期']}  {项['分类']:12} {字:5}字  {项['标题']}")
print(f"\n共 {总} 字")
