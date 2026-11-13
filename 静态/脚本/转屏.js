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
