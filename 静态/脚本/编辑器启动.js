/* ============================================================
   写文章页的编辑器初始化
   从 模板/后台写文章.html 的内联 <script> 抽出来的。

   为什么抽出来：工具栏要拿到 CodeMirror 实例，内联脚本没法被别的文件
   干净地共享状态；而且模板里塞几百行 JS，改起来容易碰上 Django 模板语法
   和 JS 语法互相干扰（比如 {% %} 出现在字符串里）。
   抽成文件后，编辑器实例挂在 window.写文章编辑器 上，工具栏直接取。
   ============================================================ */
(function () {
  "use strict";

  // 开关按钮：点一下翻转隐藏字段
  ["发布", "置顶"].forEach(function (名) {
    var 钮 = document.getElementById("开关-" + 名);
    var 藏 = document.getElementById("藏-" + 名);
    if (!钮 || !藏) return;
    钮.addEventListener("click", function () {
      var 现在 = 钮.getAttribute("aria-checked") === "true";
      钮.setAttribute("aria-checked", 现在 ? "false" : "true");
      藏.value = 现在 ? "0" : "1";
    });
  });

  var 框 = document.getElementById("正文框");
  if (!框 || !window.CodeMirror) return;

  var 编辑器 = CodeMirror.fromTextArea(框, {
    mode: "gfm",
    theme: "写稿",
    lineNumbers: true,
    lineWrapping: true,
    styleActiveLine: true,
    matchBrackets: true,
    autoCloseBrackets: true,
    indentUnit: 4,
    tabSize: 4,
    extraKeys: {
      Tab: function (cm) {
        cm.replaceSelection("    ", "end");
      },
      "Shift-Tab": "indentLess",
    },
  });

  // 点提交前把编辑器内容写回 textarea（CodeMirror 不会自动同步）
  框.form.addEventListener("submit", function () {
    编辑器.save();
  });

  // Ctrl+S 保存
  编辑器.addKeyMap({
    "Ctrl-S": function () {
      编辑器.save();
      框.form.submit();
    },
  });

  // 空文档时显示一句提示（CodeMirror 没有原生 placeholder）
  var 提示文字 = "在这里写正文，支持 Markdown…";
  function 画提示() {
    var 空 = 编辑器.getValue().trim() === "";
    var 旧 = document.querySelector(".空提示层");
    if (空 && !旧) {
      var 层 = document.createElement("div");
      层.className = "空提示层";
      层.textContent = 提示文字;
      var 框元素 = 编辑器.getWrapperElement();
      框元素.style.position = "relative";
      框元素.appendChild(层);
    } else if (!空 && 旧) {
      旧.remove();
    }
  }
  编辑器.on("change", 画提示);
  画提示();

  // 页面刚打开时容器可能还没算好高度，强制刷新一次
  // （否则行号栏和光标会看不见 —— 踩过）
  setTimeout(function () {
    编辑器.refresh();
  }, 60);
  setTimeout(function () {
    编辑器.refresh();
  }, 400);
  window.addEventListener("load", function () {
    编辑器.refresh();
  });

  编辑器.focus();

  // 交给 写作工具.js 用
  window.写文章编辑器 = 编辑器;
})();
