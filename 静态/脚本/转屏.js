/* 手机竖屏时提示转横屏。
 * 为什么不用 CSS 强制旋转：那会打乱触控坐标和输入框光标位置，
 * 而且 iOS Safari 上观感很怪。让用户自己转过来最稳，不转也能点「继续竖屏看」。
 */
(function () {
  "use strict";

  var 提示 = document.getElementById("转屏提示");
  var 跳过 = document.getElementById("转屏跳过");
  if (!提示) return;

  // 记住用户已经选了「继续竖屏看」，这次会话内不再弹
  try {
    if (sessionStorage.getItem("代码本_竖屏看过") === "1") {
      document.documentElement.setAttribute("data-竖屏继续", "1");
    }
  } catch (错) {
    /* 隐私模式下 sessionStorage 会抛错，忽略 */
  }

  if (跳过) {
    跳过.addEventListener("click", function () {
      document.documentElement.setAttribute("data-竖屏继续", "1");
      try {
        sessionStorage.setItem("代码本_竖屏看过", "1");
      } catch (错) {
        /* 忽略 */
      }
    });
  }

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

  // 转成横屏后，把竖屏标记清掉，下次竖屏还会提醒
  window.addEventListener("orientationchange", function () {
    if (window.matchMedia("(orientation: landscape)").matches) {
      document.documentElement.removeAttribute("data-竖屏继续");
      try {
        sessionStorage.removeItem("代码本_竖屏看过");
      } catch (错) {
        /* 忽略 */
      }
    }
  });
})();
