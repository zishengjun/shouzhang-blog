/*
 * 打招呼.js —— 页面和扩展之间的桥
 *
 * 两个作用：
 *   1. 给 <html> 打标记，让站里的脚本知道「扩展在」
 *   2. 当传话筒：页面脚本没法直接调 chrome.* 接口，
 *      只能通过 window.postMessage 交给这里，再由这里问后台
 *
 * ===== 为什么用 postMessage 而不是直接暴露函数 =====
 *   content script 跑在隔离世界里，和页面共享 DOM 但**不共享 JS 变量**。
 *   页面拿不到 chrome.runtime，这里也拿不到页面的变量。
 *   postMessage 是唯一两边都能用的通道。
 *
 * ===== 安全 =====
 *   只接受同源的消息（event.origin 必须是本站），
 *   只转发白名单里的几种「要」，别的网页就算往这个窗口发消息也进不来。
 */

(function () {
  var 标记 = "data-梦夏手账";
  var 版本标 = "data-梦夏手账-版";
  var 版本 = chrome.runtime.getManifest().version;

  function 打标() {
    var 根 = document.documentElement;
    if (!根) return false;
    根.setAttribute(标记, "1");
    根.setAttribute(版本标, 版本);
    return true;
  }

  if (!打标()) {
    var 观察 = new MutationObserver(function () {
      if (打标()) 观察.disconnect();
    });
    观察.observe(document, { childList: true, subtree: true });
  }

  /* ---------------- 传话筒 ---------------- */

  // 页面发消息时带的消息名，前后缀固定，避免和页面里的其它 postMessage 撞车
  var 问 = "梦夏手账:问";
  var 答 = "梦夏手账:答";

  window.addEventListener("message", function (事) {
    // 只认同源。别的网页嵌我们、或者我们嵌别人，一律不理。
    if (事.source !== window) return;
    if (事.origin !== location.origin) return;

    var 包 = 事.data;
    if (!包 || 包.类型 !== 问 || !包.序号) return;

    // 只转发认识的几种
    var 认得 = ["状态", "取地址", "有权限"];
    if (认得.indexOf(包.要) < 0) return;

    try {
      chrome.runtime.sendMessage(
        { 要: 包.要, bv: 包.bv, 高: 包.高 },
        function (回) {
          // 扩展被禁用/出错时 chrome.runtime.lastError 会有值，别让它冒到控制台
          var 错 = chrome.runtime.lastError;
          window.postMessage(
            {
              类型: 答,
              序号: 包.序号,
              结果: 回 || null,
              错: 错 ? String(错.message || 错) : null,
            },
            location.origin
          );
        }
      );
    } catch (错) {
      window.postMessage(
        { 类型: 答, 序号: 包.序号, 结果: null, 错: String(错) },
        location.origin
      );
    }
  });
})();
