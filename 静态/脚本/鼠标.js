/* ============================================================
   鼠标的两个小动效（光标本身在 静态/鼠标/*.cur + 静态/样式/鼠标.css）
   ------------------------------------------------------------
     萤火虫  在夜空侧栏里移动，身后飘起几只萤火虫 —— 只在侧栏，纸上要安静看字
     小红章  点一下，点的地方盖一枚「梦」字小圆章，一秒内淡掉
   都是用完即删的小元素，pointer-events: none，不挡任何点击。

   为什么这里不像上一版那样去「藏起系统光标、自己画一颗」：
     光标的形状已经用真正的 .cur 文件做到了（浏览器不再在按住/右键时换掉它），
     不用接管指针，也就没有自己画总要慢一帧的问题。这里只管两件小动效。

   触屏不放萤火虫（手指拖着走一路冒光很乱）；点输入框、编辑器不盖章（正要打字）。
   系统开了「减少动态效果」就全都不做。
   ============================================================ */
(function () {
  "use strict";

  if (window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;

  // ---------------- 萤火虫
  var 上次 = { 时: 0, x: -99, y: -99 };
  var 活着 = 0;
  var 最多 = 14;

  document.addEventListener("pointermove", function (事) {
    if (事.pointerType !== "mouse") return;
    var 侧栏 = 事.target.closest && 事.target.closest(".侧栏");
    if (!侧栏) return;

    var 现在 = 事.timeStamp;
    var 走了 = Math.abs(事.clientX - 上次.x) + Math.abs(事.clientY - 上次.y);
    // 动得够远、隔得够久才放一只：慢慢挪就稀稀拉拉几只，划得快才一串
    if (现在 - 上次.时 < 55 || 走了 < 16) return;
    上次 = { 时: 现在, x: 事.clientX, y: 事.clientY };

    if (活着 >= 最多) return;
    var 萤 = document.createElement("i");
    萤.className = "鼠标萤";
    萤.style.left = 事.clientX + "px";
    萤.style.top = 事.clientY + "px";
    萤.style.setProperty("--飘x", (Math.random() * 24 - 12).toFixed(1) + "px");
    萤.style.setProperty("--飘y", (-14 - Math.random() * 22).toFixed(1) + "px");
    萤.style.setProperty("--飞时", (0.7 + Math.random() * 0.6).toFixed(2) + "s");
    活着 += 1;
    萤.addEventListener("animationend", function () {
      萤.remove();
      活着 -= 1;
    });
    document.body.appendChild(萤);
  }, { passive: true });

  // ---------------- 小红章
  var 打字的 = "input, textarea, select, [contenteditable], .CodeMirror";

  document.addEventListener("pointerdown", function (事) {
    if (事.button !== 0) return;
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
})();
