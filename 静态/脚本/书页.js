/* ============================================================
   书页 —— 前台整站变成「不重载页面」的换页（SPA 式）
   ============================================================
   为什么做这个
     以前点侧栏是整页跳转：浏览器新开一个文档，CSS 要重新解析、光标要重新解码，
     这几十毫秒里画的是系统光标 —— 用户看到的就是「跳转那一下鼠标变回自己的」。
     参考站（rainzt.cn）不会有这个问题，因为它用 swup 只换内容、整页从不刷新。

   做法（不引第三方库，两百行够用）
     1. 拦下站内的普通链接点击 → fetch 新页面 HTML
     2. 从新 HTML 里取出：<body class>、主区内容、每个区块的 <title>
     3. 用 document.startViewTransition 包住「换 DOM」这一步 —— 翻页动画照旧
     4. <html> 不动、文档不重载 → 光标、字体、CSS 全都在，一次都不会断

   要换哪些 DOM
     .主区 里的内容（各页不一样的正文）
     <body class>（手帐页 / 首屏页 / 空间页 ……，样式全靠它）
     <title>
     <head> 里该页才有的样式表（比如 空间.css / 账号.css）—— 靠 data-页面样式 标记
     页面级脚本（空间.js / 音乐台.js 这些）—— 靠 data-页面脚本 标记

   脚本重复执行怎么办（这是 SPA 最容易出事的地方）
     每次换页把页面级脚本的 <script> 重新插一遍，让它们对新 DOM 重新初始化。
     但 document / window 上的监听会累积，所以每个脚本自己用
     「已挂过就跳过」的守卫（看文件里的 全局守卫）。
     全局的东西（书.js / 转屏.js / 鼠标.js）只在第一次加载，不重跑。

   不拦哪些链接
     后台 /写/、Django admin /后台/、外站、新窗口（target）、下载、
     Ctrl/Cmd/Shift 点击、中键、api/、静态文件、.xml/.txt —— 一律走普通跳转。
   ============================================================ */
(function () {
  "use strict";

  // 给排查用的痕迹（线上无害，只是几个属性）
  window.__书页 = { 启动: false, 拦截: 0, 取回: 0, 换好: 0, 错: "" };

  // 浏览器不支持就没有这回事：老老实实跳转
  if (!window.fetch || !window.DOMParser || !history.pushState) return;
  window.__书页.启动 = true;

  var 根 = document.documentElement;
  var 能过渡 = typeof document.startViewTransition === "function";

  // 不接管的地址：后台、admin、接口、静态资源、外站。
  // 前缀从模板给的 window.__站前缀 拿：/zisheng 入口下真实路径是 /zisheng/写/，
  // 写死 "/写/" 永远匹配不上 —— 后台页会被当普通页塞进 .主区，而后台模板
  // 根本没有 .主区，换页失败地址却已经 push 成 /写/，表现就是「点写作后台
  // 先进了我的账户、再点一次才真进后台」（实测踩过）。
  var 前缀 = window.__站前缀 || "";
  var 跳过前缀 = [前缀 + "/写/", 前缀 + "/后台/", 前缀 + "/api/",
                  前缀 + "/静态/", 前缀 + "/上传/"];

  function 可接管(地址) {
    if (地址.origin !== location.origin) return false;
    跳过前缀.forEach(function () {});
    for (var i = 0; i < 跳过前缀.length; i++) {
      if (地址.pathname.indexOf(跳过前缀[i]) === 0) return false;
    }
    if (/\.(xml|txt|json|zip|pdf|png|jpe?g|gif|svg|webp|mp4|mp3|cur|ico)$/i.test(地址.pathname)) return false;
    return true;
  }

  // ---------------- 换页
  var 正在换 = false;

  function 摘样式(doc, 选择器) {
    return [].slice.call(doc.querySelectorAll(选择器));
  }

  // head 里该页才有的样式表：按 href 比对，新页有旧页没有就加，反之去掉
  function 换样式(新doc) {
     var 新表 = 摘样式(新doc, "link[data-页面样式]");
     var 旧表 = 摘样式(document, "link[data-页面样式]");
     var 旧址 = 旧表.map(function (l) { return l.getAttribute("href"); });
     var 新址 = 新表.map(function (l) { return l.getAttribute("href"); });

    // 去掉新页不要的
    旧表.forEach(function (l) {
      if (新址.indexOf(l.getAttribute("href")) < 0) l.remove();
    });
    // 加上新页要的
    新表.forEach(function (l) {
      var 址 = l.getAttribute("href");
      if (旧址.indexOf(址) >= 0) return;
      if (document.querySelector('link[data-页面样式][href="' + 址.replace(/"/g, '\\"') + '"]')) return;
      var 新 = document.createElement("link");
      新.rel = "stylesheet";
      新.href = 址;
      新.setAttribute("data-页面样式", "");
      document.head.appendChild(新);
    });
  }

  // 页面级脚本：先全摘掉，再按新页插一遍（顺序照新 HTML 里的）
  function 换脚本(新doc) {
    摘样式(document, "script[data-页面脚本]").forEach(function (s) { s.remove(); });

    var 新们 = 摘样式(新doc, "script[data-页面脚本]");
    新们.forEach(function (原) {
      var 新 = document.createElement("script");
      var 址 = 原.getAttribute("src");
      if (址) {
        新.src = 址;
        新.async = false;           // 保持顺序，后面依赖前面的
      } else {
        新.textContent = 原.textContent;
      }
      新.setAttribute("data-页面脚本", "");
      document.body.appendChild(新);
    });
  }

  // 页面里内联的 <script>（不是 src 的，比如 文章.html 里那段目录高亮）
  function 换内联脚本(新doc) {
    摘样式(document, "script[data-页内脚本]").forEach(function (s) { s.remove(); });
    摘样式(新doc, "script[data-页内脚本]").forEach(function (原) {
      var 新 = document.createElement("script");
      新.textContent = 原.textContent;
      新.setAttribute("data-页内脚本", "");
      document.body.appendChild(新);
    });
  }

  function 换内容(新doc) {
    // body 的类：样式全靠它（手帐页 / 首屏页 / 空间页）
    var 新类 = 新doc.body.getAttribute("class") || "";
    // 注意：这里只清「属于上一页的状态」，别碰 环开 ——
    // 环是这次换页刚打开的，正放到一半，清掉就等于把动画掐了（踩过：
    // 表现是「切几次以后环的动画没了」）。
    根.classList.remove("整本", "藏光标", "抽屉开");
    document.body.className = 新类;

    // 主区
    var 新主 = 新doc.querySelector(".主区");
    var 旧主 = document.querySelector(".主区");
    if (!新主 || !旧主) return false;
    旧主.className = 新主.className;
    旧主.innerHTML = 新主.innerHTML;

    // 侧栏里「选中」那枚书签
    var 新导航 = 新doc.querySelectorAll(".导航 .导航项");
    var 旧导航 = document.querySelectorAll(".导航 .导航项");
    for (var i = 0; i < 旧导航.length && i < 新导航.length; i++) {
      旧导航[i].classList.toggle("选中", 新导航[i].classList.contains("选中"));
    }

    // 顶条上的当前栏目（手机竖屏）
    摘样式(document, ".顶条签").forEach(function (旧) {
      var 新 = 新doc.querySelector(".顶条签");
      if (新) 旧.textContent = 新.textContent;
    });

    // 侧栏底部（登录 / 退出）可能变
    var 新底 = 新doc.querySelector(".侧栏底");
    var 旧底 = document.querySelector(".侧栏底");
    if (新底 && 旧底) 旧底.innerHTML = 新底.innerHTML;

    // 标题
    var 新标 = 新doc.querySelector("title");
    if (新标) document.title = 新标.textContent;

    换样式(新doc);
    return true;
  }

  function 收尾(新doc, 地址) {
    // 页面级脚本最后插：DOM 已经就位，它们初始化时才找得到元素
    换脚本(新doc);
    换内联脚本(新doc);

    // 通知各页面脚本（可选的约定）
    document.dispatchEvent(new CustomEvent("书:换页完成", { detail: { 地址: 地址 } }));

    // 新的翻页角（书.js 留的钩子；没加载就跳过）
    if (window.书_画翻页角) window.书_画翻页角();
  }

  function 换页(地址, 历史方式) {
    if (正在换) return;
    正在换 = true;

    // 环先打开（和整页跳转时一个手感）
    开环();

    // 注意：HTTP 头的值只能是 ISO-8859-1，写中文会当场抛
    //「TypeError: String contains non ISO-8859-1 code point」——
    // 这个错在 fetch 之前同步抛，被 catch 接住以后就整页跳转了，看着像「SPA 没生效」。
    // 本来也不需要自定义头：服务端照旧返回整页 HTML，我们自己从里面取 .主区。
    fetch(地址.href, { credentials: "same-origin" })
      .then(function (回) {
        if (!回.ok) throw new Error("HTTP " + 回.status);
        return 回.text();
      })
      .then(function (html) {
        window.__书页.取回 += 1;
        var 新doc = new DOMParser().parseFromString(html, "text/html");

        // 新页不是前台书版式（没有 .主区，比如后台登录页）：别 push 地址再失败，
        // 直接整页跳过去。先 push 后失败的话，地址已经变成 /写/ 而画面还停着
        // 旧页 —— 看起来就是「点了一次没进去」（实测踩过）。
        if (!新doc.querySelector(".主区")) {
          合环();
          正在换 = false;
          location.href = 地址.href;
          return;
        }

        if (历史方式 === "push") {
          history.pushState({ 书页: true }, "", 地址.href);
        }

        // 注意：startViewTransition 的回调是**异步**执行的（浏览器先给旧页面拍快照，
        // 再调回调换 DOM）。所以「换 DOM + 插页面脚本」必须都写在这个回调里，
        // 不能回调一调完就在外面接着插脚本 —— 那时新 DOM 还没进来，
        // 页面脚本找不到元素，整页就只剩空壳（这个坑踩过）。
        var 做完 = function () {
          换内容(新doc);
          收尾(新doc, 地址);
        };

        if (能过渡 && !window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
          var 过渡 = document.startViewTransition(做完);
          过渡.finished.then(function () { 合环(); }, function () { 合环(); });
        } else {
          做完();
          合环();
        }

        window.__书页.换好 += 1;
        正在换 = false;
      })
      .catch(function (错) {
        // 拿不到就老实整页跳转，别让人点了没反应
        // 错误写进 sessionStorage：整页跳转会把 window 上的痕迹全冲掉，这样才查得到原因
        try {
          sessionStorage.setItem("书页.错", String(错 && (错.stack || 错.message) || 错));
        } catch (e2) { /* 存不了就算了 */ }
        window.__书页.错 = String(错 && 错.message || 错);
        合环();
        正在换 = false;
        location.href = 地址.href;
      });
  }

  // 合上环。
  // 为什么不是「过渡结束就立刻合」：startViewTransition 的 finished 一般几十毫秒就
  // resolve 了，而「打开」这个动作本身要 200ms（见 书.css 里 html.环开 .环半 的过渡）。
  // 一 resolve 就合，等于刚开一条缝就关回去 —— 用户看到的就是「环的动画没了」。
  // 所以合环前先保证这一轮至少开了 最少开毫秒，让「掰开」这一下看得见。
  var 环开于 = 0;
  var 最少开毫秒 = 260;

  function 开环() {
    if (根.classList.contains("环开")) return;   // 已经在开了，别重置计时
    根.classList.add("环开");
    环开于 = Date.now();
  }

  function 合环() {
    var 已开 = Date.now() - 环开于;
    var 还差 = Math.max(0, 最少开毫秒 - 已开);
    setTimeout(function () { 根.classList.remove("环开"); }, 还差);
  }

  // ---------------- 拦链接
  // 必须用 capture 阶段：书.js（在 <head> 里）也拦点击，它会给整页跳转留 0.21 秒的环动画。
  // 冒泡阶段谁先注册谁先跑，书.js 在 head 里，一定比这里早 —— 那样点击被它抢走、
  // 走 location.href 整页重载，SPA 就白做了。capture 永远先于冒泡，这里先拦住，
  // 书.js 那边看到 事.defaultPrevented 就会自己让开。
  document.addEventListener("click", function (事) {
    if (事.defaultPrevented || 事.button !== 0) return;
    if (事.metaKey || 事.ctrlKey || 事.shiftKey || 事.altKey) return;

    var 链 = 事.target.closest && 事.target.closest("a[href]");
    if (!链) return;
    if (链.target && 链.target !== "_self") return;
    if (链.hasAttribute("download")) return;

    // 带 data-不换页 的链接：页面自己管，别当站内跳转接管。
    // 音乐台的歌曲行就是这样 —— 它要点一下原地放歌，而不是跳到「?歌=N」那个地址。
    // 为什么不能只靠事.defaultPrevented：下面要 stopPropagation，
    // 而这里是 capture 阶段，先于页面自己的冒泡监听跑，
    // 页面的处理器根本没机会 preventDefault（踩过：列表点了没反应）。
    if (链.closest("[data-不换页]")) return;

    var 址;
    try { 址 = new URL(链.href, location.href); } catch (错) { return; }
    if (!可接管(址)) return;

    // 只换锚点（同页滚到某处）：不接管
    if (址.pathname === location.pathname && 址.search === location.search) return;

    事.preventDefault();
    事.stopPropagation();          // 别让 书.js 再拦一遍
    window.__书页.拦截 += 1;
    换页(址, "push");
  }, true);

  // 前进 / 后退
  window.addEventListener("popstate", function () {
    var 址 = new URL(location.href);
    if (!可接管(址)) { location.reload(); return; }
    换页(址, "none");
  });

  // 让 书.js 能重画翻页角
  document.addEventListener("书:要翻页角", function () {
    var 旧角 = document.querySelector(".书角");
    if (旧角) 旧角.remove();
  });
})();
