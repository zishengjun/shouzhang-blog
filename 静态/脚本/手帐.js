/* 梦夏手帐的几件小物件（主页 / 分类页 / 安利页用）：
 *   1. 往下翻时，拍立得和年份签一张张「贴上墙」—— 只给首屏以下的，首屏不闪
 *   2. 翻过一屏后，右下角露出一根红缎带书签，点一下回到扉页
 *   3. [data-复制] 按钮：点一下把文字复制到剪贴板（交换友链的名片）
 * 整页不滚、只有 .主区 在滚，所以监听的是 .主区 的滚动，不是 window。
 * 没有 JS 或者系统开了「减少动效」：卡片直接显示，什么都不藏。
 */
(function () {
  var 主区 = document.querySelector('.主区');
  var 静 = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  // ---------- 1. 贴上墙
  if (!静 && 'IntersectionObserver' in window) {
    var 屏高 = window.innerHeight || 800;
    var 观察 = new IntersectionObserver(function (条们) {
      var 批 = 0;
      条们.forEach(function (条) {
        if (!条.isIntersecting) return;
        // 同一批进来的错开一点点，像一张张按上去的
        条.target.style.setProperty('--迟', Math.min(批++, 5) * 70 + 'ms');
        条.target.classList.add('已贴');
        观察.unobserve(条.target);
      });
    }, { rootMargin: '0px 0px -6% 0px', threshold: 0.06 });

    document.querySelectorAll('.帐墙 .帐拍立得, .帐年签').forEach(function (卡) {
      if (卡.getBoundingClientRect().top < 屏高 * 0.92) return;   // 首屏里的不动
      卡.classList.add('待贴');
      观察.observe(卡);
    });
  }

  // ---------- 3. 复制按钮（安利页的「交换友链」名片）：data-复制 里就是要复制的文字
  document.querySelectorAll('[data-复制]').forEach(function (钮) {
    var 原字 = 钮.textContent;
    钮.addEventListener('click', function () {
      var 文字 = 钮.getAttribute('data-复制');
      var 成了 = function () {
        钮.textContent = '✓ 复制好了';
        钮.classList.add('好了');
        setTimeout(function () { 钮.textContent = 原字; 钮.classList.remove('好了'); }, 1800);
      };
      if (navigator.clipboard && window.isSecureContext) {
        navigator.clipboard.writeText(文字).then(成了, function () { 退路(文字); 成了(); });
      } else { 退路(文字); 成了(); }
    });
  });
  // 非 https（比如本机 http 调试）没有 clipboard API，用老办法
  function 退路(文字) {
    var 框 = document.createElement('textarea');
    框.value = 文字;
    框.style.cssText = 'position:fixed;left:-9999px;top:0';
    document.body.appendChild(框);
    框.select();
    try { document.execCommand('copy'); } catch (错) { /* 复制不了就算了 */ }
    框.remove();
  }

  // ---------- 2. 回到扉页
  if (!主区) return;
  var 书签 = document.createElement('a');
  书签.className = '帐回扉页';
  书签.href = '#';
  书签.setAttribute('aria-label', '回到这一页最上面');
  书签.textContent = '回到扉页';
  书签.addEventListener('click', function (事件) {
    事件.preventDefault();
    主区.scrollTo({ top: 0, behavior: 静 ? 'auto' : 'smooth' });
  });
  document.body.appendChild(书签);

  var 排队 = false;
  function 更新() {
    排队 = false;
    书签.classList.toggle('显', 主区.scrollTop > 主区.clientHeight * 1.1);
  }
  主区.addEventListener('scroll', function () {
    if (!排队) { 排队 = true; requestAnimationFrame(更新); }
  }, { passive: true });
  更新();
})();
