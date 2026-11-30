/* ============================================================
   照片墙跨页：等比缩放（2026-11-26 第四版）

   为什么需要这个脚本：
     成品设计稿是一张 1500 x 900 的固定画布，坐标全是写死的百分比/像素。
     照片墙嵌在空间页 iframe 里，iframe 内部尺寸通常比 1500x900 小 ——
     直接放会溢出。

   为什么不用 CSS 的 zoom / 改百分比：
     · zoom 在 Firefox 长期不支持，而且会连带把字体渲染搞糊
     · 把百分比全改成相对容器算，等于把设计稿重新推一遍坐标，
       必然引入偏差，而用户明确说「把做完的这份移过去就行了」—— 要的是原样
   所以：画布保持 1500x900 不动，整体 transform:scale(倍)。
     每个 px、每个角度、每个字号都按设计稿原样生效，只是整体变小。

   ★ 第一版错在哪（踩过）：
     只按**宽度**算比例（倍 = 容器宽 / 1500）。
     用户窗口 1905x845 时 iframe 是 1475x597，
     按宽算倍 0.9793 → 画布高 881px，可 iframe 只有 597 高 → 露出 284px。

   ★ 第三版踩过的坑（已不需要，记下来别再犯）：
     那版把控件放在书**外面**，所以要「扣掉控件占的高度」再算倍率，
     结果算得很绕、还容易漏。
     第四版把控件全都搬进画布里了 —— 它们跟着画布一起缩，
     对页面高度没有任何额外占用。所以这里回到最干净的算法：
       倍 = min(容器宽/1500, 可用高/900, 1)
     不需要扣任何兄弟元素的高度，页面结构变了也不会有连锁 bug。
   ============================================================ */
(function () {
  "use strict";

  var 外套们 = Array.prototype.slice.call(
    document.querySelectorAll(".照片跨页 .跨页外"));
  if (!外套们.length) return;

  var 设计宽 = 1500;
  var 设计高 = 900;

  function 视口高() {
    /* ★ 竖屏手机把整页转了 90°（见 横屏.css）：
       这时候页面里的「高」其实用的是手机的宽。不换过来的话，
       缩放会以为有 844 高可用，书被撑到 0.56 倍，横向直接溢出。 */
    if (document.documentElement.classList.contains("横过来")) {
      return window.innerWidth || document.documentElement.clientWidth || 0;
    }
    return window.innerHeight || document.documentElement.clientHeight || 0;
  }

  /* 外套「之外」还有没有别人占高度 —— 现在为止是 0，
     但保留这个函数：以后要是又有人在书外面加东西（比如站点面包屑），
     这里会自动扣，不至于又开始溢出。 */
  function 外面占的高(外) {
    var 围 = 外.closest(".照片跨页") || 外.parentElement;
    if (!围) return 0;
    var 总 = 0;
    [].forEach.call(围.children, function (元) {
      if (元 === 外 || 元.contains(外)) return;
      var 样 = window.getComputedStyle(元);
      if (样.display === "none" || 样.visibility === "hidden") return;
      总 += 元.getBoundingClientRect().height;
      总 += (parseFloat(样.marginTop) || 0) + (parseFloat(样.marginBottom) || 0);
    });
    var 样2 = window.getComputedStyle(围);
    总 += (parseFloat(样2.paddingTop) || 0) + (parseFloat(样2.paddingBottom) || 0);
    return 总;
  }

  function 缩(外) {
    /* 翻页动画进行中不许重算倍率（2026-11-30）。
       踩到的现象：手机点折角翻页，动画一开始就"变小"、和书页对不上。
       原因 —— 翻页会往 .跨页外 里插一层盖板，容器尺寸一变，
       ResizeObserver 立刻回调 全缩()，于是**画布被重新缩放**，
       而已经按旧倍率摆好的翻页层不会跟着变 → 动画比书页小一圈。
       这里由 照片翻页.js 在翻页期间置 window.__照片墙忙 = true，
       翻完再发一次 resize 让尺寸重新对齐。 */
    if (window.__照片墙忙) return;

    var 画布 = 外.querySelector(".跨页");
    if (!画布) return;

    var 可用宽 = 外.clientWidth || 外.getBoundingClientRect().width || 0;
    if (!(可用宽 > 0)) return;

    var 可用高 = 视口高() - 外面占的高(外);
    /* 2026-11-30 再修一次（用户把浏览器缩放到 50% 时又露出来了）：
       上面这个算法是"视口高 减去 兄弟元素的高度"，兄弟里有绝对定位的大块时
       会算多，缩放一变就更不准 —— 结果书比容器高，底下被裁。
       改成直接用**容器自己的实际高度**（getBoundingClientRect），
       容器多大就装多大，跟缩放、兄弟元素都无关；量不到再退回视口高。 */
    var 框 = 外.getBoundingClientRect();
    if (框.height > 0) 可用高 = 框.height;
    if (!(可用高 > 0)) 可用高 = 视口高();
    if (!(可用高 > 0)) 可用高 = 设计高;

    /* 2026-11-30 修「缩小以后分类被吃掉」：
       书口那叠索引贴是伸到画布外面的（设计坐标里伸 32px），
       原来算倍率只按画布的 1500 宽算，缩到手机上时贴子那 32px 就顶出屏幕右侧
       被窗口裁掉 —— 看着像分类被吃了一半。
       现在把这块宽度先让出来：倍率按 (设计宽 + 贴让) 算，贴子也就永远在可视区内。 */
    var 贴让 = 34;   // 贴子伸出书口 32px + 1px 描边/阴影的余量
    /* 2026-11-30 第三次修（用户给的实测数据：视口 2714×1844、纸框高 1608）：
       原来这里有个 `Math.min(..., 1)` 的上限 —— 书**最多按原尺寸显示，不许放大**。
       于是容器再大，书也只有 1500×900，四周全剩纸：这就是用户一直在说的"没铺满"。
       现在放开上限（封到 2 倍，防止超大屏上字糊成一团），让书真的按容器长满。 */
    var 倍 = Math.min(可用宽 / (设计宽 + 贴让), 可用高 / 设计高, 2);
    倍 = Math.round(倍 * 10000) / 10000;
    if (!(倍 > 0.05)) 倍 = 0.05;          // 兜底，别缩成 0

    画布.style.setProperty("--跨页缩", 倍);
    外.style.setProperty("--跨页高", Math.round(设计高 * 倍) + "px");

    /* 画布比容器窄时（宽屏、或高度受限缩小了）水平居中。
       居中要把「画布 + 贴子」当成一整块来算，否则贴子那一侧会多出来 32px。 */
    var 余 = 可用宽 - (设计宽 + 贴让) * 倍;
    var 左 = 余 > 0 ? Math.round(余 / 2) : 0;
    画布.style.left = 左 + "px";

    /* 竖向也居中（2026-11-30）。
       聊天页那边是 translate(x, y) 两个方向都居中，所以从来没露出"底下空一条"；
       照片墙原来只给了 left，竖向多出来的高度全堆在底部，看着就是"下面空了"。
       这里把它补上：多出来的高度上下各分一半。 */
    var 余高 = 可用高 - 设计高 * 倍;
    var 上 = 余高 > 0 ? Math.round(余高 / 2) : 0;
    画布.style.top = 上 + "px";
    外.style.setProperty("--跨页上", 上 + "px");

    /* ★ 索引贴不在画布里（它要伸到纸外面去），挂在 .跨页外 上。
       所以把画布的「缩放倍率」和「左边距」也写给 跨页外，
       贴子才能和纸严丝合缝地对齐 —— 差 1px 都会看着像贴歪了。 */
    外.style.setProperty("--跨页缩", 倍);
    外.style.setProperty("--跨页左", 左 + "px");

    外.dataset.倍 = 倍.toFixed(4);
  }

  function 全缩() {
    外套们.forEach(缩);
  }

  /* 两轮：高度受限时缩完画布变矮、容器能给的高度又变多，不收敛会抖。
     宁可小一点点，也绝不让它溢出（溢出就是滚动条）。 */
  function 稳定() {
    全缩();
    requestAnimationFrame(全缩);
  }

  稳定();

  /* iframe 里宽度变化不一定触发 window.resize（外面拖窗口时也不会），
     所以用 ResizeObserver 盯着外套自己。 */
  if (typeof ResizeObserver === "function") {
    var 看 = new ResizeObserver(全缩);
    外套们.forEach(function (外) { 看.observe(外); });
  }

  var 待 = null;
  window.addEventListener("resize", function () {
    if (待) clearTimeout(待);
    待 = setTimeout(稳定, 120);
  });

  /* 字体加载完宽度会变一点（楷体/宋体回退），再补一次 */
  if (document.fonts && document.fonts.ready) {
    document.fonts.ready.then(稳定).catch(function () {});
  }

  /* ---------------------------------------------------------- 双击放大看大图
     用户要求：「用户双击可以放大查看图片」。

     为什么用事件委托挂在 .照片跨页 上，而不是给每张图单独绑：
       翻页是换掉整个 innerHTML 的 —— 单独绑的话，每翻一页都要重新绑一遍，
       漏一页就有一页点不动。挂在容器上，换多少内容都管用。

     为什么还要用宽度卡一道：
       手账里那些 5%~7% 宽的小卡、角贴也是 <img>，
       双击它们放大成一整屏没有意义，还会挡住想看的照片。 */
  var 大图层 = document.getElementById("大图层");
  var 大图图 = document.getElementById("大图图");
  var 大图注 = document.getElementById("大图注");

  function 关大图() {
    if (!大图层 || 大图层.hidden) return;
    大图层.hidden = true;
    document.body.style.overflow = "";
  }

  if (大图层 && 大图图) {
    document.addEventListener("dblclick", function (事) {
      var 图 = 事.target && 事.target.closest ? 事.target.closest("img") : null;
      if (!图 || !图.src) return;
      /* 大图层自己里面的图不要再触发一次 */
      if (大图层.contains(图)) return;

      var 块 = 图.closest(".自定, .位");
      var 宽 = 块 ? 块.getBoundingClientRect().width : 图.getBoundingClientRect().width;
      if (宽 < 110) return;          /* 小卡、角贴：不放大 */

      事.preventDefault();
      大图图.src = 图.src;
      大图图.alt = 图.alt || "";
      大图注.textContent = 图.alt || "";
      大图层.hidden = false;
      /* 放大时锁住底下的滚动，不然滚轮会把背后的书页滚走 */
      document.body.style.overflow = "hidden";
    });

    大图层.addEventListener("click", 关大图);

    document.addEventListener("keydown", function (事) {
      if (事.key === "Escape") 关大图();
    });
  }
})();