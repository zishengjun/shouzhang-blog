/* ============================================================
   扩展版本检查 —— 旧了就在页角提示升级
   
   为什么需要它：
     用户装上「梦夏手账」以后，我这边继续更新扩展（加功能、修 bug），
     他浏览器里还是旧的，自己也不知道。没有提示的话，
     永远就那么旧着。
   
   怎么判断新旧：
     · 装着的版本：扩展的 打招呼.js 打在 <html data-梦夏手账-版="1.6">
     · 最新版本：本站的 静态/空间/梦夏手账版本.json
     两个一比就知道。都用语义化版本（主.次），逐段比数字，不按字符串比
     （"1.10" 按字符串比会小于 "1.9"，那就闹笑话了）。
   
   什么时候提示：
     · 只在**装了扩展**、且**装的比最新旧**时提示
     · 没装扩展 → 这条跟它没关系，不提示（装扩展的入口在「网站空间」）
     · 一天只提示一次（存 localStorage），别每次翻页都跳出来烦人
       —— 但用户点了「知道了」就当天不再提
   
   提示长什么样：
     右下角一张小纸条，跟站里那套手帐风格一致，不是浏览器原生 alert。
   ============================================================ */
(function () {
  "use strict";

  var 版本档 = "/静态/空间/梦夏手账版本.json";
  var 存键 = "梦夏手账_升级提示_上次";
  var 一天 = 24 * 60 * 60 * 1000;

  /* 拿装着的那版。没有扩展就返回空串。 */
  function 装的版本() {
    try {
      var 根 = document.documentElement;
      if (根.getAttribute("data-梦夏手账") !== "1") return "";
      return 根.getAttribute("data-梦夏手账-版") || "";
    } catch (错) {
      return "";
    }
  }

  /* 语义化版本比大小：逐段比数字。
     返回 true 表示 甲 比 乙 旧。 */
  function 更旧(甲, 乙) {
    var a = String(甲).split(".").map(function (x) { return parseInt(x, 10) || 0; });
    var b = String(乙).split(".").map(function (x) { return parseInt(x, 10) || 0; });
    var 长 = Math.max(a.length, b.length);
    for (var i = 0; i < 长; i++) {
      var 左 = a[i] || 0;
      var 右 = b[i] || 0;
      if (左 < 右) return true;
      if (左 > 右) return false;
    }
    return false;
  }

  /* 今天提示过了吗 */
  function 今天提过() {
    try {
      var 上 = parseInt(localStorage.getItem(存键) || "0", 10);
      return 上 && (Date.now() - 上) < 一天;
    } catch (错) {
      return false;   // 存不了 localStorage（隐私模式）就当没提过
    }
  }

  function 记住() {
    try { localStorage.setItem(存键, String(Date.now())); } catch (错) { /* 存不了就算了 */ }
  }

  /* ---------------- 提示条 ---------------- */
  function 弹提示(装, 新) {
    if (document.getElementById("梦夏升级条")) return;

    var 条 = document.createElement("div");
    条.id = "梦夏升级条";
    条.className = "梦夏升";
    条.innerHTML =
      '<div class="梦夏升文">' +
      '  <b>梦夏手账有新版本</b>' +
      '  <span>你装的是 v' + 装 + '，最新是 v' + 新 + '</span>' +
      '</div>' +
      '<a class="梦夏升去" href="/空间/">去更新</a>' +
      '<button class="梦夏升关" type="button" aria-label="知道了">✕</button>';

    document.body.appendChild(条);
    // 进来先滑上来，别硬生生出现
    requestAnimationFrame(function () { 条.classList.add("在"); });

    条.querySelector(".梦夏升关").addEventListener("click", function () {
      条.classList.remove("在");
      记住();
      setTimeout(function () { if (条.parentNode) 条.parentNode.removeChild(条); }, 260);
    });

    条.querySelector(".梦夏升去").addEventListener("click", 记住);
  }

  /* ---------------- 主流程 ---------------- */
  function 查() {
    var 装 = 装的版本();
    if (!装) return;                 // 没装扩展，不管
    if (今天提过()) return;           // 今天提过了

    // 拿最新版本。加时间戳防缓存 —— 不然用户永远看到旧的 json
    fetch(版本档 + "?t=" + Math.floor(Date.now() / 60000), { cache: "no-store" })
      .then(function (回) {
        if (!回.ok) throw new Error("拿不到版本清单");
        return 回.json();
      })
      .then(function (据) {
        var 新 = (据 && 据.最新版) || "";
        if (!新) return;
        if (!更旧(装, 新)) return;      // 不比旧的，什么都不做
        弹提示(装, 新);
      })
      .catch(function () {
        // 拿不到清单就算了 —— 这是锦上添花的功能，不能因为它报错
      });
  }

  /* 书页.js 换页会把 <html> 上的属性留着，所以每次换页重查一次也没问题；
     但页面初次加载就够了。放 DOMContentLoaded 后面跑，
     免得跟正文渲染抢。 */
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", function () { setTimeout(查, 1200); });
  } else {
    setTimeout(查, 1200);
  }
})();
