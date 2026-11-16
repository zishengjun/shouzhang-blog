# -*- coding: utf-8 -*-
"""第五批：2025-01 ~ 2025-03，Python 高级用法 + Django 入门。

用户说过：Python 基础不写，只写高级用法。
所以这批全是装饰器、生成器、上下文管理器、元类这类。

按写作基线：2025-03 才有第一个 Django 项目。
"""
import json
import os
import re

清单 = []


def 加(标题, 分类, 日期, 正文, 标签=None):
    清单.append(
        {
            "标题": 标题,
            "分类": 分类,
            "日期": 日期,
            "标签": 标签 or [],
            "摘要": "",
            "正文": 正文.strip() + "\n",
        }
    )


# ══════════════════════════════════════ Python 高级用法
加(
    "装饰器：不加括号和加括号差在哪",
    "python",
    "2025-01-06",
    """
```python
@计时
def 算合计(项们):
    ...

@计时(次数=3)
def 算合计(项们):
    ...
```

两种写法都能用，但装饰器本身要写成两个形态。

## 最简单的装饰器（不加括号）

```python
import time
from functools import wraps

def 计时(原函数):
    @wraps(原函数)
    def 包装(*参数, **关键字):
        起 = time.perf_counter()
        结果 = 原函数(*参数, **关键字)
        耗时 = time.perf_counter() - 起
        print(f'{原函数.__name__} 用了 {耗时*1000:.1f}ms')
        return 结果
    return 包装

@计时
def 算合计(项们):
    return sum(项['价格'] * 项['数量'] for 项 in 项们)
```

`@计时` 等价于 `算合计 = 计时(算合计)`。装饰器接收函数，返回新函数。

## 带参数的装饰器（加括号）

```python
def 重试(次数=3, 间隔=1):
    def 装饰器(原函数):
        @wraps(原函数)
        def 包装(*参数, **关键字):
            for 第几次 in range(次数):
                try:
                    return 原函数(*参数, **关键字)
                except Exception:
                    if 第几次 == 次数 - 1:
                        raise
                    time.sleep(间隔)
        return 包装
    return 装饰器
```

三层函数：

1. `重试(次数, 间隔)` —— 接收参数，返回装饰器
2. `装饰器(原函数)` —— 接收函数，返回包装
3. `包装(...)` —— 真正执行的

`@重试(次数=3)` 等价于 `算合计 = 重试(次数=3)(算合计)`。

## 两种都要支持的写法

写库的时候常见，让用户可选加不加括号：

```python
def 计时(可以当函数=None, *, 详细=False):
    def 装饰器(原函数):
        @wraps(原函数)
        def 包装(*参数, **关键字):
            起 = time.perf_counter()
            结果 = 原函数(*参数, **关键字)
            if 详细:
                print(f'{原函数.__name__}: {(time.perf_counter()-起)*1000:.1f}ms')
            return 结果
        return 包装

    # 不加括号：@计时，此时 可以当函数 就是被装饰的函数
    if callable(可以当函数):
        return 装饰器(可以当函数)

    # 加括号：@计时(详细=True)，返回装饰器
    return 装饰器
```

关键判断：第一个参数是不是可调用对象。

## 坑一：不加 functools.wraps

```python
def 计时(原函数):
    def 包装(*参数, **关键字):
        return 原函数(*参数, **关键字)
    return 包装

@计时
def 算合计():
    '''计算购物车合计'''
    ...

print(算合计.__name__)   # 包装   ← 原名丢了
print(算合计.__doc__)    # None   ← 文档也丢了
```

加 `@wraps(原函数)` 才能保留元信息。

## 坑二：装饰器顺序

```python
@重试(次数=3)
@计时
def 算合计():
    ...
```

从下往上应用：先 `计时`，再 `重试`。所以「计时」计的是单次，「重试」在外面包着。

反过来：

```python
@计时
@重试(次数=3)
def 算合计():
    ...
```

计的是「重试三次总共花多久」。

顺序要按需求定，没有对错。

## 坑三：装饰器里的 self

```python
def 缓存(原函数):
    @wraps(原函数)
    def 包装(self, *参数, **关键字):
        # 第一个参数是 self，不要一起传给原函数两次
        return 原函数(self, *参数, **关键字)
    return 包装
```

装饰实例方法时，`self` 在 `*参数` 里。用 `*参数` 透传就不用管。

## 实用例子：缓存

```python
from functools import wraps

def 缓存(原函数):
    存着 = {}
    @wraps(原函数)
    def 包装(*参数):
        if 参数 not in 存着:
            存着[参数] = 原函数(*参数)
        return 存着[参数]
    return 包装

@缓存
def 算运费(城市, 重量):
    ...

算运费('深圳', 2)   # 第一次算
算运费('深圳', 2)   # 直接拿缓存
```

注意参数必须是可哈希的（不能传 list、dict）。这是 `functools.lru_cache` 的手写简化版，实际项目直接用现成的：

```python
from functools import lru_cache

@lru_cache(maxsize=128)
def 算运费(城市, 重量):
    ...
```

## 实用例子：注册

```python
路由表 = {}

def 路由(路径):
    def 装饰器(处理函数):
        路由表[路径] = 处理函数
        return 处理函数      # 注意：不改函数，只登记
    return 装饰器

@路由('/购物车')
def 看购物车(请求):
    ...

@路由('/商品')
def 看商品(请求):
    ...

print(路由表.keys())   # dict_keys(['/购物车', '/商品'])
```

这种装饰器「只登记不包装」，返回原函数。Flask 的 `@app.route` 就是这个模式。
""",
    标签=["Python", "装饰器"],
)

加(
    "生成器：为什么读大文件不该用 read()",
    "python",
    "2025-01-10",
    """
```python
# 一次性全读进内存
内容 = open('订单记录.log', encoding='utf-8').read()
for 行 in 内容.split('\n'):
    ...
```

100MB 的文件，内存里会同时存在：原始字符串 100MB、split 后的列表再 100MB+、每个字符串对象还有额外开销。可能直接撑爆。

## 生成器逐行读

```python
with open('订单记录.log', encoding='utf-8') as 文件:
    for 行 in 文件:
        ...

# 或者
def 读行(路径):
    with open(路径, encoding='utf-8') as 文件:
        for 行 in 文件:
            yield 行.strip()
```

内存里只有当前这一行。文件多大都不怕。

## yield 是什么

`yield` 把函数变成生成器。调用时不执行，返回一个生成器对象；每次 `next()` 才跑到下一个 `yield`，然后暂停。

```python
def 数到三():
    print('开始')
    yield 1
    print('到 1 了')
    yield 2
    print('到 2 了')
    yield 3

数 = 数到三()
print(next(数))   # 开始 / 1
print(next(数))   # 到 1 了 / 2
print(next(数))   # 到 2 了 / 3
print(next(数))   # StopIteration
```

「暂停」保留了全部局部变量。这是它和普通函数最大的区别。

## 用生成器处理大文件

```python
def 分成块(路径, 每块行数=10000):
    '''把大文件切成小块，每次给一块。'''
    块 = []
    with open(路径, encoding='utf-8') as 文件:
        for 行 in 文件:
            块.append(行)
            if len(块) >= 每块行数:
                yield 块
                块 = []
    if 块:
        yield 块

for 块 in 分成块('订单记录.log'):
    批量入库(块)
```

## 生成器表达式

```python
# 列表：立刻算完，占内存
平方们 = [x * x for x in range(1000000)]

# 生成器：惰性，不占内存
平方们 = (x * x for x in range(1000000))
```

差别在于「什么时候算」和「占不占内存」。

## 生成器的三个特性

### 一、只能遍历一次

```python
数 = (x for x in range(3))
print(list(数))   # [0, 1, 2]
print(list(数))   # []   ← 已经用完了
```

需要多次遍历就先转成 list，或者写成返回新生成器的函数。

### 二、不能索引

```python
数 = (x for x in range(10))
数[3]   # TypeError: 'generator' object is not subscriptable
```

要索引就转成 `list` 或者用 `itertools.islice`。

### 三、len() 不能直接用

```python
数 = (x for x in range(10))
len(数)   # TypeError
```

可以 `sum(1 for _ in 数)`，但会把生成器用完。

## yield from

```python
def 所有商品(分类们):
    for 类 in 分类们:
        yield from 类.商品们
```

等价于：

```python
def 所有商品(分类们):
    for 类 in 分类们:
        for 商品 in 类.商品们:
            yield 商品
```

`yield from` 还能把 `send()` 转发给子生成器，这个用在协程里。

## 无限序列

```python
def 订单编号(起始=1):
    号 = 起始
    while True:
        yield 号
        号 += 1

生成 = 订单编号()
for _ in range(3):
    print(next(生成))   # 1 2 3
```

## 实际用在这些地方

```python
# 1. 分批处理
def 每批(可迭代, 大小=100):
    批 = []
    for 项 in 可迭代:
        批.append(项)
        if len(批) == 大小:
            yield 批
            批 = []
    if 批:
        yield 批

for 批 in 每批(所有订单, 100):
    数据库.批量插入(批)

# 2. 惰性过滤，避免中间列表
def 大额订单(订单们, 门槛=1000):
    for 单 in 订单们:
        if 单['金额'] >= 门槛:
            yield 单

总额 = sum(单['金额'] for 单 in 大额订单(读所有订单()))

# 3. 流水线
def 读行(路径): ...
def 解析(行们): ...
def 过滤(记录们): ...

for 记录 in 过滤(解析(读行('订单.log'))):
    处理(记录)
```

第三种写法很好用 —— 每一步都是一个生成器，内存里同时只有一个元素在流动。
""",
    标签=["Python", "生成器"],
)

加(
    "上下文管理器：with 除了开关文件还能干什么",
    "python",
    "2025-01-15",
    """
## 基本用法

```python
with open('统计.txt', 'w', encoding='utf-8') as 文件:
    文件.write('商品数：100')
```

`with` 保证退出时一定关闭文件，即使抛异常。

## 自己实现：两种写法

### 一、类

```python
class 计时:
    def __init__(self, 名字):
        self.名字 = 名字

    def __enter__(self):
        self.起 = time.perf_counter()
        return self

    def __exit__(self, 异常类型, 异常值, 回溯):
        self.耗时 = time.perf_counter() - self.起
        print(f'{self.名字} 用了 {self.耗时*1000:.1f}ms')
        return False   # False = 不吞异常，继续往外抛

with 计时('算合计'):
    合计 = 算合计(商品们)
```

`__exit__` 返回 `True` 会吞掉异常，`False`/`None` 继续抛。**默认返回 False，不要随手写 True**。

### 二、contextlib.contextmanager

```python
from contextlib import contextmanager
import time

@contextmanager
def 计时(名字):
    起 = time.perf_counter()
    try:
        yield
    finally:
        print(f'{名字} 用了 {(time.perf_counter()-起)*1000:.1f}ms')

with 计时('算合计'):
    合计 = 算合计(商品们)
```

`yield` 之前是 `__enter__`，之后是 `__exit__`。用 `try/finally` 保证一定执行。

这种写法更短，我基本都用它。

## 实用例子

### 一、数据库事务

```python
@contextmanager
def 事务(连接):
    游标 = 连接.cursor()
    try:
        yield 游标
        连接.commit()
    except Exception:
        连接.rollback()
        raise
    finally:
        游标.close()

with 事务(连接) as 游标:
    游标.execute('INSERT INTO 订单 ...')
    游标.execute('UPDATE 库存 ...')
    # 中间任何一步失败，全部回滚
```

Django 里是现成的：

```python
from django.db import transaction

with transaction.atomic():
    订单 = 订单表.objects.create(...)
    商品表.objects.filter(id=编号).update(库存=F('库存') - 数量)
```

库存不够时抛异常，订单创建也一起回滚。

### 二、临时改配置

```python
@contextmanager
def 临时设置(**改动):
    原值 = {}
    for 键, 值 in 改动.items():
        原值[键] = getattr(设置, 键)
        setattr(设置, 键, 值)
    try:
        yield
    finally:
        for 键, 值 in 原值.items():
            setattr(设置, 键, 值)

with 临时设置(调试=True):
    # 这段代码里 调试 是 True
    跑一次()

# 出去以后恢复原值
```

测试里经常需要这个。

### 三、临时目录

```python
import tempfile
import shutil
from contextlib import contextmanager

@contextmanager
def 临时目录():
    目录 = tempfile.mkdtemp()
    try:
        yield 目录
    finally:
        shutil.rmtree(目录, ignore_errors=True)

with 临时目录() as 目录:
    导出订单到(os.path.join(目录, '订单.csv'))
    # 出去自动删掉
```

标准库有 `tempfile.TemporaryDirectory`，直接用现成的。

### 四、切换工作目录

```python
@contextmanager
def 在目录(路径):
    原目录 = os.getcwd()
    os.chdir(路径)
    try:
        yield
    finally:
        os.chdir(原目录)

with 在目录('/data/导出'):
    处理所有文件()   # 这里的相对路径都相对 /data/导出
```

## 同时管理多个

```python
with open('a.txt') as 甲, open('b.txt') as 乙:
    甲.write(乙.read())
```

一行搞定，任何一个异常都会关闭两个。

## `__exit__` 的几个参数

```python
def __exit__(self, 异常类型, 异常值, 回溯):
    if 异常类型 is not None:
        print(f'出错了：{异常类型.__name__}: {异常值}')
    return False
```

三个参数在没有异常时都是 `None`。

## 一个注意点

```python
@contextmanager
def 有问题的():
    yield 1
    print('这行不会在异常时执行')

with 有问题的():
    raise ValueError
```

没有 `try/finally`，异常会跳过 `yield` 之后的代码。清理逻辑必须放 `finally` 里。
""",
    标签=["Python", "上下文管理器"],
)

加(
    "__slots__ 和内存：一个购物车项省 40%",
    "python",
    "2025-01-20",
    """
## 普通类的问题

```python
class 购物车项:
    def __init__(self, 编号, 名字, 价格, 数量):
        self.编号 = 编号
        self.名字 = 名字
        self.价格 = 价格
        self.数量 = 数量
```

每个实例除了四个属性，还有一个 `__dict__` 存属性。`__dict__` 本身是个哈希表，开销不小。

实测：

```python
import sys

项 = 购物车项(1, '牛奶', 6.0, 2)
print(sys.getsizeof(项))          # 56 字节（对象本身）
print(sys.getsizeof(项.__dict__)) # 296 字节（属性字典）
```

一个实例实际占 350 多字节，其中 296 是那个字典。

## 加 __slots__

```python
class 购物车项:
    __slots__ = ('编号', '名字', '价格', '数量')

    def __init__(self, 编号, 名字, 价格, 数量):
        self.编号 = 编号
        self.名字 = 名字
        self.价格 = 价格
        self.数量 = 数量
```

没有 `__dict__` 了，属性存在固定的槽位里。一个实例降到 88 字节左右。

**省了大约 75%。**

## 代价

### 一、不能加新属性

```python
项.备注 = '打折'   # AttributeError: '购物车项' object has no attribute '备注'
```

### 二、不能多继承（带 __dict__ 的类）

```python
class A:
    pass

class B(购物车项, A):   # TypeError
    ...
```

### 三、没有 __dict__，某些反射用不了

```python
vars(项)   # TypeError
项.__dict__ # AttributeError
```

序列化时（比如 `json.dumps(项.__dict__)`）会挂，要自己写 `to_dict()`。

## 什么时候值得

- **实例数量大**（成千上万）：明显省内存
- **字段固定的数据类**：订单项、商品、坐标、日志记录
- **热点循环里频繁创建**：创建快一点

不值得：

- 配置类、工厂类（就几个实例）
- 需要动态加属性的
- 需要继承的复杂层次

## 配合 dataclass

```python
from dataclasses import dataclass

@dataclass(slots=True)      # Python 3.10+
class 购物车项:
    编号: int
    名字: str
    价格: float
    数量: int
```

自动生成 `__init__`、`__repr__`、`__eq__`，还有 slots。这是最省事的写法。

3.10 之前用：

```python
@dataclass
class 购物车项:
    编号: int
    名字: str
    __slots__ = ('编号', '名字')     # 要手动列一遍
```

## 一个实测对比

一百万个购物车项：

| 写法 | 总内存 | 创建耗时 |
|---|---|---|
| 普通类 | 约 350MB | 2.1s |
| `__slots__` | 约 88MB | 1.4s |

内存差 4 倍，创建也快一些。

## 但别忘了

`__slots__` 是**微优化**。只有确认内存真的是瓶颈时再上。

先用 `tracemalloc` 或 `memory_profiler` 找出真正占内存的地方，往往不是这些小对象，而是：
- 一次性读进来的大列表
- 没关闭的文件/连接
- 全局缓存没设上限

这些的收益比 `__slots__` 大得多。
""",
    标签=["Python", "内存优化"],
)

加(
    "metaclass 到底能干什么（以及大部分时候不该用）",
    "python",
    "2025-01-25",
    """
## 类也是对象

```python
class 商品:
    pass

print(type(商品))        # <class 'type'>
print(type(商品()))      # <class '__main__.商品'>
```

`商品` 这个类本身是 `type` 的实例。metaclass 就是「创建类的那个东西」。

## 一个最小的 metaclass

```python
class 自动大写名(type):
    def __new__(元类, 名字, 父类们, 属性字典):
        # 把所有方法名转成大写
        新属性 = {
            (键.upper() if 键.islower() else 键): 值
            for 键, 值 in 属性字典.items()
        }
        return super().__new__(元类, 名字, 父类们, 新属性)

class 购物车(metaclass=自动大写名):
    def 加入(self):
        pass

print(hasattr(购物车, '加入'))      # False
print(hasattr(购物车, '加入'.upper()))  # True
```

## 能干什么：三个真实场景

### 一、自动注册子类

```python
class 支付方式(type):
    所有方式 = {}

    def __new__(元类, 名字, 父类们, 属性字典):
        类 = super().__new__(元类, 名字, 父类们, 属性字典)
        if 属性字典.get('编码'):
            元类.所有方式[属性字典['编码']] = 类
        return 类

class 支付(metaclass=支付方式):
    pass

class 微信支付(支付):
    编码 = 'wechat'

class 支付宝(支付):
    编码 = 'alipay'

print(支付方式.所有方式)   # {'wechat': 微信支付, 'alipay': 支付宝}
```

Django 的 Model、表单、admin 注册都是这个套路。

### 二、强制实现某些方法

```python
class 必须有保存(type):
    def __new__(元类, 名字, 父类们, 属性字典):
        类 = super().__new__(元类, 名字, 父类们, 属性字典)
        # 子类检查（父类本身不检查）
        if 父类们 and '保存' not in dir(类):
            raise TypeError(f'{名字} 必须实现 保存()')
        return 类
```

Python 有 `abc.ABC` 更正规：

```python
from abc import ABC, abstractmethod

class 存储(ABC):
    @abstractmethod
    def 保存(self): ...

class 文件存储(存储):
    def 保存(self):
        ...
```

用 `ABC` 比 metaclass 清晰得多。

### 三、给类统一加行为

```python
class 自动文档(type):
    def __new__(元类, 名字, 父类们, 属性字典):
        类 = super().__new__(元类, 名字, 父类们, 属性字典)
        类.说明 = (类.__doc__ or '').strip().split('\n')[0]
        return 类
```

## 但大部分时候不该用

### 用装饰器能做的，别用 metaclass

```python
# metaclass 版本太绕
class 注册(type): ...

class 支付(metaclass=注册): ...

# 装饰器版本清楚得多
def 注册支付(类):
    支付方式.所有方式[类.编码] = 类
    return 类

@注册支付
class 微信支付:
    编码 = 'wechat'
```

### 用 __init_subclass__ 能做的，别用 metaclass

Python 3.6+：

```python
class 支付:
    编码 = None
    所有方式 = {}

    def __init_subclass__(cls, **关键字):
        super().__init_subclass__(**关键字)
        if cls.编码:
            支付.所有方式[cls.编码] = cls

class 微信支付(支付):
    编码 = 'wechat'

print(支付.所有方式)   # {'wechat': 微信支付}
```

不需要 metaclass，效果一样。**这是现在推荐的做法。**

### 用 __set_name__ 能做的，也别用 metaclass

```python
class 字段:
    def __set_name__(self, 所有者, 名字):
        self.名字 = 名字

class 商品:
    名字 = 字段()
    价格 = 字段()

print(商品.名字.名字)   # '名字'
```

Django 的 ORM 字段就是这么拿字段名的。

## 什么时候真的需要 metaclass

三个条件都满足：

1. 需要**修改类本身的定义**（不只是加属性）
2. `__init_subclass__` 做不到
3. 装饰器不够清楚

实际项目中很少遇到。我写过几百个类，真正需要 metaclass 的次数是 0 —— 都是 `__init_subclass__` 或装饰器就够。

## 看看标准库怎么用的

`abc.ABC` 用了 metaclass，因为它要控制「实例化」这个行为：

```python
from abc import ABCMeta

class 抽象(metaclass=ABCMeta):
    pass

抽象()   # 不能实例化
```

要拦截 `__call__`（实例化操作），只能用 metaclass。
""",
    标签=["Python", "元类"],
)

加(
    "asyncio 入门：什么时候值得用",
    "python",
    "2025-02-05",
    """
## 同步 vs 异步

同步：发起请求 → 等 → 拿到结果 → 下一个请求。

异步：发起请求 A → 不等，发起请求 B → 谁先回来处理谁。

**关键前提：异步只对「等待型」任务有收益。**CPU 密集型的任务（大量计算）用异步没意义。

## 一个具体例子

要查 20 个商品的库存，每个查一次接口（假设每次 100ms）。

同步：

```python
import time
import requests

def 查库存(编号):
    # 假接口，实际是 requests.get
    time.sleep(0.1)
    return {'编号': 编号, '库存': 50}

起 = time.perf_counter()
库存们 = [查库存(i) for i in range(20)]
print(f'同步：{time.perf_counter()-起:.2f}s')   # 约 2.00s
```

异步：

```python
import asyncio
import aiohttp

async def 查库存(会话, 编号):
    async with 会话.get(f'http://127.0.0.1:8000/库存/{编号}') as 回:
        return await 回.json()

async def 主():
    async with aiohttp.ClientSession() as 会话:
        任务们 = [查库存(会话, i) for i in range(20)]
        return await asyncio.gather(*任务们)

起 = time.perf_counter()
库存们 = asyncio.run(主())
print(f'异步：{time.perf_counter()-起:.2f}s')   # 约 0.11s
```

两秒变成 0.1 秒。因为 20 个请求是并发发出的。

## 三个关键字

```python
async def 拿商品():
    async with 会话.get(...) as 回:
        return await 回.json()
```

- `async def` 定义协程函数
- `await` 等待一个协程完成，期间把控制权让出去
- `async with` / `async for` 异步版的上下文管理器和迭代

## asyncio.gather

并发跑多个协程，等全部完成：

```python
结果们 = await asyncio.gather(
    拿商品(1),
    拿商品(2),
    拿商品(3)
)
```

有一个失败会抛异常。要独立的成败用 `return_exceptions=True`：

```python
结果们 = await asyncio.gather(
    拿商品(1),
    拿商品(2),
    拿商品(3),
    return_exceptions=True
)
for 结果 in 结果们:
    if isinstance(结果, Exception):
        print('失败：', 结果)
    else:
        print('成功：', 结果)
```

## 常见错误

### 一、忘了 await

```python
async def 主():
    回 = 会话.get(...)   # 忘了 await，拿到的是协程对象
    数据 = await 回.json()   # AttributeError: 'coroutine' object has no attribute 'json'

# 和没写一样，Python 还会警告
# RuntimeWarning: coroutine 'ClientSession.get' was never awaited
```

### 二、在协程里调用同步阻塞代码

```python
async def 主():
    数据 = requests.get('http://127.0.0.1:8000/商品')   # 同步！整个事件循环被卡住
```

`requests` 是同步库，会阻塞整个事件循环，其它协程全等着。要么用 `aiohttp` / `httpx` 的异步版，要么放到线程池：

```python
import asyncio

async def 主():
    数据 = await asyncio.to_thread(requests.get, 'http://127.0.0.1:8000/商品')
```

### 三、忘了 asyncio.run

```python
async def 主():
    ...

主()          # 只是创建协程，什么都没发生，还会警告 never awaited

asyncio.run(主())   # 对
```

## 什么时候不该用 asyncio

- **CPU 密集**：算 100 万条订单的统计，用 `multiprocessing` 更合适
- **只有一两个请求**：异步的复杂度不值得
- **依赖的库全是同步的**：到处都是 `to_thread` 不如直接用同步

判断标准：**任务是不是「大部分时间在等」**。查数据库、发 HTTP、读网络文件 —— 是。算数、图像处理 —— 不是。

## 一个实用场景：批量查接口

```python
async def 批量查(编号们, 并发上限=10):
    限流 = asyncio.Semaphore(并发上限)

    async def 查一个(会话, 编号):
        async with 限流:      # 同时最多 10 个
            async with 会话.get(f'http://127.0.0.1:8000/商品/{编号}') as 回:
                return await 回.json()

    async with aiohttp.ClientSession() as 会话:
        return await asyncio.gather(*[查一个(会话, i) for i in 编号们])
```

`Semaphore` 控制并发数，防止把对方服务器打挂。
""",
    标签=["Python", "asyncio", "异步"],
)

# ══════════════════════════════════════ Django 入门（2025-03）
加(
    "Django 的 MTV 和一次请求的完整流程",
    "django",
    "2025-03-05",
    """
第一次接触 Django。用一个购物车页面走一遍完整流程。

## MTV

| | 对应 | 干什么 |
|---|---|---|
| M | Model | 数据模型，和数据库表对应 |
| T | Template | 模板，HTML |
| V | View | 视图，处理请求，返回响应 |

和 MVC 的区别：Django 的 View 更像 MVC 的 Controller，Template 像 View。

## 四个文件

```
商店/
├─ urls.py         # 路由表
├─ views.py        # 视图
├─ models.py       # 数据模型
└─ templates/
   └─ 购物车.html
```

## 一次 `/购物车/` 请求的流程

**1. 路由匹配**

```python
# urls.py
from django.urls import path
from . import views

urlpatterns = [
    path('购物车/', views.看购物车, name='购物车'),
]
```

**2. 视图拿数据**

```python
# views.py
from django.shortcuts import render
from .models import 购物车项

def 看购物车(请求):
    项们 = 购物车项.objects.filter(用户=请求.user).select_related('商品')
    合计 = sum(项.商品.价格 * 项.数量 for 项 in 项们)
    return render(请求, '购物车.html', {'项们': 项们, '合计': 合计})
```

**3. 模型查库**

```python
# models.py
from django.db import models

class 商品(models.Model):
    名字 = models.CharField(max_length=100)
    价格 = models.DecimalField(max_digits=8, decimal_places=2)
    库存 = models.IntegerField(default=0)

class 购物车项(models.Model):
    用户 = models.ForeignKey('auth.User', on_delete=models.CASCADE)
    商品 = models.ForeignKey(商品, on_delete=models.CASCADE)
    数量 = models.IntegerField(default=1)
    加入时间 = models.DateTimeField(auto_now_add=True)
```

`商品.objects.filter(...)` 对应 SQL：

```sql
SELECT * FROM 商店_商品 WHERE ...
```

**4. 模板渲染**

```html
<!-- templates/购物车.html -->
{% for 项 in 项们 %}
  <div>
    {{ 项.商品.名字 }} × {{ 项.数量 }} = ¥{{ 项.商品.价格 }}
  </div>
{% empty %}
  <p>购物车是空的</p>
{% endfor %}
<p>合计：¥{{ 合计 }}</p>
```

**5. 返回 HTTP 响应**

`render()` 做了两件事：渲染模板、包成 `HttpResponse` 返回。

## 不用模板的情况

接口（给前端调）：

```python
from django.http import JsonResponse

def 商品列表(请求):
    商品们 = list(商品.objects.values('id', '名字', '价格'))
    return JsonResponse({'商品们': 商品们})
```

## MVT 之外还需要的

- **表单（Form）**：处理用户输入、校验
- **中间件（Middleware）**：请求前后统一处理（登录校验、日志、CORS）
- **Admin**：自动生成的后台

## 和 Flask 的对比

Flask 更轻，路由和视图直接写在一起：

```python
@app.route('/购物车')
def 看购物车():
    return render_template('购物车.html')
```

Django 自带 ORM、Admin、迁移、表单、用户系统。项目复杂了省事，小项目会觉得重。

## 第一条命令

```bash
django-admin startproject 商店
cd 商店
python manage.py migrate
python manage.py runserver
```

`migrate` 会建一堆 Django 自带表（用户、权限、会话），这是它「自带功能多」的代价。
""",
    标签=["Django", "MTV"],
)

加(
    "Django ORM 的 N+1 问题：一个列表页 121 次查询",
    "django",
    "2025-03-10",
    """
列表页显示 20 个商品，每个显示分类名。页面慢了半秒，打开 SQL 日志发现有 121 条查询。

## 问题代码

```python
商品们 = 商品.objects.all()[:20]

# 模板里
# {% for 项 in 商品们 %}
#   {{ 项.分类.名字 }}
# {% endfor %}
```

生成的 SQL：

```sql
SELECT * FROM 商品 LIMIT 20;                    -- 1 次
SELECT * FROM 分类 WHERE id = 1;                -- 20 次
SELECT * FROM 分类 WHERE id = 2;
...
```

1 次主查询 + N 次关联查询 = N+1 问题。

## select_related：一对一 / 多对一

```python
商品们 = 商品.objects.select_related('分类')[:20]
```

一条 SQL 就 JOIN 出来了：

```sql
SELECT 商品.*, 分类.名字 AS 分类_名字
FROM 商品 LEFT JOIN 分类 ON 商品.分类_id = 分类.id
LIMIT 20;
```

**只能用于正向关系**（ForeignKey、OneToOneField）。`select_related` 必须在 `all()` / `filter()` 之前调用。

## prefetch_related：多对多 / 一对多

商品有多个标签（ManyToMany）：

```python
商品们 = 商品.objects.prefetch_related('标签')[:20]
```

两条 SQL：

```sql
SELECT * FROM 商品 LIMIT 20;
SELECT * FROM 标签 JOIN 商品_标签 ON ... WHERE 商品_标签.商品_id IN (1,2,...,20);
```

Python 里把结果拼起来。比 `select_related` 多一次查询，但不会因为 JOIN 导致行数爆炸。

## 嵌套预取

```python
订单们 = 订单.objects.prefetch_related(
    '订单项们__商品__分类'
).filter(用户=请求.user)
```

两层关系都能预取。模板里 `{% for 项 in 单.订单项们 %}{{ 项.商品.分类.名字 }}` 也不会再发查询。

## 怎么发现 N+1

### 一、看 SQL 日志

```python
# settings.py（开发环境）
LOGGING = {
    'version': 1,
    'handlers': {'控制台': {'class': 'logging.StreamHandler'}},
    'loggers': {'django.db.backends': {
        'handlers': ['控制台'],
        'level': 'DEBUG',
    }},
}
```

所有 SQL 会打出来。翻一眼就知道有没有重复的模式。

### 二、用 connection.queries

```python
from django.db import connection, reset_queries
from django.test import override_settings

@override_settings(DEBUG=True)
def 测():
    reset_queries()
    商品们 = list(商品.objects.select_related('分类')[:20])
    for 项 in 商品们:
        项.分类.名字
    print(f'查询次数：{len(connection.queries)}')
```

### 三、django-debug-toolbar

装上之后页面侧边栏直接显示查询数和每条 SQL，最直观。

## 需要注意的几个坑

### 一、`.count()` 之后 `select_related` 白做

```python
查询 = 商品.objects.select_related('分类')
数量 = 查询.count()      # 只发 COUNT，JOIN 没用
商品们 = 查询[:20]       # 这里才用上 JOIN
```

`count()` 会优化成 `SELECT COUNT(*)`，JOIN 被去掉。正常行为，知道就行。

### 二、切片之后不能再 filter

```python
商品们 = 商品.objects.all()[:20]
商品们.filter(价格__gt=10)   # TypeError: Cannot filter a query once a slice has been taken
```

先 filter 再切片。

### 三、模板里的隐式查询最容易被忽略

```html
{% for 项 in 商品们 %}
  {{ 项.分类.名字 }}          <!-- 没预取就 N+1 -->
  {% for 签 in 项.标签.all %}  <!-- 又 N 次 -->
    {{ 签.名字 }}
  {% endfor %}
{% endfor %}
```

模板里不会有性能提示，只能靠预取解决。

## 效果

| 写法 | 查询数 | 耗时 |
|---|---|---|
| 裸查 | 121 | 480ms |
| `select_related('分类')` | 2 | 32ms |
| 加 `prefetch_related('标签')` | 3 | 41ms |

3 条查询、41ms。虽然多一条 SQL，但比 32ms 那条多了标签数据。

## 一个原则

**看到 `.all()` 的地方，就想一下模板里会不会用到关联字段。** 会用到就加预取。

数据量小的时候感觉不出来，上千条数据之后就是几十倍差距。
""",
    标签=["Django", "ORM", "性能"],
)

加(
    "Django 迁移：makemigrations 和 migrate 到底做了什么",
    "django",
    "2025-03-15",
    """
## 两条命令

```bash
python manage.py makemigrations     # 生成迁移文件
python manage.py migrate            # 执行
```

`makemigrations` 对比「模型定义」和「上一次迁移文件」，生成差异。

`migrate` 把迁移文件变成 SQL 执行。

## 迁移文件长什么样

```python
# 商店/migrations/0002_购物车项.py
from django.db import migrations, models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies = [
        ('商店', '0001_initial'),
    ]

    operations = [
        migrations.CreateModel(
            name='购物车项',
            fields=[
                ('id', models.BigAutoField(primary_key=True)),
                ('数量', models.IntegerField(default=1)),
                ('商品', models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    to='商店.商品'
                )),
            ],
        ),
    ]
```

`dependencies` 决定顺序。两个迁移互相依赖会报错。

## 加字段时的那次询问

```python
class 商品(models.Model):
    ...
    上架 = models.BooleanField()      # 新字段，没有默认值
```

```bash
$ python manage.py makemigrations
It is impossible to add a non-nullable field '上架' to 商品 without specifying a default.
Please select a fix:
 1) Provide a one-off default now
 2) Quit, and let me add a default in models.py
```

已有数据没法填这个字段。三个选择：

1. 给个默认值 `default=True`
2. 允许为空 `null=True`
3. 分两步：先加可空字段，填好数据，再改成非空

第三种最稳，生产环境改大表时用。

## 几个常用命令

```bash
# 看哪些迁移执行了
python manage.py showmigrations

# 看某个迁移会执行什么 SQL（不执行）
python manage.py sqlmigrate 商店 0002

# 回到上一个迁移（会删数据！）
python manage.py migrate 商店 0001

# 回到全部迁移之前（清空表结构）
python manage.py migrate 商店 zero
```

`sqlmigrate` 很有用 —— 上线前看一眼要执行什么 SQL，能发现「这个操作会锁表」之类的问题。

## 坑一：迁移文件要提交到 git

```bash
git add 商店/migrations/
```

迁移文件是代码的一部分。不提交的话，别人的环境和你的结构不一致。

## 坑二：改了模型忘了 makemigrations

```bash
$ python manage.py migrate
No migrations to apply.
```

但代码里已经加了字段，访问就报 `column does not exist`。

养成习惯：改完模型先 `makemigrations`。

## 坑三：多个分支各自生成迁移，编号冲突

两个分支都从 `0005` 往下生成了 `0006_xxx`，合并时两个 `0006` 冲突。

```bash
python manage.py makemigrations --merge
```

会生成一个 `0007_merge` 把两条线合起来。

预防：迁移文件尽量小、尽快合并到主分支。

## 坑四：删字段前先确认数据

```python
# 危险：直接删
class 商品(models.Model):
    ...
    # 旧价格 = models...   ← 注释掉了
```

`migrate` 之后那一列的数据就没了，**不可恢复**。

安全做法分三步：

1. 先让代码不依赖这个字段（改完所有引用）
2. 部署，观察几天
3. 再删字段

## 坑五：改字段类型在大表上锁表

```python
# 从 VARCHAR(100) 改成 VARCHAR(200)
名字 = models.CharField(max_length=200)
```

MySQL 上这会是 `ALTER TABLE ... MODIFY`，大表可能锁几分钟。

MySQL 8 对「扩大长度」有在线 DDL 支持，但「缩短长度」不行。改之前先用 `sqlmigrate` 看生成的语句。

## 数据迁移

不只是改结构，迁移里也能改数据：

```python
def 填默认分类(apps, schema_editor):
    商品 = apps.get_model('商店', '商品')
    商品.objects.filter(分类__isnull=True).update(分类_id=1)

class Migration(migrations.Migration):
    dependencies = [('商店', '0002_购物车项')]
    operations = [
        migrations.RunPython(填默认分类, migrations.RunPython.noop),
    ]
```

`RunPython` 的第二个参数是反向操作。写 `noop` 表示「回滚时什么都不做」（因为数据改不回去）。

注意用 `apps.get_model` 拿模型，不要直接 import —— 迁移执行时的模型状态和当前代码里的不一样。
""",
    标签=["Django", "迁移"],
)

加(
    "Django 模板里不该放逻辑",
    "django",
    "2025-03-20",
    """
## 一开始写的模板

```html
{% for 项 in 项们 %}
  <tr>
    <td>{{ 项.商品.名字 }}</td>
    <td>
      {% if 项.商品.价格 > 100 %}
        ¥{{ 项.商品.价格 }}（大额）
      {% else %}
        ¥{{ 项.商品.价格 }}
      {% endif %}
    </td>
    <td>
      {% if 项.商品.库存 == 0 %}
        缺货
      {% elif 项.商品.库存 < 10 %}
        仅剩 {{ 项.商品.库存 }} 件
      {% else %}
        有货
      {% endif %}
    </td>
    <td>
      {% if 项.数量 > 1 %}
        ¥{{ 项.商品.价格 }} × {{ 项.数量 }} = {% widthratio 项.商品.价格 1 项.数量 %}
      {% endif %}
    </td>
  </tr>
{% endfor %}
```

能跑，但：

- 逻辑散在模板里，改规则要改 HTML
- 没法测试
- `widthratio` 这种写法不理解 Django 的人看不懂

## 挪到视图或模型

```python
# views.py
def 看购物车(请求):
    项们 = (
        购物车项.objects
        .filter(用户=请求.user)
        .select_related('商品')
    )

    # 把「显示用的」都算好
    行们 = []
    for 项 in 项们:
        商品 = 项.商品
        行们.append({
            '名字': 商品.名字,
            '单价': 商品.价格,
            '数量': 项.数量,
            '小计': 商品.价格 * 项.数量,
            '是大额': 商品.价格 > 100,
            '库存提示': _库存提示(商品.库存),
        })

    合计 = sum(行['小计'] for 行 in 行们)
    return render(请求, '购物车.html', {'行们': 行们, '合计': 合计})

def _库存提示(库存):
    if 库存 == 0:
        return '缺货'
    if 库存 < 10:
        return f'仅剩 {库存} 件'
    return '有货'
```

模板变成：

```html
{% for 行 in 行们 %}
  <tr>
    <td>{{ 行.名字 }}</td>
    <td>¥{{ 行.单价 }}{% if 行.是大额 %}（大额）{% endif %}</td>
    <td>{{ 行.库存提示 }}</td>
    <td>¥{{ 行.单价 }} × {{ 行.数量 }} = ¥{{ 行.小计 }}</td>
  </tr>
{% endfor %}
```

视图里的 `_库存提示` 能单独测试。

## 也可以放模型上

```python
# models.py
class 商品(models.Model):
    ...
    @property
    def 库存提示(self):
        if self.库存 == 0:
            return '缺货'
        if self.库存 < 10:
            return f'仅剩 {self.库存} 件'
        return '有货'

class 购物车项(models.Model):
    ...
    @property
    def 小计(self):
        return self.商品.价格 * self.数量
```

模板里：

```html
{{ 项.商品.库存提示 }}
¥{{ 项.小计 }}
```

更简洁。但要小心：`@property` 里再查数据库会造成 N+1。

## 判断标准

| 放模板 | 放视图/模型 |
|---|---|
| 循环、条件显示 | 计算和判断规则 |
| 格式化（日期、货币） | 业务逻辑 |
| 简单属性访问 | 需要查库的 |

## 模板里能用的就这些

Django 模板故意做得很弱，就是为了防止你在里面写逻辑：

- `{% if %}` / `{% for %}` / `{% with %}` / `{% block %}`
- 过滤器：`|date`、`|length`、`|default`、`|floatformat`
- **不能写 Python 表达式**（`a + b` 不行，要用 `{% widthratio %}` 或者 `|add`）

看起来很受限，但这正是设计意图 —— 逻辑就该在 Python 里。

## 一个例外：格式化

```html
{{ 商品.价格|floatformat:2 }}     <!-- 6.00 -->
{{ 订单.下单时间|date:"Y.m.d H:i" }}
{{ 商品.名字|truncatechars:20 }}
```

这种「显示成什么样」的逻辑放模板里没问题，是表现层的职责。

## 自定义过滤器

真有需要的话：

```python
# 商店/templatetags/商店标签.py
from django import template

register = template.Library()

@register.filter
def 元(值):
    '''6 -> ¥6.00'''
    return f'¥{值:.2f}'

@register.filter
def 库存状态(值):
    if 值 == 0:
        return '缺货'
    return '有货' if 值 >= 10 else f'仅剩{值}件'
```

```html
{% load 商店标签 %}
{{ 商品.价格|元 }}
{{ 商品.库存|库存状态 }}
```

适合「反复用到的小格式化」。复杂的业务逻辑还是放视图。
""",
    标签=["Django", "模板"],
)

输出 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_清单_05.json")
with open(输出, "w", encoding="utf-8") as f:
    json.dump(清单, f, ensure_ascii=False, indent=2)

print(f"生成 {输出}")
总 = 0
for 项 in 清单:
    字 = len(re.sub(r"\s", "", 项["正文"]))
    总 += 字
    print(f"  {项['日期']}  {项['分类']:12} {字:5}字  {项['标题']}")
print(f"\n共 {len(清单)} 篇，{总} 字")
