// 空闲预取：页面自己跑起来之后，趁闲把站里其他几个主要页面先拉进浏览器缓存。
//
// 为什么这么做：这站是服务端直出，每次点导航都要重新走一遍「请求 → 等 HTML → 解析」。
// 如果在上一个页面闲着的时候就把下一个页面的 HTML 预取下来，点过去几乎是瞬开。
//
// 几条自我约束（不做的话会变成"偷跑流量"）：
//   1. 只在页面 load 之后、浏览器真正空闲（requestIdleCallback）时才动；
//   2. 开了省流量模式（saveData）或走的是 2G/慢速网络就整个不干；
//   3. 一次只取一个，隔 800ms，避免和别的请求抢带宽；
//   4. 这次会话里取过的记在 sessionStorage，来回跳不重复取；
//   5. 页面切到后台就停（标签页关掉/切走时不该继续偷流量）。
//
// 怎么预取：用 <link rel="prefetch">，交给浏览器自己的预取机制
// （它知道什么时候该真去取、什么时候该丢，比 fetch 下来揣在 JS 里省内存）。
(function () {
  "use strict";

  // 预取顺序＝侧栏导航的顺序。放前面的是用户更可能点到的。
  var 预取表 = ["/文章/", "/空间/", "/emo/", "/视频/", "/动态/", "/安利/"];
  var 间隔毫秒 = 800;
  var 存键 = "预取过";

  var 连 = navigator.connection || navigator.mozConnection || navigator.webkitConnection;
  if (连 && (连.saveData || /(^|-)2g$/.test(连.effectiveType || ""))) return;

  function 记过() {
    try {
      return JSON.parse(sessionStorage.getItem(存键) || "[]");
    } catch (e) {
      return [];
    }
  }
  function 记下(址) {
    try {
      var 已 = 记过();
      已.push(址);
      sessionStorage.setItem(存键, JSON.stringify(已.slice(-30)));
    } catch (e) { }
  }
  function 取过了吗(址) {
    return 记过().indexOf(址) >= 0;
  }

  function 预取(址) {
    if (取过了吗(址)) return false;
    var 条 = document.createElement("link");
    条.rel = "prefetch";
    /* 不写 as：写了 Chrome 会当成 preload 来管，几秒内没用上就在控制台报
       "resource was preloaded but not used"（用户控制台里那串黄字就是它）。
       prefetch 本来就不需要 as。 */
    条.href = 址;
    条.setAttribute("data-预取", "");
    document.head.appendChild(条);
    记下(址);
    return true;
  }

  var 序 = 0;
  function 下一步() {
    if (document.visibilityState === "hidden") return;
    while (序 < 预取表.length && 取过了吗(预取表[序])) 序++;
    if (序 >= 预取表.length) return;
    预取(预取表[序]);
    序++;
    setTimeout(下一步, 间隔毫秒);
  }

  var 闲 = window.requestIdleCallback || function (做) {
    return setTimeout(function () { 做({ timeRemaining: function () { return 50; } }); }, 1200);
  };

  function 开始() {
    闲(function () { 下一步(); }, { timeout: 3000 });
  }

  if (document.readyState === "complete") 开始();
  else window.addEventListener("load", 开始);

  /* 鼠标挪到站内链接上时，把这一页提前取掉 —— 比"按清单猜"准得多。
     不接管点击，网关掉也不影响正常跳转。 */
  document.addEventListener("mouseover", function (事) {
    var 点 = 事.target && 事.target.closest ? 事.target.closest("a[href]") : null;
    if (!点) return;
    var 址 = 点.getAttribute("href") || "";
    if (址.charAt(0) !== "/" || 址.indexOf("//") === 0) return;   // 只要站内相对地址
    if (点.target && 点.target !== "_self") return;
    预取(址.split("#")[0]);
  }, { passive: true });
})();
