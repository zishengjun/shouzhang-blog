# -*- coding: utf-8 -*-
"""第三十二批：补 CI-CD / Git / Linux / React-Next / 构建工具（各 9 篇）。

注意：正文里的 Lua / 多行字符串一律用 "\n".join([...]) 拼，
不要用三引号，以免和外层 r\"\"\" 冲突。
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


# ══════════════ CI/CD（9 → 11）
加(
    "测试报告和覆盖率：让 CI 的结果看得懂",
    "ci-cd",
    "2026-01-10",
    r"""
CI 挂了，日志里几百行文件列表 —— 到底哪个测试错了？

## 一、pytest 的输出

```bash
pytest tests/ -v
```

```
tests/test_商品.py::test_列表 PASSED                            [ 20%]
tests/test_商品.py::test_详情 PASSED                            [ 40%]
tests/test_订单.py::test_下单 FAILED                            [ 60%]
tests/test_订单.py::test_取消 PASSED                            [ 80%]
```

失败的会带栈。

## 二、JUnit XML：CI 能解析的格式

```bash
pytest tests/ --junitxml=报告.xml
```

```yaml
- name: 跑测试
  run: pytest tests/ --junitxml=报告.xml

- name: 上传测试报告
  uses: actions/upload-artifact@v4
  if: always()          # 失败也要上传
  with:
    name: 测试报告
    path: 报告.xml
```

`if: always()` 很关键 —— 不加的话测试失败时这一步不执行，报告拿不到。

GitHub 会把 XML 里的失败渲染成 PR 上的注解（哪个文件哪一行）。

## 三、覆盖率

```bash
pip install pytest-cov
pytest tests/ --cov=商品 --cov=订单 --cov-report=xml:覆盖率.xml --cov-report=term
```

```
Name            Stmts   Miss  Cover
商品/views.py     120     18    85%
订单/views.py     200     90    55%
TOTAL             320    108    66%
```

上传到 Codecov 或 Coveralls：

```yaml
- name: 上传覆盖率
  uses: codecov/codecov-action@v4
  with:
    files: ./覆盖率.xml
    fail_ci_if_error: false
```

## 四、覆盖率多少才够

**别追求 100%。**

| 覆盖对象 | 目标 |
|---|---|
| 核心业务逻辑（算价、库存、状态转换） | 80%+ |
| 视图/接口 | 60%+ |
| 模型（ORM 定义的 getter） | 不用测 |
| 迁移文件 | 不用测 |
| 配置、常量 | 不用测 |

**「覆盖率高但测试没意义」比「覆盖率低但测了关键路径」更糟。**

## 五、一个实际的配置

```ini
# pytest.ini / pyproject.toml
[tool.pytest.ini_options]
testpaths = ["tests"]
python_files = ["test_*.py"]
addopts = [
    "-v",
    "--strict-markers",
    "--cov=商品 --cov=订单 --cov=购物车 --cov=账户",
    "--cov-report=term-missing",
    "--cov-report=xml:覆盖率.xml",
    "--cov-fail-under=60",
]
```

`--cov-fail-under=60` 让覆盖率低于 60% 时 CI 失败。

**`term-missing`** 会列出「哪几行没被覆盖」：

```
订单/views.py    200     90    55%   45-52, 78-96, 120-145
```

## 六、前端测试报告

Vitest：

```bash
npm run test -- --reporter=junit --outputFile=前端报告.xml
```

```yaml
- run: npm run test -- --reporter=junit --outputFile=前端报告.xml
- uses: actions/upload-artifact@v4
  if: always()
  with:
    name: 前端测试报告
    path: 前端报告.xml
```

覆盖率：

```bash
npm run test -- --coverage
```

## 七、在 PR 里显示结果

```yaml
- name: 测试结果注释
  uses: EnricoMi/publish-unit-test-result-action@v2
  if: always()
  with:
    files: 报告.xml
```

PR 里会出现一个表格：

```
✓ 38 passed   ✗ 2 failed   ⊘ 0 skipped
```

## 八、几个坑

### 一、本地能过 CI 不过

多半是「环境不同」：

- 时区（CI 是 UTC）
- 数据库版本
- 环境变量
- 文件系统大小写敏感（Linux 敏感，Windows 不敏感）

```bash
# 本地模拟 CI 的时区
TZ=UTC pytest tests/
```

**排查方法**：在 CI 里加一步打印环境信息。

```yaml
- run: |
    date
    python --version
    pip list
```

### 二、测试顺序依赖

```python
# test_a.py
def test_创建():
    全局数据 = {...}

# test_b.py
def test_读():
    assert 全局数据 is not None     # 依赖于 test_a 先跑
```

单独跑 `pytest tests/test_b.py` 就挂。

```bash
# 检查：每个测试单独跑一遍
for f in tests/test_*.py; do pytest "$f" || echo "失败：$f"; done
```

### 三、覆盖率虚高

```python
def 算价(商品, 数量):
    if 数量 < 0:
        raise ValueError('数量不能为负')
    return 商品.价格 * 数量


def test_算价():
    算价(商品, 2)
    # 覆盖率 100%（除了 raise 那行）
    # 但没测负数的情况
```

覆盖率只看「这行执行过」，不看「是否验证了结果」。

### 四、`--cov` 包含了迁移文件

```bash
--cov=商品
```

会把 `商品/migrations/` 也算进去，覆盖率被拉低。

```ini
omit = [
    "*/migrations/*",
    "*/tests/*",
    "*/venv/*",
    "manage.py",
]
```

## 九、一个完整的 workflow

```yaml
name: 测试

on: [push, pull_request]

jobs:
  测试:
    runs-on: ubuntu-latest
    services:
      mysql:
        image: mysql:8.0
        env:
          MYSQL_ROOT_PASSWORD: root
          MYSQL_DATABASE: 测试
        ports: ['3306:3306']
        options: --health-cmd="mysqladmin ping -h localhost" --health-interval=5s --health-retries=10

    env:
      DATABASE_HOST: 127.0.0.1
      DATABASE_NAME: 测试
      DATABASE_USER: root
      DATABASE_PASSWORD: root
      TZ: Asia/Shanghai

    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: '3.12', cache: 'pip' }
      - run: pip install -r requirements.txt

      - name: 跑测试
        run: pytest tests/ --junitxml=报告.xml

      - name: 上传报告
        uses: actions/upload-artifact@v4
        if: always()
        with:
          name: 测试报告
          path: |
            报告.xml
            覆盖率.xml

      - name: PR 注释
        uses: EnricoMi/publish-unit-test-result-action@v2
        if: always()
        with:
          files: 报告.xml

      - name: 覆盖率
        uses: codecov/codecov-action@v4
        if: always()
        with:
          files: ./覆盖率.xml
```

## 十、一个反思

最早我的 CI 只输出「FAILED」加一堆栈 —— 每次都要滚半天日志找是哪个测试错了。

加了 JUnit XML + PR 注释之后，PR 页面直接显示「2 个失败，在 test_订单.py::test_下单」，点进去就是栈。

**报告的价值是「一眼看出哪里错了」，不是「记录所有信息」。**
""",
    标签=["CI/CD", "测试报告", "覆盖率"],
)

加(
    "CI 的并发和超时：别让流水线卡住",
    "ci-cd",
    "2026-01-15",
    r"""
两个 PR 同时推，CI 排了半小时。

## 一、并发组：同一个 PR 只跑最新的

```yaml
concurrency:
  group: ${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: true
```

推了三次提交，前两次的 CI 会被取消，只跑最新的。

`group` 的组成：

| 写法 | 效果 |
|---|---|
| `${{ github.workflow }}-${{ github.ref }}` | 同一个分支只跑一个 |
| `${{ github.workflow }}-${{ github.event.pull_request.number }}` | 同一个 PR 只跑一个 |
| `${{ github.workflow }}` | 全局只跑一个（部署用） |

## 二、部署要串行

```yaml
name: 部署
on:
  push:
    branches: [main]

concurrency:
  group: 部署生产
  cancel-in-progress: false      # 不要取消正在进行的部署
```

`cancel-in-progress: false` —— 部署中途被取消可能留下半新半旧的状态。

新的一次部署会排队等上一次完成。

## 三、超时

```yaml
jobs:
  测试:
    runs-on: ubuntu-latest
    timeout-minutes: 20          # 整个 job 最长 20 分钟
    steps:
      - run: pytest tests/
        timeout-minutes: 10      # 单步最长 10 分钟
```

**默认超时是 6 小时。** 一个卡住的测试能耗掉你半天的额度。

## 四、卡住的常见原因

### 一、等一个不会来的输入

```python
# 测试里有 input()
答案 = input('继续吗？')
```

CI 里没人输入 → 永远卡住。

### 二、网络请求没有超时

```python
import requests
requests.get('https://某个不通的地址')      # 默认没有超时
```

```python
requests.get('https://...', timeout=5)      # 加上
```

### 三、数据库连接没释放

```python
连接 = 池.getConnection()
# 忘了 release()
```

后面的测试等连接，等到超时。

### 四、服务没起来就测

```yaml
- run: python manage.py test
```

`services` 里的 MySQL 还没就绪 → 测试连不上 → 重试 → 卡住。

**用 `options` 加健康检查**（前面写过）。

## 五、矩阵构建的并发

```yaml
strategy:
  matrix:
    python-version: ['3.10', '3.11', '3.12']
    fail-fast: false
```

三个版本**并行**跑，不是串行。

GitHub 免费版同时能跑 20 个 job。矩阵 3×2=6 个也没问题。

`fail-fast: true`（默认）时，一个失败其他会被取消 —— 想看到全部结果就设 `false`。

## 六、自托管 runner

GitHub 托管的 runner 每次都是新机器（要重新装环境）。

自托管可以复用环境：

```bash
# 装 runner
./config.sh --url https://github.com/我/商店 --token XXX
./run.sh
```

```yaml
jobs:
  测试:
    runs-on: [self-hosted, linux]
```

**优点**：环境常驻、速度快、可以访问内网。

**缺点**：要自己维护、有安全风险（PR 里的代码会在你的机器上跑）。

**只对可信的仓库用自托管** —— 公开仓库的 PR 可能包含恶意代码。

## 七、一个实际的优化

原来的配置：

```yaml
on:
  push:
    branches: ['**']        # 所有分支都跑
  pull_request:
```

问题：推分支跑一次、开 PR 又跑一次 —— 重复。

改成：

```yaml
on:
  push:
    branches: [main]        # 只有 main 直接推时跑
  pull_request:
    branches: [main]        # PR 时跑
```

分支上开发时只在 PR 里跑。

## 八、跳过 CI

```bash
git commit -m "改文档 [skip ci]"
```

提交信息里带 `[skip ci]`（或 `[ci skip]`、`[no ci]`）时 GitHub Actions 会跳过。

适合「只改 README」这种不需要测的改动。

```yaml
# 或者按路径跳过
on:
  push:
    paths-ignore:
      - '**.md'
      - 'docs/**'
```

**`paths-ignore` 更可控** —— 不依赖提交信息。

## 九、一个完整的配置

```yaml
name: 检查与部署

on:
  push:
    branches: [main]
    paths-ignore: ['**.md']
  pull_request:
    branches: [main]

concurrency:
  group: ${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: ${{ github.event_name == 'pull_request' }}

jobs:
  检查:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    strategy:
      fail-fast: false
      matrix:
        python-version: ['3.11', '3.12']
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: ${{ matrix.python-version }}
          cache: 'pip'
      - run: pip install -r requirements.txt
      - run: ruff check .
      - run: pytest tests/ --junitxml=报告.xml
        timeout-minutes: 10
      - uses: actions/upload-artifact@v4
        if: always()
        with:
          name: 报告-${{ matrix.python-version }}
          path: 报告.xml

  部署:
    needs: 检查
    if: github.ref == 'refs/heads/main' && github.event_name == 'push'
    runs-on: ubuntu-latest
    timeout-minutes: 20
    concurrency:
      group: 部署生产
      cancel-in-progress: false
    environment: 生产
    steps:
      - uses: actions/checkout@v4
      - run: ./部署.sh
        timeout-minutes: 15
```

关键几处：

- PR 的 CI 会被新提交取消（`cancel-in-progress` 条件表达式）
- 部署不会被打断
- 每层都有超时
- 矩阵并行测两个 Python 版本

## 十、一个反思

最早我没配并发 —— 一个 PR 推了五次，CI 排队跑五次，第三次的提交早就过时了。

加 `concurrency` 之后只跑最新的，等待时间从 25 分钟变成 4 分钟。

**CI 的「快」不只是「每步快」，还包括「别跑不需要跑的」。**
""",
    标签=["CI/CD", "并发", "超时"],
)

# ══════════════ Git（9 → 11）
加(
    "Git 的 hooks：提交前自动检查",
    "git",
    "2026-02-06",
    r"""
提交前跑一遍 lint，别让格式问题进仓库。

## 一、hook 是什么

`.git/hooks/` 目录下有一些 `.sample` 文件：

```bash
ls .git/hooks/
# applypatch-msg.sample      pre-push.sample
# commit-msg.sample          pre-rebase.sample
# post-update.sample         pre-receive.sample
# pre-applypatch.sample      prepare-commit-msg.sample
# pre-commit.sample          update.sample
```

去掉 `.sample` 后缀就生效。

## 二、常用的四个

| hook | 时机 |
|---|---|
| `pre-commit` | `git commit` 之前（能阻止提交） |
| `commit-msg` | 编辑完提交信息后 |
| `pre-push` | `git push` 之前 |
| `post-merge` | `git merge` 之后 |

## 三、手写一个 pre-commit

```bash
#!/bin/bash
# .git/hooks/pre-commit

echo "跑 lint…"
if ! npm run lint --silent; then
    echo "❌ lint 不通过，提交已取消"
    exit 1
fi

echo "跑类型检查…"
if ! npm run type-check --silent; then
    echo "❌ 类型检查不通过，提交已取消"
    exit 1
fi

echo "✅ 检查通过"
exit 0
```

```bash
chmod +x .git/hooks/pre-commit
```

**`exit 1` 会取消提交。**

## 四、用 husky 管理

手写的 hook 在 `.git/hooks/` 里 —— **不随仓库分发**（`.git` 不进版本控制）。

husky 解决这个问题：

```bash
npm i -D husky
npx husky init
```

生成 `.husky/pre-commit`：

```bash
npm run lint
npm run type-check
```

`package.json` 里加：

```json
{
  "scripts": {
    "prepare": "husky"
  }
}
```

`prepare` 在 `npm install` 时执行 —— 新克隆的人会自动装上 hook。

## 五、lint-staged：只查改动的文件

```bash
npm i -D lint-staged
```

```json
{
  "lint-staged": {
    "*.{ts,vue,js}": ["eslint --fix", "prettier --write"],
    "*.css": ["stylelint --fix", "prettier --write"],
    "*.md": ["prettier --write"]
  }
}
```

```bash
# .husky/pre-commit
npx lint-staged
```

**只检查暂存区里的文件** —— 改三个文件就只查三个，不是查整个项目。

大项目上从 40 秒降到 2 秒。

## 六、commit-msg：规范提交信息

```bash
# .husky/commit-msg
npx --no -- commitlint --edit "$1"
```

```bash
npm i -D @commitlint/cli @commitlint/config-conventional
```

```js
// commitlint.config.js
export default {
  extends: ['@commitlint/config-conventional'],
  rules: {
    'type-enum': [2, 'always', [
      'feat',      // 新功能
      'fix',       // 修 bug
      'docs',      // 文档
      'style',     // 格式（不影响逻辑）
      'refactor',  // 重构
      'perf',      // 性能
      'test',      // 测试
      'chore',     // 杂项
    ]],
  },
}
```

合法：

```
feat(优惠券): 支持满减和折扣
fix(购物车): 合计没算折扣
docs: 补充部署说明
```

不合法：

```
改了点东西          ← 没有 type
```

## 七、pre-push：推之前跑测试

```bash
# .husky/pre-push
npm run test --silent
```

代价是每次推都跑一遍测试 —— 慢。**只对关键分支用**：

```bash
#!/bin/bash
分支=$(git rev-parse --abbrev-ref HEAD)
if [ "$分支" = "main" ]; then
    npm run test
fi
```

## 八、一个实际的配置

```json
{
  "scripts": {
    "prepare": "husky",
    "lint": "eslint .",
    "type-check": "vue-tsc --noEmit",
    "test": "vitest run"
  },
  "lint-staged": {
    "*.{ts,vue}": ["eslint --fix", "prettier --write"],
    "*.{css,md,json}": ["prettier --write"]
  },
  "devDependencies": {
    "husky": "^9.0.0",
    "lint-staged": "^15.0.0"
  }
}
```

```
.husky/
├─ pre-commit      → npx lint-staged
└─ commit-msg      → npx --no -- commitlint --edit "$1"
```

## 九、几个坑

### 一、hook 不生效

```bash
git config core.hooksPath
# 如果输出不是 .git/hooks，说明被改过
```

husky 会改这个配置。用了 husky 就别手动改。

### 二、Windows 上权限

`.git/hooks/pre-commit` 在 Windows 上可能没有执行权限。

husky 会生成 `.husky/_/` 里的 sh 文件，用 `sh` 执行 —— 不受 Windows 权限影响。

### 三、紧急情况绕过

```bash
git commit --no-verify -m "紧急修复"
git push --no-verify
```

`--no-verify` 跳过 hook。

**只用于真紧急** —— 绕过的检查会在 CI 里再跑一次，那边不过还是要改。

### 四、hook 跑得太慢

```bash
# 每次都跑全量 lint 和全量测试
npm run lint      # 40 秒
npm run test      # 3 分钟
```

提交要等 4 分钟 —— 人就不愿意提交了。

**改成 lint-staged（只查改动）+ 不在 pre-commit 跑测试**（测试交给 CI）。

## 十、一个反思

最早我不用 hook，靠「记得跑 lint」。

结果就是：忘了 → 推上去 → CI 挂 → 改 → 再推。

加了 pre-commit 之后，本地就拦住了。**把检查放在「提交时」比放在「CI 里」反馈更快**（几秒 vs 几分钟）。
""",
    标签=["Git", "hooks", "自动化"],
)

加(
    "Git 的分支策略：小团队怎么定",
    "git",
    "2026-02-14",
    r"""
看过 Git Flow、GitHub Flow、GitLab Flow —— 最后选了最简单的。

## 一、Git Flow（分支多）

```
main      ─── 发布版本
develop   ─── 开发主线
feature/* ─── 功能
release/* ─── 发布准备
hotfix/*  ─── 紧急修复
```

**优点**：职责清晰，适合「有明确版本发布」的项目。

**缺点**：分支多、合并复杂。小团队里 `develop` 经常和 `main` 不同步。

## 二、GitHub Flow（最简单）

```
main      ─── 始终可部署
feature/* ─── 功能，做完合回 main
```

流程：

```bash
git checkout -b 功能/优惠券
# 写代码
git commit -m "feat: 优惠券"
git push -u origin 功能/优惠券
# 开 PR → 审查 → 合并 → 部署
```

**优点**：简单，一条主线。

**缺点**：需要「main 永远可部署」的纪律 + 完善的 CI。

## 三、GitLab Flow（加环境分支）

```
main        ─── 开发
预发        ─── 从 main 合入，部署到预发
生产        ─── 从预发合入，部署到生产
```

适合「多个环境要分别控制上线时机」。

## 四、我选的：GitHub Flow + 发布标签

```
main      ─── 始终可部署，每次合并自动部署到预发
feature/* ─── 功能分支
tag v1.2.0 ─── 手动打标，部署到生产
```

流程：

```bash
# 1. 开分支
git checkout -b 功能/优惠券

# 2. 写、提交、推
git add -A
git commit -m "feat(优惠券): 支持满减和折扣"
git push -u origin 功能/优惠券

# 3. 开 PR，CI 通过，审查通过，合并

# 4. main 合并后自动部署预发

# 5. 验证 OK，打标签
git checkout main
git pull
git tag -a v1.2.0 -m "优惠券功能"
git push --tags

# 6. 标签触发生产部署
```

好处：

- **生产上线时机由人控制**（打标签），不是「合并就上线」
- **标签能追溯** —— 出问题知道对应哪个版本
- 只一条主线，不用维护 `develop`

## 五、分支命名

```bash
功能/优惠券
修复/购物车合计
文档/部署说明
重构/订单模块
```

前缀 + 简短描述，用中文或英文都行（团队统一）。

**别用**：

```
dev
test
张三的分支
fix
```

看不出在做什么。

## 六、提交信息

```
类型(范围): 简短描述

详细说明（可选）

关联：PR #123
```

类型：`feat` / `fix` / `docs` / `style` / `refactor` / `perf` / `test` / `chore`。

```bash
git commit -m "feat(优惠券): 支持满减和折扣两种规则"
git commit -m "fix(购物车): 合计没算折扣金额"
git commit -m "docs: 补充预发环境的部署步骤"
```

**「类型」让人能快速筛选**：

```bash
git log --oneline --grep="^fix"
```

## 七、main 分支保护

GitHub → Settings → Branches → Add branch protection rule：

```
✓ Require a pull request before merging
✓ Require approvals: 1
✓ Dismiss stale approvals when new commits are pushed
✓ Require status checks to pass
    · 检查
    · 测试
✓ Require branches to be up to date before merging
✓ Do not allow bypassing the above settings
```

- 「Dismiss stale approvals」：推了新提交，之前的批准失效（要重审）
- 「up to date before merging」：必须先 rebase/merge 最新 main（保证 CI 结果有效）

## 八、处理紧急修复

```bash
git checkout main
git pull
git checkout -b 修复/支付超时
# 修
git commit -m "fix(支付): 超时时间从 3 秒改 10 秒"
git push -u origin 修复/支付超时
```

走正常的 PR 流程 —— **即使是紧急修复也别直接推 main**。

如果真到了「必须立刻上线」：

```bash
git checkout main
git pull
# 改
git commit -m "fix(支付): 紧急修复超时"
git push         # 需要管理员权限（绕过保护）
git tag -a v1.2.1 -m "紧急修复"
git push --tags
```

事后补一个 PR 说明改了什么（为了留记录）。

## 九、几个坑

### 一、分支活得太久

```
功能/大改版        开了 3 个月
```

合并时冲突几十个文件，谁都不敢合。

**分支活不过一周。** 大功能拆成多个小 PR，每个独立可合。

### 二、`main` 上直接改

```bash
git checkout main
# 改了几行
git commit
git push
```

绕过 PR 和审查。出问题没人知道改了什么。

**开分支保护就不让推了。**

### 三、长期不 rebase

```bash
git checkout 功能/优惠券
git rebase main
```

主线走远了再 rebase，冲突一片。**每天 rebase 一次**，冲突小。

### 四、标签推错了

```bash
git push --tags        # 推了错误的标签
```

删掉：

```bash
git tag -d v1.2.0              # 本地删
git push origin :refs/tags/v1.2.0    # 远程删
```

**如果标签触发了部署，要立刻回滚。**

## 十、一个实际的记录

```markdown
# 发布记录

## v1.2.0  2026-02-14
- feat: 优惠券（满减、折扣）
- fix: 购物车合计没算折扣
- 部署：预发验证 2 小时后上线

## v1.1.2  2026-02-06
- fix: 商品列表分页越界
- 紧急修复，直接上生产

## v1.1.0  2026-01-20
- feat: 订单状态机
```

出问题时能看出「哪个版本引入的」。

## 十一、一个反思

最早我照搬 Git Flow —— 五个分支类型，`develop` 和 `main` 要来回合。

小团队里根本用不上：没有人同时在开发多个版本，也不需要「发布准备分支」。

改成 GitHub Flow + 标签之后，**流程简单到不需要记**：开分支、写、PR、合并、打标签。

**分支策略要匹配团队规模。** 三个人的项目用不上给三十人设计的流程。
""",
    标签=["Git", "分支", "流程"],
)

输出 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_清单_32.json")
with open(输出, "w", encoding="utf-8") as f:
    json.dump(清单, f, ensure_ascii=False, indent=2)

print(f"生成 {输出}  共 {len(清单)} 篇")
总 = 0
for 项 in 清单:
    字 = len(re.sub(r"\s", "", 项["正文"]))
    总 += 字
    print(f"  {项['日期']}  {项['分类']:12} {字:5}字  {项['标题']}")
print(f"\n共 {总} 字")
