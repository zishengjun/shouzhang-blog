/* ============================================================
   emo时间 · 深夜来信（第五版）· 页面交互
   ------------------------------------------------------------
   分工：
     · 本文件   = 这一页：信插里抽信、查信、右边那封拆开的信和歌词
     · 播放器.js = 全站常驻的 <audio> 和底部播放条（换页不重跑）

   右边那封信自己不管放歌：
     「上一封 / 读信 / 下一封」直接按底部播放条上对应的按钮，
     画面靠 250ms 一次读 window.__播放器.态 和 #全站音频。
     播放逻辑永远只有一份，这封信只是一个会动的外壳。

   没有 JS 也能用：信插里每一封都是 <a href="?歌=N">，点了整页跳过去照样能放。
   ============================================================ */
(function () {
  "use strict";

  var 数据元素 = document.getElementById("播放数据");
  var 歌词区 = document.getElementById("台词滚");
  if (!数据元素 || !歌词区) return;          // 不是 emo 页

  var 数据 = JSON.parse(数据元素.textContent);
  // 站长这一单（当前歌单 + 心情筛过的）；曲库 = 整库，「我的信箱」和信箱模式下的查信都用它
  var 站长队列 = 数据.队列 || [];
  var 曲库 = 数据.曲库 || 站长队列;
  var 信插 = document.getElementById("台信插");
  var 信们 = document.getElementById("台信们");
  var 站长区 = document.getElementById("台站长区");
  var 我的信们 = document.getElementById("台我的信们");
  var 我的空 = document.getElementById("台我的空");
  var 我的数 = document.getElementById("台我的数");
  var 分隔们 = document.getElementById("台分隔们");
  var 信注 = document.getElementById("台信注");
  var 查信们 = document.getElementById("台查信们");
  var 查空 = document.getElementById("台查空");
  var 翻页 = document.getElementById("台翻");
  var 查框 = document.getElementById("台查框");
  var 查数 = document.getElementById("台查数");
  var 信滚 = document.getElementById("台信滚");

  if (window.__播放器 && 数据.取词) window.__播放器.设取词前缀(数据.取词);

  /* 信纸上已经有整块歌词，底部播放条的「词」面板就是重复的，藏掉 */
  var 词钮 = document.getElementById("播词钮");
  if (词钮) {
    词钮.hidden = true;
    var 词板 = document.getElementById("播词板");
    if (词板) 词板.hidden = true;
  }

  function 在(表, 编号) {
    for (var 序 = 0; 序 < 表.length; 序++) {
      if (String(表[序].编号) === String(编号)) return 表[序];
    }
    return null;
  }

  function 找歌(编号) { return 在(曲库, 编号) || 在(站长队列, 编号); }

  function 秒转字(秒) {
    if (!isFinite(秒) || 秒 < 0) 秒 = 0;
    var 分 = Math.floor(秒 / 60);
    var 余 = Math.floor(秒 % 60);
    return 分 + ":" + (余 < 10 ? "0" : "") + 余;
  }

  // ========================================================== 我的信箱
  /* 访客自己收的歌，只存编号（按收的先后），放在 localStorage：
       · 不用登录就能用；换台设备、清了浏览器数据就没了（空状态里写明了这一点）
       · 以后后端加了「按账号存」，只要换掉 读信箱 / 写信箱 这两个函数
     曲库里已经下架的歌，读出来时自动丢掉。 */
  var 信箱键 = "梦夏我的信箱";

  function 读信箱() {
    try {
      var 编号们 = JSON.parse(localStorage.getItem(信箱键) || "[]");
      return Array.isArray(编号们) ? 编号们.map(String) : [];
    } catch (错) { return []; }
  }

  function 写信箱(编号们) {
    try { localStorage.setItem(信箱键, JSON.stringify(编号们)); } catch (错) { /* 存不下就算了 */ }
  }

  /* 只改存的东西和信封按钮的样子；信箱签上的数字、信箱那一叠什么时候变，由 点收() 安排
     （收的时候要等信封飞到签上那一刻才 +1） */
  function 收或退(编号) {
    var 编号们 = 读信箱();
    var 位 = 编号们.indexOf(String(编号));
    if (位 >= 0) 编号们.splice(位, 1);
    else 编号们.push(String(编号));
    写信箱(编号们);
    画收章();
    return 位 < 0;
  }

  /* 信箱签上的计数不管在哪个视图都要跟着变（看站长歌单时收一首，签上也得 +1） */
  function 刷新信箱() {
    if (我的数) 我的数.textContent = 我的队列().length;
    if (当前箱 === "我的") 画我的();
  }

  /* 信箱里的歌：按收的先后排，最新收的在最上面 */
  function 我的队列() {
    return 读信箱().slice().reverse().map(function (编号) { return 在(曲库, 编号); }).filter(Boolean);
  }

  function 画我的() {
    var 歌们 = 我的队列();
    if (我的数) 我的数.textContent = 歌们.length;
    if (!我的信们) return;
    我的信们.innerHTML = "";
    // 重画了就得让 所有行 的缓存失效，否则定时器还在拿已被删掉的旧节点
    行缓存失效();
    歌们.forEach(function (歌, 序) { 我的信们.appendChild(做一封(歌, 序, "")); });
    行缓存失效();
    画收章();
    if (当前箱 === "我的" && !查中) {
      我的信们.hidden = !歌们.length;
      if (我的空) 我的空.hidden = !!歌们.length;
    }
    if (信注 && 当前箱 === "我的") {
      var 总秒 = 歌们.reduce(function (和, 歌) { return 和 + (歌.时长 || 0); }, 0);
      信注.textContent = 歌们.length
        ? "我的信箱 · " + 歌们.length + " 封 · " + Math.round(总秒 / 60) + " 分钟 · 存在这台设备的浏览器里"
        : "我的信箱还空着";
    }
    画连听();
    上次编号 = null;
  }

  // ---- 连着听：把「现在这一单」整个排进播放队列，从第一首开始
  /* 为什么要它：以前只能一封一封点，想顺着听一整单得自己一首首点下去。
     这一单是谁：看我的信箱时是我的信箱，看站长歌单时是当前歌单 + 心情筛过的那一单。
     按钮上的数字跟着换，空单时按钮整个藏掉。 */
  var 连听钮 = document.getElementById("台连听");
  var 连听数 = document.getElementById("台连听数");

  function 这一单() {
    return 当前箱 === "我的" ? 我的队列() : 站长队列;
  }

  function 画连听() {
    if (!连听钮) return;
    var 单 = 这一单();
    var 在放 = !!(window.__播放器 && window.__播放器.态.队列.length &&
      window.__播放器.态.队列.length === 单.length &&
      window.__播放器.态.队列[0] && 单[0] &&
      String(window.__播放器.态.队列[0].编号) === String(单[0].编号));
    连听钮.hidden = !单.length;
    连听钮.setAttribute("aria-pressed", 在放 ? "true" : "false");
    连听钮.title = 在放 ? "这一单已经排在播放条里了（在播）" : "把这一单整个排进去，从第一首连着听";
    if (连听数) 连听数.textContent = 单.length;
    var 字 = 连听钮.querySelector(".台连听字");
    if (字) 字.textContent = 在放 ? "正在连听这一单" : "连着听这一单";
  }

  if (连听钮) {
    连听钮.addEventListener("click", function () {
      var 单 = 这一单();
      if (!单.length || !window.__播放器) return;
      // 从第一首开始；队列就是整单，放完自动接下一首（顺序 / 列表循环都照播放条上的设定）
      window.__播放器.播(单[0], 单);
      同步();
      画连听();
    });
  }

  /* 随机收听（2026-11-25）：像电视那样，随便抽一封，从它的任意位置开始读。
     走 /emo/随机/ 接口而不是在本页 曲库 里抽：
       · 曲库/队列 只含当前这一单或整库，而随机要能只抽某个心情/歌单
       · 起播秒要按每首的真实时长算，那是后端的数据（歌曲.时长）
     接口不通就退回 ?随机=1，由服务端抽 —— 不能点了没反应。 */
  var 随机钮 = document.getElementById("台随机听");
  if (随机钮) {
    随机钮.addEventListener("click", function () {
      if (!window.__播放器) {
        // 播放器没起来（共用播放条没加载）：直接走服务端
        location.href = 随机钮.dataset.兜底 || "?随机=1";
        return;
      }
      随机钮.disabled = true;

      var 参 = [];
      // 只在「看站长歌单」时按歌单/心情筛；我的信箱模式下随机也该覆盖我的收藏，
      // 但那一份只存在浏览器里，后端拿不到，所以那种情况交给服务端抽整库
      if (当前箱 !== "我的") {
        var 单 = new URLSearchParams(location.search).get("单");
        var 心情 = new URLSearchParams(location.search).get("心情");
        if (单) 参.push("单=" + encodeURIComponent(单));
        if (心情) 参.push("心情=" + encodeURIComponent(心情));
      }
      var 址 = "/emo/随机/" + (参.length ? "?" + 参.join("&") : "");

      fetch(址, { credentials: "same-origin" })
        .then(function (回) {
          if (!回.ok) throw new Error("HTTP " + 回.status);
          return 回.json();
        })
        .then(function (数据) {
          if (!数据 || !数据.ok) throw new Error("没抽到歌");
          var 歌 = 找歌(数据.编号);
          if (!歌) {
            // 本页数据里没有这首（比如在「我的信箱」视图里抽到了别的单的歌）：
            // 用接口给的最小信息也能播 —— 播放条只需要 编号/歌名/歌手/音频
            var 跳 = "?歌=" + encodeURIComponent(数据.编号);
            if (数据.起播秒 > 0) 跳 += "&起=" + 数据.起播秒;
            location.href = 跳;
            return;
          }
          var 队 = 当前箱 === "我的" ? 我的队列() : 站长队列;
          if (!在(队, 数据.编号)) 队 = 曲库;
          window.__播放器.播(歌, 队, 数据.起播秒 || 0);
          同步();
          画连听();
        })
        .catch(function (错) {
          if (window.console) console.info("随机接口不行，改用服务端抽：", 错 && 错.message);
          location.href = 随机钮.dataset.兜底 || "?随机=1";
        })
        .finally(function () {
          随机钮.disabled = false;
        });
    });
  }

  /* ?起=N 进来时的起播点（服务端随机跳转带过来的）。
     和随机按钮的区别：那个是页面内直接播，这个是整页刚加载，
     等用户在播放条上点「读信」时才跳。
     数据从 播放数据 里来（后端已经解析过，外面不用再读一遍地址栏）。 */
  var 起播秒 = parseFloat((数据 && 数据.起播秒) || 0);

  /* 所有信封按钮（信封上的 + 信纸上的）跟着信箱同步。
     按钮里没有字：图标是 CSS 画的（空信封带红色 + / 收过的变成红信封带 ✓），
     读屏软件靠 aria-label 知道它是干什么的。 */
  function 画收章() {
    var 编号们 = 读信箱();
    Array.prototype.forEach.call(document.querySelectorAll(".台收章[data-收]"), function (章) {
      var 收 = 编号们.indexOf(String(章.dataset.收)) >= 0;
      var 说明 = 收 ? "已在我的信箱里（再点一下拿出来）" : "放进我的信箱";
      章.classList.toggle("已收", 收);
      章.setAttribute("aria-pressed", 收 ? "true" : "false");
      章.setAttribute("aria-label", 说明);
      章.title = 说明;
    });
  }

  // ---- 两个信箱之间切换（不刷新页面；地址栏跟着变，刷新后还是这个）
  var 当前箱 = (信插 && 信插.dataset.箱) || "我的";

  function 换箱(箱) {
    当前箱 = 箱;
    if (信插) 信插.dataset.箱 = 箱;
    Array.prototype.forEach.call(document.querySelectorAll(".台箱"), function (签) {
      var 是 = 签.dataset.箱 === 箱;
      签.classList.toggle("当前", 是);
      签.setAttribute("aria-selected", 是 ? "true" : "false");
    });
    if (分隔们) 分隔们.hidden = 箱 !== "站长";
    if (站长区) 站长区.hidden = 箱 !== "站长";
    if (翻页) 翻页.hidden = 箱 !== "站长";
    if (查框) 查框.placeholder = 查框.dataset[箱 === "我的" ? "我的" : "站长"] || "";
    if (箱 === "站长") {
      if (我的信们) 我的信们.hidden = true;
      if (我的空) 我的空.hidden = true;
      if (信注) 信注.textContent = 信注.dataset.站长 || "";
    } else {
      画我的();
    }
    if (查框 && 查框.value.trim()) 搜(查框.value);
    画连听();
    if (window.history && history.replaceState) {
      var 参 = new URLSearchParams(location.search);
      if (箱 === "站长") 参.set("看", "站长");
      else ["看", "单", "心情", "页"].forEach(function (键) { 参.delete(键); });
      var 串 = 参.toString();
      history.replaceState(history.state, "", 串 ? "?" + 串 : location.pathname);
    }
    上次编号 = null;
    同步();
  }

  /* 信箱签：「我的信箱」原地换；「站长的歌单」如果这一页本来就带着站长的数据也原地换，
     否则（比如从带 单= 的页面回来）照常跳链接。两枚签都标了 data-不换页，书页.js 不会抢。 */
  Array.prototype.forEach.call(document.querySelectorAll("[data-箱]"), function (签) {
    if (签.tagName !== "A") return;
    签.setAttribute("data-不换页", "");
    签.addEventListener("click", function (事) {
      if (事.metaKey || 事.ctrlKey || 事.shiftKey || 事.altKey || 事.button !== 0) return;
      事.preventDefault();
      换箱(签.dataset.箱);
    });
  });

  // ========================================================== 找
  /* 看站长歌单时搜这一单；看我的信箱时搜整个曲库（找到了好收）。
     结果另起一叠信画出来，清空就换回原来那叠。 */
  var 查中 = false;

  function 写字(元素, 文本, 关键词) {
    // 命中的那段包进 <mark>；全程用文本节点，歌名里有尖括号也不会被当成 HTML
    元素.textContent = "";
    var 位 = 关键词 ? 文本.toLowerCase().indexOf(关键词) : -1;
    if (位 < 0) { 元素.textContent = 文本; return; }
    元素.appendChild(document.createTextNode(文本.slice(0, 位)));
    var 标 = document.createElement("mark");
    标.textContent = 文本.slice(位, 位 + 关键词.length);
    元素.appendChild(标);
    元素.appendChild(document.createTextNode(文本.slice(位 + 关键词.length)));
  }

  /* 现画一封信，结构和模板里那封一模一样（邮编格 / 收件行 / 时长 / 邮票 / 信封按钮） */
  function 做一封(歌, 序, 关键词) {
    var 行 = document.createElement("li");
    行.className = "台信";
    行.dataset.编号 = 歌.编号;
    var 链 = document.createElement("a");
    链.className = "台信链";
    链.setAttribute("data-不换页", "");
    链.href = "?歌=" + encodeURIComponent(歌.编号);
    链.setAttribute("aria-label", "拆开《" + 歌.歌名 + "》");

    var 邮编 = document.createElement("span");
    邮编.className = "台邮编";
    邮编.setAttribute("aria-hidden", "true");
    ("00" + (序 + 1)).slice(-3).split("").forEach(function (字) {
      邮编.appendChild(document.createElement("i")).textContent = 字;
    });

    var 收件 = document.createElement("span");
    收件.className = "台收件";
    var 名 = document.createElement("b");
    名.className = "台信名";
    写字(名, 歌.歌名 || "", 关键词);
    var 手 = document.createElement("span");
    手.className = "台信手";
    写字(手, 歌.歌手 || "不知名的歌手", 关键词);
    收件.appendChild(名);
    收件.appendChild(手);

    var 时 = document.createElement("span");
    时.className = "台信时";
    时.textContent = 歌.时长 ? 秒转字(歌.时长) : "—";

    var 票 = document.createElement("span");
    票.className = "台邮票" + (歌.封面 ? "" : " 空");
    票.setAttribute("aria-hidden", "true");
    if (歌.封面) 票.style.backgroundImage = "url('" + 歌.封面.replace(/'/g, "%27") + "')";
    else 票.textContent = "♪";

    [邮编, 收件, 时, 票].forEach(function (块) { 链.appendChild(块); });
    行.appendChild(链);

    var 章 = document.createElement("button");
    章.type = "button";
    章.className = "台收章";
    章.dataset.收 = 歌.编号;
    行.appendChild(章);
    return 行;
  }

  function 搜(原词) {
    var 关键词 = (原词 || "").trim().toLowerCase();
    if (!关键词) {
      查中 = false;
      if (查信们) { 查信们.hidden = true; 查信们.innerHTML = ""; }
      if (查空) 查空.hidden = true;
      if (查数) 查数.textContent = "";
      if (当前箱 === "站长") {
        if (站长区) 站长区.hidden = false;
        if (翻页) 翻页.hidden = false;
      } else {
        画我的();
      }
      上次编号 = null;
      return;
    }
    查中 = true;
    var 范围 = 当前箱 === "我的" ? 曲库 : 站长队列;
    var 命中 = [];
    范围.forEach(function (歌, 序) {
      var 名 = (歌.歌名 || "").toLowerCase();
      var 手 = (歌.歌手 || "").toLowerCase();
      if (名.indexOf(关键词) >= 0 || 手.indexOf(关键词) >= 0) 命中.push([歌, 序]);
    });
    if (站长区) 站长区.hidden = true;
    if (我的信们) 我的信们.hidden = true;
    if (我的空) 我的空.hidden = true;
    if (翻页) 翻页.hidden = true;
    if (查信们) {
      查信们.innerHTML = "";
      行缓存失效();
      命中.forEach(function (对) { 查信们.appendChild(做一封(对[0], 对[1], 关键词)); });
      行缓存失效();
      查信们.hidden = !命中.length;
      画收章();
    }
    if (查空) 查空.hidden = !!命中.length;
    if (查数) 查数.textContent = 命中.length ? "找到 " + 命中.length + " 封" : "";
    if (信滚) 信滚.scrollTop = 0;
    上次编号 = null;
  }

  if (查框) {
    查框.addEventListener("input", function () { 搜(查框.value); });
    查框.addEventListener("keydown", function (事) {
      if (事.key === "Escape") { 查框.value = ""; 搜(""); 查框.blur(); }
      if (事.key === "Enter") {            // 回车 = 放搜到的第一首
        事.preventDefault();
        var 首 = 查信们 && !查信们.hidden && 查信们.querySelector(".台信");
        if (首) 放(首.dataset.编号);
      }
    });
  }

  /* 按 / 跳到「查信」（打字时不抢）。监听只挂一份：换页回来本脚本会重跑 */
  if (!window.__音乐台_斜杠已挂) {
    window.__音乐台_斜杠已挂 = true;
    document.addEventListener("keydown", function (事) {
      if (事.key !== "/" || 事.ctrlKey || 事.metaKey || 事.altKey) return;
      var 标 = 事.target;
      if (标 && (/INPUT|TEXTAREA|SELECT/.test(标.tagName) || 标.isContentEditable)) return;
      var 框 = document.getElementById("台查框");
      if (!框) return;
      事.preventDefault();
      框.focus();
      框.select();
    });
  }

  // ========================================================== 点一封就放
  /* 放哪一单：看我的信箱时，队列就是我的信箱（放完接着放我收的下一首）；
     看站长歌单时是站长这一单。搜索结果不在这一单里时，退到整个曲库。 */
  function 放(编号) {
    var 歌 = 找歌(编号);
    if (!歌 || !window.__播放器) return false;
    var 队 = 当前箱 === "我的" ? 我的队列() : 站长队列;
    if (!在(队, 编号)) 队 = 曲库;
    window.__播放器.播(歌, 队);
    同步();
    if (window.history && history.replaceState) {
      var 参 = new URLSearchParams(location.search);
      参.set("歌", 编号);
      history.replaceState(history.state, "", "?" + 参.toString());
    }
    return true;
  }

  /* 三叠信（站长的 / 我的 / 搜索结果）共用一个委托监听：后两叠是现画的，逐个挂会漏。
     先看是不是点了信封按钮 —— 它在链接外面，点它只收不放。 */
  function 拦点击(事) {
    var 章 = 事.target.closest && 事.target.closest(".台收章[data-收]");
    if (章) {
      事.preventDefault();
      点收(章, 章.dataset.收, 章.closest(".台信"));
      return;
    }
    var 链 = 事.target.closest && 事.target.closest(".台信链");
    if (!链) return;
    if (事.metaKey || 事.ctrlKey || 事.shiftKey || 事.altKey || 事.button !== 0) return;
    事.preventDefault();
    if (!放(链.closest(".台信").dataset.编号)) location.href = 链.href;   // 播放器没起来就老实整页跳
  }
  if (信滚) 信滚.addEventListener("click", 拦点击);

  // 信纸上那枚信封按钮：收的是正在读的那封
  var 信收 = document.getElementById("台信收");
  if (信收) {
    信收.addEventListener("click", function () {
      if (!信收.dataset.收) return;
      点收(信收, 信收.dataset.收, null);
    });
  }

  // ========================================================== 收进信箱的动效
  /* 用户要的：「点一下，有一封信封被抽走，然后加进歌单」，不要「收」字。
       收：信插里那封往上抽出一截 → 划一道弧线飞向「我的信箱」签 → 越飞越小、落进去；
           落下那一刻签弹一下、数字 +1、冒一个「+1」。信插里原位先空着，信落地后再慢慢补回来
           （站长歌单里这首还在，只是你的信箱里多了一份）。
       退：在「我的信箱」里点，那一封往左滑走再重排；别的地方点，只是按钮变回空信封。
     飞的是一个临时元素（复制出来的那封信，fixed 定位挂在 body 上），飞完就删。
     系统开了「减少动效」/ 浏览器不支持 Web Animations 时，直接落账，不飞。 */
  var 少动 = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  function 在视野里(元素) {
    if (!元素 || !元素.getClientRects().length) return false;      // hidden / display:none
    var 框 = 元素.getBoundingClientRect();
    var 界 = 信滚 ? 信滚.getBoundingClientRect() : { top: 0, bottom: window.innerHeight };
    var 上 = Math.max(界.top, 0), 下 = Math.min(界.bottom, window.innerHeight);
    return 框.height > 0 && 框.bottom > 上 + 10 && 框.top < 下 - 10;
  }

  function 点收(按钮, 编号, 行) {
    var 收下 = 收或退(编号);
    按钮.classList.remove("弹");
    void 按钮.offsetWidth;
    按钮.classList.add("弹");
    if (收下) 飞进信箱(编号, 行);
    else 拿出信箱(编号);
  }

  function 拿出信箱(编号) {
    var 那封 = 当前箱 === "我的" && !查中 && 我的信们 &&
      我的信们.querySelector('.台信[data-编号="' + String(编号).replace(/"/g, "") + '"]');
    if (!那封 || 少动 || !那封.animate) { 刷新信箱(); return; }
    var 动 = 那封.animate([
      { transform: "none", opacity: 1 },
      { transform: "translateX(-48px) rotate(-2deg)", opacity: 0 }
    ], { duration: 260, easing: "cubic-bezier(.4, 0, .6, 1)", fill: "forwards" });
    动.onfinish = 刷新信箱;
  }

  function 飞进信箱(编号, 行) {
    var 签 = document.getElementById("台箱我的");
    // 从哪飞：点的是信封上的按钮，就是那一封；点的是信纸上的，信插里看得见这一封就抽它，否则从按钮那里飞一枚小信封
    var 源链 = 行 && 行.querySelector(".台信链");
    if (!源链) {
      var 候选 = 所有行().filter(function (某) { return String(某.dataset.编号) === String(编号); })
        .map(function (某) { return 某.querySelector(".台信链"); })
        .filter(在视野里);
      源链 = 候选[0] || null;
    }
    if (!签 || 少动 || !document.body.animate) { 刷新信箱(); 签收(签); return; }

    var 鬼, 起框;
    if (源链 && 在视野里(源链)) {
      起框 = 源链.getBoundingClientRect();
      鬼 = 源链.cloneNode(true);
      var 样 = getComputedStyle(源链);
      鬼.style.backgroundImage = 样.backgroundImage;
      鬼.style.backgroundColor = 样.backgroundColor;
    } else {
      鬼 = 做小信封(找歌(编号));
      var 钮框 = 信收 ? 信收.getBoundingClientRect() : { left: 0, top: 0, width: 0, height: 0 };
      起框 = { left: 钮框.left + 钮框.width / 2 - 55, top: 钮框.top - 30, width: 110, height: 70 };
    }
    鬼.classList.add("台飞信");
    鬼.removeAttribute("href");
    鬼.setAttribute("aria-hidden", "true");
    鬼.style.left = 起框.left + "px";
    鬼.style.top = 起框.top + "px";
    鬼.style.width = 起框.width + "px";
    鬼.style.height = 起框.height + "px";
    document.body.appendChild(鬼);

    // 原位那封先空出来（被抽走了）
    if (源链 && 源链 !== 鬼) 源链.classList.add("抽空");

    // 飞到哪：签的中心；签不在屏幕里（窄屏时信插在下面，可能滚出去了）就飞到屏幕边上
    var 签框 = 签.getBoundingClientRect();
    var 终x = 签框.left + 签框.width / 2;
    var 终y = Math.min(Math.max(签框.top + 签框.height / 2, 16), window.innerHeight - 16);
    var 移x = 终x - (起框.left + 起框.width / 2);
    var 移y = 终y - (起框.top + 起框.height / 2);
    var 缩 = Math.min(1, 46 / 起框.width);
    var 动 = 鬼.animate([
      { transform: "translate(0, 0) rotate(0) scale(1)", opacity: 1, offset: 0 },
      // 先从信插里往上抽出一截
      { transform: "translate(4px, -34px) rotate(-3deg) scale(1.03)", opacity: 1, offset: .3 },
      // 划一道往上拱的弧线
      { transform: "translate(" + 移x * .55 + "px, " + (移y * .55 - 70) + "px) rotate(5deg) scale(" + (缩 + 1) / 2 + ")", opacity: 1, offset: .68 },
      // 落进信箱签
      { transform: "translate(" + 移x + "px, " + 移y + "px) rotate(10deg) scale(" + 缩 + ")", opacity: .15, offset: 1 }
    ], { duration: 820, easing: "cubic-bezier(.45, 0, .3, 1)", fill: "forwards" });

    var 落了 = false;
    function 落地() {
      if (落了) return;
      落了 = true;
      if (鬼.parentNode) 鬼.parentNode.removeChild(鬼);
      if (源链) 源链.classList.remove("抽空");
      刷新信箱();
      签收(签);
    }
    动.onfinish = 落地;
    动.oncancel = 落地;
  }

  /* 信纸上点、信插里又看不见这一封时，飞的是一枚现做的小信封：贴着这首的封面当邮票 */
  function 做小信封(歌) {
    var 封 = document.createElement("div");
    封.className = "台小信封";
    var 票 = document.createElement("span");
    票.className = "台邮票" + (歌 && 歌.封面 ? "" : " 空");
    if (歌 && 歌.封面) 票.style.backgroundImage = "url('" + 歌.封面.replace(/'/g, "%27") + "')";
    var 名 = document.createElement("b");
    名.textContent = (歌 && 歌.歌名) || "";
    封.appendChild(票);
    封.appendChild(名);
    return 封;
  }

  /* 信落进签里：签弹一下，冒一个「+1」 */
  function 签收(签) {
    if (!签) return;
    签.classList.remove("收到");
    void 签.offsetWidth;
    签.classList.add("收到");
    if (少动) return;
    var 加一 = document.createElement("span");
    加一.className = "台加一";
    加一.setAttribute("aria-hidden", "true");
    加一.textContent = "+1";
    签.appendChild(加一);
    setTimeout(function () { if (加一.parentNode) 加一.parentNode.removeChild(加一); }, 900);
  }

  // ========================================================== 右边：拆开的那封信
  var 拆区 = document.getElementById("台拆区");
  var 信纸 = document.getElementById("台信纸");
  var 信态 = document.getElementById("台信态");
  var 信封票 = document.getElementById("台空封票");
  var 信题 = document.getElementById("台信题");
  var 信手 = document.getElementById("台信手");
  var 信心情 = document.getElementById("台信心情");
  var 附言 = document.getElementById("台附言");
  var 邮路 = document.getElementById("台邮路");
  var 路实 = document.getElementById("台路实");
  var 纸机 = document.getElementById("台纸机");
  var 路时 = document.getElementById("台路时");
  var 戳 = document.getElementById("台戳");
  var 放键字 = document.getElementById("台键放字");

  /* 把一封信的内容写上去；要换 = 旧信纸滑回去、新的抽出来 */
  function 写信(歌, 要换) {
    if (信题) 信题.textContent = 歌.歌名 || "";
    if (信手) 信手.textContent = 歌.歌手 || "不知名的歌手";
    if (信封票) {
      信封票.classList.toggle("空", !歌.封面);
      信封票.style.backgroundImage = 歌.封面 ? "url('" + 歌.封面.replace(/'/g, "%27") + "')" : "";
    }
    if (信心情) { 信心情.textContent = 歌.心情 || ""; 信心情.hidden = !歌.心情; }
    if (附言) { 附言.textContent = 歌.话 || ""; 附言.hidden = !歌.话; }
    if (要换) {
      // 换了一封：邮戳要重新盖；去掉再加回来，动画才会重放
      if (戳) 戳.classList.remove("已盖");
      if (信纸) {
        信纸.classList.remove("换");
        void 信纸.offsetWidth;
        信纸.classList.add("换");
      }
    }
  }

  /* 邮戳：这一封第一次真出声时「啪」地盖上，之后一直留着 */
  function 盖戳() {
    if (戳 && !戳.classList.contains("已盖")) 戳.classList.add("已盖");
  }

  function 按(按钮编号) {
    var 钮 = document.getElementById(按钮编号);
    if (钮) 钮.click();
  }

  function 放或停() {
    var 条 = document.getElementById("播放条");
    // 播放条上还没歌（刚进站）：直接把本页认定的那首放起来
    if (!条 || 条.dataset.有歌 !== "是") {
      var 首 = 找歌(数据.当前) || 我的队列()[0] || 站长队列[0];
      if (首 && 放(首.编号)) return;
    }
    按("播播放");
  }

  var 键上 = document.getElementById("台键上");
  var 键放 = document.getElementById("台键放");
  var 键下 = document.getElementById("台键下");
  if (键上) 键上.addEventListener("click", function () { 按("播上一首"); });
  if (键下) 键下.addEventListener("click", function () { 按("播下一首"); });
  if (键放) 键放.addEventListener("click", 放或停);

  /* 邮路：点哪儿跳哪儿；聚焦后 ← → 每次 5 秒 */
  function 跳到(比例) {
    var 音频 = document.getElementById("全站音频");
    if (!音频 || !isFinite(音频.duration) || !音频.duration) return;
    音频.currentTime = Math.max(0, Math.min(1, 比例)) * 音频.duration;
    同步();
  }

  if (邮路) {
    var 线 = 邮路.querySelector(".台路线");
    if (线) {
      线.addEventListener("click", function (事) {
        var 框 = 线.getBoundingClientRect();
        跳到((事.clientX - 框.left) / 框.width);
      });
    }
    邮路.addEventListener("keydown", function (事) {
      var 音频 = document.getElementById("全站音频");
      if (!音频 || !音频.duration) return;
      if (事.key === "ArrowRight" || 事.key === "ArrowLeft") {
        事.preventDefault();
        跳到((音频.currentTime + (事.key === "ArrowRight" ? 5 : -5)) / 音频.duration);
      }
    });
  }

  // ========================================================== 歌词（原 / 对照 / 译）
  var 词缓存 = {};
  var 取词地址 = 数据.取词 || "";
  var 要词 = null;

  function 取歌词(编号, 回调) {
    var 键 = String(编号);
    if (词缓存[键]) { 回调(词缓存[键].词, 词缓存[键].译); return; }
    if (!取词地址) { 回调("", ""); return; }
    要词 = 键;
    fetch(取词地址 + encodeURIComponent(键) + "/", { credentials: "same-origin" })
      .then(function (回) {
        if (!回.ok) throw new Error("HTTP " + 回.status);
        return 回.json();
      })
      .then(function (包) {
        词缓存[键] = { 词: 包.歌词 || "", 译: 包.歌词翻译 || "" };
        if (要词 === 键) 回调(词缓存[键].词, 词缓存[键].译);
      })
      .catch(function () {
        if (要词 === 键) 回调("", "");
      });
  }

  var 时间正则 = /\[(\d{1,3}):(\d{1,2})(?:[.:](\d{1,3}))?\]/g;
  var 记号正则 = /^(作词|作曲|编曲|制作人|制作|词|曲|混音|母带|和声|录音|监制|出品|发行|统筹|策划|企划|宣传|营销|吉他|贝斯|鼓|键盘|弦乐|口琴|二胡|古筝|竹笛|笛子|琵琶|音频编辑|混音工程师|母带工程师|OP|SP|未经许可)\s*[:：]?/;

  function 解析(文本) {
    var 行们 = [];
    if (!文本) return 行们;
    文本.split(/\r?\n/).forEach(function (原行) {
      var 时们 = [], 配;
      时间正则.lastIndex = 0;
      while ((配 = 时间正则.exec(原行)) !== null) {
        var 小数 = 配[3] ? parseInt((配[3] + "00").slice(0, 3), 10) / 1000 : 0;
        时们.push(parseInt(配[1], 10) * 60 + parseInt(配[2], 10) + 小数);
      }
      var 词 = 原行.replace(时间正则, "").trim();
      if (!时们.length || !词) return;
      时们.forEach(function (时) { 行们.push({ 时: 时, 词: 词 }); });
    });
    // 稳定排序：同一时间的几行保持原来先后（混排翻译靠这个认「先原文后译文」）
    行们.forEach(function (行, 序) { 行.序 = 序; });
    行们.sort(function (甲, 乙) { return 甲.时 - 乙.时 || 甲.序 - 乙.序; });
    return 行们;
  }

  /* 把原文和翻译拼成 [{时, 原, 译}]。翻译有两个来源：
       1. 接口单独给了「歌词翻译」：按时间戳对上
       2. 没给：有些歌（网易云导出的日语歌）是「同一时间戳两行 = 原文 + 译文」混在一起的。
          成对的行占到三成以上才这么认 —— 不然开头那串制作名单（好几行挤在 00:00）也会被误认。 */
  function 拼词(原文, 翻译) {
    var 原行 = 解析(原文);
    var 结果 = [];
    if (翻译) {
      var 译表 = {};
      解析(翻译).forEach(function (行) { 译表[行.时.toFixed(2)] = 行.词; });
      原行.forEach(function (行) {
        var 译 = 译表[行.时.toFixed(2)];
        结果.push({ 时: 行.时, 原: 行.词, 译: 译 && 译 !== 行.词 ? 译 : "" });
      });
      return 结果;
    }
    var 分组 = [];
    原行.forEach(function (行) {
      var 末 = 分组[分组.length - 1];
      if (末 && Math.abs(末.时 - 行.时) < 0.005) 末.词们.push(行.词);
      else 分组.push({ 时: 行.时, 词们: [行.词] });
    });
    function 成对吗(组) { return 组.词们.length === 2 && !记号正则.test(组.词们[0]); }
    var 成对数 = 分组.filter(成对吗).length;
    var 是混排 = 成对数 >= 4 && 成对数 >= 分组.length * 0.3;
    分组.forEach(function (组) {
      if (是混排 && 成对吗(组)) 结果.push({ 时: 组.时, 原: 组.词们[0], 译: 组.词们[1] });
      else 组.词们.forEach(function (词) { 结果.push({ 时: 组.时, 原: 词, 译: "" }); });
    });
    return 结果;
  }

  // ---- 三档：选过哪档记在本地，下次进来还是它
  var 档盒 = document.getElementById("台词档");
  var 档键 = "梦夏词档";
  var 当前档 = "对";
  try { 当前档 = localStorage.getItem(档键) || "对"; } catch (错) { /* 隐私模式 */ }
  var 本首有译 = false;

  function 设档(档) {
    当前档 = 档;
    歌词区.dataset.档 = 本首有译 ? 档 : "原";
    if (档盒) {
      Array.prototype.forEach.call(档盒.querySelectorAll("button"), function (钮) {
        钮.setAttribute("aria-pressed", 钮.dataset.档 === 档 ? "true" : "false");
      });
    }
    try { localStorage.setItem(档键, 档); } catch (错) { /* 存不下就算了 */ }
    上次高亮 = -2;
    标歌词(当前秒());
  }

  if (档盒) {
    档盒.addEventListener("click", function (事) {
      var 钮 = 事.target.closest("button[data-档]");
      if (钮) 设档(钮.dataset.档);
    });
  }

  var 词行们 = [];
  var 词时间们 = [];
  var 上次高亮 = -2;

  function 当前秒() {
    var 音频 = document.getElementById("全站音频");
    return 音频 ? (音频.currentTime || 0) : 0;
  }

  function 画歌词(原文, 翻译) {
    词行们 = [];
    词时间们 = [];
    上次高亮 = -2;
    歌词区.innerHTML = "";
    歌词区.scrollTop = 0;

    var 行们 = 拼词(原文, 翻译);
    本首有译 = 行们.some(function (行) { return 行.译; });
    if (档盒) 档盒.hidden = !本首有译;
    歌词区.dataset.档 = 本首有译 ? 当前档 : "原";

    if (!行们.length) {
      var 空 = document.createElement("p");
      空.className = "台词占位";
      空.textContent = 原文 ? "这首的歌词还没对上时间" : "纯音乐，请欣赏";
      歌词区.appendChild(空);
      return;
    }

    行们.forEach(function (行) {
      var 块 = document.createElement("p");
      块.className = "台词行" + (记号正则.test(行.原) ? " 记号" : "");
      var 原 = document.createElement("span");
      原.className = "台词原";
      原.textContent = 行.原;
      块.appendChild(原);
      if (行.译) {
        var 译 = document.createElement("span");
        译.className = "台词译";
        译.textContent = 行.译;
        块.appendChild(译);
      }
      歌词区.appendChild(块);
      词行们.push(块);
      词时间们.push(行.时);
    });

    // 歌词是异步回来的：画完立刻按当前秒数标一次，暂停着也能看到停在哪句
    标歌词(当前秒());
  }

  /* 读到哪句：那句用红墨水写实，底下一支笔按这一句的时长从左往右划一道线；
     唱过的墨迹干了变黑。拖进度时用负的 animation-delay 让笔直接停在「这句唱到一半」的位置。 */
  function 标歌词(秒) {
    if (!词时间们.length) return;
    var 低 = 0, 高 = 词时间们.length - 1, 中, 中意 = -1;
    while (低 <= 高) {
      中 = (低 + 高) >> 1;
      if (词时间们[中] <= 秒 + 0.05) { 中意 = 中; 低 = 中 + 1; } else { 高 = 中 - 1; }
    }
    if (中意 === 上次高亮) return;
    var 上一个 = 上次高亮;
    上次高亮 = 中意;

    /* 性能（2026-11-25）：原来每次都把整篇歌词的每一行都 toggle 两遍 ——
       60 多行 × 2 次 classList 操作，每 250ms 跑一次，等于主线程一直在忙，
       滚动时就掉帧。
       其实每次只变两处：旧的那行从「当前」→「已唱」，新的那行 → 「当前」。
       下面按区间批量处理，但跳过明显不变的那些（只碰变化点附近的几行）。 */
    if (上一个 >= 0 && 词行们[上一个]) 词行们[上一个].classList.remove("当前");
    if (上一个 >= 0 && 词行们[上一个]) 词行们[上一个].classList.add("已唱");

    if (中意 >= 0 && 词行们[中意]) {
      // 新的那行以及它之前、还没标「已唱」的（正常只有它自己）
      词行们[中意].classList.remove("已唱");
      词行们[中意].classList.add("当前");
      // 往回拖进度条（上一首/重放）时，后面的行要恢复未唱状态
      var 头 = Math.min(词行们.length, 中意 + 1);
      for (var 序 = 0; 序 < 头; 序 += 1) {
        if (序 === 中意) continue;
        if (!词行们[序].classList.contains("已唱")) 词行们[序].classList.add("已唱");
      }
    } else {
      // 回到前奏：把整篇都还原成未播
      for (var 序2 = 0; 序2 < 词行们.length; 序2 += 1) {
        词行们[序2].classList.remove("当前");
        词行们[序2].classList.remove("已唱");
      }
    }
    if (中意 < 0) { if (信态) 信态.textContent = "前奏 …… 信还没开始写"; return; }

    var 目标 = 词行们[中意];
    var 下一时 = 中意 + 1 < 词时间们.length ? 词时间们[中意 + 1] : 词时间们[中意] + 5;
    var 句长 = Math.max(.6, Math.min(12, 下一时 - 词时间们[中意]));
    目标.style.setProperty("--划", 句长.toFixed(2) + "s");
    目标.style.setProperty("--起", (-Math.max(0, Math.min(句长, 秒 - 词时间们[中意]))).toFixed(2) + "s");

    var 距 = 目标.offsetTop - 歌词区.clientHeight / 2 + 目标.offsetHeight / 2;
    歌词区.scrollTo({ top: Math.max(0, 距), behavior: "smooth" });
    if (信态) 信态.textContent = "读到第 " + (中意 + 1) + " 句，共 " + 词时间们.length + " 句";
  }

  // ========================================================== 跟全局播放器同步
  /* 250ms 一次读状态：播放器是全局的、这一页每次换页都重建，
     挂回调会在换页后指向旧 DOM（踩过），轮询永远不会错位。 */
  var 上次编号 = null;
  var 上次画词 = null;
  var 头一回 = true;

  /* 缓存三叠信里的行（2026-11-25 性能）。
     原来每次调用都对三叠各跑一遍 querySelectorAll 再把结果 concat 起来 ——
     这个函数被 250ms 的定时器里调用两次，等于每秒 8 次全量扫描 DOM。
     「我的信箱」和搜索结果那两叠是 JS 现画的，DOM 会变，
     所以留一个 失效() 让它们在重画后主动清缓存；平时直接返回数组。 */
  var 行缓存 = null;

  function 所有行() {
    if (行缓存) return 行缓存;
    var 行们 = [];
    [信们, 我的信们, 查信们].forEach(function (叠) {
      if (叠) 行们 = 行们.concat(Array.prototype.slice.call(叠.querySelectorAll(".台信")));
    });
    行缓存 = 行们;
    return 行们;
  }

  function 行缓存失效() { 行缓存 = null; }

  function 同步() {
    if (!document.body.contains(歌词区)) return;      // 已经换到别的页面了
    var 播放器 = window.__播放器;
    var 音频 = document.getElementById("全站音频");
    var 态 = 播放器 && 播放器.态;
    var 歌 = 态 && 态.队列 ? 态.队列[态.当前] : null;
    if (!歌) 歌 = 找歌(数据.当前);
    var 在放 = !!(音频 && 音频.getAttribute("src") && !音频.paused);

    if (歌) {
      var 编号 = String(歌.编号);
      if (编号 !== 上次编号) {
        var 换了歌 = 上次编号 !== null && 上次画词 !== 编号;
        上次编号 = 编号;
        所有行().forEach(function (行) {
          行.classList.toggle("当前", String(行.dataset.编号) === 编号);
        });
        // 队列里的歌可能来自别的歌单（跨页连播），本页数据里找得到就用本页的（带心情和附言）
        写信(找歌(编号) || 歌, 换了歌 && !头一回);
        // 信纸上的信封按钮跟着换成这一封
        if (信收) { 信收.dataset.收 = 编号; 画收章(); }
        // 信插里正在读的那封滚进视野
        var 叠 = 当前箱 === "我的" ? 我的信们 : 信们;
        var 那封 = 叠 && !叠.hidden && 叠.querySelector(".台信.当前");
        if (那封 && 信滚) {
          var 上 = 那封.offsetTop, 视 = 信滚.scrollTop;
          if (上 < 视 || 上 > 视 + 信滚.clientHeight - 60) 信滚.scrollTop = 上 - 信滚.clientHeight / 3;
        }
      }
      if (上次画词 !== 编号) {
        上次画词 = 编号;
        取歌词(编号, 画歌词);
      }
    }
    头一回 = false;

    所有行().forEach(function (行) {
      行.classList.toggle("在放", 在放 && 行.classList.contains("当前"));
    });
    if (拆区) 拆区.classList.toggle("在放", 在放);
    if (在放) 盖戳();
    if (放键字) 放键字.textContent = 在放 ? "合上" : "读信";

    /* 进度条（2026-11-25 性能）：只在「秒数真的变了」时才碰 DOM。
       原来每 250ms 无条件写 style.width / style.left / textContent，
       即使没在播也在改样式 —— 浏览器就得为这几处反复做样式计算和重排，
       滚动时明显能感觉到。
       没播放时 秒 是 0 或不变，直接跳过这一整段。 */
    var 秒 = 音频 ? (音频.currentTime || 0) : 0;
    var 总 = 音频 && isFinite(音频.duration) && 音频.duration > 0 ? 音频.duration : (歌 && 歌.时长) || 0;
    var 秒整数 = Math.floor(秒);
    if (在放 || 秒整数 !== 上次秒) {
      上次秒 = 秒整数;
      var 比例 = 总 ? Math.min(1, 秒 / 总) : 0;
      var 百分 = (比例 * 100).toFixed(2) + "%";
      if (路实) 路实.style.width = 百分;
      if (纸机) 纸机.style.left = 百分;
      if (邮路) 邮路.setAttribute("aria-valuenow", Math.round(比例 * 100));
      if (路时) 路时.textContent = 秒转字(秒) + " / " + 秒转字(总);
      if (!词时间们.length && 信态) 信态.textContent = 在放 ? "正在读" : (秒 > 0 ? "读到 " + 秒转字(秒) : "信还没读");
      标歌词(秒);
    }

    // 「连着听」那枚按钮：队列 / 在放状态变了才重画（250ms 一次，不能每次都动 DOM）
    var 连听签 = (window.__播放器 ? window.__播放器.态.队列.length + "|" + (在放 ? 1 : 0) + "|" +
      (window.__播放器.态.队列[0] ? window.__播放器.态.队列[0].编号 : "") : "") + "|" + 当前箱;
    if (连听签 !== 上次连听签) {
      上次连听签 = 连听签;
      画连听();
    }
  }

  var 上次连听签 = null;
  var 上次秒 = -1;

  // 定时器挂在 window 上：换页回来本脚本会重跑，先清掉旧的，别越叠越多
  if (window.__音乐台定时) clearInterval(window.__音乐台定时);
  if (window.__音乐台慢定时) clearInterval(window.__音乐台慢定时);

  /* 为什么分两档频率（2026-11-25 性能）：
     真正需要 250ms 精度的只有「播放中」——进度条、歌词高亮要跟得上。
     没在播的时候，界面几乎不变，还每 250ms 全量读一遍状态、写一遍样式，
     纯属白烧 CPU：滚动时主线程被这些无意义的样式写入占着，就掉帧。
     所以：在播 → 250ms；没播 → 1 秒（足够发现「用户点了播放」）。 */
  window.__音乐台定时 = setInterval(function () {
    var 音频 = document.getElementById("全站音频");
    var 在放 = !!(音频 && 音频.getAttribute("src") && !音频.paused);
    if (在放) 同步();
  }, 250);
  window.__音乐台慢定时 = setInterval(function () {
    var 音频 = document.getElementById("全站音频");
    var 在放 = !!(音频 && 音频.getAttribute("src") && !音频.paused);
    if (!在放) 同步();
  }, 1000);

  // ========================================================== 初始
  设档(当前档);
  换箱(当前箱);
  画收章();
  if (数据.当前) {
    var 首 = 找歌(数据.当前);
    if (首 && 数据.首词 !== undefined && 数据.首词 !== null) {
      词缓存[String(首.编号)] = { 词: 数据.首词 || "", 译: 数据.首词翻译 || "" };
    }
    // 播放器还没有队列（刚进站）：把这一单交给它，但不自动播（浏览器会拦）。
    // 看我的信箱、而且信箱里有歌时，交过去的是我的信箱。
    // 起播秒一并交过去：?起=N 进来（服务端随机跳转）时，用户点「读信」
    // 就会从那一位开始，而不是从头。
    if (首 && window.__播放器 && !window.__播放器.态.队列.length) {
      var 我的 = 我的队列();
      if (当前箱 === "我的" && 我的.length) window.__播放器.装载(我的, 我的[0], 起播秒);
      else window.__播放器.装载(站长队列, 首, 起播秒);
    }
  }
  同步();
})();
