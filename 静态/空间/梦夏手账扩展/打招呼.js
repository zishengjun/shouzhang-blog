/*
 * 打招呼.js —— 梦夏手账扩展的「我在这儿」标记
 *
 * 只做一件事：在页面根元素上留两个属性，告诉站里的脚本「扩展装上了、是哪个版本」。
 *
 * 为什么用属性、不用消息通道：
 *   content script 跑在隔离世界里，但 DOM 是共用的。
 *   放映室.js 只要读一下 document.documentElement 的属性就知道能不能走直连，
 *   不用 sendMessage（那个是异步的，等回来第一片可能已经开始下了）。
 *
 * 为什么是 document_start：
 *   放映室.js 可能在 readyState 还是 loading 的时候就要判断。
 *   document_start 比页面里任何脚本都早，属性一定先就位。
 *
 * 为什么只注入顶层页面（manifest 里没写 all_frames）：
 *   网站空间里的应用跑在 iframe 里，那些 iframe 不会重复打标；
 *   安装向导要判断时直接读 window.top.document（同源，读得到）。
 *
 * 为什么不带 declarativeNetRequestFeedback：
 *   那个权限会在扩展页显示「读取你的浏览记录」这类提示，装的人会犹豫。
 *   本扩展只改 B 站视频流的两个请求头，用不上它。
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

  // 绝大多数情况下 document_start 时 <html> 已经有了，直接打；
  // 万一还没有（极早期 / XML 文档），等它出现再打。
  if (!打标()) {
    var 观察 = new MutationObserver(function () {
      if (打标()) 观察.disconnect();
    });
    观察.observe(document, { childList: true, subtree: true });
  }
})();
