/* ============================================================
   书 —— 翻书方向、活页环开合、翻页角、开书（基页.html 在 <head> 里同步加载）
   ------------------------------------------------------------
   为什么放在 <head> 里、不加 defer：
     跨页面视图过渡的 pagereveal 事件在新页面「第一次渲染之前」就触发，
     脚本放在 body 末尾时有可能已经错过，翻页方向就永远是默认的「向前」。

   翻页方向怎么判断（旧页面在 pageswap 里判断，DOM 是完整的；
   结果写进 sessionStorage，新页面在 pagereveal 里读出来交给 CSS）：
     · 浏览器后退 / 前进        → 比较历史记录的序号
     · 侧栏里跳到排在前面的栏目  → 向后；排在后面的 → 向前
     · 同一栏目里从文章回到列表  → 向后
     · 同一页换 ?页=           → 页码小了向后、大了向前
     · 同一页只换筛选          → 轻（只晃一下，不整页翻）
     · 刷新                    → 不翻
   ============================================================ */
(function () {
  "use strict";

  var 根 = document.documentElement;
  var 方向键 = "书.方向";

  function 读会话(键) {
    try { return sessionStorage.getItem(键); } catch (错) { return null; }
  }

  function 写会话(键, 值) {
    try {
      if (值 === null) sessionStorage.removeItem(键);
      else sessionStorage.setItem(键, 值);
    } catch (错) { /* 隐私模式存不了就不翻方向 */ }
  }

  // ---------------- 开书：这次会话里第一次打开站点
  var 少动 = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (!少动 && !读会话("书.翻开过")) {
    根.classList.add("开书");
  }
  写会话("书.翻开过", "1");

  // ---------------- 活页环：换页时先打开、新页铺好再合上（样子在 书.css「6. 活页环」）
  //   旧页面：点了站内链接 → 环打开 → 稍等一下再跳（不等的话本机响应太快，还没打开就被换走了）
  //   新页面：pagereveal 时环保持打开（和旧页最后一帧对上）→ 换页过渡放完 → 合上
  //   浏览器后退 / 前进不经过点击：新页面那一半照样有，只是少了「打开」那一下
  var 能过渡 = "onpagereveal" in window;
  var 开环等毫秒 = 210;

  function 开环() { 根.classList.add("环开"); }

  function 合环(延) {
    setTimeout(function () { 根.classList.remove("环开"); }, 延 || 0);
  }

  // 第一次打开：环也是开着的，开书动画放完一起合上
  if (根.classList.contains("开书")) 开环();

  document.addEventListener("click", function (事) {
    // 书页.js（SPA 换页）已经在捕获阶段接管了这类点击：它会让整页不重载，
    // 环的开合由它自己管。这里让开，别再插一脚去 location.href。
    if (事.defaultPrevented) return;
    if (少动 || !能过渡 || 事.button !== 0) return;
    if (事.metaKey || 事.ctrlKey || 事.shiftKey || 事.altKey) return;   // 新标签 / 新窗口打开
    var 链 = 事.target.closest && 事.target.closest("a[href]");
    if (!链 || 链.hasAttribute("download")) return;
    if (链.target && 链.target !== "_self") return;
    if (!document.body || !document.body.classList.contains("夜空侧栏")) return;

    /* 带 data-不换页 的链接是「本页自己处理」的（放映室点票换片、音乐台点歌放歌）。
       这个监听在 <head> 里注册，比页面脚本的冒泡监听先跑，
       所以不能指望 事.defaultPrevented —— 那时页面还没来得及 preventDefault。
       不在这里让开的话，点票会走 location.href 整页重载：
       地址被冲成只剩 ?部=，?页= 和放映状态全丢（踩过）。 */
    if (链.closest("[data-不换页]")) return;

    var 去 = new URL(链.href, location.href);
    if (去.origin !== location.origin) return;
    // 只换锚点（#留言）不是换页
    if (去.pathname === location.pathname && 去.search === location.search && 去.hash) return;

    事.preventDefault();
    if (根.classList.contains("环开") && 根.dataset.要去) return;     // 连点：已经在开了
    根.dataset.要去 = 去.href;
    开环();
    setTimeout(function () { location.href = 去.href; }, 开环等毫秒);
  });

  // 从浏览器的往返缓存里退回来：页面还停在「环开着、正要走」的那一刻，合上
  window.addEventListener("pageshow", function (事) {
    if (事.persisted) {
      delete 根.dataset.要去;
      合环(120);
    }
  });

  // ---------------- 侧栏栏目：顺序就是书的页序
  function 栏目们() {
    return [].slice.call(document.querySelectorAll(".导航 .导航项")).map(function (链) {
      return new URL(链.href, location.href).pathname;
    });
  }

  // 一个地址属于第几栏。精确等于栏目地址最好；否则取最长的前缀（文章页 /文章/xx/ 归「我的主页」）。
  // 首页的地址是 / 或 /zisheng/，只认精确匹配，不然所有页面都成了它的子页。
  function 归栏(路径, 栏) {
    var 最好 = -1;
    var 最长 = -1;
    for (var 序 = 0; 序 < 栏.length; 序++) {
      if (路径 === 栏[序]) return { 序: 序, 精确: true };
      if (序 > 0 && 路径.indexOf(栏[序]) === 0 && 栏[序].length > 最长) {
        最好 = 序;
        最长 = 栏[序].length;
      }
    }
    return { 序: 最好, 精确: false };
  }

  function 判方向(从地址, 到地址) {
    var 从 = new URL(从地址, location.href);
    var 到 = new URL(到地址, location.href);

    if (从.pathname === 到.pathname) {
      var 从页 = parseInt(从.searchParams.get("页") || "1", 10) || 1;
      var 到页 = parseInt(到.searchParams.get("页") || "1", 10) || 1;
      if (到页 < 从页) return "向后";
      if (到页 > 从页) return "向前";
      return "轻";
    }

    var 栏 = 栏目们();
    var 甲 = 归栏(从.pathname, 栏);
    var 乙 = 归栏(到.pathname, 栏);
    if (甲.序 >= 0 && 乙.序 >= 0) {
      if (乙.序 < 甲.序) return "向后";
      if (乙.序 > 甲.序) return "向前";
      // 同一栏：从里页（文章）回到栏目首页，是往回翻
      if (乙.精确 && !甲.精确) return "向后";
    }
    return "向前";
  }

  // 旧页面：要离开了，判断往哪边翻
  window.addEventListener("pageswap", function (事) {
    if (!事.viewTransition) return;
    var 激活 = 事.activation;
    if (!激活 || 激活.navigationType === "reload") {
      事.viewTransition.skipTransition();
      写会话(方向键, null);
      return;
    }
    var 方向 = "向前";
    if (激活.navigationType === "traverse" && 激活.entry && window.navigation && navigation.currentEntry) {
      方向 = 激活.entry.index < navigation.currentEntry.index ? "向后" : "向前";
    } else if (激活.entry && 激活.entry.url) {
      方向 = 判方向(location.href, 激活.entry.url);
    }
    写会话(方向键, 方向);
  });

  // 新页面：第一次渲染前，把方向交给 CSS 的 :active-view-transition-type()
  window.addEventListener("pagereveal", function (事) {
    if (!事.viewTransition) return;
    var 方向 = 读会话(方向键);
    写会话(方向键, null);
    if ((方向 === "向后" || 方向 === "轻") && 事.viewTransition.types) {
      事.viewTransition.types.add(方向);
    }
    // 环先开着（和旧页最后一帧一样），新页滑进来以后再合上
    if (!少动) {
      开环();
      事.viewTransition.finished.then(function () { 合环(60); }, function () { 合环(0); });
    }
  });

  // ---------------- 页面就绪以后：开书收尾 + 翻页角
  function 就绪() {
    var 主区 = document.querySelector(".主区");

    // 开书动画结束就把类摘掉：transform / filter 留在主区上会让里面的 position:fixed 跟着偏
    if (根.classList.contains("开书")) {
      var 收尾 = function () { 根.classList.remove("开书"); 合环(0); };
      // 子元素的动画结束也会冒泡上来，只认主区自己的「书开封」
      if (主区) {
        主区.addEventListener("animationend", function (事) {
          if (事.target === 主区 && 事.animationName === "书开封") 收尾();
        });
      }
      setTimeout(收尾, 1600);
    }

    画翻页角();
  }

  // 右下角的翻页角：只在手帐纸页上有（首页是封面大图，网站空间右下角是档案袋）
  function 画翻页角() {
    var 体 = document.body;
    if (!体.classList.contains("手帐页") || 体.classList.contains("空间页")) return;

    var 链们 = [].slice.call(document.querySelectorAll(".导航 .导航项"));
    if (链们.length < 2) return;
    var 当前 = -1;
    链们.forEach(function (链, 序) { if (链.classList.contains("选中")) 当前 = 序; });
    if (当前 < 0) return;

    var 末页 = 当前 === 链们.length - 1;
    var 下一个 = 链们[末页 ? 0 : 当前 + 1];
    var 名 = (下一个.querySelector(".导航字") || 下一个).textContent.trim();

    var 角 = document.createElement("a");
    角.className = "书角";
    角.href = 下一个.href;
    角.setAttribute("aria-label", 末页 ? "合上书，回到封面" : "翻到下一页：" + 名);

    var 字 = document.createElement("span");
    字.className = "书角字";
    var 页码 = document.createElement("b");
    页码.textContent = "第 " + (当前 + 1) + " 页";
    字.appendChild(页码);
    字.appendChild(document.createTextNode(末页 ? "合上书，回到封面" : "翻到「" + 名 + "」›"));
    角.appendChild(字);

    // 一次会话只招手一次，免得每页都晃
    if (!读会话("书.招过手")) {
      角.classList.add("招手");
      写会话("书.招过手", "1");
    }

    体.appendChild(角);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", 就绪);
  } else {
    就绪();
  }

  // 给 书页.js（SPA 换页）用：换完 DOM 以后重画右下角那个翻页角。
  // 翻页角是按「当前选中哪一栏」算的，换页后必须重算，不能沿用旧的。
  window.书_画翻页角 = function () {
    var 旧角 = document.querySelector(".书角");
    if (旧角) 旧角.remove();
    画翻页角();
  };
})();

/* ---------------- 资源自愈：加载失败自己再要一次 ----------------
   为什么需要：Chromium 对「失败的样式表 / 失败的图片」不会自动重试。
   一次网络抖动就会让整页少一份样式或几张图，而且**只有手动刷新才恢复**——
   实测现象是版面塌掉、海报变白块，刷新后又好了，用户根本无从判断。
   这里统一兜一层：失败就带时间戳再要一次，成功就悄悄补上。
   只在真的出错时动手，正常加载完全不受影响。 */
(function () {
  "use strict";
  if (window.__资源自愈) return;
  window.__资源自愈 = { 重试: 0 };

  function 带戳(址) {
    var 分隔 = 址.indexOf("?") >= 0 ? "&" : "?";
    return 址 + 分隔 + "重试=" + Date.now();
  }

  // 图片：失败就换带时间戳的地址重来一次（只重来一次，不会死循环）
  window.addEventListener("error", function (事) {
    var 元 = 事.target;
    if (!元 || 元.tagName !== "IMG") return;
    if (元.dataset.已重试) return;
    元.dataset.已重试 = "1";
    var 原 = 元.getAttribute("src") || "";
    if (!原 || 原.indexOf("data:") === 0) return;
    window.__资源自愈.重试++;
    元.src = 带戳(原);
  }, true);

  // 样式表：没建起 sheet，或者建起来了但**里面一条规则都没有**，都算没拿到。
  // 为什么第二种也要管（2026-11-30 实测）：
  //   请求被截断 / 拿到空响应时，浏览器照样会生成 link.sheet，
  //   只是 cssRules.length === 0 —— 页面于是完全没样式，而 Chrome 不会自己重试。
  //   用户看到的就是「整页白底黑字」，刷新一次才恢复。
  function 补样式() {
    var 链们 = document.querySelectorAll('link[rel="stylesheet"]');
    for (var i = 0; i < 链们.length; i++) {
      var 链 = 链们[i];
      var 是空的 = false;
      if (!链.sheet) {
        是空的 = true;
      } else {
        try {
          if (链.sheet.cssRules.length === 0) 是空的 = true;
        } catch (错误) {
          是空的 = false;          // 跨源读不到规则，别乱重试
        }
      }
      if (!是空的) continue;
      var 轮 = parseInt(链.dataset.已重试 || "0", 10);
      if (轮 >= 2) continue;
      链.dataset.已重试 = String(轮 + 1);
      window.__资源自愈.重试++;
      var 新链 = 链.cloneNode(false);
      新链.href = 带戳(链.href);
      链.parentNode.insertBefore(新链, 链.nextSibling);
    }
  }

  window.__资源自愈.补样式 = 补样式;

  // 为什么不能只挂 window.load（2026-11-30 踩到）：
  //   Edge 在把 loading="lazy" 的图片替换成占位图时，会**推迟 load 事件**
  //   （控制台那条 "Load events are deferred"）。
  //   挂在 load 上的自愈于是永远不执行 —— 等于没写。
  //   改成 DOMContentLoaded 立刻查，再隔一段时间补查几次，不依赖 load。
  function 起查() {
    补样式();
    window.setTimeout(补样式, 800);
    window.setTimeout(补样式, 2500);
    window.setTimeout(补样式, 6000);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", 起查);
  } else {
    起查();
  }
  window.addEventListener("load", 补样式);
})();


/* ---------------- 样式自检：只在真的不对时出现 ----------------
   为什么放这里：有的问题在开发机上复现不出来（浏览器差异、扩展、渲染模式）。
   与其猜，不如让页面自己把结论写在屏幕上：哪份样式没加载、加载了但规则是空的、
   页面是不是跑在「怪异模式」（compatMode 不是 CSS1Compat）。
   正常时完全不显示，不打扰任何人。 */
(function () {
  "use strict";
  function 报(内容) {
    if (document.getElementById("__样式自检")) return;
    var 盒 = document.createElement("div");
    盒.id = "__样式自检";
    盒.style.cssText = "position:fixed;left:12px;bottom:12px;z-index:99999;max-width:min(600px,92vw);" +
      "background:#2b1b1b;color:#ffe9e9;font:13px/1.75 system-ui,-apple-system,'Microsoft YaHei',sans-serif;" +
      "padding:12px 15px;border-radius:8px;box-shadow:0 10px 30px rgba(0,0,0,.45);" +
      "border:1px solid #ff8a8a;white-space:pre-wrap;word-break:break-all";
    盒.textContent = 内容;
    document.body.appendChild(盒);
  }

  function 查() {
    var 问题 = [];
    if (document.compatMode !== "CSS1Compat") {
      问题.push("页面跑在怪异模式：" + document.compatMode + "（doctype 没被识别）");
    }
    var 链们 = document.querySelectorAll('link[rel="stylesheet"]');
    for (var i = 0; i < 链们.length; i++) {
      var 链 = 链们[i];
      var 名 = decodeURIComponent((链.getAttribute("href") || "").split("/").pop().split("?")[0]);
      if (!链.sheet) {
        问题.push("没加载：" + 名);
        continue;
      }
      var 数 = -1;
      try { 数 = 链.sheet.cssRules.length; } catch (错误) { 数 = -2; }
      if (数 === 0) 问题.push("加载了但 0 条规则：" + 名);
      if (数 === -2) 问题.push("读不到规则（跨源？）：" + 名);
    }
    if (问题.length) {
      报("样式自检发现问题：\n· " + 问题.join("\n· ") +
         "\n\n浏览器：" + navigator.userAgent);
    }
  }

  // 同样不能依赖 load（见上面「文档 load 会被推迟」那段）。
  // 等到重试都跑过一轮再看，避免误报。
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", function () {
      window.setTimeout(查, 9000);
    });
  } else {
    window.setTimeout(查, 9000);
  }
})();
