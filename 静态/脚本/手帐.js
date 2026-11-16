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

  // ---------- 4. 目录卡折叠
  // 分类树是「摊平的」，每项带 data-层 和 data-上级。
  // 收起某一项时，它后面所有「层更深」的项一起藏起来，直到遇到同级或更浅的。
  // 状态记在 localStorage，刷新和翻页都保持；默认全展开（选分类时想看到全部）。
  (function 目录折叠() {
    var 树 = document.getElementById('帐目录树');
    if (!树) return;

    var 项们 = [].slice.call(树.querySelectorAll('.帐目录项'));
    if (!项们.length) return;

    var 存键 = '目录折叠';

    // ── 语义：不再记「收起的」，改记「用户主动展开的」──
    // 这样空集合 = 全收起，和「分类一多右栏太长」的现状一致。
    // 旧版存的是「收起的」，没法反推哪些是主动展开的 —— 带 __格式 标记，旧数据直接丢弃。
    var 展开的 = {};
    try {
      var 存着 = JSON.parse(localStorage.getItem(存键) || '{}');
      if (存着 && typeof 存着 === 'object' && 存着.__格式 === 2) {
        展开的 = 存着;
        delete 展开的.__格式;
      }
    } catch (错) {
      展开的 = {};
    }

    function 存() {
      try {
        展开的.__格式 = 2;
        localStorage.setItem(存键, JSON.stringify(展开的));
        delete 展开的.__格式;
      } catch (错) { /* 存不了就算了 */ }
    }

    // 按当前的「展开的」集合，重算每一项该不该显示
    // 规则：某一项有下级、且没被展开 -> 它后面所有层更深的项都藏起来
    function 重画() {
      var 藏到层 = -1;      // 当前被藏起来的最大层；-1 表示没有
      项们.forEach(function (项) {
        var 层 = Number(项.dataset.层) || 0;

        // 遇到同级或更浅的，解除隐藏
        if (藏到层 >= 0 && 层 <= 藏到层) 藏到层 = -1;

        var 该藏 = 藏到层 >= 0;
        项.hidden = 该藏;

        // 这一步很关键：有下级但没展开，就把后续更深层藏掉
        if (!该藏 && 项.classList.contains('有下级') && !展开的[项.dataset.编号]) {
          藏到层 = 层;
        }
      });

      // 更新每个三角的状态
      项们.forEach(function (项) {
        var 钮 = 项.querySelector('.帐目录钮');
        if (!钮 || 钮.classList.contains('空')) return;
        钮.setAttribute('aria-expanded', 展开的[项.dataset.编号] ? 'true' : 'false');
      });

      // 「全部收起 / 全部展开」按钮的文字跟着变
      var 全钮 = document.getElementById('帐目录全折');
      if (全钮) {
        var 有展开的 = Object.keys(展开的).some(function (键) { return 展开的[键]; });
        全钮.textContent = 有展开的 ? '全部收起' : '全部展开';
        全钮.dataset.全折 = 有展开的 ? '1' : '0';
      }
    }

    // 点单项的三角
    项们.forEach(function (项) {
      var 钮 = 项.querySelector('.帐目录钮');
      if (!钮 || 钮.classList.contains('空')) return;
      钮.addEventListener('click', function (事) {
        事.preventDefault();
        事.stopPropagation();
        var 编号 = 项.dataset.编号;
        展开的[编号] = !展开的[编号];
        存();
        重画();
      });
    });

    // 点「全部收起 / 全部展开」
    var 全钮 = document.getElementById('帐目录全折');
    if (全钮) {
      全钮.addEventListener('click', function (事) {
        事.preventDefault();
        var 现在全收 = 全钮.dataset.全折 === '0';   // 当前是「全部展开」状态 -> 要点成全开
        if (现在全收) {
          项们.forEach(function (项) {
            if (项.classList.contains('有下级')) 展开的[项.dataset.编号] = true;
          });
        } else {
          展开的 = {};
        }
        存();
        重画();
      });
    }

    // 当前分类所在的那条链始终展开 —— 「跳转过来却看不见自己在哪」比「记住折叠状态」更重要。
    // 而且「跳到一个新分类」时只保留这一条链：之前手动展开的别的分类要合上。
    // 不这样的话，「前端」开着、「考研英语学习」也开着，两条互不相干的链同时张着，
    // 右栏又变长了，也说不清现在看的是哪一支。
    //
    // 但要区分「跳转过来」和「在同一页手动展开后再刷新」：
    // 后者当前项没变，手动展开的应该留住。所以用 上次当前 记住上一次落在哪个分类。
    var 当前项 = 树.querySelector('.帐目录项.当前');
    var 当前编号 = 当前项 ? 当前项.dataset.编号 : null;

    var 上次当前 = null;
    try {
      上次当前 = localStorage.getItem('目录折叠.上次当前');
    } catch (错) {
      上次当前 = null;
    }

    var 换了分类 = 当前编号 && String(当前编号) !== String(上次当前);

    if (当前项 && 换了分类) {
      展开的 = {};
    }

    if (当前项) {
      展开的[当前编号] = true;
      var 上 = 当前项.dataset.上级;
      while (上) {
        展开的[上] = true;
        var 上级项 = 树.querySelector('.帐目录项[data-编号="' + 上 + '"]');
        上 = 上级项 ? 上级项.dataset.上级 : null;
      }
    }

    try {
      if (当前编号) localStorage.setItem('目录折叠.上次当前', String(当前编号));
    } catch (错) { /* 存不了就算了 */ }

    存();

    重画();
  })();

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
