/* ============================================================
   写文章页的 Markdown 工具栏
   参照 Typecho Purple 那排按钮做的：点一下往光标处插语法，
   选中文字就包起来，没选就插占位符并把光标停在中间。

   设计上刻意不引入第三方编辑器：现在的 CodeMirror 已经够用，
   这套工具栏只是「帮你记 Markdown 语法」，纯 DOM + CodeMirror API。
   ============================================================ */
(function () {
  "use strict";

  var 编辑器 = null;
  var 正文框 = document.getElementById("正文框");
  if (!正文框 || !window.CodeMirror) return;
  /* ---------------------------------------------------------- 工具函数 */

  // 包住选中文字；没有选中就插入占位符，并把光标放中间
  function 包住(前, 后, 占位) {
    后 = 后 === undefined ? 前 : 后;
    占位 = 占位 || "";
    var 选中 = 编辑器.getSelection();
    if (选中) {
      编辑器.replaceSelection(前 + 选中 + 后, "end");
    } else {
      编辑器.replaceSelection(前 + 占位 + 后, "end");
      // 光标退回到占位符前面，方便直接打字
      if (占位) {
        var 位 = 编辑器.getCursor();
        编辑器.setCursor({ line: 位.line, ch: 位.ch - 后.length - 占位.length });
        编辑器.setSelection(
          { line: 位.line, ch: 位.ch - 后.length - 占位.length },
          { line: 位.line, ch: 位.ch - 后.length }
        );
      }
    }
    编辑器.focus();
  }

  // 在行首插入前缀（标题、列表、引用）
  function 行首加(前缀) {
    var 范围 = 编辑器.listSelections();
    编辑器.operation(function () {
      for (var i = 范围.length - 1; i >= 0; i -= 1) {
        var 起 = 范围[i].anchor.line < 范围[i].head.line ? 范围[i].anchor.line : 范围[i].head.line;
        var 止 = 范围[i].anchor.line < 范围[i].head.line ? 范围[i].head.line : 范围[i].anchor.line;
        for (var 行号 = 起; 行号 <= 止; 行号 += 1) {
          var 文本 = 编辑器.getLine(行号);
          if (文本.indexOf(前缀) === 0) {
            编辑器.replaceRange("", { line: 行号, ch: 0 }, { line: 行号, ch: 前缀.length });
          } else {
            编辑器.replaceRange(前缀, { line: 行号, ch: 0 });
          }
        }
      }
    });
    编辑器.focus();
  }

  // 插入一整块多行文本，前后补空行，别和上下文黏在一起
  function 插入块(文本) {
    var 位 = 编辑器.getCursor();
    var 行 = 编辑器.getLine(位.line);
    var 前空 = 位.ch === 0 && 行 === "" ? "" : "\n\n";
    var 后空 = "\n\n";
    编辑器.replaceSelection(前空 + 文本 + 后空, "end");
    编辑器.focus();
  }

  // 光标处的行号，用于表格/代码块插入前的判断
  function 当前行() {
    return 编辑器.getLine(编辑器.getCursor().line);
  }

  /* ---------------------------------------------------------- 表格 */
  function 插表格() {
    var 行 = 当前行().trim();
    var 列数 = 3;
    var 表头 = "表头";
    // 支持「2x3」这种写法：2 列 3 行
    var 命中 = 行.match(/^(\d+)\s*[x×*]\s*(\d+)$/i);
    if (命中) {
      列数 = Math.max(1, parseInt(命中[1], 10));
    }
    var 行数 = 命中 ? Math.max(1, parseInt(命中[2], 10)) : 3;

    var 头 = [];
    for (var i = 1; i <= 列数; i += 1) 头.push(表头 + i);
    var 分隔 = [];
    for (var j = 0; j < 列数; j += 1) 分隔.push(" --- ");

    var 全部 = ["| " + 头.join(" | ") + " |", "|" + 分隔.join("|") + "|"];
    for (var k = 0; k < 行数; k += 1) {
      var 空 = [];
      for (var m = 0; m < 列数; m += 1) 空.push("   ");
      全部.push("|" + 空.join("|") + "|");
    }
    插入块(全部.join("\n"));
  }

  /* ---------------------------------------------------------- 代码块 */
  function 插代码块() {
    var 选中 = 编辑器.getSelection();
    var 语言 = prompt("代码语言（留空也行）\n可选：python / javascript / html / css / bash / json", "python");
    if (语言 === null) return;
    语言 = (语言 || "").trim();

    var 围栏 = "```";
    // 内容里本来就有 ``` 就把围栏加长，否则会提前闭合
    while (选中 && 选中.indexOf(围栏) !== -1) 围栏 += "`";

    var 位 = 编辑器.getCursor();
    var 行 = 编辑器.getLine(位.line);
    var 前空 = 位.ch === 0 && 行 === "" ? "" : "\n\n";

    var 内容 = 选中 || "";
    编辑器.replaceSelection(前空 + 围栏 + 语言 + "\n" + 内容 + "\n" + 围栏 + "\n\n", "end");
    if (!选中) {
      // 把光标放到代码块中间那行，直接开写
      var 新位 = 编辑器.getCursor();
      编辑器.setCursor({ line: 新位.line - 2, ch: 0 });
    }
    编辑器.focus();
  }

  /* ---------------------------------------------------------- 上传 */
  var 上传中 = 0;

  // 统一的上传入口：传完拿到「路径」，再按种类决定往正文里插什么
  function 上传(文件, 种类, 回调) {
    var 数据 = new FormData();
    数据.append("文件", 文件);
    数据.append("种类", 种类);
    数据.append("csrfmiddlewaretoken", 取CSRF());

    上传中 += 1;
    更新状态();

    fetch("/写/上传/", { method: "POST", body: 数据 })
      .then(function (回) {
        return 回.json().then(function (体) {
          return { 状态: 回.status, 体: 体 };
        });
      })
      .then(function (结果) {
        if (!结果.体.ok) {
          提示(结果.体.错误 || "上传失败", true);
          return;
        }
        回调(结果.体);
      })
      .catch(function () {
        提示("上传失败，看下网络或文件大小", true);
      })
      .finally(function () {
        上传中 -= 1;
        更新状态();
      });
  }

  function 插图片() {
    var 选 = document.createElement("input");
    选.type = "file";
    选.accept = "image/*";
    选.multiple = true;
    选.addEventListener("change", function () {
      Array.prototype.forEach.call(选.files, function (文件) {
        上传(文件, "图", function (结果) {
          // 正文里存相对路径（上传/文内图/x.png），换部署前缀也不会失效
          插入块("![" + 结果.文件名 + "](" + 结果.路径 + ")");
        });
      });
    });
    选.click();
  }

  function 插附件() {
    var 选 = document.createElement("input");
    选.type = "file";
    选.multiple = true;
    选.addEventListener("change", function () {
      Array.prototype.forEach.call(选.files, function (文件) {
        上传(文件, "附件", function (结果) {
          插入块("[📎 " + 结果.文件名 + "](" + 结果.路径 + ")");
        });
      });
    });
    选.click();
  }

  /* ---------------------------------------------------------- 小面板 */
  var 面板 = null;

  function 关面板() {
    if (面板 && 面板.parentNode) 面板.parentNode.removeChild(面板);
    面板 = null;
  }

  function 开面板(按钮, 内容) {
    关面板();
    面板 = document.createElement("div");
    面板.className = "编辑器面板";
    面板.innerHTML = 内容;
    按钮.parentNode.appendChild(面板);

    // 点别处就关掉
    setTimeout(function () {
      document.addEventListener("click", 点外面, { once: true });
    }, 0);
    return 面板;
  }

  function 点外面(事) {
    if (面板 && !面板.contains(事.target)) 关面板();
  }

  // 表情：够用就行，别塞几百个让人翻
  var 表情表 = [
    "😀", "😄", "😁", "😆", "😂", "🤣", "😊", "😇",
    "🙂", "😉", "😍", "🥰", "😘", "😜", "🤪", "😎",
    "🤔", "🤨", "😐", "😑", "😴", "😪", "😌", "🙃",
    "😢", "😭", "😤", "😠", "🤯", "😱", "🥺", "😳",
    "👍", "👎", "👌", "✌️", "🤝", "👏", "🙏", "💪",
    "❤️", "💔", "💯", "🔥", "✨", "🎉", "🌈", "⭐",
    "🌙", "☀️", "🍀", "🌸", "🍂", "☕", "🍜", "🎮",
  ];

  function 插表情(按钮) {
    开面板(
      按钮,
      '<div class="表情格">' +
        表情表
          .map(function (符) {
            return '<button type="button" class="表情项">' + 符 + "</button>";
          })
          .join("") +
        "</div>"
    );
    面板.addEventListener("click", function (事) {
      var 项 = 事.target.closest(".表情项");
      if (!项) return;
      编辑器.replaceSelection(项.textContent, "end");
      编辑器.focus();
      关面板();
    });
  }

  /* ---------------------------------------------------------- 媒体内嵌 */
  // Markdown 没有原生视频/音频语法。这里用一个自定义写法：
  //   @[bilibili](BV1xx)
  //   @[视频](上传/附件/a.mp4)
  //   @[音频](上传/附件/b.mp3)
  // 落在渲染时统一处理（见 站点/工具.py 的 渲染）。
  function 插视频(按钮) {
    开面板(
      按钮,
      '<div class="面板体">' +
        '<label class="面板标">B 站视频 BV 号</label>' +
        '<input class="面板输入" id="BV框" placeholder="BV1xx411c7mD">' +
        '<p class="面板注">只填 BV 号，不用整条链接</p>' +
        '<button type="button" class="面板钮" id="BV确定">插入</button>' +
        '<div class="面板隔">或者</div>' +
        '<button type="button" class="面板钮 淡" id="传视频">上传本地视频</button>' +
        "</div>"
    );
    面板.querySelector("#BV确定").addEventListener("click", function () {
      var 号 = (面板.querySelector("#BV框").value || "").trim();
      号 = 号.replace(/^.*(BV[\w]+).*$/i, "$1");
      if (!号) return;
      插入块("@[bilibili](" + 号 + ")");
      关面板();
    });
    面板.querySelector("#传视频").addEventListener("click", function () {
      关面板();
      var 选 = document.createElement("input");
      选.type = "file";
      选.accept = "video/*";
      选.addEventListener("change", function () {
        上传(选.files[0], "附件", function (结果) {
          插入块("@[视频](" + 结果.路径 + ")");
        });
      });
      选.click();
    });
  }

  function 插音频(按钮) {
    开面板(
      按钮,
      '<div class="面板体">' +
        '<label class="面板标">网易云音乐 ID</label>' +
        '<input class="面板输入" id="音框" placeholder="2136278792">' +
        '<p class="面板注">歌曲页地址里那串数字</p>' +
        '<button type="button" class="面板钮" id="音确定">插入</button>' +
        '<div class="面板隔">或者</div>' +
        '<button type="button" class="面板钮 淡" id="传音频">上传本地音频</button>' +
        "</div>"
    );
    面板.querySelector("#音确定").addEventListener("click", function () {
      var 号 = (面板.querySelector("#音框").value || "").trim();
      if (!/^\d+$/.test(号)) return;
      插入块("@[网易云](" + 号 + ")");
      关面板();
    });
    面板.querySelector("#传音频").addEventListener("click", function () {
      关面板();
      var 选 = document.createElement("input");
      选.type = "file";
      选.accept = "audio/*";
      选.addEventListener("change", function () {
        上传(选.files[0], "附件", function (结果) {
          插入块("@[音频](" + 结果.路径 + ")");
        });
      });
      选.click();
    });
  }

  /* ---------------------------------------------------------- 状态提示 */
  var 状态条 = null;

  function 更新状态() {
    if (!状态条) return;
    if (上传中 > 0) {
      状态条.textContent = "正在上传 " + 上传中 + " 个文件…";
      状态条.classList.add("在传");
    } else {
      状态条.textContent = "";
      状态条.classList.remove("在传");
    }
  }

  function 提示(文字, 是错) {
    if (!状态条) return;
    状态条.textContent = 文字;
    状态条.classList.toggle("是错", !!是错);
    状态条.classList.add("在传");
    setTimeout(function () {
      状态条.classList.remove("在传", "是错");
      状态条.textContent = "";
    }, 4000);
  }

  function 取CSRF() {
    var 枚 = document.cookie.split("; ");
    for (var i = 0; i < 枚.length; i += 1) {
      if (枚[i].indexOf("csrftoken=") === 0) return 枚[i].slice(10);
    }
    var 藏 = document.querySelector('input[name="csrfmiddlewaretoken"]');
    return 藏 ? 藏.value : "";
  }

  /* ---------------------------------------------------------- 字数 */
  var 字数框 = null;

  function 更新字数() {
    if (!字数框) return;
    var 文 = 编辑器.getValue();
    var 字 = 文.replace(/\s/g, "").length;
    var 行 = 编辑器.lineCount();
    字数框.textContent = 字 + " 字 · " + 行 + " 行 · 约 " + Math.max(1, Math.round(字 / 400)) + " 分钟";
  }

  /* ---------------------------------------------------------- 按钮表 */
  // 按「行」分组：每一行是一组同类操作，和旧站那种两三排按钮的布局对齐。
  // 每项：{ 图, 名, 做 }，{ 隔: true } 是分隔线，{ 行: true } 表示换到下一行。
  var 按钮行们 = [
    // ---- 第一行：撤销、格式、标题层级
    [
      { 图: "↶", 名: "撤销（Ctrl+Z）", 做: function () { 编辑器.undo(); 编辑器.focus(); } },
      { 图: "↷", 名: "重做（Ctrl+Y）", 做: function () { 编辑器.redo(); 编辑器.focus(); } },
      { 隔: true },
      { 图: "B", 名: "粗体（Ctrl+B）", 样: "粗", 做: function () { 包住("**", "**", "粗体"); } },
      { 图: "I", 名: "斜体（Ctrl+I）", 样: "斜", 做: function () { 包住("*", "*", "斜体"); } },
      { 图: "S", 名: "删除线", 样: "删", 做: function () { 包住("~~", "~~", "删除线"); } },
      { 图: "<>", 名: "行内代码", 做: function () { 包住("`", "`", "代码"); } },
      { 隔: true },
      { 图: "H1", 名: "一级标题", 做: function () { 行首加("# "); } },
      { 图: "H2", 名: "二级标题", 做: function () { 行首加("## "); } },
      { 图: "H3", 名: "三级标题", 做: function () { 行首加("### "); } },
      { 图: "H4", 名: "四级标题", 做: function () { 行首加("#### "); } },
      { 隔: true },
      { 图: "•", 名: "无序列表", 做: function () { 行首加("- "); } },
      { 图: "1.", 名: "有序列表", 做: function () { 行首加("1. "); } },
      { 图: "☑", 名: "待办清单", 做: function () { 行首加("- [ ] "); } },
      { 图: "❝", 名: "引用", 做: function () { 行首加("> "); } },
      { 隔: true },
      { 图: "🔗", 名: "链接（Ctrl+K）", 做: 插链接 },
      { 图: "🖼", 名: "插入图片（可拖拽/粘贴）", 做: 插图片 },
      { 图: "▦", 名: "表格", 做: 插表格 },
      { 图: "{}", 名: "代码块（Ctrl+Shift+C）", 做: 插代码块 },
    ],
    // ---- 第二行：媒体、特殊块、工具
    [
      { 图: "📎", 名: "附件", 做: 插附件 },
      { 图: "▶", 名: "视频（B站 / 本地）", 做: function (钮) { 插视频(钮); } },
      { 图: "♪", 名: "音乐（网易云 / 本地）", 做: function (钮) { 插音频(钮); } },
      { 隔: true },
      { 图: "😊", 名: "表情", 做: function (钮) { 插表情(钮); } },
      { 隔: true },
      { 图: "―", 名: "分割线", 做: function () { 插入块("---"); } },
      { 图: "↵", 名: "换行", 做: function () { 编辑器.replaceSelection("<br>", "end"); 编辑器.focus(); } },
      { 图: "¶", 名: "脚注", 做: 插脚注 },
      { 图: "⊞", 名: "折叠块（点击展开）", 做: 插折叠 },
      { 隔: true },
      { 图: "↑", 名: "上标", 做: function () { 包住("<sup>", "</sup>", "上标"); } },
      { 图: "↓", 名: "下标", 做: function () { 包住("<sub>", "</sub>", "下标"); } },
      { 图: "◱", 名: "居中", 做: function () { 包住('<div align="center">\n', "\n</div>", "居中的内容"); } },
      { 隔: true },
      { 图: "✎", 名: "插入当前日期", 做: 插日期 },
      { 图: "🔍", 名: "字数/读时", 做: 显示统计 },
      { 图: "?", 名: "Markdown 速查", 做: 显示帮助 },
    ],
  ];

  // 老代码用的是扁平 按钮表，这里拍平一份兼容
  var 按钮表 = [];
  按钮行们.forEach(function (行) {
    按钮表.push({ 行: true });
    行.forEach(function (项) { 按钮表.push(项); });
  });

  /* ---------------------------------------------------------- 新增的小功能 */
  function 插脚注() {
    var 选中 = 编辑器.getSelection() || "脚注内容";
    插入块("[^1]\n\n[^1]: " + 选中);
  }

  function 插折叠() {
    var 选中 = 编辑器.getSelection() || "折叠起来的内容";
    插入块("<details>\n<summary>点开看</summary>\n\n" + 选中 + "\n\n</details>");
  }

  function 插日期() {
    var 今 = new Date();
    var 文字 = 今.getFullYear() + " 年 " + (今.getMonth() + 1) + " 月 " + 今.getDate() + " 日";
    编辑器.replaceSelection(文字, "end");
    编辑器.focus();
  }

  function 显示统计() {
    var 文 = 编辑器.getValue();
    var 字 = 文.replace(/\s/g, "").length;
    var 行 = 编辑器.lineCount();
    var 段 = 文.split(/\n\s*\n/).filter(function (段) { return 段.trim(); }).length;
    提示("共 " + 字 + " 字 · " + 行 + " 行 · " + 段 + " 段 · 约 " + Math.max(1, Math.round(字 / 400)) + " 分钟读完");
  }

  function 显示帮助() {
    var 按钮 = document.querySelector(".工具栏 .工具钮:last-of-type");
    开面板(按钮 || document.body, [
      '<div class="面板体">',
      '<div class="面板标">常用的 Markdown 写法</div>',
      '<pre class="速查表"># 一级标题        ## 二级标题',
      '**粗体**         *斜体*',
      '- 列表           1. 有序列表',
      '> 引用           `行内代码`',
      '```python 代码块 ```',
      '[文字](链接)     ![说明](图片地址)',
      '--- 分割线       | 表格 | 用 | 竖线 |',
      '- [ ] 待办       - [x] 已完成</pre>',
      '<div class="面板注">工具栏上每个按钮的悬停提示里也写了快捷键。</div>',
      "</div>",
    ].join(""));
  }

  function 插链接() {
    var 选中 = 编辑器.getSelection();
    if (选中) {
      编辑器.replaceSelection("[" + 选中 + "](https://)", "end");
      // 光标停在 ( 后面，直接粘地址
      var 位 = 编辑器.getCursor();
      编辑器.setCursor({ line: 位.line, ch: 位.ch - 1 });
    } else {
      编辑器.replaceSelection("[链接文字](https://)", "end");
      var 位2 = 编辑器.getCursor();
      编辑器.setSelection({ line: 位2.line, ch: 位2.ch - 18 }, { line: 位2.line, ch: 位2.ch - 13 });
    }
    编辑器.focus();
  }

  /* ---------------------------------------------------------- 搭界面 */
  function 搭工具栏() {
    var 栏 = document.createElement("div");
    栏.className = "工具栏";

    // 每一行一个 .工具栏行，行内是 .工具栏组；右侧的字数/状态钉在最后一行
    按钮行们.forEach(function (行, 行序) {
      var 行盒 = document.createElement("div");
      行盒.className = "工具栏行";

      var 组 = document.createElement("div");
      组.className = "工具栏组";

      行.forEach(function (项) {
        if (项.隔) {
          var 线 = document.createElement("span");
          线.className = "工具栏隔";
          组.appendChild(线);
          return;
        }
        var 钮 = document.createElement("button");
        钮.type = "button";
        钮.className = "工具钮" + (项.样 ? " 钮" + 项.样 : "");
        钮.textContent = 项.图;
        钮.title = 项.名;
        钮.addEventListener("click", function (事) {
          事.preventDefault();
          项.做(钮);
        });
        组.appendChild(钮);
      });

      行盒.appendChild(组);

      // 最后一行右侧放字数、上传状态、全屏
      if (行序 === 按钮行们.length - 1) {
        var 右 = document.createElement("div");
        右.className = "工具栏组 右";

        字数框 = document.createElement("span");
        字数框.className = "字数";
        右.appendChild(字数框);

        状态条 = document.createElement("span");
        状态条.className = "上传状态";
        右.appendChild(状态条);

        var 全屏钮 = document.createElement("button");
        全屏钮.type = "button";
        全屏钮.className = "工具钮";
        全屏钮.textContent = "⛶";
        全屏钮.title = "全屏写作（Esc 退出）";
        全屏钮.addEventListener("click", function () { 切全屏(全屏钮); });
        右.appendChild(全屏钮);

        行盒.appendChild(右);
      }

      栏.appendChild(行盒);
    });

    // 插在编辑器框前面
    var 框 = document.querySelector(".编辑器框");
    框.parentNode.insertBefore(栏, 框);
  }

  /* ---------------------------------------------------------- 全屏 */
  var 全屏中 = false;

  function 切全屏(钮) {
    全屏中 = !全屏中;
    document.body.classList.toggle("写作全屏", 全屏中);
    钮.classList.toggle("打开", 全屏中);
    if (全屏中) {
      钮.textContent = "⤡";
      钮.title = "退出全屏（Esc）";
    } else {
      钮.textContent = "⛶";
      钮.title = "全屏写作（Esc 退出）";
    }
    setTimeout(function () { 编辑器.refresh(); }, 60);
  }

  /* ---------------------------------------------------------- 挂上去 */
  // 编辑器由 编辑器启动.js 创建，实例挂在 window.写文章编辑器 上
  function 启动() {
    编辑器 = window.写文章编辑器;
    if (!编辑器) {
      setTimeout(启动, 80);
      return;
    }
    搭工具栏();
    更新字数();
    编辑器.on("change", 更新字数);

    // 快捷键
    编辑器.addKeyMap({
      "Ctrl-B": function () { 包住("**", "**", "粗体"); },
      "Cmd-B": function () { 包住("**", "**", "粗体"); },
      "Ctrl-I": function () { 包住("*", "*", "斜体"); },
      "Cmd-I": function () { 包住("*", "*", "斜体"); },
      "Ctrl-K": 插链接,
      "Cmd-K": 插链接,
      "Ctrl-Shift-C": 插代码块,
      "Cmd-Shift-C": 插代码块,
    });

    // 粘贴图片直接上传（截图后 Ctrl+V 就能插图，很顺手）
    // 绑在 DOM 上而不是编辑器实例上：CodeMirror 自己会拦掉 drop/paste 事件
    // 做它的内部处理，绑在实例上根本收不到（踩过）。
    var 框元素 = 编辑器.getWrapperElement();

    框元素.addEventListener("paste", function (事) {
      var 项 = 事.clipboardData || window.clipboardData;
      if (!项) return;
      var 文件们 = 项.files;
      if (!文件们 || !文件们.length) return;
      for (var i = 0; i < 文件们.length; i += 1) {
        if (文件们[i].type.indexOf("image/") === 0) {
          事.preventDefault();
          事.stopPropagation();
          上传(文件们[i], "图", function (结果) {
            插入块("![" + 结果.文件名 + "](" + 结果.路径 + ")");
          });
        }
      }
    }, true);

    // 拖文件进来
    框元素.addEventListener("dragover", function (事) {
      事.preventDefault();
      事.stopPropagation();
    }, true);

    框元素.addEventListener("drop", function (事) {
      var 文件们 = 事.dataTransfer && 事.dataTransfer.files;
      if (!文件们 || !文件们.length) return;
      事.preventDefault();
      事.stopPropagation();
      for (var i = 0; i < 文件们.length; i += 1) {
        (function (文件) {
          var 是图 = 文件.type.indexOf("image/") === 0;
          上传(文件, 是图 ? "图" : "附件", function (结果) {
            if (是图) {
              插入块("![" + 结果.文件名 + "](" + 结果.路径 + ")");
            } else {
              插入块("[📎 " + 结果.文件名 + "](" + 结果.路径 + ")");
            }
          });
        })(文件们[i]);
      }
    }, true);
  }

  document.addEventListener("keydown", function (事) {
    if (事.key === "Escape") {
      if (面板) {
        关面板();
        return;
      }
      if (全屏中) {
        var 钮 = document.querySelector(".工具钮[title^='退出全屏']");
        切全屏(钮 || document.createElement("button"));
      }
    }
  });

  启动();
})();
