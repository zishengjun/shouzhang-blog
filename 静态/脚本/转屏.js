/* 手机竖屏的抽屉侧栏 + 索引贴定位。
 * 「把手机横过来看」的全屏提示已经去掉：手机竖屏版式适配好了，不再需要。
 * 这个文件保留抽屉和索引贴的逻辑（顶条按钮 / 罩子 / Esc 都靠它）。
 */
(function () {
  "use strict";

  // 竖屏时手帐页的索引贴一行横着滑：把当前这一枚滑到看得见的地方
  function 露出() {
    var 容器 = document.querySelector(".帐索引");
    var 项 = 容器 && 容器.querySelector(".帐索引贴.当前");
    if (!项 || 容器.scrollWidth <= 容器.clientWidth) return;
    容器.scrollLeft = Math.max(0, 项.offsetLeft - (容器.clientWidth - 项.offsetWidth) / 2);
  }
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", 露出);
  } else {
    露出();
  }

  // 竖屏时侧栏是抽屉：顶条上的按钮拉出来，点罩子 / 按 Esc / 点了导航就收回
  var 钮 = document.getElementById("抽屉钮");
  var 罩 = document.getElementById("抽屉罩");
  function 抽屉(开) {
    document.documentElement.classList.toggle("抽屉开", 开);
    if (钮) {
      钮.setAttribute("aria-expanded", 开 ? "true" : "false");
      钮.setAttribute("aria-label", 开 ? "收起菜单" : "打开菜单");
    }
  }
  if (钮) {
    钮.addEventListener("click", function () {
      抽屉(!document.documentElement.classList.contains("抽屉开"));
    });
  }
  if (罩) 罩.addEventListener("click", function () { 抽屉(false); });
  document.addEventListener("keydown", function (事件) {
    if (事件.key === "Escape") 抽屉(false);
  });
  // 转成横屏时侧栏回到常驻，抽屉状态清掉
  window.matchMedia("(orientation: landscape)").addEventListener &&
    window.matchMedia("(orientation: landscape)").addEventListener("change", function () { 抽屉(false); });
})();
