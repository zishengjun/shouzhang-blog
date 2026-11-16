/* ============================================================
   鼠标 —— 自己画的那颗（样子在 鼠标.css，由 生成鼠标.py 生成）+ 两个小动效
   ------------------------------------------------------------
   为什么需要「自己画」：
     CSS 的 url() 光标只在普通状态生效。按住鼠标、右键、拖选、拖滚动条、
     浏览器弹菜单的时候，浏览器一定亮出它自己的光标，CSS 改不了 ——
     用户看到的「右键 / 按住就变回自己的鼠标」就是这几下。
     所以这几种状态里我们把系统光标藏掉（html.藏光标 → cursor: none），
     用 .鼠标身 这个元素顶上去，样子永远是我们画的那个。

   平时不动它：CSS 原生光标是零延迟的，自己画的总有差一帧的可能。
   只在 moving / 按住 / 右键 / 拖选 / 拖滚动条 这些「必须有差」的时候才接管。

   另外两个小动效：
     萤火虫  在夜空侧栏里移动，身后飘起几只
     小红章  点一下，点的地方盖一枚「梦」字圆章
   ============================================================ */
(function () {
  "use strict";

  var 根 = document.documentElement;
  var 少动 = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // ================================================================ 自己画的那颗鼠标
  var 身 = null;
  var 接管中 = false;

  function 建身() {
    if (身) return 身;
    身 = document.createElement("div");
    身.className = "鼠标身";
    身.setAttribute("aria-hidden", "true");
    document.body.appendChild(身);
    return 身;
  }

  // 当前位置该用哪种样子：和 鼠标.css 里那三条规则一致
  function 样式类(目标) {
    if (!目标 || !目标.closest) 目标 = document.body;
    if (目标.closest(".鼠标身, .鼠标萤, .鼠标章")) 目标 = document.elementFromPoint(上次.x, 上次.y) || document.body;
    if (目标.closest("input:not([type]),input[type=text],input[type=search],input[type=email]," +
        "input[type=password],input[type=number],input[type=url],input[type=tel],textarea," +
        "[contenteditable=true],[contenteditable=''],.CodeMirror-lines")) return "打字";
    if (目标.closest("a[href],button:not(:disabled),[role=button],[role=tab],summary,label[for],select," +
        "input[type=checkbox],input[type=radio],input[type=submit],input[type=button]," +
        "input[type=range],input[type=file],.帐目录折,.院海报,.CodeMirror-hint")) return "能点";
    return "";
  }

  var 上次 = { x: -100, y: -100, 目标: null };

  // 触发接管的几种状态（下面几个函数都读它，所以先声明）
  var 按下 = false;
  var 拖动选字 = false;
  var 拖动滚动 = false;
  var 动着 = false;          // 鼠标正在划
  var 菜单刚开 = false;      // 右键后的一小段时间
  var 动中定时 = null;

  function 按住中() { return 按下 || 拖动选字 || 拖动滚动; }

  function 变换(x, y, 类) {
    var 偏x = 类 === "打字" ? -16 : -3;
    var 偏y = 类 === "打字" ? -16 : (类 === "能点" ? -3 : -2);
    return "translate(" + (x + 偏x) + "px," + (y + 偏y) + "px)" + (按下 ? " scale(.94)" : "");
  }

  function 挪(x, y, 目标) {
    上次.x = x;
    上次.y = y;
    if (目标 !== undefined) 上次.目标 = 目标;
    if (!接管中) return;
    var 图 = 建身();
    var 类 = 样式类(上次.目标);
    图.className = "鼠标身" + (类 ? " " + 类 : "") + (按下 ? " 按住" : "");
    图.style.transform = 变换(x, y, 类);
  }

  function 接管(开) {
    if (开 === 接管中) return;
    接管中 = 开;
    根.classList.toggle("藏光标", 开);
    if (开) {
      var 图 = 建身();
      图.style.visibility = "visible";
      挪(上次.x, 上次.y);
    } else if (身) {
      身.style.visibility = "hidden";
    }
  }

  function 刷接管() {
    // 只在「CSS 光标会掉回系统样子」的几种情况下画自己那颗：
    //   动着 / 按住 / 拖选 / 拖滚动条 / 右键菜单刚弹出
    // 其余时间交回 CSS 的零延迟原生光标（站着不动、停稳之后）。
    接管(按住中() || 动着 || 菜单刚开);
  }

  function 标记动着(毫秒) {
    if (动中定时) clearTimeout(动中定时);
    动着 = true;
    刷接管();
    动中定时 = setTimeout(function () {
      动着 = false;
      刷接管();
    }, 毫秒);
  }

  document.addEventListener("pointermove", function (事) {
    if (事.pointerType !== "mouse") return;
    // 停住 220ms 以后交回 CSS 原生光标（零延迟、更跟手）
    标记动着(220);
    挪(事.clientX, 事.clientY, 事.target);
    放萤(事);
  }, { passive: true });

  document.addEventListener("pointerdown", function (事) {
    if (事.pointerType !== "mouse" || 事.button !== 0) return;
    按下 = true;
    标记动着(220);
    挪(事.clientX, 事.clientY, 事.target);
  }, { passive: true });

  window.addEventListener("pointerup", function () {
    按下 = false;
    // 松手以后如果鼠标没再动，立刻交回 CSS
    刷接管();
  }, { passive: true });

  // 右键：菜单是浏览器画的（盖不住），但光标必须一直是我们自己的，别在弹菜单那一下变脸
  document.addEventListener("contextmenu", function () {
    菜单刚开 = true;
    // 右键那一刻「正在移动」的计时可能刚好到期，这里续上，不要靠时序碰运气
    标记动着(400);
    setTimeout(function () { 菜单刚开 = false; 刷接管(); }, 1500);
  });

  // 按住不放的时候，浏览器可能不发 pointerup（比如拖到窗口外）。兜一层。
  window.addEventListener("blur", function () {
    按下 = false; 拖动选字 = false; 拖动滚动 = false; 动着 = false;
    刷接管();
  });

  document.addEventListener("pointercancel", function () {
    按下 = false; 拖动选字 = false; 拖动滚动 = false;
    刷接管();
  }, { passive: true });

  // 拖选文字：系统光标换样子，这里也接管
  document.addEventListener("selectstart", function () { 拖动选字 = true; 刷接管(); }, { passive: true });
  document.addEventListener("selectionchange", function () {
    var 选 = window.getSelection && window.getSelection();
    var 有选 = !!(选 && String(选).length);
    if (有选 !== 拖动选字) {
      拖动选字 = 有选;
      刷接管();
    }
  });

  // 拖动滚动条：指针停在主区右缘的滚动条上时也接管（系统会换成自己的滚动条光标）
  document.addEventListener("pointermove", function (事) {
    var 主 = 事.target.closest && 事.target.closest(".主区");
    var 在滚动条上 = false;
    if (主) {
      var 框 = 主.getBoundingClientRect();
      在滚动条上 = 事.clientX >= 框.right - 12;
    }
    if (在滚动条上 !== 拖动滚动) {
      拖动滚动 = 在滚动条上;
      刷接管();
    }
  }, { passive: true });

  // ================================================================ 萤火虫
  var 萤上次 = { 时: 0, x: -99, y: -99 };
  var 活着 = 0;
  var 最多 = 14;

  function 放萤(事) {
    var 侧栏 = 事.target.closest && 事.target.closest(".侧栏");
    if (!侧栏 || 少动) return;
    var 现在 = 事.timeStamp;
    var 走了 = Math.abs(事.clientX - 萤上次.x) + Math.abs(事.clientY - 萤上次.y);
    if (现在 - 萤上次.时 < 55 || 走了 < 16) return;
    萤上次 = { 时: 现在, x: 事.clientX, y: 事.clientY };
    if (活着 >= 最多) return;
    var 萤 = document.createElement("i");
    萤.className = "鼠标萤";
    萤.style.left = 事.clientX + "px";
    萤.style.top = 事.clientY + "px";
    萤.style.setProperty("--飘x", (Math.random() * 24 - 12).toFixed(1) + "px");
    萤.style.setProperty("--飘y", (-14 - Math.random() * 22).toFixed(1) + "px");
    萤.style.setProperty("--飞时", (0.7 + Math.random() * 0.6).toFixed(2) + "s");
    活着 += 1;
    萤.addEventListener("animationend", function () { 萤.remove(); 活着 -= 1; });
    document.body.appendChild(萤);
  }

  // ================================================================ 小红章
  var 打字的 = "input, textarea, select, [contenteditable], .CodeMirror";

  document.addEventListener("pointerdown", function (事) {
    if (事.button !== 0 || 少动) return;
    if (事.target.closest && 事.target.closest(打字的)) return;
    var 章 = document.createElement("i");
    章.className = "鼠标章";
    章.textContent = "梦";
    章.style.left = 事.clientX + "px";
    章.style.top = 事.clientY + "px";
    章.style.setProperty("--斜", (Math.random() * 26 - 18).toFixed(1) + "deg");
    章.addEventListener("animationend", function () { 章.remove(); });
    document.body.appendChild(章);
  }, { passive: true });

  // 页面从缓存里回来时状态清干净
  window.addEventListener("pageshow", function () {
    按下 = false; 拖动选字 = false; 拖动滚动 = false; 动着 = false; 菜单刚开 = false;
    刷接管();
  });
})();
