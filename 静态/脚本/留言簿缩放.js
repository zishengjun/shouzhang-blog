/* ============================================================
   留言簿：画布等比缩放 + 长留言自动缩字号（2026-11-26）

   这件脚本只做两件事，都不改设计稿的坐标：

   ① 把 1920 x 1080 的画布整体缩到容器里
      设计稿是固定画布，坐标全写死的像素值。留言簿嵌在空间页 iframe 里，
      iframe 内部通常只有 1100~1500 宽，比 1920 窄 —— 直接放会溢出。
      所以：画布尺寸不动，整体 transform: scale(倍)，每个 px、每个角度、
      每个字号都按设计稿原样生效，只是整体变小。

      倍 = min(容器宽 / 1920, 视口高 / 1080, 1)
      为什么也要看高度：窗口矮的时候只按宽度缩，画布会比视口高，
      又冒出滚动条 —— 用户明确说过不要滚轮滑动。

   ② 长留言自动缩字号
      一张纸片的位置和尺寸是设计稿定死的，但留言内容长度是用户写的。
      300 字塞进 326 x 227 的小卡里一定溢出。
      做法：从设计稿的字号开始，一档 0.5px 往下试，缩到放得下为止；
      缩到下限（原字号的 62%）还放不下，就让它保持下限、由 CSS 裁掉 ——
      总比字挤出纸外、把整张拼贴撑乱好。
   ============================================================ */
(function () {
  "use strict";

  var 设计宽 = 1920;
  var 设计高 = 1080;

  var 簿 = document.querySelector(".留言簿");
  if (!簿) return;

  var 外套 = 簿.querySelector(".簿外");
  var 画布 = 簿.querySelector(".簿画布");
  if (!外套 || !画布) return;

  /* ---------------------------------------------------------- ① 缩放 */
  /* ★ 竖屏手机把整页转了 90°（见 横屏.css）：
     转完之后页面里的「高」其实用的是手机的宽，「宽」用的是手机的高。
     不换过来的话：可用高算成 844、书被撑到 0.56 倍，横向直接溢出到屏幕外。 */
  function 转了() {
    return document.documentElement.classList.contains("横过来");
  }

  function 视口高() {
    if (转了()) return window.innerWidth || document.documentElement.clientWidth || 0;
    return window.innerHeight || document.documentElement.clientHeight || 0;
  }

  function 视口宽() {
    if (转了()) return window.innerHeight || document.documentElement.clientHeight || 0;
    return window.innerWidth || document.documentElement.clientWidth || 0;
  }

  function 缩() {
    var 可用宽 = 外套.clientWidth || 0;
    var 可用高 = 视口高();
    if (!(可用宽 > 0)) return;

    var 倍 = Math.min(可用宽 / 设计宽, 可用高 > 0 ? 可用高 / 设计高 : 1, 1);

    /* 窄屏兜底：缩到 0.45 以下字就看不清了。
       这时不再继续缩，改成让 .簿外 横向滚动（CSS 里 max-width:760px 开了 overflow:auto）。
       宁可滚一下，也别把一张留言簿缩成邮票。
       ★ 转成横屏时「宽」是 844，已经不算窄了，这个兜底就该让开 ——
         不然会强行撑到 0.45 倍、高度溢出屏幕。 */
    var 最窄 = !转了() && 视口宽() <= 760;
    if (最窄 && 倍 < 0.45) 倍 = 0.45;

    倍 = Math.round(倍 * 10000) / 10000;
    if (!(倍 > 0.05)) 倍 = 0.05;

    var 布宽 = 设计宽 * 倍;
    var 布高 = 设计高 * 倍;

    /* 居中：容器比画布大的时候才居中，小的时候贴左上（不能出负偏移，
       否则左/上会被裁掉一截）。 */
    var 左 = 可用宽 > 布宽 ? Math.round((可用宽 - 布宽) / 2) : 0;
    var 上 = 可用高 > 布高 ? Math.round((可用高 - 布高) / 2) : 0;

    画布.style.transform = "translate(" + 左 + "px," + 上 + "px) scale(" + 倍 + ")";
    画布.dataset.倍 = 倍.toFixed(4);

    /* 窄屏要横向滚动时，外套里的内容宽度得真的等于画布宽，
       否则浏览器不知道往右滚到哪。 */
    if (最窄 && 布宽 > 可用宽) {
      画布.style.setProperty("--滚动宽", Math.ceil(布宽) + "px");
      外套.style.width = Math.ceil(布宽) + "px";
    } else {
      外套.style.width = "";
    }
  }

  /* 两轮：高度受限时缩完画布变矮，容器能给的高度又变多，不收敛会抖。 */
  function 稳定() {
    缩();
    requestAnimationFrame(缩);
  }

  /* ---------------------------------------------------------- ② 缩字号 */
  function 收一张(框) {
    var 文 = 框.querySelector(".正文");
    if (!文) return;
    if (!文.textContent.trim()) return;

    /* 先还原成设计稿的字号（CSS 里定的那个），再往下试。
       不还原的话，窗口拉大拉小时会一层层越缩越小。 */
    文.style.fontSize = "";
    var 原 = parseFloat(window.getComputedStyle(文).fontSize) || 20;
    /* 下限取原字号的 50%：再小就成蚂蚁字了，看不清等于没有。
       正常情况下到不了下限 —— 视图那边已经按容量给每条留言分了合适的卡，
       这里只是兜底（比如用户以后把字数上限调大）。 */
    var 底 = Math.max(11, 原 * 0.5);
    var 号 = 原;

    /* 有没有溢出：**只看正文自己占多高**，不要看框的 scrollHeight。
       ★ 踩过：卡4 里有一枚 rotate(26deg) 的回形针线稿，斜着顶出卡底 3px，
         scrollHeight 就永远比 clientHeight 大 3。
         用 scrollHeight 判断，缩字号会一直追这 3px，一路缩到下限 11px ——
         明明是 7 个字的短留言，字被缩成蚂蚁字。
       offsetTop / offsetHeight 是排版值，不受 transform 影响，正好绕开装饰件。 */
    var 溢 = function () {
      return (文.offsetTop + 文.offsetHeight) > 框.clientHeight + 1;
    };

    var 次数 = 0;
    while (溢() && 号 > 底 && 次数 < 60) {
      号 -= 0.5;
      文.style.fontSize = 号 + "px";
      次数++;
    }
  }

  function 全收() {
    /* 卡2 里有两层要分别收：
         .卡2顶     —— 上半那张（只有 302 高，长留言会压到下面的便签）
         .撕边便签  —— 内嵌那张（386 高，字号本来就更小）
       它们都不是「整张卡」，直接用整张卡（702 高）去判断会漏掉溢出。

       ★ 卡2 **必须从整卡那一轮里排除**（踩过）：
         卡2 的第一个 .正文 就是卡2顶里那一个。
         先收紧卡2顶（缩到 15px），再跑一轮整卡，收一张(卡2) 会把这个
         正文的字号还原成 23px，然后用「卡2 整张 702 高」去判断 —— 不溢出，
         于是就这么放过了，上半的字又被裁掉一大截。
    */
    Array.prototype.forEach.call(
      document.querySelectorAll(".卡2顶"), 收一张);
    Array.prototype.forEach.call(
      document.querySelectorAll(".撕边便签"), 收一张);
    Array.prototype.forEach.call(
      document.querySelectorAll(".簿画布 > .纸片:not(.卡2):not(.垫下)"), 收一张);
  }

  /* ---------------------------------------------------------- 提示条淡出
     投递成功 / 被字数挡下 的那条提示，3.6 秒后自己淡掉。
     不做关闭按钮：它不吃鼠标（pointer-events:none），点不到，也不需要点。 */
  function 起提示条定时() {
    var 提 = document.getElementById("簿提示");
    if (!提) return;
    setTimeout(function () { 提.dataset.淡出 = "1"; }, 3600);
  }

  /* ============================================================
     ③ 拖动便签（按住纸条就能拖 · 双击放回原位 · 全部复位）

     这事为什么要自己写：
       设计稿里就有这个交互（页脚写着「按住纸条就能拖动 · 双击放回原位」），
       但换成一整张 1920x1080 的缩放画布之后，用不了任何现成的拖拽库 ——
       它们都按屏幕像素算位移，而我们要改的是**设计坐标**（画布里的 left/top）。
       所以位移必须先除以当前缩放倍率，否则画布缩到 0.55 时，
       鼠标拖 100px，纸条会跑 181px。

     位置存 localStorage：每个访客自己摆的样子自己留着，
     不写库、不影响别人（这是装饰性交互，不需要服务端参与）。
     按「卡N」存，不按纸条 id 存 —— 纸条是按容量分配位置的，
     内容换了位置不变，存 id 反而对不上。
     ============================================================ */
  var 位置键 = "留言簿便签位置_v1";
  var 位置表 = {};
  /* ★ 初始层级必须比画布上任何一张纸都高（顶层是 200+，垫下的两层是 100+ 和原值）。
     这一条踩过：原来写的 100，拖完一张提层到 101 —— 结果那张直接沉到
     垫在下面的两层（108~128）和顶层（208~228）**底下**，看着像「拖一下就没了」，
     再想拖也抓不到。所以起步就给 1000。 */
  var 当前层 = 1000;

  try {
    位置表 = JSON.parse(localStorage.getItem(位置键) || "{}") || {};
    if (typeof 位置表 !== "object" || 位置表 === null) 位置表 = {};
  } catch (错) {
    位置表 = {};
  }

  function 取倍() {
    /* ★ 竖屏手机整页转过 90° 时，getBoundingClientRect() 拿到的是**转完的包围盒** —
       宽高被交换了。用宽度算倍率会少算一半，拖一下纸条就飞出去。
       转过的话得读高度。 */
    var r = 画布.getBoundingClientRect();
    var 宽 = 转了() ? r.height : r.width;
    return 宽 > 0 ? 宽 / 设计宽 : 1;
  }

  function 卡号(片) {
    var 对 = (片.className || "").match(/卡(\d+)/);
    return 对 ? "卡" + 对[1] : "";
  }

  /* 存档用的键。
     顶层那张用「卡N」就够（一页只有一个卡N）；
     垫在下层的同一位置有两张（深 1 / 深 2），光用「卡N」会互相覆盖，
     所以模板里给它们写了 data-拖键（卡N 垫 深 纸条id）。 */
  function 拖键(片) {
    return 片.dataset.拖键 || 卡号(片);
  }

  function 记位置() {
    try {
      localStorage.setItem(位置键, JSON.stringify(位置表));
    } catch (错) {
      /* 无痕窗口 / 存储被禁：拖还是能拖，只是记不住，不报错 */
    }
  }

  function 摆到(片, 值) {
    if (!值) return;
    if (typeof 值.左 === "number") 片.style.left = 值.左 + "px";
    if (typeof 值.上 === "number") 片.style.top = 值.上 + "px";
    if (typeof 值.层 === "number") {
      片.style.zIndex = 值.层;
      if (值.层 > 当前层) 当前层 = 值.层;
    }
  }

  function 复原(片) {
    /* 整条 style 一起还原 —— 因为垫在下面那两层的位置、角度、层级本来就是
       模板写在内联 style 上的，只清 left/top 会把它们甩回设计稿的原位，
       错开和歪斜全没了。进场时把原始 style 整串记在 data-原样式 里。 */
    var 原 = 片.dataset.原样式 || "";
    if (原) {
      片.setAttribute("style", 原);
    } else {
      片.removeAttribute("style");
    }
    var 键 = 拖键(片);
    if (键) delete 位置表[键];
  }

  /* 顶层那 10 张 + 垫在下面的两层，全都能拖。
     ★ 「垫在下面的」原来是被我关掉鼠标事件的（pointer-events:none），
       理由是「它们是下面一层，不该动」—— 这个判断是错的：
       用户看到的就是一张露出半截的真纸条，当然会去拉它，
       拉不动只会以为坏了。现在它们和顶层一样可以拖。

     ★ 卡1 排除在外：它是设计稿里那张「被压住只露一条」的装饰窄纸片，
       没有内容、被压得死死的（能点比例实测 0%）。给它抓取手势纯属骗人。 */
  var 纸片们 = Array.prototype.slice.call(
    document.querySelectorAll(".簿画布 > .纸片:not(.卡1)"));

  /* 进场先记下每张纸原本的 style，再按存档摆已拖过的那些 */
  纸片们.forEach(function (片) {
    片.dataset.原样式 = 片.getAttribute("style") || "";
    var 键 = 拖键(片);
    if (键 && 位置表[键]) 摆到(片, 位置表[键]);
  });

  var 拖 = null;

  function 按住(事) {
    if (事.button !== undefined && 事.button !== 0) return;   // 只认左键
    var 片 = 事.currentTarget;
    拖 = {
      片: 片,
      键: 拖键(片),
      起X: 事.clientX,
      起Y: 事.clientY,
      原左: parseFloat(片.style.left) || parseFloat(window.getComputedStyle(片).left) || 0,
      原上: parseFloat(片.style.top) || parseFloat(window.getComputedStyle(片).top) || 0,
      倍: 取倍(),
      动了: false,
    };
    /* 抓的时候不选中文字、不触发浏览器自带的图片拖动 */
    事.preventDefault();
    if (片.setPointerCapture) {
      try { 片.setPointerCapture(事.pointerId); } catch (错) {}
    }
    片.classList.add("抓取中");
  }

  function 移动(事) {
    if (!拖) return;
    var 倍 = 拖.倍 > 0 ? 拖.倍 : 1;

    var 屏横 = 事.clientX - 拖.起X;
    var 屏纵 = 事.clientY - 拖.起Y;

    /* ★ 整页转了 90°（顺时针）以后，手指在屏幕上「往右」推，
       在设计坐标里其实是「往下」。不换方向的话，纸条会横着跑、完全跟不住手 ——
       用户在手机上拖不动就是这个原因。
       屏幕点 = (-y, x) ⇒ 设计位移 = (屏幕纵, -屏幕横)。 */
    if (转了()) {
      var 换横 = 屏纵;
      var 换纵 = -屏横;
      屏横 = 换横;
      屏纵 = 换纵;
    }

    var 新左 = 拖.原左 + 屏横 / 倍;
    var 新上 = 拖.原上 + 屏纵 / 倍;

    /* 别让它被拖出画布：拖出去就再也抓不回来了（虽然有复位按钮兜底） */
    var 最右 = 设计宽 - 拖.片.offsetWidth;
    var 最下 = 设计高 - 拖.片.offsetHeight;
    新左 = Math.max(0, Math.min(新左, 最右));
    新上 = Math.max(0, Math.min(新上, 最下));

    if (Math.abs(新左 - 拖.原左) > 1 || Math.abs(新上 - 拖.原上) > 1) 拖.动了 = true;

    拖.片.style.left = Math.round(新左) + "px";
    拖.片.style.top = Math.round(新上) + "px";
  }

  function 松开(事) {
    if (!拖) return;
    var 片 = 拖.片;
    片.classList.remove("抓取中");

    if (拖.动了) {
      /* 提层：刚拖过的那张压在最上面，符合「我刚动了它」的直觉 */
      当前层 += 1;
      片.style.zIndex = 当前层;
      if (拖.键) {
        位置表[拖.键] = {
          左: Math.round(parseFloat(片.style.left) || 0),
          上: Math.round(parseFloat(片.style.top) || 0),
          层: 当前层,
        };
        记位置();
      }
    }
    拖 = null;
  }

  /* 双击 → 这一张放回原位 */
  function 双击(事) {
    var 片 = 事.currentTarget;
    复原(片);
    记位置();
    事.preventDefault();
  }

  纸片们.forEach(function (片) {
    片.addEventListener("pointerdown", 按住);
    片.addEventListener("pointermove", 移动);
    片.addEventListener("pointerup", 松开);
    片.addEventListener("pointercancel", 松开);
    片.addEventListener("dblclick", 双击);
  });

  /* 「全部复位」 */
  var 复位钮 = document.getElementById("复位按钮");
  if (复位钮) {
    复位钮.addEventListener("click", function () {
      /* 为什么不用 confirm：这一排纸本来就能再拖回来，
         弹窗反而打断手感。只在真的摆过东西时才需要点它。 */
      纸片们.forEach(复原);
      位置表 = {};
      当前层 = 100;
      记位置();
    });
  }

  /* ---------------------------------------------------------- 开跑 */
  function 开跑() {
    稳定();
    全收();
    起提示条定时();
    /* 字体加载完宽度会变（楷体 / 行楷回退到别的字体），宽度一变就得重收 */
    if (document.fonts && document.fonts.ready) {
      document.fonts.ready.then(function () {
        稳定();
        全收();
      }).catch(function () {});
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", 开跑);
  } else {
    开跑();
  }

  /* iframe 里改宽度不一定触发 window.resize，用 ResizeObserver 盯外套 */
  if (typeof ResizeObserver === "function") {
    new ResizeObserver(缩).observe(外套);
  }

  var 待 = null;
  window.addEventListener("resize", function () {
    if (待) clearTimeout(待);
    待 = setTimeout(function () { 稳定(); }, 120);
  });
})();
