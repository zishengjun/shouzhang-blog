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
    //
    // 为什么不写「事.source !== window」：本站的页面经常跑在「空间」的 iframe 里，
    // 那时候消息是 iframe 发给 window.top 的，source 是那一帧而不是顶层窗口，
    // 按旧写法会被直接丢掉（表现就是一键按钮点了没反应）。
    // 同源已经能保证「发信的是本站自己的页面」，够用了。
    if (事.origin !== location.origin) return;

    var 包 = 事.data;
    if (!包 || 包.类型 !== 问 || !包.序号) return;

    // 只转发认识的几种。
    // 认本站 是「一键绑定」用的：它允许在**还没绑定**时调用（见 后台.js 的说明），
    // 所以这里不加额外限制，绑定校验全在后台做。
    var 认得 = ["状态", "取地址", "有权限", "认本站"];
    if (认得.indexOf(包.要) < 0) return;

    // 回到「发信的那一帧」：顶层页面发就回顶层，iframe 发就回 iframe。
    var 回信窗 = 事.source || window;

    try {
      chrome.runtime.sendMessage(
        { 要: 包.要, bv: 包.bv, 高: 包.高 },
        function (回) {
          // 扩展被禁用/出错时 chrome.runtime.lastError 会有值，别让它冒到控制台
          var 错 = chrome.runtime.lastError;
          回信窗.postMessage(
            {
              类型: 答,
              序号: 包.序号,
              结果: 回 || null,
              错: 错 ? String(错.message || 错) : null,
            },
            事.origin
          );
        }
      );
    } catch (错) {
      回信窗.postMessage(
        { 类型: 答, 序号: 包.序号, 结果: null, 错: String(错) },
        事.origin
      );
    }
  });
})();
