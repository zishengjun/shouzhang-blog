# -*- coding: utf-8 -*-
"""第十批：2026-04 ~ 2026-10，项目实战收尾 —— 性能、安全、复盘。"""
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


加(
    "商品列表页从 3 秒到 400ms",
    "前端工程化",
    "2026-04-08",
    r"""
一个列表页 3 秒。按「网络 → 后端 → 前端」的顺序逐层排。

## 先量，别猜

打开 DevTools → Network：

```
文档        120ms
主 JS       840ms   (1.2MB)
CSS         180ms
接口 /商品/  2100ms   ← 瓶颈
图片 × 20   1200ms
```

接口 2.1 秒占大头，但 JS 1.2MB 也不小。

## 后端：2100ms → 180ms

### 一、N+1 查询

```python
商品们 = 商品.objects.filter(上架=True)[:20]
# 模板里每个都要 项.分类.名字
```

21 条 SQL。

```python
商品们 = 商品.objects.filter(上架=True).select_related('分类')[:20]
```

2 条。

### 二、算评论数的方式

```python
# 每个商品查一次 COUNT
for 项 in 商品们:
    项.评论数 = 评论.objects.filter(商品=项).count()
```

改成一次聚合：

```python
from django.db.models import Count

商品们 = (
    商品.objects.filter(上架=True)
    .select_related('分类')
    .annotate(评论数=Count('评论集', filter=Q(评论集__已通过=True)))
    [:20]
)
```

### 三、缺索引

```python
# 查上架商品按时间倒序
商品.objects.filter(上架=True).order_by('-创建时间')
```

`上架` 和 `创建时间` 没索引，全表扫。

```sql
CREATE INDEX idx_上架时间 ON 商店_商品 (上架, 创建时间 DESC);
```

### 四、结果

| 优化 | 耗时 |
|---|---|
| 原始 | 2100ms |
| 加 select_related | 720ms |
| 加 annotate | 380ms |
| 加索引 | 180ms |

## 前端：840ms → 120ms

### 一、路由懒加载

```ts
// 之前：所有页面打成一个包
import 商品列表 from './views/商品列表.vue'
import 购物车 from './views/购物车.vue'
import 订单 from './views/订单.vue'

// 之后：按页面拆包
const 路由们 = [
  { path: '/', component: () => import('./views/商品列表.vue') },
  { path: '/购物车', component: () => import('./views/购物车.vue') },
  { path: '/订单', component: () => import('./views/订单.vue') },
]
```

首屏只要首页那个 chunk。

### 二、第三方库按需引入

```ts
// 之前：整个组件库打进包
import ElementPlus from 'element-plus'
app.use(ElementPlus)

// 之后：只引用的几个
import { ElButton, ElInput, ElPagination } from 'element-plus'
app.component('ElButton', ElButton)
app.component('ElInput', ElInput)
app.component('ElPagination', ElPagination)
```

或者用 `unplugin-vue-components` 自动按需。

### 三、图片

```html
<!-- 之前：20 张原图，每张 500KB -->
<img :src="项.图片">

<!-- 之后：懒加载 + 缩略图 -->
<img :src="项.缩略图" loading="lazy" width="240" height="180">
```

后端生成缩略图：

```python
from PIL import Image

def 生成缩略图(原路径, 目标宽=480):
    图 = Image.open(原路径)
    比 = 目标宽 / 图.width
    图 = 图.resize((目标宽, int(图.height * 比)), Image.LANCZOS)
    图.save(原路径.replace('.jpg', f'-{目标宽}.jpg'), quality=82)
```

### 四、结果

| 优化 | 主 JS | 图片 | 合计 |
|---|---|---|---|
| 原始 | 840ms | 1200ms | 2040ms |
| 路由懒加载 | 320ms | 1200ms | 1520ms |
| 按需引入 | 180ms | 1200ms | 1380ms |
| 图片懒加载 + 缩略图 | 180ms | 240ms | 420ms |

## 一个被忽略的点：首屏渲染

接口快了，但页面还是白一下 —— 因为数据回来之前是空的。

骨架屏：

```vue
<template>
  <div v-if="加载中" class="骨架列表">
    <div v-for="i in 6" :key="i" class="骨架卡">
      <div class="骨架图"></div>
      <div class="骨架行"></div>
      <div class="骨架行 短"></div>
    </div>
  </div>
  <商品墙 v-else :商品们="商品们" />
</template>
```

用户感知的「快」，很大程度来自「立刻有东西出来」，而不是「最终数据多快到」。

## 完整的数字

| | 之前 | 之后 |
|---|---|---|
| 首屏可见 | 3.0s | 0.4s |
| 数据完整 | 3.2s | 0.6s |
| 主 JS | 1.2MB | 180KB |
| 图片总量 | 10MB | 2.1MB |

## 优化顺序

```
1. 先量 —— 不知道慢在哪就不要动手
2. 后端接口（通常占大头）
3. 静态资源体积
4. 图片
5. 骨架屏 / 过渡动画
```

反过来（先做骨架屏）用户看着舒服了，但真的慢还是慢。
""",
    标签=["性能优化", "前端", "后端"],
)

加(
    "安全加固清单：上线前该检查什么",
    "建站",
    "2026-05-06",
    r"""
按「能被攻击的方式」逐条自查。

## 一、密钥不进代码库

```python
# 错
SECRET_KEY = 'django-insecure-abc123'
DATABASES = {'default': {'PASSWORD': 'db密码'}}
```

```python
# 对：从环境变量读
import os

SECRET_KEY = os.environ['DJANGO_SECRET_KEY']
DATABASES = {
    'default': {
        'PASSWORD': os.environ.get('DATABASE_PASSWORD', ''),
    }
}
```

`.gitignore` 要有：

```
.env
.env.*
配置.py
```

**已经进过 git 的要清历史** —— 光删文件不够，`git log` 里还能看到。

## 二、DEBUG 关掉

```python
DEBUG = os.environ.get('DJANGO_DEBUG', '0') == '1'
```

`DEBUG=True` 时出错页面会暴露：源代码、局部变量、SQL、文件路径、环境变量。等于把系统内部公开。

## 三、ALLOWED_HOSTS

```python
ALLOWED_HOSTS = ['商店.example.com']
```

不能是 `['*']` —— 那会接受任何域名，配合其他配置可能被利用。

## 四、CSRF

```python
MIDDLEWARE = ['django.middleware.csrf.CsrfViewMiddleware', ...]
```

Django 默认开着。接口用 JSON 时要确认前端带了 token：

```js
fetch('/接口/下单/', {
  method: 'POST',
  headers: {
    'Content-Type': 'application/json',
    'X-CSRFToken': (document.cookie.match(/csrftoken=([^;]+)/) || [])[1],
  },
  credentials: 'same-origin',
})
```

HTTPS 下还要配：

```python
CSRF_TRUSTED_ORIGINS = ['https://商店.example.com']
```

## 五、SQL 注入

Django ORM 默认安全。危险的是手写 SQL：

```python
# 危险
商品表.objects.raw(f"SELECT * FROM 商店_商品 WHERE 名字 = '{关键词}'")

# 安全
商品表.objects.raw("SELECT * FROM 商店_商品 WHERE 名字 = %s", [关键词])

# 更好：用 ORM
商品表.objects.filter(名字=关键词)
```

## 六、XSS

Django 模板默认转义，别关：

```html
<!-- 危险 -->
{{ 用户输入|safe }}

<!-- 安全 -->
{{ 用户输入 }}
```

真要渲染 HTML（比如 Markdown），必须过滤：

```python
import bleach

允许标签 = ['p', 'br', 'strong', 'em', 'a', 'ul', 'ol', 'li', 'code', 'pre', 'h2', 'h3']
允许属性 = {'a': ['href', 'title']}

安全HTML = bleach.clean(用户输入HTML, tags=允许标签, attributes=允许属性)
```

`|safe` 用在「用户能控制的内容」上等于给对方执行 JS 的权限。

## 七、文件上传

```python
# 只按后缀判断不够
if 文件.name.endswith('.jpg'):     # 改个名就能绕过
    ...

# 看文件头
图片魔数 = {
    b'\x89PNG\r\n\x1a\n': '.png',
    b'\xff\xd8\xff': '.jpg',
    b'GIF87a': '.gif',
    b'GIF89a': '.gif',
}

头 = 文件.read(8)
文件.seek(0)
if not any(头.startswith(魔) for 魔 in 图片魔数):
    raise ValueError('不是图片')
```

还要：

- 限制大小（`DATA_UPLOAD_MAX_MEMORY_SIZE`）
- 存放目录不可执行（Nginx 上传目录不配 `location ~ \.php`）
- 文件名要清洗（防 `../../` 越权写入）
- **不收 SVG**（能内嵌 `<script>`）

## 八、权限

```python
# 错：只判断登录
@login_required
def 删订单(请求, 编号):
    订单.objects.get(pk=编号).delete()      # 谁都能删别人的

# 对：判断归属
@login_required
def 删订单(请求, 编号):
    影响, _ = 订单.objects.filter(pk=编号, 用户=请求.user).delete()
    if 影响 == 0:
        return 失败('订单不存在', '不存在', 404)
```

**水平越权**是最常见的漏洞 —— 每个「按 ID 操作」的地方都要带用户条件。

## 九、限流

```python
from django.core.cache import cache

def 限流(键前缀, 上限, 窗口秒):
    def 装饰器(视图):
        def 包装(请求, *参数, **关键字):
            ip = 请求.META.get('HTTP_X_REAL_IP') or 请求.META.get('REMOTE_ADDR', '')
            键 = f'限流:{键前缀}:{ip}'
            次数 = cache.get(键, 0)
            if 次数 >= 上限:
                return 失败('请求太频繁', '限流', 429)
            cache.set(键, 次数 + 1, 窗口秒)
            return 视图(请求, *参数, **关键字)
        return 包装
    return 装饰器


@限流('登录', 上限=5, 窗口秒=300)
def 登录(请求):
    ...
```

登录、注册、发留言、下单都要限流。不限的话，一天能被灌几万条。

## 十、Cookie 安全

```python
SESSION_COOKIE_SECURE = True      # 只在 HTTPS 发送
SESSION_COOKIE_HTTPONLY = True    # JS 读不到
SESSION_COOKIE_SAMESITE = 'Lax'
CSRF_COOKIE_SECURE = True
CSRF_COOKIE_HTTPONLY = False      # 前端要读 CSRF token
```

## 十一、安全响应头

Nginx：

```nginx
add_header X-Content-Type-Options "nosniff" always;
add_header X-Frame-Options "DENY" always;
add_header Referrer-Policy "strict-origin-when-cross-origin" always;
add_header Strict-Transport-Security "max-age=31536000" always;
```

## 十二、依赖漏洞

```bash
pip install pip-audit
pip-audit

# 或
pip list --outdated
```

定期跑，被曝出漏洞的包（比如旧版 requests、PyYAML）要及时升级。

## 自查清单

```
[ ] 密钥不在仓库里
[ ] DEBUG=False
[ ] ALLOWED_HOSTS 写具体域名
[ ] CSRF 中间件开着，HTTPS 下配了 TRUSTED_ORIGINS
[ ] 没有手拼 SQL
[ ] 模板里没有对用户输入用 |safe
[ ] 上传只收白名单格式，看文件头验证
[ ] 每个按 ID 的操作都带用户条件
[ ] 登录/注册/留言有频率限制
[ ] Cookie 有 Secure + HttpOnly
[ ] 安全响应头齐了
[ ] pip-audit 没有高危
```

## 一个教训

我当时有个接口：

```python
def 商品详情(请求, 编号):
    商品对象 = 商品.objects.get(pk=编号)      # 没过滤「上架」
```

下架的商品也能通过直接输 URL 看到。虽然只泄露商品名和价格，但「下架」这个业务意图就失效了。

**所有查询都要问一句：这个用户该不该看到这条数据。**
""",
    标签=["安全", "加固", "清单"],
)

加(
    "反思：这个购物车项目哪里设计错了",
    "工程化",
    "2026-06-10",
    r"""
项目做完了，回头看几个当时觉得没问题、后来证明是错的。

## 错误一：购物车状态存 localStorage

**当时想的**：不用登录也能加购物车，用户体验好。

**结果**：

```ts
function 存本地() {
  localStorage.setItem('购物车', JSON.stringify(项们.value))
}
```

问题：

1. 换设备就没了
2. 登录后要把本地购物车合并到服务器 —— 合并逻辑写了两版都有 bug（同一商品重复、数量算错）
3. 用户清浏览器数据就全丢了
4. 商品价格变了，本地存的还是旧价

**现在会怎么做**：未登录时购物车存服务端，用 session 或临时用户标识。登录后绑定用户。

```python
def 加购物车(请求):
    if 请求.user.is_authenticated:
        用户标识 = ('用户', 请求.user.id)
    else:
        if not 请求.session.session_key:
            请求.session.create()
        用户标识 = ('会话', 请求.session.session_key)
    ...
```

代价是「匿名用户也占数据库」，但避免了合并问题。

## 错误二：价格用 float 计算

```python
class 商品(models.Model):
    价格 = models.DecimalField(max_digits=8, decimal_places=2)
```

数据库是精确的，但：

```python
合计 = sum(float(项.商品.价格) * 项.数量 for 项 in 项们)
```

转成 float 再算。`0.1 + 0.2 = 0.30000000000000004` 那个问题。

实际表现：凑单满 100 减 10，用户买了 99.99 的商品，显示「还差 0.01」，加了一件 0.01 的变成 100.00，但判断还是不满。

**现在会怎么做**：全程用 `Decimal`，或者用「分」的整数。

```python
合计分 = sum(int(项.商品.价格 * 100) * 项.数量 for 项 in 项们)
```

前端也传整数分，只在显示时除 100。

## 错误三：订单号用自增 ID

```python
class 订单(models.Model):
    id = models.BigAutoField(primary_key=True)
```

结果：

1. 用户能算出你一天卖了多少单（看自己的订单号）
2. 订单号短，容易被猜测遍历
3. 暴露业务量

**现在会怎么做**：

```python
import uuid

class 订单(models.Model):
    订单号 = models.CharField(max_length=32, unique=True, default=lambda: uuid.uuid4().hex[:16])
```

对外用 `订单号`，内部仍用自增 ID 做外键。

## 错误四：状态存在多个字段

```python
已付款 = models.BooleanField(default=False)
已发货 = models.BooleanField(default=False)
已取消 = models.BooleanField(default=False)
```

出现了「已取消 + 已付款」这种矛盾状态。

**现在会怎么做**：单个 `状态` 字段 + 转换校验（前面写过）。

## 错误五：删商品直接删

```python
def 删商品(请求, 编号):
    商品.objects.get(pk=编号).delete()
```

历史订单里指向这个商品的外键变成悬空，订单详情页崩。

**现在会怎么做**：软删除。

```python
class 商品(models.Model):
    已删除 = models.BooleanField(default=False)

def 删商品(请求, 编号):
    商品.objects.filter(pk=编号).update(已删除=True)
```

列表查询加 `filter(已删除=False)`，历史订单还能显示商品名。

## 错误六：接口返回所有字段

```python
def 商品详情(请求, 编号):
    return 成功(商品对象.__dict__)
```

把 `成本价`、`供应商`、`内部备注` 都返回给前端了。虽然前端不显示，但 F12 就能看到。

**现在会怎么做**：显式列出要返回的字段。

```python
return 成功({
    'id': 商品对象.id,
    '名字': 商品对象.名字,
    '价格': float(商品对象.价格),
})
```

多写几行，但不会误泄露。

## 错误七：没有操作日志

用户投诉「订单被取消了」，查不出是谁、什么时候、为什么。

**现在会怎么做**：关键操作都记日志。

```python
class 操作日志(models.Model):
    用户 = models.ForeignKey('auth.User', null=True, on_delete=models.SET_NULL)
    动作 = models.CharField(max_length=50)
    对象类型 = models.CharField(max_length=30)
    对象编号 = models.CharField(max_length=50)
    详情 = models.JSONField(default=dict)
    时间 = models.DateTimeField(auto_now_add=True)
```

## 错误八：定时任务没幂等

```python
@应用.task
def 取消超时订单():
    超时们 = 订单.objects.filter(状态='待付款', 创建时间__lt=截止)
    for 单 in 超时们:
        单.状态 = '已取消'
        单.save()
        释放库存(单)          # 如果任务重跑，库存被释放两次
```

worker 崩溃重启后任务重跑，库存多加了一倍。

**现在会怎么做**：

```python
@应用.task
def 取消超时订单():
    超时们 = 订单.objects.filter(状态='待付款', 创建时间__lt=截止)
    for 单 in 超时们:
        # 用状态条件保证只成功一次
        影响 = 订单.objects.filter(pk=单.id, 状态='待付款').update(状态='已取消')
        if 影响 == 1:
            释放库存(单)
```

状态更新成功才释放库存，重跑时 `影响 == 0`。

## 错误九：把所有东西放一个 app

```
商店/
├─ models.py      （商品、订单、购物车、用户、优惠券全在里面）
├─ views.py       （2000 行）
└─ urls.py
```

后来想复用「商品」到另一个项目，发现所有东西都纠缠在一起。

**现在会怎么做**：

```
商品/      models.py  views.py
订单/
购物车/
账户/
```

每个 app 职责单一，能独立复用。

## 一个总结

这九个错误里，**六个是「当时觉得省事」造成的**：

- 状态存 localStorage → 省了服务端存储
- float 计算 → 省了类型处理
- 自增 ID → 省了生成逻辑
- 直接删 → 省了软删除逻辑
- 返回 `__dict__` → 省了字段列举
- 一个 app → 省了目录划分

省事的时候要问一句：**这个省下的时间，后面会用多少时间还回来**。

这几次都是「写的时候省十分钟，改的时候花两天」。
""",
    标签=["复盘", "设计", "重构"],
)

加(
    "数据库备份和恢复：演练一次",
    "django",
    "2026-07-08",
    r"""
备份没验证过等于没备份。

## 备份

```bash
mysqldump -h 127.0.0.1 -P 3306 -u 商店 -p \
  --single-transaction \
  --quick \
  --default-character-set=utf8mb4 \
  商店 > 备份-$(date +%F).sql
```

参数的意思：

| 参数 | 为什么 |
|---|---|
| `--single-transaction` | 用事务保证一致性，不锁表 |
| `--quick` | 逐行读，不把整表装进内存 |
| `--default-character-set=utf8mb4` | 不然 emoji 会乱码 |

## 压缩

```bash
mysqldump ... | gzip > 备份-$(date +%F).sql.gz
```

文本 SQL 压缩率很高，1GB 能压到 100MB。

## 定时备份

`/etc/cron.daily/备份商店`：

```bash
#!/bin/bash
set -e

备份目录=/var/backups/商店
mkdir -p "$备份目录"
日期=$(date +%F)

mysqldump -h 127.0.0.1 -u 商店 -p"$数据库密码" \
  --single-transaction --quick --default-character-set=utf8mb4 \
  商店 | gzip > "$备份目录/数据库-$日期.sql.gz"

# 只留最近 14 天
find "$备份目录" -name '数据库-*.sql.gz' -mtime +14 -delete

# 上传目录也备份
tar czf "$备份目录/上传-$日期.tar.gz" -C /var/www/商店 上传

find "$备份目录" -name '上传-*.tar.gz' -mtime +7 -delete
```

## 恢复

```bash
# 1. 建库（如果没建）
mysql -u root -p -e "CREATE DATABASE 商店 CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"

# 2. 解压并导入
gunzip < 备份-2026-07-08.sql.gz | mysql -h 127.0.0.1 -u 商店 -p 商店
```

或者：

```bash
zcat 备份-2026-07-08.sql.gz | mysql -u 商店 -p 商店
```

## 演练一次

**这一步不能省。**

```bash
# 1. 建个临时库
mysql -u root -p -e "CREATE DATABASE 商店演练 CHARACTER SET utf8mb4;"

# 2. 导到临时库
zcat 备份-2026-07-08.sql.gz | mysql -u root -p 商店演练

# 3. 核对数据
mysql -u root -p 商店演练 -e "
  SELECT '商品' AS 表, COUNT(*) AS 行数 FROM 商店_商品
  UNION ALL SELECT '订单', COUNT(*) FROM 商店_订单
  UNION ALL SELECT '购物车项', COUNT(*) FROM 商店_购物车项;
"

# 4. 和生产库对比
mysql -u 商店 -p 商店 -e "
  SELECT '商品' AS 表, COUNT(*) AS 行数 FROM 商店_商品
  UNION ALL SELECT '订单', COUNT(*) FROM 商店_订单
  UNION ALL SELECT '购物车项', COUNT(*) FROM 商店_购物车项;
"

# 5. 删掉演练库
mysql -u root -p -e "DROP DATABASE 商店演练;"
```

行数对不上就说明备份有问题。

## 常见失败原因

### 一、密码写在命令行里被记入历史

```bash
mysqldump -u 商店 -p密码 ...     # ps aux 能看到，bash_history 也有
```

用配置文件：

```ini
# ~/.my.cnf ，权限 600
[client]
user=商店
password=密码
host=127.0.0.1
```

```bash
mysqldump --defaults-file=~/.my.cnf 商店 > 备份.sql
```

### 二、备份文件在同一个盘

服务器硬盘坏了，数据和备份一起没。

**至少放两个地方**：

```bash
# 传到另一台机
rsync -avz /var/backups/商店/ 备份机:/backups/商店/

# 或者传到对象存储
aws s3 cp /var/backups/商店/ s3://我的桶/商店/ --recursive
```

### 三、备份了但从没验证

三个月后发现所有备份文件都是 0 字节 —— 磁盘满了，`mysqldump` 一直失败但脚本没检查返回码。

`set -e` 能解决一部分，还要检查文件大小：

```bash
大小=$(stat -c%s "$备份目录/数据库-$日期.sql.gz")
if [ "$大小" -lt 1000 ]; then
  echo "备份文件太小，可能失败" | mail -s "备份告警" 我的邮箱
  exit 1
fi
```

### 四、恢复了但 id 变了

`mysqldump` 默认带 `CREATE TABLE` 和 `INSERT`，自增 ID 会保留。

但如果恢复了「部分表」，外键可能对不上。要么全恢复，要么恢复时注意顺序。

## 一个更省事的方案

小项目直接用 Docker 的数据卷备份：

```bash
docker run --rm \
  -v 商店_数据库数据:/数据:ro \
  -v $(pwd):/备份 \
  alpine tar czf /备份/mysql-$(date +%F).tar.gz -C /数据 .
```

恢复：

```bash
docker run --rm \
  -v 商店_数据库数据:/数据 \
  -v $(pwd):/备份 \
  alpine sh -c "rm -rf /数据/* && tar xzf /备份/mysql-2026-07-08.tar.gz -C /数据"
```

**必须在数据库容器停止时做** —— 运行中直接拷数据文件会不一致。

## 备份策略

| 频率 | 保留 | 存放 |
|---|---|---|
| 每天 | 7 天 | 本机 + 远程 |
| 每周 | 4 周 | 远程 |
| 每月 | 12 个月 | 远程 |

数据量小的话，全量备份就够。数据量大了才考虑增量（binlog）。

## 一个提醒

这个站最早没做备份，改数据库密码时改错了，服务连不上。虽然最后靠 `配置.py` 的备份恢复了，但那是运气。

**备份要满足三个条件才叫备份**：

1. 定期自动执行
2. 存在别的地方
3. 演练过能恢复
""",
    标签=["备份", "MySQL", "运维"],
)

加(
    "日志该记什么：从查不到问题说起",
    "django",
    "2026-08-12",
    r"""
用户说「下单失败了」，但日志里什么都没有。因为只记了访问日志：

```
127.0.0.1 - - [12/Aug/2026:10:15:33] "POST /订单/ HTTP/1.1" 500 1520
```

500 了，但不知道为什么。

## 三层日志

### 一、访问日志（Nginx）

```nginx
log_format 详细 '$remote_addr - $remote_user [$time_local] '
                 '"$request" $status $body_bytes_sent '
                 '"$http_referer" "$http_user_agent" '
                 'rt=$request_time urt=$upstream_response_time';
access_log /var/log/nginx/access.log 详细;
```

`rt` 是总耗时，`urt` 是后端耗时。两者差很多说明网络或 Nginx 有问题。

### 二、应用日志（Django）

```python
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        '详细': {
            'format': '{asctime} {levelname} [{name}] {message}',
            'style': '{',
        },
    },
    'handlers': {
        '文件': {
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': '/var/log/商店/应用.log',
            'maxBytes': 10 * 1024 * 1024,      # 10MB 切一次
            'backupCount': 5,                   # 留 5 个历史
            'formatter': '详细',
        },
        '控制台': {
            'class': 'logging.StreamHandler',
            'formatter': '详细',
        },
    },
    'loggers': {
        '商店': {
            'handlers': ['文件', '控制台'],
            'level': 'INFO',
        },
        'django.request': {
            'handlers': ['文件'],
            'level': 'WARNING',
        },
    },
}
```

用：

```python
import logging

日志 = logging.getLogger('商店')

def 下单(请求):
    日志.info('开始下单 用户=%s 商品=%s', 请求.user.id, 数据['商品编号'])

    try:
        ...
        日志.info('下单成功 订单号=%s 金额=%s', 订单.订单号, 订单.合计)
    except 库存不足 as e:
        日志.warning('库存不足 用户=%s 商品=%s', 请求.user.id, 数据['商品编号'])
        raise
    except Exception:
        日志.exception('下单异常 用户=%s 数据=%s', 请求.user.id, 数据)
        raise
```

`日志.exception()` 会带上完整栈。`日志.info()` 不会。

### 三、业务日志（数据库）

```python
class 操作日志(models.Model):
    用户 = models.ForeignKey('auth.User', null=True, on_delete=models.SET_NULL)
    动作 = models.CharField(max_length=50, db_index=True)
    对象 = models.CharField(max_length=100, blank=True)
    详情 = models.JSONField(default=dict)
    ip = models.GenericIPAddressField(null=True, blank=True)
    时间 = models.DateTimeField(auto_now_add=True, db_index=True)
```

关键操作记一条：

```python
操作日志.objects.create(
    用户=请求.user if 请求.user.is_authenticated else None,
    动作='下单',
    对象=f'订单#{订单.订单号}',
    详情={'金额': float(订单.合计), '商品数': len(订单.项们.all())},
    ip=请求.META.get('HTTP_X_REAL_IP') or 请求.META.get('REMOTE_ADDR'),
)
```

## 记什么

### 正面清单

| 类型 | 内容 | 级别 |
|---|---|---|
| 用户操作 | 登录、下单、付款、取消 | INFO |
| 业务异常 | 库存不足、优惠券无效 | WARNING |
| 系统异常 | 未捕获的异常栈 | ERROR |
| 外部依赖 | 调用第三方接口的耗时和结果 | INFO |
| 慢查询 | 超过 500ms 的 SQL | WARNING |
| 安全事件 | 登录失败、限流触发 | WARNING |

### 反面清单

**不要记**：

```python
日志.info('用户密码：%s', 密码)              # 密码
日志.info('请求头：%s', 请求.META)           # 含 Cookie、Authorization
日志.info('身份证号 %s', 用户.身份证)        # 敏感信息
```

另外「每次请求都打一堆日志」也不好 —— 日志文件几小时就几 GB，真出问题时翻都翻不动。

## 慢查询日志

```python
class 慢查询中间件:
    def __init__(self, 取响应):
        self.取响应 = 取响应

    def __call__(self, 请求):
        from django.db import connection, reset_queries
        from django.conf import settings
        import time

        if settings.DEBUG:
            reset_queries()

        起 = time.perf_counter()
        响应 = self.取响应(请求)
        耗时 = (time.perf_counter() - 起) * 1000

        if 耗时 > 500:
            logging.getLogger('商店').warning(
                '慢请求 %s %s 耗时=%.0fms', 请求.method, 请求.path, 耗时
            )

        查询数 = len(connection.queries)
        if 查询数 > 20:
            logging.getLogger('商店').warning(
                '查询过多 %s %s 共%d条', 请求.method, 请求.path, 查询数
            )

        return 响应
```

## 查问题时怎么用

### 一、从访问日志定位

```bash
# 看有多少个 500
grep ' 500 ' /var/log/nginx/access.log | wc -l

# 看具体哪些路径
grep ' 500 ' /var/log/nginx/access.log | awk '{print $7}' | sort | uniq -c | sort -rn

# 看慢请求
awk '$NF ~ /rt=/ {split($NF,a,"="); if (a[2] > 2) print}' /var/log/nginx/access.log | head
```

### 二、从应用日志找栈

```bash
tail -f /var/log/商店/应用.log | grep ERROR
grep -A 20 '下单异常' /var/log/商店/应用.log | tail -40
```

`-A 20` 是「匹配行后 20 行」，能看到完整栈。

### 三、从业务日志确认影响面

```python
# 这次故障影响了多少人
操作日志.objects.filter(
    动作='下单', 时间__gte=故障开始, 时间__lte=故障结束
).count()
```

## 一个实际案例

用户说「订单没生成但钱扣了」。

查下来：

1. 访问日志 → `/订单/付款/` 返回 200
2. 应用日志 → 当时有个 WARNING：`库存不足 用户=123 商品=45`
3. 业务日志 → 没有「付款成功」这条

结论：付款接口返回 200 但内部走了「库存不足」分支，没有正确返回错误。

修复：库存不足要返回 400 而不是 200。

**没有业务日志，这个结论查不出来** —— 应用日志只记了 warning，看不出「最终状态」。

## 日志的保留

```bash
# logrotate
/var/log/商店/*.log {
    daily
    rotate 14
    compress
    delaycompress
    missingok
    notifempty
    copytruncate
}
```

`copytruncate` 适用于不支持重新打开文件的应用（Django 的 `RotatingFileHandler` 自己会切，不用 logrotate）。
""",
    标签=["日志", "排查", "运维"],
)

加(
    "把自己写的东西交接出去：文档该写什么",
    "工程化",
    "2026-09-10",
    r"""
项目要交给别人维护。文档写什么才够用？

## 一份有用的交接文档

我最后写的是这样的结构：

```
一、这是什么
二、怎么跑起来
三、目录结构
四、部署
五、数据库
六、常见问题
七、还没做的
```

## 一、这是什么

不要写「本项目是一个电商系统」这种正确的废话。

要写：

```markdown
超市购物 APP，个人练手项目。

三个部分：
· 前端：Vue3 + Vite + TypeScript，纯静态，放在 Nginx 的 /var/www/商店前端/dist
· 后端：Django 5 + MySQL + Redis + Celery，跑在一台 2G 内存的云服务器
· 部署：Docker Compose，三个容器（web / mysql / redis）

数据量：商品约 2000 条，订单约 500 单/月。
没有用 Kubernetes，因为规模不够。
```

「多少数据量」很关键 —— 决定后来的人要不要考虑分库分表、加缓存。

## 二、怎么跑起来

从零到能访问，一步一步：

```bash
# 1. 装依赖
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# 2. 配环境变量
cp .env.example .env
# 编辑 .env，填数据库密码

# 3. 建库
mysql -u root -p -e "CREATE DATABASE 商店 CHARACTER SET utf8mb4;"

# 4. 迁移
python manage.py migrate

# 5. 建管理员
python manage.py createsuperuser

# 6. 造测试数据（可选）
python manage.py loaddata 示例数据.json

# 7. 跑起来
python manage.py runserver
```

**每一条都要能直接复制执行**，不要写「配置一下数据库」。

## 三、目录结构

不只要列目录，要说清「什么放哪」：

```
商店/
├─ 商品/
│  ├─ models.py       商品表、分类（分类是字符串字段，不是表）
│  ├─ views.py        列表、详情、搜索
│  └─ tests.py
├─ 订单/
│  ├─ models.py       订单、订单项、订单日志
│  ├─ views.py        下单、付款、发货、取消
│  ├─ tasks.py        超时取消（Celery）
│  └─ 状态机.py        状态转换规则，改状态必须走这里
├─ 购物车/
├─ 账户/              登录、注册、收货地址
├─ 公共/
│  ├─ 响应.py         统一的 成功() / 失败()
│  └─ 中间件.py       限流、慢查询日志
└─ settings/
   ├─ base.py         公共配置
   ├─ dev.py          本地开发
   └─ prod.py         生产
```

关键文件加一句说明。特别是「改状态必须走状态机」这种**约束**，不写下来后来的人会绕过。

## 四、部署

```bash
# 服务器上
cd /var/www/商店
git pull
docker compose up -d --build
docker compose logs -f web
```

如果有特殊步骤（比如改了模型要迁移）：

```bash
docker compose exec web python manage.py migrate
```

如果有坑：

```markdown
⚠️ 不要用 `docker compose down -v` —— 会删数据卷。
⚠️ 改 .env 后必须 `docker compose up -d --force-recreate`，光重启不生效。
```

**这些「别做什么」比「怎么做」更有价值** —— 都是踩过的。

## 五、数据库

```markdown
MySQL 8.0，库名 商店，字符集 utf8mb4。

主要表：
· 商品_商品           商品
· 商品_购物车项        购物车（用户 + 商品唯一）
· 订单_订单           订单
· 订单_订单项         订单里的商品明细
· 订单_订单日志        状态变更记录

索引说明：
· 商品(上架, 创建时间) —— 列表页排序用
· 订单(用户, 创建时间) —— 我的订单用
· 订单(状态, 创建时间) —— 后台待处理列表用

备份：/etc/cron.daily/备份商店，每天 3 点，留 14 天。
恢复方法见 备份恢复.md。
```

## 六、常见问题

这一节最有价值，都是从实际问题里攒的：

```markdown
## 页面样式没变
浏览器缓存。CSS 引用带 ?v=N，改了 CSS 要把 N 加一。

## 上传图片 413
Nginx 的 client_max_body_size 默认 1M。改 nginx.conf 里这个值。

## 定时任务不执行
Celery beat 和 worker 是两个进程，都要起。
检查：docker compose ps 里有没有 beat。

## 订单状态改不了
必须走 订单/状态机.py 的 改状态()，直接赋值会被下一个请求覆盖。

## 迁移报 Deadlock
多个容器同时 migrate。单独跑一个迁移容器，见 docker-compose.yml 的 迁移 服务。
```

## 七、还没做的

诚实列出：

```markdown
· 没有单元测试（只有几个手工验证脚本）
· 支付是假的，没有接真实支付
· 没有搜索功能，只有 LIKE 查询
· 图片处理在请求里同步做，大图会慢
· 没有监控和告警，出问题靠用户反馈
· 手机端只做了响应式，没做小程序
```

不写的话，接手的人以为这些都做完了，出问题才发现。

## 写在代码里的注释

文档覆盖不到细节。代码里的注释写「为什么」，不写「是什么」。

```python
# 不好
# 把商品状态改成上架
商品.状态 = '上架'

# 好
# 这里必须先查库存再改状态：并发下两个请求同时上架，
# 后一个会覆盖前一个的库存快照。用 update 带条件避免。
影响 = 商品.objects.filter(pk=编号, 版本=旧版本).update(状态='上架', 版本=旧版本+1)
```

## 一个检验标准

写完之后自己试一遍：**假装什么都不知道，按文档能不能跑起来**。

我当时试了一次，发现第 4 步 `migrate` 之前要先装 `mysqlclient`（需要系统库），但文档没写。补上之后才真的能从零跑。

## 交接清单

```
[ ] 一份 README，从零能跑起来
[ ] 部署步骤（含回滚）
[ ] 数据库表说明和索引说明
[ ] 备份和恢复方法（且演练过）
[ ] 环境变量清单（值不在文档里）
[ ] 常见问题（至少 5 条）
[ ] 还没做的事
[ ] 关键约束（哪些地方不能那么改）
```

## 一个反思

我一开始觉得「代码写清楚就行了，看代码就懂」。

实际上手交接别人的项目后才知道：代码能告诉你「怎么做的」，但告诉不了你「为什么这么做」「哪些不能改」「出问题了先看哪」。

这三件事只能写在文档里。
""",
    标签=["文档", "交接", "工程"],
)

加(
    "个人项目的复盘：两年学到了什么",
    "工程化",
    "2026-10-08",
    r"""
从 2024 年 4 月开始写，到这个购物车项目收尾。按「学到的顺序」排。

## 一、先跑起来，再想架构

第一版是几个 HTML 文件，用 CDN 引 Bootstrap，数据写死在 JS 里。

那时候想的「架构」都是幻想 —— 还不知道真实需求是什么。先做出一个能点开的东西，比画一张漂亮的架构图有用。

## 二、知道「为什么」比知道「怎么写」重要

```js
// 会用 forEach
数组.forEach(项 => { ... })

// 但不知道为什么不用 for
```

直到踩了 `var` 在循环里的坑（闭包），才理解 `let` 和 `var` 的作用域差别。

**框架的 API 看文档就会，原理要撞过才记住。**

## 三、数据结构和接口设计决定后面好不好改

最早的商品数据：

```js
{ 名字: '牛奶', 价格: 6, 分类: '生鲜' }
```

没有 id。后来要加购物车，只能按名字找，重名就错了。加 id 的时候改了十几个文件。

**第一天就该想清楚：这个东西的唯一标识是什么。**

## 四、错误处理不是「加个 try」

最早：

```js
try {
  await 请求()
} catch (e) {
  console.log(e)      // 然后呢？
}
```

用户看到的是「没反应」。

后来理解：每个 catch 都要回答三个问题 —— 用户看到什么、要不要重试、要不要上报。

## 五、性能问题都是量的

「感觉有点慢」没法优化。

打开 DevTools，看到「接口 2100ms」，才有方向。量出来之前，所有优化都是猜。

## 六、可维护性来自约束

一开始什么都能改：状态字段直接赋值、数据库直接改、字段名前端后端各叫一套。

三个月后自己都看不懂。

**约束要主动建立**：状态只能通过状态机改、字段名只由后端定、所有密钥从环境变量读。

约束的价值在三个月后体现。

## 七、写文档是在给自己省时间

不是给别人看的。半年后回来看这个项目，文档比代码有用 —— 代码能看出怎么做的，但看不出「为什么没做分库分表」「为什么订单号用 UUID」。

## 八、技术选型没那么重要

Vue 还是 React，Django 还是 FastAPI —— 做出来之后用户感知不到。

真正影响项目质量的是：

- 数据模型设计得对不对
- 错误处理完整不完整
- 有没有测试
- 部署可靠不可靠

这些东西跟框架无关。

## 九、部署比开发难

开发时所有东西在一台机器、一个端口，随便写都能跑。

上线要考虑：进程管理、静态文件、HTTPS、反向代理、日志、备份、监控。每一项都有坑。

**很多人会写代码但不会部署**，这块反而是差异化的。

## 十、会写和会讲是两件事

面试时说不清「你为什么用 Redis」，跟没做过差不多。

写博客的作用不只是记录 —— **写的过程逼自己把「我觉得」变成「因为……所以……」**。

## 一个清单

如果重来一次，会先做这些：

```
1. 数据模型先画清楚（有哪些表、主键、外键）
2. 接口文档先写（路径、方法、请求、响应）
3. 一个统一的请求封装和响应格式
4. 状态用单字段 + 转换校验
5. 所有密钥从环境变量读
6. 从第一天就有备份
7. 从第一天就有日志
```

这七条不需要额外时间，只是换个做法。

## 时间线

| 时间 | 在做什么 |
|---|---|
| 2024 上 | 纯前端：HTML/CSS/JS、Bootstrap、XHR |
| 2024 下 | Vue3 + Vite + TypeScript，第一个完整项目 |
| 2025 上 | Python 进阶、Django、MySQL、Linux、Nginx |
| 2025 下 | FastAPI、Redis、Celery、Docker、CI/CD |
| 2026 | 前后端打通、性能、安全、部署、复盘 |

两年，从一个只会写静态页面的，到能独立做一个能上线的系统。

真正花时间的不在「学新框架」，而在把这些串起来之后遇到的每一个具体问题。
""",
    标签=["复盘", "总结"],
)

输出 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_清单_10.json")
with open(输出, "w", encoding="utf-8") as f:
    json.dump(清单, f, ensure_ascii=False, indent=2)

print(f"生成 {输出}  共 {len(清单)} 篇")
总 = 0
for 项 in 清单:
    字 = len(re.sub(r"\s", "", 项["正文"]))
    总 += 字
    print(f"  {项['日期']}  {项['分类']:12} {字:5}字  {项['标题']}")
print(f"\n共 {总} 字")
