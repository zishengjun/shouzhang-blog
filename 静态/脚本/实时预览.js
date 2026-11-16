/* ============================================================
   写文章页的实时预览
   ------------------------------------------------------------
   为什么把正文发给后端渲染，而不是在浏览器里解析 Markdown：
     本站的 渲染() 不只是「Markdown 转 HTML」，它还做三件事：
       · 包裸 HTML —— 正文里直接写的 <div>、<iframe> 也能生效
       · 扶围栏   —— 忘了写 ``` 的代码块会被救回来
       · 媒体预处理 —— !音频(…)、演示 iframe、图表这些自定义语法
     前端另写一套必然和最终页面不一样，那预览就失去意义了。
     所以预览 = 把正文 POST 给 /写/预览/，拿回 HTML 塞进容器。

   三条不显眼的约束（踩过或差点踩）：
     1. 防抖 300ms —— 每次按键都发请求，一篇长文能把进程拖到卡；
        而且中文输入法组合期间 value 是拼音字母，发出去只会得到一堆乱码预览。
        用 compositionstart/compositionend 判断，组合中不发。
     2. 请求要能作废 —— 打字快的时候会有多个请求在飞，
        回来的顺序不保证。用「序号」只认最后一次的结果，否则画面会来回跳。
     3. 滚动位置要留住 —— 每次替换 innerHTML 都会滚回顶部，
        写着写着预览自己跳回开头，完全没法对照。
   ============================================================ */
(function () {
  "use strict";

  var 区 = document.getElementById("预览区");
  var 容器 = document.getElementById("预览正文");
  var 布局 = document.getElementById("写布局");
  var 开关 = document.getElementById("开关-预览");
  var 态 = document.getElementById("预览态");
  if (!区 || !容器) return;

  // ---------------- 编辑器实例：编辑器启动.js 挂上来的
  // 它可能是异步挂的（CodeMirror 还没初始化完），所以这里轮询等一小会儿。
  var 编辑器 = null;
  var 等到 = 0;
  var 等编辑器 = setInterval(function () {
    编辑器 = window.写文章编辑器;
    if (编辑器 || ++等到 > 50) {
      clearInterval(等编辑器);
      if (编辑器) 接上编辑器();
    }
  }, 100);

  var 已开 = false;
  var 序号 = 0;
  var 定时 = null;
  var 组合中 = false;
  var 上次HTML = "";

  function 取正文() {
    if (编辑器) {
      编辑器.save(); // 让 CodeMirror 的内容同步回 textarea
    }
    var 框 = document.getElementById("正文框");
    if (编辑器) return 编辑器.getValue();
    return 框 ? 框.value : "";
  }

  function 说(字, 种) {
    if (!态) return;
    态.textContent = 字 || "";
    态.className = "预览态" + (种 ? " " + 种 : "");
  }

  function 排() {
    if (!已开) return;
    clearTimeout(定时);
    定时 = setTimeout(刷新, 300);
  }

  function 刷新() {
    if (!已开 || 组合中) return;

    var 正文 = 取正文();
    if (!正文.trim()) {
      容器.innerHTML = '<p class="预览空">还没有正文，左边写点东西就能看到效果。</p>';
      上次HTML = "";
      说("");
      return;
    }

    var 本次 = ++序号;
    var 我的 = 本次;
    说("渲染中…", "忙");

    var 体 = new URLSearchParams();
    体.set("正文", 正文);
    体.set("csrfmiddlewaretoken", window.预览令牌 || "");

    fetch(window.预览地址, {
      method: "POST",
      credentials: "same-origin",
      headers: {
        "Content-Type": "application/x-www-form-urlencoded;charset=UTF-8",
        "X-CSRFToken": window.预览令牌 || "",
      },
      body: 体.toString(),
    })
      .then(function (回) {
        return 回.json().catch(function () {
          return { 成功: false, 错误: { 信息: "服务返回了非 JSON（" + 回.status + "）" } };
        });
      })
      .then(function (数据) {
        // 顺序作废：只认最后一次请求的结果
        if (我的 !== 序号) return;

        if (!数据 || !数据.成功) {
          var 因 = (数据 && 数据.错误 && 数据.错误.信息) || "预览失败";
          说(因, "错");
          return;
        }

        var HTML = (数据.数据 && 数据.数据.HTML) || "";
        if (HTML !== 上次HTML) {
          // 换内容前记下滚动位置，换完还原 —— 不然写着写着预览跳回顶部
          var 滚 = 容器.scrollTop;
          容器.innerHTML = HTML;
          上次HTML = HTML;
          容器.scrollTop = 滚;
        }
        说("已是最新", "好");
      })
      .catch(function () {
        if (我的 !== 序号) return;
        说("网络出错了", "错");
      });
  }

  function 接上编辑器() {
    编辑器.on("change", 排);
    // 中文输入法：组合期间不请求（那会儿拿到的是拼音）
    编辑器.on("compositionstart", function () {
      组合中 = true;
    });
    编辑器.on("compositionend", function () {
      组合中 = false;
      排();
    });
    if (已开) 刷新();
  }

  // ---------------- 开 / 关
  function 开(值) {
    已开 = !!值;
    区.hidden = !已开;
    if (布局) 布局.classList.toggle("有预览", 已开);
    if (开关) 开关.setAttribute("aria-checked", 已开 ? "true" : "false");
    try {
      localStorage.setItem("写文章.预览", 已开 ? "1" : "0");
    } catch (错) { /* 存不了就算了 */ }

    if (已开) {
      // 展开后编辑区高度对齐预览区，两栏看起来是一回事
      刷新();
    } else {
      说("");
    }
  }

  if (开关) {
    开关.addEventListener("click", function () {
      开(开关.getAttribute("aria-checked") !== "true");
    });
  }

  // 记住上次的选择：习惯用预览的人不用每次点
  var 上次 = null;
  try {
    var 价 = localStorage.getItem("写文章.预览");
    上次 = 价 === null ? null : 价 === "1";
  } catch (错) {
    上次 = null;
  }
  // 有正文且上次开着，就直接展开；新文章（没正文）默认不展开
  开(上次 === null ? !!取正文().trim() && 取正文().trim().length > 400 : 上次);

  // Ctrl+P 切换（浏览器打印也是 Ctrl+P，这里明确拦掉）
  document.addEventListener("keydown", function (事) {
    if ((事.ctrlKey || 事.metaKey) && (事.key === "p" || 事.key === "P")) {
      事.preventDefault();
      开(!已开);
    }
  });

  // 提交前不需要做额外的事：预览只是只读渲染，不参与表单
})();
