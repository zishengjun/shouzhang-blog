/* ============================================================
   照片墙：真的把纸翻过去（2026-11-26）

   用户要求：「点折角时整页纸真的翻过去」。

   为什么不用 CSS 动画糊一下：
     书页.js（全站的换页 SPA）会拦掉站内链接、只换 .主区 的 DOM。
     它换完不会重算跨页的缩放倍率，结果就是翻完页画布变成 1500px 原尺寸、
     直接溢出 —— 所以照片墙的链接必须自己管（模板里给 .照片跨页 加了
     data-不换页，书页.js 看到就让开）。

   这一版的做法：
     ① 先 fetch 目标地址，从返回的 HTML 里只取 .跨页 的内容
     ② 把**旧**内容克隆成两层，盖在画布上方：
          翻面 —— 要翻走的那一半（向前翻是右半，往回翻是左半）
          让面 —— 留在原地的那一半，等翻过来的纸盖住它以后再淡出
     ③ 底下的画布立刻换成新内容（所以翻过去的瞬间，露出来的是新页）
     ④ 翻面绕书脊（x = 48%）做 rotateY 0 → ∓180deg，
        backface-visibility: hidden 保证过了 90 度就看不到它，
        于是「纸翻过去、底下是新的一页」这件事就成立了

   为什么绕 48%：那是这本书的中缝（设计稿定的）。
     右半是 720px~1500px，绕 x=720 转 180 度正好落到 0~720 ——
     也就是「右页翻到左页上面」，和真书一模一样。
   ============================================================ */
(function () {
  "use strict";

  var 根 = document.querySelector(".照片跨页");
  if (!根) return;
  var 画布 = 根.querySelector(".跨页");
  var 外 = 根.querySelector(".跨页外");
  /* 索引贴挂在画布**外面**（要伸到纸外面去），所以换页时它不会跟着变，
     必须单独一起换 —— 否则会出现「点了音乐、内容换了、高亮还停在生活」。 */
  var 索引贴 = 根.querySelector(".索引贴");
  if (!画布 || !外) return;

  /* 老浏览器（没有 fetch / DOMParser）：什么都不做。
     链接本来就是 <a href>，不接管也能正常翻页。 */
  if (typeof window.fetch !== "function" || typeof window.DOMParser !== "function") return;

  var 减动 = false;
  try {
    减动 = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  } catch (错) { /* 老浏览器没有 matchMedia，按不减弱处理 */ }

  var 翻时长 = 820;
  var 淡时长 = 200;
  var 忙 = false;

  /* 当前缩放倍率：画布实际宽 / 设计宽 1500 */
  function 倍() {
    var 宽 = 画布.getBoundingClientRect().width;
    if (!(宽 > 0)) return 1;
    return Math.round((宽 / 1500) * 10000) / 10000;
  }

  /* 取目标地址，把要换的两块内容都取出来：
       .跨页        —— 跨页里的全部内容（照片、便签、页脚…）
       .索引贴      —— 右边那叠分类贴（当前是哪一本靠它标） */
  function 取新(址) {
    return window.fetch(址, { credentials: "same-origin" }).then(function (回) {
      if (!回.ok) throw new Error("HTTP " + 回.status);
      return 回.text();
    }).then(function (文) {
      var 档 = new window.DOMParser().parseFromString(文, "text/html");
      var 新 = 档.querySelector(".照片跨页 .跨页");
      if (!新) throw new Error("新页面里没有跨页");
      var 新贴 = 档.querySelector(".照片跨页 .索引贴");
      return {
        跨页: 新.innerHTML,
        索引: 新贴 ? 新贴.innerHTML : null
      };
    });
  }

  /* 把新内容换上去。索引贴和跨页必须**一起换**。 */
  function 换内容(新) {
    画布.innerHTML = 新.跨页;
    if (索引贴 && 新.索引 !== null) 索引贴.innerHTML = 新.索引;
  }

  /* 等这一页的照片真的能画出来。
     为什么需要（2026-11-30 修「手机翻页像翻到白纸」）：
       模板里的照片是 loading="lazy" 的，新插进来的那批要等浏览器判断它们在视口里
       才去下载解码；而翻页动画只有 820ms，翻完把遮着的翻页层一撤，
       底下往往还是空白纸 —— 手机上特别明显（网络慢、解码慢），
       看着就像"翻过去以后整页没了"。
     做法：新插进来的图强制 eager 加载，等它们 decode 完（最多等 500ms）再撤层。 */
  function 等图(容器) {
    var 图们 = [].slice.call(容器.querySelectorAll("img"));
    if (!图们.length) return Promise.resolve();
    var 等们 = 图们.map(function (图) {
      图.loading = "eager";
      图.decoding = "sync";
      if (图.decode) return 图.decode().catch(function () { });
      return new Promise(function (好) { 图.onload = 图.onerror = 好; });
    });
    return Promise.race([
      Promise.all(等们),
      new Promise(function (好) { setTimeout(好, 500); })
    ]);
  }

  function 记址(址) {
    try {
      window.history.pushState({ 照片墙: 1 }, "", 址);
    } catch (错) {
      /* file:// 之类的环境不允许改 history，忽略即可 —— 功能不受影响 */
    }
  }

  /* ---------------------------------------------------------- 翻页 */
  function 翻(址, 向) {
    if (忙) return;
    忙 = true;
    /* 翻页期间锁住尺寸重算（见 照片跨页.js 里 缩() 开头的说明）：
       不然插进盖板 → 容器变高 → ResizeObserver 立刻重算倍率 → 画布缩一圈，
       而翻页层还是旧倍率，动画就会"突然变小"、和书页对不上。 */
    window.__照片墙忙 = true;
    var 解锁 = function () {
      window.__照片墙忙 = false;
      忙 = false;
      /* 翻完重新对齐一次尺寸（这期间窗口可能真的被转过 / 缩过） */
      try {
        window.dispatchEvent(new Event("resize"));
      } catch (错) { }
    };

    取新(址).then(function (新) {
      /* 减少动态效果：直接换，不做动画 */
      if (减动) {
        换内容(新);
        解锁();
        记址(址);
        return;
      }

      var 旧内容 = 画布.innerHTML;

      /* 盖在画布上的一层。它自己带 scale，坐标就是画布的 1500x900 原始坐标，
         所以里面那两半可以直接按 48% 中缝切。 */
      var 层 = document.createElement("div");
      层.className = "翻页层";
      层.style.left = (画布.offsetLeft || 0) + "px";
      层.style.transform = "scale(" + 倍() + ")";

      var 让面 = document.createElement("div");
      让面.className = "翻页面 让位 " + (向 > 0 ? "左半" : "右半");
      让面.innerHTML = 旧内容;

      var 翻面 = document.createElement("div");
      翻面.className = "翻页面 " + (向 > 0 ? "右半" : "左半");
      翻面.innerHTML = 旧内容;

      层.appendChild(让面);
      层.appendChild(翻面);
      外.appendChild(层);

      /* 自我校准（2026-11-30 修「手机上翻页动画变小」）：
         翻页层是按 1500×900 设计坐标摆的，外面只乘了 倍()。
         但有些页面宽度下，这层外面还叠着别的缩放/换算，
         于是实拍出来只有书页的 60% —— 用户看到的就是「动画突然变小、不固定」。
         插进去之后量一次真实尺寸，按实际比例反推该乘多少，位置也对齐画布左缘。 */
      (function 校准() {
        var 画框 = 画布.getBoundingClientRect();
        var 层框 = 层.getBoundingClientRect();
        if (!(画框.width > 0) || !(层框.width > 0)) return;
        var 缩放 = 倍() * (画框.width / 层框.width);
        层.style.transform = "scale(" + 缩放 + ")";
        var 差 = 层.getBoundingClientRect().left - 画框.left;
        if (Math.abs(差) > 0.5) {
          层.style.left = (parseFloat(层.style.left || 0) - 差) + "px";
        }
      })();

      /* 底下先换成新的一页：纸翻过去时露出来的就是它。
         索引贴也一起换（它在画布外面，不跟着翻，但高亮必须立刻更新）。 */
      换内容(新);

      /* 翻完了收摊。不用 animationend ——
         翻面的 ::after 打光动画也会冒泡出一个同名事件，容易提前收。
         ★ 2026-11-30：撤层的时机改成「动画走完 **并且** 新页的照片解码完」，
           两者都好才撤。原来只等 820+90ms，手机上网慢时底下还是空白纸，
           撤层那一下就是"翻过去整页没了"的观感。另留一个兜底定时器，
           万一 decode 永远不回来，也不能让 忙 卡住（卡住就再也翻不了页）。 */
      var 收 = function () {
        if (层.parentNode) 层.parentNode.removeChild(层);
        解锁();
      };
      var 动画好了 = new Promise(function (好) { setTimeout(好, 翻时长 + 90); });
      Promise.all([动画好了, 等图(画布)]).then(收);
      setTimeout(收, 翻时长 + 1500);

      记址(址);
    }).catch(function () {
      /* 任何一步失败（网络、解析）：退回普通跳转，别把用户卡住。
         注意要把「锁尺寸」也解开，否则跳过去以后整页再也不会重新缩放。 */
      解锁();
      window.location.href = 址;
    });
  }

  /* ---------------------------------------------------------- 换相册（淡一下）
     ★ 淡出必须把**索引贴一起淡**。
     踩过 —— 之前只淡 .跨页，画布外面那叠索引贴不跟着淡，
     淡出的那一瞬间书没了、只剩右边四张分类贴浮在空桌上，很怪（用户指出来了）。
     所以这里对「画布 + 索引贴」两个元素同时做 opacity。 */
  function 淡换(址) {
    if (忙) return;
    忙 = true;

    取新(址).then(function (新) {
      var 淡们 = [画布, 索引贴].filter(Boolean);
      淡们.forEach(function (元) {
        元.style.transition = "opacity " + 淡时长 + "ms ease";
        元.style.opacity = "0";
      });

      if (减动) {
        换内容(新);
        淡们.forEach(function (元) { 元.style.opacity = "1"; });
        忙 = false;
        记址(址);
        return;
      }

      setTimeout(function () {
        换内容(新);
        淡们.forEach(function (元) { 元.style.opacity = "1"; });
        setTimeout(function () {
          淡们.forEach(function (元) { 元.style.transition = ""; });
          忙 = false;
        }, 淡时长);
        记址(址);
      }, 淡时长);
    }).catch(function () {
      忙 = false;
      window.location.href = 址;
    });
  }

  /* ---------------------------------------------------------- 点折角 / 点索引贴 */
  document.addEventListener("click", function (事) {
    if (事.button !== 0) return;
    if (事.metaKey || 事.ctrlKey || 事.shiftKey || 事.altKey) return;

    var 角 = 事.target.closest && 事.target.closest(".照片跨页 .折角");
    if (角) {
      var 址1 = 角.getAttribute("href");
      if (!址1) return;
      事.preventDefault();
      事.stopPropagation();
      翻(址1, 角.classList.contains("折角右") ? 1 : -1);
      return;
    }

    var 贴 = 事.target.closest && 事.target.closest(".照片跨页 .索引签");
    if (贴) {
      var 址2 = 贴.getAttribute("href");
      if (!址2 || 贴.classList.contains("当前")) {
        /* 点当前这一本：没有变化，不该重载整页 */
        if (址2) 事.preventDefault();
        return;
      }
      事.preventDefault();
      事.stopPropagation();
      淡换(址2);
    }
  }, false);

  /* 浏览器前进 / 后退：不播动画，直接换回对应内容 */
  window.addEventListener("popstate", function () {
    if (忙) return;
    忙 = true;
    取新(window.location.href).then(function (新) {
      换内容(新);
      忙 = false;
    }).catch(function () {
      忙 = false;
      window.location.reload();
    });
  });
})();