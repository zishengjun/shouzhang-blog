# -*- coding: utf-8 -*-
"""第六批：2025-04 ~ 2025-06，MySQL + Linux/SSH + Nginx。

建站分类现在只有 1 篇，这批补上部署链路的基础。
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


# ══════════════════════════════════════ MySQL（2025-04）
加(
    "MySQL 的字符集：一次 emoji 插入失败",
    "django",
    "2025-04-02",
    """
给商品加评论，用户输入带 emoji 的就报错：

```
Incorrect string value: '\\xF0\\x9F\\x98\\x80' for column '内容' at row 1
```

## 原因

`utf8` 在 MySQL 里**不是真正的 UTF-8**，它最多只用 3 个字节，只能存 BMP（基本多文种平面）的字符。emoji 在 4 字节区，`utf8` 存不下。

要存 emoji 必须用 `utf8mb4`（mb4 = most bytes 4）。

## 三处都要改

MySQL 的字符集分四个层次，任何一层是 `utf8` 都可能出问题。

### 一、数据库

```sql
ALTER DATABASE 商店 CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

### 二、表

```sql
ALTER TABLE 商店_评论 CONVERT TO CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

### 三、连接

Django 的 `settings.py`：

```python
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.mysql',
        'NAME': '商店',
        'OPTIONS': {
            'charset': 'utf8mb4',
        },
    }
}
```

连接层不设的话，即使表是 utf8mb4，Django 用 utf8 连上去照样存不进。

## 查当前状态

```sql
-- 数据库
SELECT DEFAULT_CHARACTER_SET_NAME FROM information_schema.SCHEMATA WHERE SCHEMA_NAME = '商店';

-- 表
SELECT TABLE_NAME, TABLE_COLLATION FROM information_schema.TABLES WHERE TABLE_SCHEMA = '商店';

-- 列
SELECT COLUMN_NAME, CHARACTER_SET_NAME
FROM information_schema.COLUMNS
WHERE TABLE_SCHEMA = '商店' AND TABLE_NAME = '商店_评论';
```

## 新建库时一次配好

```sql
CREATE DATABASE 商店
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;
```

## 排序规则的选择

| 排序规则 | 特点 |
|---|---|
| `utf8mb4_general_ci` | 快，比较粗糙，老默认值 |
| `utf8mb4_unicode_ci` | 按 Unicode 规则比较，更准 |
| `utf8mb4_0900_ai_ci` | MySQL 8 默认，基于 Unicode 9.0，更快 |

MySQL 8 直接用默认的 `utf8mb4_0900_ai_ci` 就行。

`ci` 是大小写不敏感（case insensitive），`cs` 是敏感。商品搜索一般用 `ci`，用户搜 "milk" 也能找到 "Milk"。

## 一个坑：改了字符集但索引长度不够

`utf8mb4` 下每个字符最多 4 字节，`VARCHAR(255)` 的索引要 255*4 = 1020 字节。老版本 MySQL（5.6 及之前）的 InnoDB 索引最长 767 字节，会报：

```
Specified key was too long; max key length is 767 bytes
```

MySQL 5.7+ 默认开了 `innodb_large_prefix`，限制变成 3072 字节，`VARCHAR(255)` 没问题。真遇到就缩短索引字段，或者只索引前缀：

```sql
CREATE INDEX idx_名字 ON 商品 (名字(100));
```

## Django 建库时的默认

Django 4.2+ 建表时默认用 utf8mb4（取决于 MySQL 版本和配置）。但**数据库本身和连接**还是要手动配。

我的做法是在 `DATABASES` 里显式写 `charset: utf8mb4`，不依赖默认值。
""",
    标签=["MySQL", "字符集"],
)

加(
    "MySQL 索引为什么没走：EXPLAIN 一次实测",
    "django",
    "2025-04-08",
    """
商品表十万条，按名字搜索很慢。加了索引还是慢。

## 先看执行计划

```sql
EXPLAIN SELECT * FROM 商店_商品 WHERE 名字 LIKE '%牛奶%';
```

结果：

```
+----+-------------+------------+------+---------------+------+---------+------+--------+-------------+
| id | select_type | table      | type | possible_keys | key  | key_len | ref  | rows   | Extra       |
+----+-------------+------------+------+---------------+------+---------+------+--------+-------------+
|  1 | SIMPLE      | 商店_商品  | ALL  | idx_名字      | NULL | NULL    | NULL | 100000 | Using where |
+----+-------------+------------+------+---------------+------+---------+------+--------+-------------+
```

关键几列：

- `type: ALL` —— 全表扫描
- `key: NULL` —— 没用索引
- `rows: 100000` —— 扫了十万行

## 为什么不走索引

`LIKE '%牛奶%'` 前面有 `%`。B+ 树索引是按前缀排序的，前面通配就没法用索引定位，只能全扫。

能走索引的写法：

```sql
-- 前缀匹配，能走索引
SELECT * FROM 商店_商品 WHERE 名字 LIKE '牛奶%';

-- 精确匹配，能走索引
SELECT * FROM 商店_商品 WHERE 名字 = '牛奶';
```

## 解决「中间匹配」的三种办法

### 一、全文索引

```sql
ALTER TABLE 商店_商品 ADD FULLTEXT INDEX ft_名字 (名字);

SELECT * FROM 商店_商品 WHERE MATCH(名字) AGAINST('牛奶' IN BOOLEAN MODE);
```

中文全文索引要配分词器（ngram）：

```sql
-- my.cnf
[mysqld]
ngram_token_size=2

CREATE FULLTEXT INDEX ft_名字 ON 商店_商品 (名字) WITH PARSER ngram;
```

`ngram_token_size=2` 表示按两字一组切分，"牛奶" 会被切成一个词。

### 二、单独做一个搜索字段

把要搜的关键词预先拼好存一列：

```python
class 商品(models.Model):
    名字 = models.CharField(max_length=100)
    搜索词 = models.CharField(max_length=500, db_index=True)

    def save(self, *args, **kwargs):
        self.搜索词 = f'{self.名字} {self.分类} {self.品牌}'
        super().save(*args, **kwargs)
```

搜索时：

```sql
SELECT * FROM 商店_商品 WHERE 搜索词 LIKE '牛奶%';
```

牺牲灵活性换性能。

### 三、数据量不大就别纠结

一万条以内，全表扫也就几十毫秒。加了索引维护成本可能更高。

**先量一下再说**：`EXPLAIN` 看 `rows`，如果只有几千行，全扫完全可接受。

## 其他 `type` 值

| type | 含义 | 好坏 |
|---|---|---|
| `system` | 只有一行 | 最好 |
| `const` | 主键/唯一索引等值 | 很好 |
| `eq_ref` | 连表时主键关联 | 好 |
| `ref` | 普通索引等值 | 还行 |
| `range` | 索引范围扫描 | 一般 |
| `index` | 全索引扫描 | 差 |
| `ALL` | 全表扫描 | 最差 |

看到 `ALL` 就该想优化，除非数据量真的很小。

## 索引不生效的其他原因

### 一、在索引列上做运算

```sql
-- 不走索引
WHERE DATE(下单时间) = '2025-04-08'

-- 改成范围，能走
WHERE 下单时间 >= '2025-04-08' AND 下单时间 < '2025-04-09'
```

### 二、隐式类型转换

```sql
-- 编号是 VARCHAR，传数字，不走索引
WHERE 编号 = 123

-- 传字符串，能走
WHERE 编号 = '123'
```

### 三、OR 连接不同列

```sql
-- 只有一边有索引，可能全扫
WHERE 名字 = '牛奶' OR 品牌 = '伊利'

-- 改 UNION，两边各用索引
SELECT * FROM 商店_商品 WHERE 名字 = '牛奶'
UNION
SELECT * FROM 商店_商品 WHERE 品牌 = '伊利'
```

### 四、索引区分度太低

```sql
-- 性别只有两三个值，索引没意义
CREATE INDEX idx_状态 ON 商店_订单 (状态);
```

优化器判断「走索引再回表」比「全扫」还慢，就不走了。区分度低于 10% 的字段不适合单独建索引。

## 联合索引的最左前缀

```sql
CREATE INDEX idx_分类价格 ON 商店_商品 (分类, 价格);
```

能走索引的：

```sql
WHERE 分类 = '生鲜'                     -- 用了 分类
WHERE 分类 = '生鲜' AND 价格 > 10       -- 用了 分类 + 价格
WHERE 分类 = '生鲜' ORDER BY 价格       -- 用了排序
```

走不了：

```sql
WHERE 价格 > 10                          -- 缺最左的 分类
WHERE 价格 > 10 AND 分类 = '生鲜'        -- 条件顺序不影响，优化器会调
```

最后一条要注意：**SQL 里条件的书写顺序不影响**，优化器自己会按索引顺序调整。真正影响的是「有没有包含最左列」。
""",
    标签=["MySQL", "索引", "EXPLAIN"],
)

加(
    "MySQL 事务和隔离级别：超卖是怎么发生的",
    "django",
    "2025-04-15",
    """
库存 1 件的商品，两个人同时下单，都成功了，库存变成 -1。

## 问题代码

```python
def 下单(商品编号, 数量):
    商品 = 商品表.objects.get(pk=商品编号)
    if 商品.库存 >= 数量:
        # 中间可能被另一个请求插进来
        商品.库存 -= 数量
        商品.save()
        return 创建订单(商品, 数量)
    raise ValueError('库存不足')
```

时序：

```
请求 A：查库存 = 1，判断够
请求 B：查库存 = 1，判断够
请求 A：库存改成 0，创建订单
请求 B：库存改成 0，创建订单   ← 两份订单，库存只减了一次
```

## 解法一：悲观锁（SELECT FOR UPDATE）

```python
from django.db import transaction

@transaction.atomic
def 下单(商品编号, 数量):
    商品 = 商品表.objects.select_for_update().get(pk=商品编号)
    if 商品.库存 < 数量:
        raise ValueError('库存不足')
    商品.库存 -= 数量
    商品.save()
    return 创建订单(商品, 数量)
```

`select_for_update()` 会加行锁，请求 B 要等 A 提交完才能读到。必须放在 `atomic()` 事务里，否则锁立即释放。

Django 打印的 SQL：

```sql
SELECT * FROM 商店_商品 WHERE id = 1 FOR UPDATE;
```

## 解法二：原子更新（推荐）

```python
from django.db.models import F

def 下单(商品编号, 数量):
    with transaction.atomic():
        影响行数 = 商品表.objects.filter(
            pk=商品编号, 库存__gte=数量
        ).update(库存=F('库存') - 数量)

        if 影响行数 == 0:
            raise ValueError('库存不足')

        return 创建订单(商品编号, 数量)
```

生成的 SQL：

```sql
UPDATE 商店_商品 SET 库存 = 库存 - 2 WHERE id = 1 AND 库存 >= 2;
```

数据库保证这一条语句是原子的。`WHERE 库存 >= 数量` 和 `SET 库存 = 库存 - 数量` 在同一条语句里，不会有中间状态。

`影响行数` 是 0 就说明库存不够。比锁更轻，不用管事务隔离级别。

## 隔离级别的四个档

| 级别 | 脏读 | 不可重复读 | 幻读 |
|---|---|---|---|
| READ UNCOMMITTED | 可能 | 可能 | 可能 |
| READ COMMITTED | 不会 | 可能 | 可能 |
| REPEATABLE READ | 不会 | 不会 | 可能（MySQL 用间隙锁避免） |
| SERIALIZABLE | 不会 | 不会 | 不会 |

MySQL InnoDB 默认 **REPEATABLE READ**。Oracle、PostgreSQL 默认 READ COMMITTED。

### 各是什么

**脏读**：读到别人还没提交的数据。别人回滚了，你读到的是不存在的。

**不可重复读**：同一个事务里查两次，结果不一样（别人改了并提交了）。

**幻读**：同一个事务里查两次，行数变了（别人插入或删除了）。

### 实测差异

```sql
-- 会话 A
BEGIN;
SELECT 库存 FROM 商店_商品 WHERE id = 1;   -- 10

-- 会话 B
UPDATE 商店_商品 SET 库存 = 5 WHERE id = 1;
COMMIT;

-- 会话 A 再查
SELECT 库存 FROM 商店_商品 WHERE id = 1;
-- REPEATABLE READ 下还是 10
-- READ COMMITTED 下变成 5
```

REPEATABLE READ 下 A 看到的一直是事务开始时的快照。

## 查看和设置

```sql
SELECT @@transaction_isolation;

SET SESSION TRANSACTION ISOLATION LEVEL READ COMMITTED;
```

Django `settings.py`：

```python
DATABASES = {
    'default': {
        'OPTIONS': {
            'isolation_level': 'read committed',
        },
    }
}
```

## Django 的 atomic 怎么用

```python
from django.db import transaction

# 装饰器
@transaction.atomic
def 下单(...):
    ...

# 上下文管理器
def 下单(...):
    with transaction.atomic():
        ...

# 嵌套时用 savepoint
with transaction.atomic():          # 外层
    创建订单()
    try:
        with transaction.atomic():  # 内层，失败只回滚这一层
            扣优惠券()
    except 优惠券不足:
        pass      # 优惠券失败不影响订单
```

内层的 `atomic()` 会自动创建 SAVEPOINT，异常时只回滚到那个点。

## 一个容易忽略的点

`atomic` 只在**数据库层面**保证原子性。如果里面发了 HTTP 请求、发了消息队列，那些操作不会回滚。

```python
@transaction.atomic
def 下单(...):
    订单 = 创建订单()
    发送短信通知()      # 事务回滚了，短信已经发出去了
```

正确做法是事务提交后再做副作用：

```python
from django.db import transaction

def 下单(...):
    with transaction.atomic():
        订单 = 创建订单()
    # 出了 atomic 块，事务已提交
    发送短信通知(订单)
```

或者用 `transaction.on_commit()`：

```python
with transaction.atomic():
    订单 = 创建订单()
    transaction.on_commit(lambda: 发送短信通知(订单))
```

`on_commit` 里的回调只在事务真正提交后执行。回滚了就不执行。
""",
    标签=["MySQL", "事务", "并发"],
)

加(
    "MySQL 慢查询怎么定位",
    "django",
    "2025-04-22",
    """
商品详情页加载要 3 秒，接口没问题，是数据库慢。

## 一、打开慢查询日志

```sql
SET GLOBAL slow_query_log = 'ON';
SET GLOBAL long_query_time = 1;        -- 超过 1 秒记下来
SET GLOBAL slow_query_log_file = '/var/log/mysql/slow.log';

SHOW VARIABLES LIKE 'slow_query_log%';
SHOW VARIABLES LIKE 'long_query_time';
```

日志里长这样：

```
# Time: 2025-04-22T10:15:33
# Query_time: 3.024185  Lock_time: 0.000152  Rows_sent: 20  Rows_examined: 120000
SELECT 商品.*, 分类.名字 FROM 商品 LEFT JOIN 分类 ...
```

`Rows_examined: 120000` 但 `Rows_sent: 20` —— 扫了十二万行只返回二十行，典型的索引问题。

## 二、EXPLAIN 看计划

```sql
EXPLAIN SELECT 商品.*, 分类.名字
FROM 商品 LEFT JOIN 分类 ON 商品.分类_id = 分类.id
WHERE 商品.价格 > 50
ORDER BY 商品.创建时间 DESC
LIMIT 20;
```

```
+------+-------------+--------+------+---------------+---------+---------+------------------+-------+-----------------------------+
| id   | select_type | table  | type | possible_keys | key     | key_len | ref              | rows  | Extra                       |
+------+-------------+--------+------+---------------+---------+---------+------------------+-------+-----------------------------+
|  1   | SIMPLE      | 商品   | ALL  | idx_价格      | NULL    | NULL    | NULL             | 120000| Using where; Using filesort |
|  1   | SIMPLE      | 分类   | ref  | PRIMARY       | PRIMARY | 8       | 商店.商品.分类_id | 1     | NULL                        |
+------+-------------+--------+------+---------------+---------+---------+------------------+-------+-----------------------------+
```

两个问题：

1. `type: ALL` + `key: NULL` —— 商品表全扫
2. `Using filesort` —— 额外的排序

## 三、建对索引

查询条件是 `价格 > 50` + `ORDER BY 创建时间`：

```sql
CREATE INDEX idx_价格时间 ON 商店_商品 (价格, 创建时间);
```

再 EXPLAIN：

```
| 商品 | range | idx_价格时间 | 8 | NULL | 2400 | Using index condition |
```

`rows` 从 120000 降到 2400。但 `Using filesort` 可能还在 —— 因为 `价格` 是范围条件，`创建时间` 的排序用不上索引。

要让排序也用上索引，得把等值条件放前面：

```sql
-- 如果是按分类筛 + 按时间排序
CREATE INDEX idx_分类时间 ON 商店_商品 (分类_id, 创建时间);
```

这条索引对下面这个查询同时解决过滤和排序：

```sql
SELECT * FROM 商店_商品
WHERE 分类_id = 3
ORDER BY 创建时间 DESC
LIMIT 20;
```

**规则：等值条件在前，范围/排序条件在后。**

## 四、`Using index condition` 和 `Using where`

| Extra | 含义 |
|---|---|
| `Using index` | 覆盖索引，不用回表 |
| `Using index condition` | 索引下推，用索引过滤一部分 |
| `Using where` | 回表后再过滤 |
| `Using filesort` | 额外排序 |
| `Using temporary` | 用了临时表（GROUP BY 常见） |

看到 `Using filesort` 和 `Using temporary` 就该想办法消掉。

## 五、覆盖索引

```sql
-- 需要 名字、价格，索引里都有
CREATE INDEX idx_分类价格名字 ON 商店_商品 (分类_id, 价格, 名字);

SELECT 名字, 价格 FROM 商店_商品 WHERE 分类_id = 3;
```

Extra 变成 `Using index`，不回表。快很多。

但索引字段越多，占空间越大、写入越慢。只覆盖高频查询就够。

## 六、LIMIT 深分页

```sql
-- 慢：先扫 100020 行，扔掉 100000 行
SELECT * FROM 商店_商品 ORDER BY id LIMIT 100000, 20;

-- 快：用游标
SELECT * FROM 商店_商品 WHERE id > 100000 ORDER BY id LIMIT 20;
```

或者先查主键再关联：

```sql
SELECT 商品.* FROM 商店_商品
JOIN (SELECT id FROM 商店_商品 ORDER BY id LIMIT 100000, 20) AS 页 ON 商品.id = 页.id;
```

## 一个实战过程

问题：商品列表页 3 秒。

1. 打开慢查询日志 → 发现 SQL 扫 12 万行
2. `EXPLAIN` → `type: ALL`，没有可用索引
3. 看查询 → `WHERE 价格 > 50 ORDER BY 创建时间 DESC LIMIT 20`
4. 建 `(价格, 创建时间)` 复合索引 → 2400ms 降到 180ms
5. 还剩 `filesort` → 改成按分类筛 + 时间排序，建 `(分类_id, 创建时间)`
6. 最终 12ms

## Django 里怎么看

开发环境打 SQL 日志：

```python
LOGGING = {
    'loggers': {'django.db.backends': {'level': 'DEBUG', 'handlers': ['控制台']}},
}
```

或者 `connection.queries`：

```python
from django.db import connection, reset_queries

reset_queries()
list(商品表.objects.filter(价格__gt=50)[:20])
for 查询 in connection.queries:
    print(查询['time'], 查询['sql'][:100])
```

只能看到 Django 发的 SQL，慢在数据库内部的原因还得靠 MySQL 侧的日志和 EXPLAIN。
""",
    标签=["MySQL", "性能", "慢查询"],
)

# ══════════════════════════════════════ Linux / SSH（2025-05）
加(
    "SSH 除了登录服务器还能干什么",
    "linux-ssh",
    "2025-05-06",
    """
第一次登服务器用 `ssh 用户名@IP`，后来发现它能干的事不止这个。

## 一、免密登录

每次输密码麻烦。生成密钥对：

```bash
ssh-keygen -t ed25519 -C "我的笔记本"
```

一路回车，生成：

```
~/.ssh/id_ed25519       私钥，绝对不能外传
~/.ssh/id_ed25519.pub   公钥，随便给
```

把公钥传到服务器：

```bash
ssh-copy-id 用户名@服务器IP
```

Windows 上没这个命令，手动追加：

```bash
cat ~/.ssh/id_ed25519.pub | ssh 用户名@服务器IP "mkdir -p ~/.ssh && cat >> ~/.ssh/authorized_keys"
```

之后 `ssh 用户名@服务器IP` 直接进去。

## 二、配置文件省掉一长串参数

`~/.ssh/config`：

```
Host 商店
    HostName 47.107.31.94
    User root
    Port 22
    IdentityFile ~/.ssh/id_ed25519

Host 测试机
    HostName 192.168.31.50
    User deploy
```

之后：

```bash
ssh 商店
scp 文件.txt 商店:/var/www/
```

不用再记 IP 和用户名。

## 三、传文件

```bash
# 本地传服务器
scp 本地文件.txt 商店:/var/www/

# 服务器传本地
scp 商店:/var/log/nginx/error.log ./

# 整个目录
scp -r 本地目录 商店:/var/www/
```

`rsync` 更好用（增量传输，断了能续）：

```bash
rsync -avz --progress 本地目录/ 商店:/var/www/
```

注意目录后的斜杠：`本地目录/` 是「传目录里的内容」，`本地目录` 是「传目录本身」。

## 四、在服务器上跑一条命令

```bash
ssh 商店 "systemctl status nginx"
ssh 商店 "df -h"
ssh 商店 "tail -n 50 /var/log/nginx/error.log"
```

不用登录进去就能看状态。

配合 `for` 循环批量操作：

```bash
for 机 in 商店 测试机; do
  echo "=== $机 ==="
  ssh $机 "uptime"
done
```

## 五、端口转发

本地访问服务器的数据库：

```bash
ssh -L 3307:127.0.0.1:3306 商店
```

之后本地连 `127.0.0.1:3307` 就等于连服务器的 3306。数据库没对外开放端口也能连。

反过来把本地服务暴露给服务器：

```bash
ssh -R 8080:127.0.0.1:5173 商店
```

服务器上的 `localhost:8080` 就指向你本地的 5173。调试回调、webhook 的时候有用。

## 六、保持连接不断

网络不稳定时 SSH 会卡住，等几分钟才断。配一下：

```
Host *
    ServerAliveInterval 60
    ServerAliveCountMax 3
    TCPKeepAlive yes
```

每 60 秒发个心跳，三次没回应就断开。

## 七、免密 + 别名 + 一条命令 = 部署脚本

```bash
#!/bin/bash
set -e

ssh 商店 "
  cd /var/www/商店 &&
  git pull &&
  source venv/bin/activate &&
  pip install -r requirements.txt &&
  python manage.py migrate &&
  systemctl restart 商店
"
echo "部署完成"
```

## 安全建议

```bash
# 1. 禁用密码登录（先确认密钥能登再改！）
sudo nano /etc/ssh/sshd_config
# PasswordAuthentication no
sudo systemctl restart sshd

# 2. 换端口（降低扫描量）
# Port 2222

# 3. 限制用户
# AllowUsers deploy
```

**改之前一定先开另一个终端验证能用新配置登录**，否则会把自己锁在外面。

## 一个常见错误

```
Permissions 0644 for '/home/我/.ssh/id_ed25519' are too open.
```

私钥权限太大，SSH 拒绝使用。修：

```bash
chmod 600 ~/.ssh/id_ed25519
chmod 700 ~/.ssh
```
""",
    标签=["SSH", "Linux"],
)

加(
    "Linux 常用命令：从 Windows 过来最不适应的地方",
    "linux-ssh",
    "2025-05-12",
    """
## 一、没有盘符

```bash
/            根目录
/home/用户名 用户目录
/var/www/    网站文件一般放这
/etc/        配置
/var/log/    日志
/tmp/        临时文件
```

`cd ~` 回家目录，`cd -` 回上一个目录。

## 二、一切皆文件

```bash
# 看文件
cat 文件.txt
less 文件.txt        # 大文件用这个，能上下翻

# 看目录
ls -la               # -l 详细，-a 显示隐藏文件

# 找文件
find /var/www -name "*.log"
find . -type f -size +100M      # 大于 100MB 的文件

# 找内容
grep -r "库存不足" /var/www/     # 递归搜
grep -n "错误" 文件.log          # 带行号
```

## 三、权限是数字

```bash
ls -l
-rw-r--r--  1 用户 组  1024 Apr 22 10:00 文件.txt
drwxr-xr-x  2 用户 组  4096 Apr 22 10:00 目录/
```

九位分三组：**所有者 / 组 / 其他人**，每组三位 `rwx`。

| 数字 | 权限 |
|---|---|
| 4 | r 读 |
| 2 | w 写 |
| 1 | x 执行 |
| 7 | rwx |
| 6 | rw- |
| 5 | r-x |
| 4 | r-- |

```bash
chmod 644 文件.txt      # 所有者读写，其他人只读
chmod 755 脚本.sh       # 所有者读写执行，其他人读执行
chmod 600 私钥          # 只有所有者能读写

chown 用户名:组 文件    # 改所有者
```

`644` 是文件默认，`755` 是目录和可执行文件默认。

## 四、进程和端口

```bash
# 看进程
ps aux | grep python
ps -ef | grep nginx

# 实时看
top
htop          # 更好看，要装

# 看端口占用
ss -tulpn | grep 8000
netstat -tulpn | grep 8000

# 结束进程
kill 进程号
kill -9 进程号       # 强杀
```

`ss -tulpn` 那几个参数：`t` TCP、`u` UDP、`l` 监听、`p` 显示进程、`n` 不解析域名。

## 五、日志

```bash
tail -f /var/log/nginx/error.log     # 实时跟
tail -n 100 文件.log                  # 最后 100 行
head -n 50 文件.log

# 统计错误数
grep -c "ERROR" 文件.log

# 按时间筛
sed -n '/2025-05-12 10:/p' 文件.log
```

`tail -f` 是最常用的，`Ctrl+C` 退出。

## 六、磁盘和内存

```bash
df -h                    # 各分区使用率
du -sh *                 # 当前目录下每个东西多大
du -sh /var/log/*        # 日志目录
free -h                  # 内存
```

`df -h` 满了通常是日志没清理：

```bash
# 清空日志但保留文件（别直接 rm）
> /var/log/nginx/access.log
```

直接 `rm` 的话，正在写日志的进程还持有文件句柄，空间不释放。

## 七、后台跑任务

```bash
# 简单后台
nohup python app.py > app.log 2>&1 &

# 看后台任务
jobs
fg %1        # 调回前台

# 会话保持（断开 SSH 也不停）
tmux
screen -S 名字
```

`nohup ... &` 是基本做法。长期跑的服务还是用 `systemd` 管。

## 八、压缩解压

```bash
tar -czf 备份.tar.gz 目录/       # 打包压缩
tar -xzf 备份.tar.gz             # 解压
tar -tzf 备份.tar.gz | head      # 看内容不解压

zip -r 压缩.zip 目录/
unzip 压缩.zip -d 目标目录/
```

`c` 创建、`x` 解压、`z` gzip、`f` 指定文件名、`t` 列表、`v` 详细。

## 九、几个省事的

```bash
# 上一条命令的最后一个参数
cat 很长的路径/文件.txt
less !$              # 等于 less 很长的路径/文件.txt

# 历史命令搜索
Ctrl+R 然后输入关键词

# 快速回到行首行尾
Ctrl+A / Ctrl+E

# 清屏
Ctrl+L 或 clear

# 重复上一条命令
!!
```

## 十、Windows 转过来最不适应的三点

1. **路径用 `/` 不是 `\\`**
2. **大小写敏感**：`File.txt` 和 `file.txt` 是两个文件
3. **没有回收站**：`rm` 就是真删，`rm -rf` 尤其危险

对 `rm` 的谨慎：先 `ls` 确认要删的东西，再删。`rm -rf 目录/*` 打错一个字就没了。
""",
    标签=["Linux", "命令"],
)

加(
    "systemd 管理服务：让 Django 一直跑着",
    "linux-ssh",
    "2025-05-20",
    """
`python manage.py runserver` 只能调试用，关掉终端就停了，也不适合对外。

## 一个 unit 文件

`/etc/systemd/system/商店.service`：

```ini
[Unit]
Description=超市购物 APP 后端
After=network.target mysql.service

[Service]
Type=simple
User=www-data
Group=www-data
WorkingDirectory=/var/www/商店
Environment="PATH=/var/www/商店/venv/bin"
Environment="DJANGO_SETTINGS_MODULE=商店.settings"
ExecStart=/var/www/商店/venv/bin/gunicorn 商店.wsgi:application \
    --bind 127.0.0.1:8000 \
    --workers 4 \
    --timeout 60 \
    --access-logfile /var/log/商店/access.log \
    --error-logfile /var/log/商店/error.log
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

## 每段的意思

**`[Unit]`**

- `After=network.target mysql.service` —— 等网络和 MySQL 起来再启动
- `Wants=` / `Requires=` 是更强的依赖

**`[Service]`**

- `User` / `Group` —— 用哪个用户跑。**别用 root 跑 Web 服务**
- `WorkingDirectory` —— 工作目录，相对路径都相对它
- `Environment` —— 环境变量。`PATH` 设成 venv 的，这样 `ExecStart` 里能直接写 `gunicorn`
- `ExecStart` —— 启动命令。绝对路径，反斜杠换行
- `Restart=always` —— 崩了自动重启
- `RestartSec=5` —— 5 秒后重启

**`[Install]`**

- `WantedBy=multi-user.target` —— `systemctl enable` 时在哪个启动阶段启用

## 常用命令

```bash
sudo systemctl daemon-reload          # 改了 unit 文件后必须执行
sudo systemctl start 商店
sudo systemctl stop 商店
sudo systemctl restart 商店
sudo systemctl status 商店
sudo systemctl enable 商店            # 开机自启
sudo systemctl disable 商店

# 看日志
journalctl -u 商店 -n 100
journalctl -u 商店 -f                  # 实时跟
journalctl -u 商店 --since "10 minutes ago"
```

`daemon-reload` 最容易忘 —— 改了 unit 文件不执行，重启还是用旧的配置。

## 日志去哪了

unit 文件里没写 `StandardOutput` / `StandardError` 时，输出进 journal：

```bash
journalctl -u 商店 -f
```

要写到文件：

```ini
StandardOutput=append:/var/log/商店/out.log
StandardError=append:/var/log/商店/err.log
```

但 gunicorn 自己有日志参数，一般不用这个。

## 几个常见的失败原因

### 一、权限

```
Permission denied
```

`User=www-data` 但目录属于 root。要改：

```bash
sudo chown -R www-data:www-data /var/www/商店
```

### 二、找不到命令

```
ExecStart=/var/www/商店/venv/bin/gunicorn: No such file or directory
```

虚拟环境没建好，或者路径写错。检查：

```bash
ls -l /var/www/商店/venv/bin/gunicorn
```

### 三、模块找不到

```
ModuleNotFoundError: No module named '商店'
```

`WorkingDirectory` 不对，或者 `Environment=PATH` 没设 venv 的路径。

### 四、端口被占

```
[ERROR] Connection in use: ('127.0.0.1', 8000)
```

```bash
sudo ss -tulpn | grep 8000
```

有个旧进程还在。`systemctl stop` 之后确认端口释放了再启动。

### 五、启动成功但访问不了

`gunicorn` 绑的是 `127.0.0.1:8000`，外面访问不到是正常的 —— 应该由 Nginx 反向代理过来。要直接对外，绑 `0.0.0.0:8000`（不推荐，没有 Nginx 挡着）。

## 一个完整的部署流程

```bash
cd /var/www/商店
git pull
source venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py collectstatic --noinput
sudo systemctl restart 商店
sudo systemctl status 商店 --no-pager
```

写成脚本：

```bash
#!/bin/bash
set -e    # 任何一步失败就停

cd /var/www/商店
git pull
source venv/bin/activate
pip install -q -r requirements.txt
python manage.py migrate --noinput
python manage.py collectstatic --noinput
sudo systemctl restart 商店
sleep 2
sudo systemctl is-active 商店
```

`set -e` 很重要 —— 不加的话 `migrate` 失败还会继续重启服务，用着坏的代码跑。

## 一个替代方案

Docker 之后就不太需要手写 unit 了，`docker compose up -d` 自带重启策略：

```yaml
services:
  商店:
    restart: always
```

但 systemd 仍然是「管宿主机上的进程」的标准方式，Nginx、MySQL 这些也是它在管。
""",
    标签=["systemd", "部署", "Linux"],
)

# ══════════════════════════════════════ Nginx（2025-06）
加(
    "Nginx 反向代理：从一台机器跑两个站说起",
    "nginx",
    "2025-06-04",
    """
一台服务器，一个公网 IP，想同时跑「商店」和另一个站。Nginx 按域名分流。

## 架构

```
                     ┌──────────────┐
用户 → 80/443 →      │    Nginx     │
                     └──────┬───────┘
                            │
                ┌───────────┴───────────┐
                ▼                       ▼
        127.0.0.1:8000          127.0.0.1:8001
        商店后端                另一个站
```

## 两个 server 块

`/etc/nginx/sites-available/商店`：

```nginx
server {
    listen 80;
    server_name 商店.example.com;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

`/etc/nginx/sites-available/另一个站`：

```nginx
server {
    listen 80;
    server_name 另一个.example.com;

    location / {
        proxy_pass http://127.0.0.1:8001;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
```

软链接启用：

```bash
sudo ln -s /etc/nginx/sites-available/商店 /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx
```

`nginx -t` 检查语法，**改完一定先测**。

## 那几个 proxy_set_header 为什么必要

不传的话，后端收到的是：

- `Host: 127.0.0.1:8000` —— 后端以为是本机
- `X-Real-IP` 为空 —— 日志里全是你自己的 IP

Django 里想拿真实 IP：

```python
真实IP = 请求.META.get('HTTP_X_REAL_IP') or 请求.META.get('REMOTE_ADDR')
```

`X-Forwarded-Proto` 让 Django 知道原始请求是 http 还是 https，影响 `request.is_secure()` 和生成的绝对 URL。

Django 要信任这个头：

```python
# settings.py
USE_X_FORWARDED_HOST = True
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
```

## 静态文件交给 Nginx

Django 自己发静态文件很慢，也没必要。

```python
# settings.py
STATIC_ROOT = BASE_DIR / '静态收集'
```

```bash
python manage.py collectstatic
```

Nginx：

```nginx
server {
    listen 80;
    server_name 商店.example.com;

    location /静态/ {
        alias /var/www/商店/静态收集/;
        expires 30d;
        add_header Cache-Control "public, immutable";
    }

    location /上传/ {
        alias /var/www/商店/上传/;
        expires 7d;
    }

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

`alias` 和 `root` 的区别：

```nginx
location /静态/ { alias /var/www/静态收集/; }   # /静态/a.css → /var/www/静态收集/a.css
location /静态/ { root  /var/www; }             # /静态/a.css → /var/www/静态/a.css
```

`alias` 替换掉 location 那段，`root` 是拼在后面。

## gzip 压缩

```nginx
gzip on;
gzip_types text/plain text/css application/json application/javascript text/xml application/xml;
gzip_min_length 1024;
gzip_comp_level 6;
```

CSS 和 JS 一般能压到三分之一。

## 上传大小限制

```nginx
client_max_body_size 20M;
```

默认 1M，上传商品图片超过就报：

```
413 Request Entity Too Large
```

这个错误来自 Nginx，Django 的日志里看不到，容易误以为是代码问题。

## 超时

```nginx
proxy_connect_timeout 10s;
proxy_send_timeout 60s;
proxy_read_timeout 60s;
```

导出大报表超过 60 秒会被 Nginx 断开，报 `504 Gateway Time-out`。按需调大。

## 一个真实的坑

`proxy_pass` 末尾有没有斜杠，行为不同：

```nginx
# 有斜杠：/接口/商品 → http://127.0.0.1:8000/商品
location /接口/ { proxy_pass http://127.0.0.1:8000/; }

# 没斜杠：/接口/商品 → http://127.0.0.1:8000/接口/商品
location /接口/ { proxy_pass http://127.0.0.1:8000; }
```

前端和后端都按 `/接口/` 前缀写，结果 Nginx 把前缀剥掉了，后端 404。

**统一原则**：Nginx 剥前缀，后端就不要带前缀；Nginx 不剥，后端就要带。两边说清楚。

## 验证

```bash
sudo nginx -t
sudo systemctl reload nginx

# 本地模拟 Host 访问
curl -H "Host: 商店.example.com" http://127.0.0.1/

# 看 Nginx 日志
sudo tail -f /var/log/nginx/access.log
sudo tail -f /var/log/nginx/error.log
```
""",
    标签=["Nginx", "反向代理", "部署"],
)

加(
    "Nginx 配 HTTPS：证书和那几个安全头",
    "nginx",
    "2025-06-12",
    """
HTTP 明文传输，登录时密码是裸的。配 HTTPS。

## 用 certbot 申请免费证书

```bash
sudo apt install certbot python3-certbot-nginx
sudo certbot --nginx -d 商店.example.com
```

certbot 会自动改 Nginx 配置，加上证书路径和 443 监听。到期自动续期（systemd timer）。

手动续期测试：

```bash
sudo certbot renew --dry-run
```

## 手写的完整配置

```nginx
# HTTP 全部跳 HTTPS
server {
    listen 80;
    server_name 商店.example.com;
    return 301 https://$host$request_uri;
}

server {
    listen 443 ssl http2;
    server_name 商店.example.com;

    ssl_certificate     /etc/letsencrypt/live/商店.example.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/商店.example.com/privkey.pem;

    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers ECDHE-ECDSA-AES128-GCM-SHA256:ECDHE-RSA-AES128-GCM-SHA256;
    ssl_prefer_server_ciphers off;

    ssl_session_cache shared:SSL:10m;
    ssl_session_timeout 1d;

    add_header Strict-Transport-Security "max-age=31536000" always;
    add_header X-Content-Type-Options "nosniff" always;
    add_header X-Frame-Options "DENY" always;
    add_header Referrer-Policy "strict-origin-when-cross-origin" always;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

## 每个头的用处

**`Strict-Transport-Security`（HSTS）**

告诉浏览器「以后访问这个域名一律用 HTTPS」，有效期一年。防止降级攻击。

**`X-Content-Type-Options: nosniff`**

禁止浏览器猜 MIME 类型。防止把 `.md` 文件当 HTML 执行。

**`X-Frame-Options: DENY`**

禁止别的站用 iframe 嵌入你的页面。防点击劫持。

**`Referrer-Policy`**

从你的页面跳到外站时，带多少来源信息。`strict-origin-when-cross-origin` 是跨站只带域名，不带具体路径。

## Django 侧要配的

```python
# settings.py
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
USE_X_FORWARDED_HOST = True

# 只在生产开
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
CSRF_TRUSTED_ORIGINS = ['https://商店.example.com']

SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_CONTENT_TYPE_NOSNIFF = True
```

`CSRF_TRUSTED_ORIGINS` 不配的话，表单提交会报：

```
CSRF verification failed. Request aborted.
Forbidden (403)
Origin checking failed - https://商店.example.com does not match any trusted origins.
```

Django 4.0+ 之后必须显式列出，因为 HTTPS 下的 `Origin` 头检查更严。

## 一个坑：mixed content

页面上有 HTTP 的图片，浏览器会拦：

```
Mixed Content: The page at 'https://...' was loaded over HTTPS,
but requested an insecure image 'http://...'. This request has been blocked.
```

Django 里写成协议相对或者用 `{% static %}`：

```html
<!-- 不要 -->
<img src="http://商店.example.com/静态/图.png">

<!-- 用 -->
<img src="{% static '图.png' %}">
```

## 又一个坑：证书过期

certbot 自动续期失败（比如 80 端口被防火墙挡了），证书过期后浏览器直接拦截。

监控：

```bash
echo | openssl s_client -servername 商店.example.com -connect 商店.example.com:443 2>/dev/null \
  | openssl x509 -noout -dates
```

输出：

```
notBefore=Jun  1 00:00:00 2025 GMT
notAfter=Aug 30 00:00:00 2025 GMT
```

定期看一眼。或者写个脚本检查剩余天数，少于 14 天就报警。

## 验证配置

```bash
sudo nginx -t
sudo systemctl reload nginx

# 看证书和头
curl -I https://商店.example.com/
```

输出里应该有：

```
strict-transport-security: max-age=31536000
x-content-type-options: nosniff
x-frame-options: DENY
```

在线检查：`ssllabs.com/ssltest/` 能给个评级，顺便指出配置问题。
""",
    标签=["Nginx", "HTTPS", "安全"],
)

加(
    "Nginx 的同源策略和 CORS：为什么开发时好好的上线就报错",
    "接口联调",
    "2025-06-20",
    """
前端 `https://商店.example.com`，接口 `https://api.example.com`。上线后全部请求失败。

```
Access to fetch at 'https://api.example.com/商品/' from origin 'https://商店.example.com'
has been blocked by CORS policy: No 'Access-Control-Allow-Origin' header is present.
```

## 同源的定义

协议 + 域名 + 端口，三者全相同才算同源。

| 地址 A | 地址 B | 同源 |
|---|---|---|
| `https://a.com/x` | `https://a.com/y` | 是（路径不影响） |
| `https://a.com` | `http://a.com` | 否（协议） |
| `https://a.com` | `https://b.com` | 否（域名） |
| `https://a.com` | `https://a.com:8443` | 否（端口） |
| `https://a.com` | `https://api.a.com` | 否（子域名也算不同） |

## 为什么开发时没问题

开发时前端 `localhost:5173`，Vite 代理把请求转发到 `127.0.0.1:8000`。**对浏览器来说请求是同源的**（都是 `localhost:5173`），不涉及 CORS。

上线后如果前端和后端分属不同域名，代理没了，就是真跨域。

## 解法一：合到一个域名下（推荐）

```
https://商店.example.com/          → 前端静态文件
https://商店.example.com/接口/     → 转发到后端
```

Nginx：

```nginx
server {
    listen 443 ssl http2;
    server_name 商店.example.com;

    root /var/www/商店前端/dist;
    index index.html;

    # 前端路由，找不到文件就回 index.html
    location / {
        try_files $uri $uri/ /index.html;
    }

    # 接口转发
    location /接口/ {
        proxy_pass http://127.0.0.1:8000/;    # 注意末尾斜杠，剥掉 /接口
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
```

前端请求写 `/接口/商品/`，实际到后端是 `/商品/`。同源，没有 CORS。

## 解法二：后端开 CORS

真要分域名，后端要允许。

Django：

```bash
pip install django-cors-headers
```

```python
INSTALLED_APPS = [
    'corsheaders',
    ...
]

MIDDLEWARE = [
    'corsheaders.middleware.CorsMiddleware',   # 要放在 CommonMiddleware 之前
    'django.middleware.common.CommonMiddleware',
    ...
]

CORS_ALLOWED_ORIGINS = [
    'https://商店.example.com',
]

CORS_ALLOW_CREDENTIALS = True     # 允许带 cookie

CSRF_TRUSTED_ORIGINS = [
    'https://商店.example.com',
]
```

**三个都配**：`CORS_ALLOWED_ORIGINS`（允许来源）、`CORS_ALLOW_CREDENTIALS`（允许 cookie）、`CSRF_TRUSTED_ORIGINS`（Django 的 CSRF 检查）。

Koa / Express：

```js
app.use(cors({
  origin: 'https://商店.example.com',
  credentials: true
}))
```

## 预检请求（OPTIONS）

非简单请求会先发一个 `OPTIONS` 预检：

- 简单请求：`GET` / `HEAD` / `POST`，且 `Content-Type` 只能是三种之一
- 其他都触发预检：`PUT`、`DELETE`、自定义头、`application/json`

预检失败的表现是「请求根本没发出去」，Network 面板里只有一个红色的 OPTIONS。

Nginx 直接返回（不走后端）：

```nginx
location /接口/ {
    if ($request_method = OPTIONS) {
        add_header Access-Control-Allow-Origin "https://商店.example.com" always;
        add_header Access-Control-Allow-Methods "GET, POST, PUT, DELETE, OPTIONS" always;
        add_header Access-Control-Allow-Headers "Content-Type, Authorization, X-CSRFToken" always;
        add_header Access-Control-Allow-Credentials "true" always;
        add_header Access-Control-Max-Age 86400 always;
        return 204;
    }

    proxy_pass http://127.0.0.1:8000/;
}
```

## `Allow-Origin` 不能写 `*`

带 cookie 的请求，`Access-Control-Allow-Origin` 必须是具体域名，不能是 `*`。

```
The value of the 'Access-Control-Allow-Origin' header in the response must not be
the wildcard '*' when the request's credentials mode is 'include'.
```

浏览器直接拒绝。

## 一个容易忽略的点

CORS 是**浏览器**的限制，不是服务器的。用 `curl` 或 Postman 请求完全没有 CORS 问题 —— 所以「我本地 curl 能通」不代表浏览器能通。

## 排查顺序

1. F12 → Network，看请求是「没发出去」还是「发了但被拦」
2. 没发出去 → 预检失败，看 OPTIONS 的响应头
3. 发了被拦 → 看响应里有没有 `Access-Control-Allow-Origin`
4. 有头但值不对 → 检查是不是 `*`（带 cookie 时不接受）
5. 头都对但仍失败 → 检查 `credentials` 配置两边是否一致

## 最简单的做法

**前后端同域部署**。一个域名，前端静态文件 + 接口都在 `/接口/` 下。这样完全避免 CORS，也不用管预检和 cookie 的那些细节。
""",
    标签=["CORS", "Nginx", "联调"],
)

输出 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_清单_06.json")
with open(输出, "w", encoding="utf-8") as f:
    json.dump(清单, f, ensure_ascii=False, indent=2)

print(f"生成 {输出}")
总 = 0
for 项 in 清单:
    字 = len(re.sub(r"\s", "", 项["正文"]))
    总 += 字
    print(f"  {项['日期']}  {项['分类']:12} {字:5}字  {项['标题']}")
print(f"\n共 {len(清单)} 篇，{总} 字")
