/* ============================================================
   全站音乐播放器
   ------------------------------------------------------------
   和「音乐台.js」的分工：
     · 音乐台.js = emo时间 那一页的列表（点歌、歌单切换）
     · 本文件   = 播放器本体，全站常驻，**只在第一次加载**
   为什么只在第一次加载：书页.js 换页时不会重跑全局脚本，而播放器恰恰
   不能重跑 —— 重跑就等于重新 new 一个 <audio>，歌立刻断。这正是要修的事。

   ==== 跨页不断歌（这次的主要目的）====
   <audio> 在 基页.html 的 .整页 外面，书页.js 只换 .主区 的 innerHTML，
   碰不到它，所以换页时音频根本没被打断。真正要做的是「记住放到哪了」：
   把当前歌和进度写进 state，换页后新页面里的播放器 UI 从 state 恢复显示。

   连整页刷新也不该断：
   把 state 存进 sessionStorage（同标签页有效，关掉就没了 —— 这是有意的，
   不往 localStorage 里塞，免得几天后一打开网站莫名其妙自己开始放歌）。
   实测浏览器允许在用户**有过交互**之后自动恢复播放；没有交互时自动播放会被拦，
   这时就停在原进度等用户点一下。

   ==== 循环方式 ====
   顺序（列表放完就停）/ 列表循环 / 单曲循环，三种轮着切，存在 state 里。

   ==== 歌词 ====
   歌词是 LRC 文本，随歌单数据一起下发（见 views.emo 的 播放数据）。
   按 [mm:ss.xx] 解析成行，播放时二分找当前行，滚到中间。
   ============================================================ */
(function () {
  "use strict";

  var 条 = document.getElementById("播放条");
  if (!条) return;

  // 只在第一次加载时初始化；换页后书页.js 不会再跑这里（全局脚本不重插），
  // 但万一被重复引入（比如某个页面又手写了一遍），用这个守卫认出「已经挂过了」。
  if (window.__播放器) {
    // 已经在了：只需要让 UI 跟新页面重新对上（见下面的 暴露）
    window.__播放器.重挂();
    return;
  }

  var 音频 = document.getElementById("全站音频");
  var 封 = document.getElementById("播封图");
  var 歌名 = document.getElementById("播歌名");
  var 歌手 = document.getElementById("播歌手");
  var 播放钮 = document.getElementById("播播放");
  var 上一钮 = document.getElementById("播上一首");
  var 下一钮 = document.getElementById("播下一首");
  var 循环钮 = document.getElementById("播循环");
  var 已放 = document.getElementById("播已放");
  var 总长 = document.getElementById("播总长");
  var 进度条 = document.getElementById("播进度条");
  var 词钮 = document.getElementById("播词钮");
  var 队列钮 = document.getElementById("播队列钮");
  var 收起钮 = document.getElementById("播收起");
  var 词板 = document.getElementById("播词板");
  var 词滚 = document.getElementById("播词滚");
  var 队列板 = document.getElementById("播队列板");
  var 队列盒 = document.getElementById("播队列");
  var 队说明 = document.getElementById("播队说明");
  var 当词 = document.getElementById("播当词");
  var 当原 = document.getElementById("播当原");
  var 当译 = document.getElementById("播当译");
  var 缩小钮 = document.getElementById("播缩小");
  var 展开钮 = document.getElementById("播展开");
  var 封钮 = document.getElementById("播封");

  var 存键 = "梦夏播放器";
  var 循环们 = ["顺序", "列表循环", "单曲循环", "随机"];
  /* 四种播放方式用四张手写图标（inline SVG，不用 emoji）。
     为什么不用 emoji：Windows 会把 🔁 / 🔂 渲染成彩色的 emoji 字体，和站里那套
     红墨线手绘不搭；而「顺序」根本没有对应的 emoji，之前只能拿个 ⇥ 凑数（用户嫌敷衍）。
     四张图必须一眼分得开，所以画法上刻意拉开：
       顺序：一条直路 + 箭头推到尽头 + 一道竖墙（到这儿就停，没有回头路）
       列表：一个完整的圈 + 上头一个回头的箭头（放到头绕回开头）
       单曲：同样的圈，中间压一个「1」（只这一首反复）
       随机：两支交叉的箭头（不按顺序走）+ 一颗小星星
             —— 交叉表示「不照队列走」，星星帮它和前面圆形的图标分开
     网格统一 24×24、线宽 2、圆头圆角。
     注意 fill="none" 直接写在 svg 上：只靠 CSS 里的 .循环钮 svg{fill:none} 的话，
     这段 HTML 一旦被挪到别处（克隆、预览、以后搬去别的组件）就会变成黑实心块 —— 踩过。 */
  var 循环图 = {
    "顺序":
      '<svg viewBox="0 0 24 24" fill="none" aria-hidden="true" focusable="false">' +
      '<path d="M3.5 12h11.5"/>' +
      '<path d="M10.8 7.6 15.4 12l-4.6 4.4"/>' +
      '<path d="M18.6 6.4v11.2"/>' +
      '</svg>',
    "列表循环":
      '<svg viewBox="0 0 24 24" fill="none" aria-hidden="true" focusable="false">' +
      // 整圆（用两段半圆弧拼，闭合可靠，不会像单段大弧那样画歪）
      '<path d="M12 3.4a8.6 8.6 0 0 1 0 17.2"/>' +
      '<path d="M12 3.4a8.6 8.6 0 0 0 0 17.2"/>' +
      // 右上角一个回头的箭头，压在圆上，表示绕回开头
      '<path d="M17.9 7.1 21 5.6l-.4 3.4"/>' +
      '</svg>',
    "单曲循环":
      '<svg viewBox="0 0 24 24" fill="none" aria-hidden="true" focusable="false">' +
      '<path d="M12 3.4a8.6 8.6 0 0 1 0 17.2"/>' +
      '<path d="M12 3.4a8.6 8.6 0 0 0 0 17.2"/>' +
      '<path d="M17.9 7.1 21 5.6l-.4 3.4"/>' +
      // 中间压一个「1」
      '<path d="M10.6 9.6l1.7-1v6.2"/>' +
      '</svg>',
    "随机":
      '<svg viewBox="0 0 24 24" fill="none" aria-hidden="true" focusable="false">' +
      // 两支交叉的箭头：从左下到右上、从左上到右下 —— 交叉就是不按顺序
      '<path d="M3.8 17.6 16.4 6.4"/>' +
      '<path d="M12.6 6.4h3.8v3.8"/>' +
      '<path d="M3.8 6.4 16.4 17.6"/>' +
      '<path d="M12.6 17.6h3.8v-3.8"/>' +
      // 右边一颗小星星，和前三张的圆/直线分开
      '<path d="M20.6 10.4l.8 1.7 1.8.25-1.3 1.28.3 1.8-1.6-.86-1.6.86.3-1.8-1.3-1.28 1.8-.25z"/>' +
      '</svg>'
  };
  var 循环样 = {
    "顺序": { 说: "顺序播放：放到最后一首就停", 开: "否" },
    "列表循环": { 说: "列表循环：放到头绕回开头", 开: "是" },
    "单曲循环": { 说: "单曲循环：这一首反复放", 开: "是" },
    "随机": { 说: "随机播放：打乱顺序放，一首不重样", 开: "是" }
  };
  var 拖动中 = false;
  var 词行们 = [];
  var 词时间们 = [];

  /* 歌词按需取：队列里不带歌词（整单加起来 600KB+，只想放歌不该下这么多）。
     取词地址由页面给（emo 页在 播放数据.取词 里，形如 /emo/词/）；
     别的页面没有这个数据，就退回到「从 存 里恢复的那首」——
     那时候歌词会跟着 sessionStorage 一起带过来（见 存 的说明）。 */
  var 取词前缀 = "";
  var 词缓存 = {};
  var 译缓存 = {};
  var 正在取 = null;

  function 设取词前缀(址) {
    if (址) 取词前缀 = 址;
  }

  function 要歌词(歌) {
    var 键 = String(歌.编号);
    if (词缓存[键] !== undefined) { 画歌词(词缓存[键], 译缓存[键] || ""); return; }
    if (!取词前缀) {
      // 没有取词地址（不在 emo 页，也没存过歌词）：显示「纯音乐」是不对的，
      // 会误导成「这首没词」。给一句中性的说明。
      画歌词("");
      return;
    }
    if (正在取 === 键) return;
    正在取 = 键;
    fetch(取词前缀 + encodeURIComponent(键) + "/", { credentials: "same-origin" })
      .then(function (回) { return 回.ok ? 回.json() : { 歌词: "" }; })
      .then(function (包) {
        词缓存[键] = 包.歌词 || "";
        译缓存[键] = 包.歌词翻译 || "";
        // 回来的可能是「已经不是当前这首」了：只在还是它时画
        var 现 = 态.队列[态.当前];
        if (现 && String(现.编号) === 键) 画歌词(词缓存[键], 译缓存[键]);
      })
      .catch(function () {
        词缓存[键] = "";
        var 现 = 态.队列[态.当前];
        if (现 && String(现.编号) === 键) 画歌词("");
      })
      .then(function () { if (正在取 === 键) 正在取 = null; });
  }

  // ---------------------------------------------------------- 状态
  var 态 = {
    队列: [],          // [{编号,歌名,歌手,封面,音频,时长,歌词,网易云}]
    当前: 0,           // 队里的下标
    循环: "列表循环",
    位置: 0,           // 上次播放到第几秒（刷新后恢复用）
  };

  /* 随机播放「这一轮已经放过谁」（2026-11-25 加随机时引入）。
     为什么要有它：真正的随机播放是「洗牌一轮、全放完再洗一轮」，
     不能每次 randint 抽 —— 那样会重复抽到同一首（用户会觉得「随机有毛病」），
     也会有几首一直抽不到。
     存的是编号，不是下标：队列会换（换歌单、切信箱），下标就失效了。
     队列换了、或者放过一轮了，就清空重来。 */
  var 随机已放 = [];

  /* 待跳的起播秒（随机收听用，2026-11-25）。
     为什么不放进 态：态 会整份存进 sessionStorage，而「随机从第 N 秒开始」
     是一次性的意图 —— 存下去会导致刷新后又跳回那个位置，很怪。
     所以留在闭包里，用完就清。 */
  var 待跳秒 = 0;

  function 存() {
    try {
      // 队列一起存：不在 emo 页时（换到文章页）播放器还得知道「下一首是谁」。
      // 歌词只存当前那首 —— 整单的歌词太大，sessionStorage 一般只给 5MB。
      var 现 = 态.队列[态.当前];
      var 队 = 态.队列.map(function (歌) {
        // 只给当前这首带歌词，其余剥掉（省空间，反正现取）
        if (!现 || String(歌.编号) !== String(现.编号)) {
          var 拷 = {};
          for (var 键 in 歌) if (键 !== "歌词") 拷[键] = 歌[键];
          return 拷;
        }
        return 歌;
      });
      sessionStorage.setItem(存键, JSON.stringify({
        队列: 队, 当前: 态.当前, 循环: 态.循环, 位置: 音频.currentTime || 态.位置,
        取词: 取词前缀,
      }));
    } catch (e) { /* 存不下就算了，不影响播放 */ }
  }

  function 读() {
    try {
      var 文 = sessionStorage.getItem(存键);
      if (!文) return null;
      var 数据 = JSON.parse(文);
      if (!数据 || !数据.队列 || !数据.队列.length) return null;
      return 数据;
    } catch (e) {
      return null;
    }
  }

  // ---------------------------------------------------------- 时间格式
  function 秒转字(秒) {
    if (!isFinite(秒) || 秒 < 0) return "0:00";
    var 分 = Math.floor(秒 / 60);
    var 余 = Math.floor(秒 % 60);
    return 分 + ":" + (余 < 10 ? "0" : "") + 余;
  }

  // ---------------------------------------------------------- LRC 解析
  /* 一行可能是 [00:12.34]词，也可能一行挂好几个时间标签（副歌复用），
     所以用全局匹配把每行拆成 {时, 词}，按时间排好再渲染。 */
  var 时间正则 = /\[(\d{1,3}):(\d{1,2})(?:[.:](\d{1,3}))?\]/g;

  function 解析歌词(文本) {
    var 行们 = [];
    if (!文本) return 行们;
    文本.split(/\r?\n/).forEach(function (原行) {
      var 标签们 = [];
      var 匹配;
      时间正则.lastIndex = 0;
      while ((匹配 = 时间正则.exec(原行)) !== null) {
        var 分 = parseInt(匹配[1], 10);
        var 秒 = parseInt(匹配[2], 10);
        var 小数 = 匹配[3] ? parseInt((匹配[3] + "00").slice(0, 3), 10) / 1000 : 0;
        标签们.push(分 * 60 + 秒 + 小数);
      }
      var 词 = 原行.replace(时间正则, "").trim();
      if (!标签们.length) return;            // 没时间轴的（作词/作曲那一行有时没有）
      if (!词) return;                        // 纯空行，跳过
      标签们.forEach(function (时) { 行们.push({ 时: 时, 词: 词 }); });
    });
    行们.sort(function (甲, 乙) { return 甲.时 - 乙.时; });
    return 行们;
  }

  function 画歌词(文本, 翻译) {
    词滚.innerHTML = "";
    词行们 = [];
    词时间们 = [];
    当词们 = [];
    var 行们 = 拼原译(文本, 翻译 || "");
    if (!行们.length) {
      词滚.innerHTML = '<p class="播词空">' + (文本 ? "这首的歌词还没对上时间" : "纯音乐，请欣赏") + "</p>";
      写当词(文本 ? "♪" : "纯音乐，请欣赏", "");
      return;
    }
    行们.forEach(function (行) {
      var 块 = document.createElement("p");
      块.className = "播词行";
      块.textContent = 行.原;
      if (行.译) {
        var 译 = document.createElement("span");
        译.className = "播词译";
        译.textContent = 行.译;
        块.appendChild(译);
      }
      词滚.appendChild(块);
      词行们.push(块);
      词时间们.push(行.时);
      当词们.push(行);
    });
    // 画完立刻标一次当前行：歌词是异步取回来的，而 timeupdate 只在播放时触发。
    // 不补这一下，暂停状态下打开词板会一行高亮都没有（踩过）。
    标歌词.上次 = -2;
    标歌词(音频.currentTime || 0);
  }

  /* 原文 + 翻译拼成 [{时, 原, 译}]，和 emo 页 音乐台.js 的 拼词 是同一套规则：
       有单独的翻译（接口里的 歌词翻译）就按时间戳对上；
       没有就认「同一时间戳两行 = 原文 + 译文」的混排（网易云导出的外语歌常这样），
       成对的行占三成以上才认，免得把挤在 00:00 的制作名单当成翻译。 */
  var 记号正则 = /^(作词|作曲|编曲|制作人|制作|词|曲|混音|母带|和声|录音|监制|出品|发行|统筹|策划|企划|宣传|营销|吉他|贝斯|鼓|键盘|弦乐|笛子|古筝|音频编辑|混音工程师|母带工程师|OP|SP)\s*[:：]?/;

  function 拼原译(原文, 翻译) {
    var 原行 = 解析歌词(原文);
    var 结果 = [];
    if (翻译) {
      var 译表 = {};
      解析歌词(翻译).forEach(function (行) { 译表[行.时.toFixed(2)] = 行.词; });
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

  /* 播放条中间那一行「正在唱的这句」：整条、小条都显示它，换页也一直在。
     开头的制作名单（作词 : xxx）跳过，显示一个音符，别让人以为歌词卡住了。 */
  var 当词们 = [];
  function 写当词(原, 译) {
    if (当原.textContent === 原 && 当译.textContent === 译) return;
    当原.textContent = 原;
    当译.textContent = 译;
    当词.dataset.有译 = 译 ? "是" : "否";
    当词.classList.remove("换");
    void 当词.offsetWidth;
    当词.classList.add("换");
  }

  /* 二分找「当前该高亮哪一行」：歌词可能几百行，每 timeupdate 都线性扫会有点浪费，
     而且 timeupdate 一秒能来四次。 */
  function 标歌词(秒) {
    if (!词时间们.length) return;
    var 低 = 0, 高 = 词时间们.length - 1, 中, 中意 = -1;
    while (低 <= 高) {
      中 = (低 + 高) >> 1;
      if (词时间们[中] <= 秒) { 中意 = 中; 低 = 中 + 1; } else { 高 = 中 - 1; }
    }
    if (中意 === 标歌词.上次) return;
    标歌词.上次 = 中意;
    词行们.forEach(function (块, 序) { 块.classList.toggle("当前", 序 === 中意); });
    // 播放条中间那一行：跳过制作名单，前奏时显示音符
    var 那句 = 中意 >= 0 ? 当词们[中意] : null;
    if (!那句 || 记号正则.test(那句.原)) 写当词("♪", "");
    else 写当词(那句.原, 那句.译);
    if (中意 >= 0 && !词板.hidden) {
      var 目标 = 词行们[中意];
      // 让当前行滚到板子中间：滚自己而不是 scrollIntoView，
      // 后者会把整页也带着滚（这是个很常见的坑）。
      var 距 = 目标.offsetTop - 词滚.clientHeight / 2 + 目标.offsetHeight / 2;
      词滚.scrollTo({ top: Math.max(0, 距), behavior: "smooth" });
    }
  }
  标歌词.上次 = -2;

  // ---------------------------------------------------------- 画界面
  /* 循环钮：图标 / 读屏文字 / 高亮都跟着当前这一档走。
     点一下换一档，画一次 —— 用户要能立刻看出「按到了」。 */
  function 画循环钮() {
    var 样 = 循环样[态.循环] || 循环样["顺序"];
    循环钮.innerHTML = 循环图[态.循环] || 循环图["顺序"];
    循环钮.title = 样.说;
    循环钮.setAttribute("aria-label", "循环方式：" + 样.说 + "（点一下换一种）");
    // 顺序不放完又回到头上，所以只有两种循环算「开着」
    循环钮.dataset.开 = 样.开;
    循环钮.dataset.循环 = 态.循环;
  }

  function 画队列() {
    队列盒.innerHTML = "";
    态.队列.forEach(function (歌, 序) {
      var 行 = document.createElement("li");
      if (序 === 态.当前) 行.className = "正放";
      行.dataset.序 = 序;
      行.innerHTML = '<span class="序">' + (序 + 1) + '</span>' +
        '<span class="名"></span><span class="人"></span>';
      行.querySelector(".名").textContent = 歌.歌名;
      行.querySelector(".人").textContent = 歌.歌手;
      行.addEventListener("click", function () { 换到(序, true); });
      队列盒.appendChild(行);
    });
    队说明.textContent = 循环们.join(" / ") + " · 现 " + 态.循环;
    画循环钮();

    // 队列里「正在放」那行滚进视野
    var 正 = 队列盒.querySelector(".正放");
    if (正) {
      var 距 = 正.offsetTop - 队列盒.clientHeight / 2 + 正.offsetHeight / 2;
      队列盒.scrollTop = Math.max(0, 距);
    }
  }

  function 画歌卡() {
    var 歌 = 态.队列[态.当前];
    if (!歌) return;
    歌名.textContent = 歌.歌名 || "未知曲目";
    歌手.textContent = 歌.歌手 || "不知名的歌手";
    封.style.backgroundImage = 歌.封面 ? "url('" + 歌.封面 + "')" : "";
    封.textContent = 歌.封面 ? "" : "♪";
    封.style.fontSize = 歌.封面 ? "0" : "";
    // 收起后那枚小邮戳上也换成这首的封面（小圆 在下面才建，首屏恢复时可能还没有）
    if (typeof 小圆 !== "undefined" && 小圆) 小圆.style.backgroundImage = 封.style.backgroundImage;
    写当词("♪", "");
    // 歌词：队列里可能带着（sessionStorage 恢复的那份），也可能要现取
    if (歌.歌词 !== undefined) {
      词缓存[String(歌.编号)] = 歌.歌词;
      画歌词(歌.歌词, 译缓存[String(歌.编号)] || "");
    } else {
      要歌词(歌);
    }
    标歌词.上次 = -2;
    画队列();
    document.title = (歌.歌名 ? 歌.歌名 + " - " : "") + (window.__站名 || document.title);
  }

  function 设态(放着) {
    条.dataset.态 = 放着 ? "放" : "停";
    播放钮.textContent = 放着 ? "❚❚" : "▶";
    播放钮.setAttribute("aria-label", 放着 ? "暂停" : "播放");
  }

  function 露出来() {
    条.dataset.有歌 = "是";
    document.body.classList.add("有播放条");
    // 露出来的时候如果当前不在 emo 页，就保持「收成小唱片」的样子
    按页面调整();
  }

  // ---------------------------------------------------------- 播放控制
  /* 随机播放：从队列里挑下一首要放的，返回下标。
     规则是「洗牌一轮、全放完再洗一轮」，不是每次真随机抽：
       · 每次真抽会重复（同一首连着放两遍，用户以为随机坏了）
       · 也会有几首一直抽不到
     当前这首先记进「已放」，再从没放过的里随便挑。
     全放完了就清空重来（新的一轮），并且避开刚放完的这首 ——
     否则一轮的最后一首和下一轮的第一首会连着放同一首。 */
  function 随机下一首() {
    var 队 = 态.队列;
    if (队.length <= 1) return 态.当前;      // 只有一首，没得随机

     // 当前这首算「已放」，别下一首又抽到它
    var 现号 = String(队[态.当前] && 队[态.当前].编号);
    if (现号 && 随机已放.indexOf(现号) < 0) 随机已放.push(现号);

     // 还没放过的
    var 余 = [];
    for (var i = 0; i < 队.length; i++) {
      var 号 = String(队[i].编号);
      if (随机已放.indexOf(号) < 0) 余.push(i);
    }

    if (!余.length) {
      // 一轮放完了：清空，只把刚放完的那首记为「已放」，避开它
      随机已放 = 现号 ? [现号] : [];
      余 = [];
      for (var j = 0; j < 队.length; j++) {
        if (String(队[j].编号) !== 现号) 余.push(j);
      }
      if (!余.length) 余 = [态.当前];
    }

    return 余[Math.floor(Math.random() * 余.length)];
  }

  /* 队列换了（换歌单 / 切信箱 / 贴新队列）就把随机记忆清掉 ——
     不清的话，新队列里的歌可能被误判成「已经放过」。 */
  function 清随机记忆() { 随机已放 = []; }

  function 换到(序, 接着放, 起播秒) {
    if (!态.队列.length) return;
    态.当前 = (序 + 态.队列.length) % 态.队列.length;
    var 歌 = 态.队列[态.当前];
    画歌卡();
    进度条.value = 0;
    已放.textContent = "0:00";
    总长.textContent = 歌.时长 ? 秒转字(歌.时长) : "0:00";
    态.位置 = 0;

    if (!歌.音频) {
      // 没有本地音频（正常不会出现：不能放的都下架了）。给个明确提示，
      // 别让人对着一个不动的按钮猜。
      歌名.textContent = 歌.歌名 || "";
      歌手.textContent = "这首没有可播的音频";
      设态(false);
      存();
      return;
    }
    音频.src = 歌.音频;
    音频.load();
    露出来();
    存();

    /* 随机起播（2026-11-25）：「像电视那样从中间接上」。
       这里给的是「换到某首歌时立刻想从第 N 秒听」的场景（随机按钮走的就是这条）。
       原理同 放()：必须等 loadedmetadata，元数据没到的时候 duration 是 NaN，
       这时的 currentTime 赋值会被浏览器忽略。 */
    if (parseFloat(起播秒 || 0) > 0.5) {
      待跳秒 = parseFloat(起播秒);
    }

    if (接着放) 放();
  }

  function 放() {
    if (!态.队列.length) return;
    var 歌 = 态.队列[态.当前];
    if (!歌 || !歌.音频) { 换到(态.当前 + 1, true); return; }

    /* 起播点（随机收听）：装载时记下的 待跳秒，在这里用掉。
       为什么放在 放() 而不是 装载()：装载故意不播放（浏览器会拦自动播放），
       currentTime 得等元数据到了才设得进去；而用户点「读信」这一刻
       音频通常已经加载完，直接设最稳。用完清零，再点播放就从头开始。 */
    if (待跳秒 > 0.5) {
      var 起 = 待跳秒;
      待跳秒 = 0;
      var 应用 = function () {
        if (isFinite(音频.duration) && 起 < 音频.duration) {
          try {
            音频.currentTime = 起;
            已放.textContent = 秒转字(起);
          } catch (错) { /* 超出范围就从头放 */ }
        }
      };
      if (音频.readyState >= 1) 应用();
      else 音频.addEventListener("loadedmetadata", 应用, { once: true });
    }

    var 结果 = 音频.play();
    if (结果 && 结果.catch) {
      结果.catch(function () {
        // 浏览器拦了自动播放（没用户交互过）：停在原地等用户点
        设态(false);
      });
    }
  }

  function 停() { 音频.pause(); }

  // ---------------------------------------------------------- 事件
  播放钮.addEventListener("click", function () {
    if (条.dataset.态 === "放") 停(); else 放();
  });

  /* 「下一首」在随机模式下要抽一首没放过的，不能简单 +1。
     手动点「下一首」也算进随机记忆 —— 否则点着点着会回头放刚听过的那几首。
     「上一首」保持 -1：随机模式里往回退没法还原上一次抽到的是谁
     （真要还原得存整个历史栈，而用户按「上一首」通常是想听刚才那首，
      顺序倒回去反而是他能预期的行为）。 */
  上一钮.addEventListener("click", function () { 换到(态.当前 - 1, 条.dataset.态 === "放"); });
  下一钮.addEventListener("click", function () {
    var 序 = 态.循环 === "随机" ? 随机下一首() : 态.当前 + 1;
    换到(序, 条.dataset.态 === "放");
  });

  循环钮.addEventListener("click", function () {
    var 位 = 循环们.indexOf(态.循环);
    态.循环 = 循环们[(位 + 1) % 循环们.length];
    // 切到随机时清一下记忆：从「现在这首」开始新的一轮，
    // 不继承切换前点过的那些（那时是按顺序点的，记着没意义）
    if (态.循环 === "随机") 清随机记忆();
    画循环钮();          // 图标 / 提示 / 高亮一起换，看得出「按到了」
    画队列();            // 队列板上的说明也跟着改
    存();
  });

  词钮.addEventListener("click", function () {
    词板.hidden = !词板.hidden;
    if (!词板.hidden) 队列板.hidden = true;
    词钮.dataset.开 = 词板.hidden ? "否" : "是";
    // 刚打开时把当前那句滚到中间（关着的时候不滚，省得白算）
    标歌词.上次 = -2;
    标歌词(音频.currentTime || 0);
  });

  队列钮.addEventListener("click", function () {
    队列板.hidden = !队列板.hidden;
    if (!队列板.hidden) 词板.hidden = true;
    队列钮.dataset.开 = 队列板.hidden ? "否" : "是";
  });

  /* ==== 三种样子：整条 / 小条 / 收起 ====
     用户要的：切到别的页面也能看到歌词，也能缩小。
       · emo 页：总是整条（那一页的信纸本来就是播放器的一部分）
       · 别的页面：默认是「小条」—— 主区左下角一张小信纸，带当前那句歌词；
                   用户点 ✕ 收成一枚小邮戳，点 ▴ 展开成整条，
                   选过哪种记在 localStorage，下次换页还是它。 */
  var 形键 = "梦夏播放条形";

  function 读形() {
    try { return localStorage.getItem(形键) || "小"; } catch (错) { return "小"; }
  }

  function 记形(形) {
    try { localStorage.setItem(形键, 形); } catch (错) { /* 存不下就算了 */ }
  }

  function 设形(形, 要记) {
    // 形：整 / 小 / 收
    条.dataset.形 = 形 === "整" ? "整" : "小";
    条.dataset.收起 = 形 === "收" ? "是" : "否";
    自动收 = false;
    if (形 !== "整") { 词板.hidden = true; 队列板.hidden = true; }
    if (要记 && !document.querySelector(".台纸")) 记形(形);
    量停靠();
  }

  /* ==== 停靠：小信纸 / 小邮票贴在哪 ====
     用户反馈（截图）：小信纸浮在主区左下角，压住了「我的动态」时间线和线圈。
     侧栏里「最后一个导航项」到「侧栏底」之间是一段空着的夜空
     （850 高的屏上约 200px，650 高约 125px），小信纸只有 100px 上下，
     贴进去就谁也不挡 —— 跟侧栏顶上那张拍立得一样，是贴在封面上的一张纸。
       · 放得下 → data-停靠="侧栏"，在空白里上下居中，位置写进 --停靠底
       · 放不下（矮屏）→ 不去压主区，自动缩成侧栏底角的小邮票；
                         这不是用户选的，不记进 localStorage，屏幕变高了自己回来
       · 侧栏变成抽屉（竖屏手机）→ data-停靠="主区"，照旧贴屏幕左下角 */
  var 自动收 = false;
  var 抽屉屏 = window.matchMedia ? window.matchMedia("(max-width: 760px) and (orientation: portrait)") : null;
  var 胶带高 = 12;      // 小信纸顶上那截和纸胶带露出来的高度
  var 留缝 = 10;        // 和导航、侧栏底各留一点缝

  function 量停靠() {
    var 侧栏 = document.getElementById("侧栏");
    var 侧框 = 侧栏 && 侧栏.getBoundingClientRect();
    if (!侧框 || 侧框.width < 150 || 侧框.left < 0 || (抽屉屏 && 抽屉屏.matches)) {
      条.dataset.停靠 = "主区";
      if (自动收) { 自动收 = false; 条.dataset.收起 = "否"; }
      return;
    }
    条.dataset.停靠 = "侧栏";
    if (条.dataset.形 !== "小") return;
    // 用户自己收起的：不动它
    if (条.dataset.收起 === "是" && !自动收) return;

    var 项们 = 侧栏.querySelectorAll(".导航项");
    var 导航底 = 项们.length ? 项们[项们.length - 1].getBoundingClientRect().bottom : 侧框.top;
    var 底 = 侧栏.querySelector(".侧栏底");
    var 底框 = 底 && 底.getBoundingClientRect();
    // 侧栏底在极矮的屏上是 display:none（高 0），这时空白一直到侧栏最底下
    var 底顶 = 底框 && 底框.height ? 底框.top : 侧框.bottom;
    var 高 = 条.offsetHeight;
    var 空白 = 底顶 - 导航底 - 胶带高 - 留缝 * 2;

    if (高 && 空白 >= 高) {
      var 顶 = 导航底 + 留缝 + 胶带高 + (空白 - 高) / 2;
      条.style.setProperty("--停靠底", Math.round(window.innerHeight - 顶 - 高) + "px");
      if (自动收) { 自动收 = false; 条.dataset.收起 = "否"; }
    } else if (条.dataset.收起 !== "是") {
      自动收 = true;
      条.dataset.收起 = "是";
    }
  }

  // 窗口一变就重量（拖窗口、缩放、横竖屏都会变）；一帧只量一次
  var 等量 = false;
  window.addEventListener("resize", function () {
    if (等量) return;
    等量 = true;
    requestAnimationFrame(function () { 等量 = false; 量停靠(); });
  });
  // 字体晚到会把导航撑高一点，全部加载完再量一遍
  window.addEventListener("load", 量停靠);

  缩小钮.addEventListener("click", function () { 设形("小", true); });
  展开钮.addEventListener("click", function () { 设形("整", true); });
  收起钮.addEventListener("click", function () { 设形("收", true); });
  // 小条里点邮票封面 = 展开成整条
  封钮.addEventListener("click", function () {
    if (条.dataset.形 === "小") 设形("整", true);
  });

  // 收起后的小邮戳：点一下回到小条（emo 页回到整条）。
  // 是屏太矮自动缩成邮票的，点开就给整条 —— 回小条又放不下，会立刻又缩回去
  var 小圆 = document.createElement("button");
  小圆.type = "button";
  小圆.className = "播小圆";
  小圆.setAttribute("aria-label", "打开播放器");
  小圆.addEventListener("click", function () {
    if (document.querySelector(".台纸") || 自动收) 设形("整", false);
    else 设形("小", true);
  });
  条.parentNode.insertBefore(小圆, 条.nextSibling);

  /* 判断「是不是 emo 页」不看 URL，看 DOM 里有没有 .台纸：
     URL 会随前缀（/zisheng）和查询串变，DOM 不会骗人。 */
  function 按页面调整() {
    var 在音乐台 = !!document.querySelector(".台纸");
    小圆.dataset.态 = 条.dataset.态;
    小圆.style.backgroundImage = 封.style.backgroundImage;
    if (条.dataset.有歌 !== "是") return;
    设形(在音乐台 ? "整" : 读形(), false);
  }
  // 播放状态变了就同步小唱片（不然停下以后它还在转）
  音频.addEventListener("play", function () { 小圆.dataset.态 = "放"; });
  音频.addEventListener("pause", function () { 小圆.dataset.态 = "停"; });

  // 播放状态 → 界面
  音频.addEventListener("play", function () { 设态(true); 露出来(); 存(); });
  音频.addEventListener("pause", function () { 设态(false); 存(); });
  音频.addEventListener("loadedmetadata", function () {
    if (isFinite(音频.duration)) 总长.textContent = 秒转字(音频.duration);
  });
  音频.addEventListener("timeupdate", function () {
    已放.textContent = 秒转字(音频.currentTime);
    if (!拖动中 && 音频.duration) {
      进度条.value = Math.round(音频.currentTime / 音频.duration * 1000);
      // 小条底边那道进度线
      条.style.setProperty("--进", (音频.currentTime / 音频.duration * 100).toFixed(2) + "%");
    }
    标歌词(音频.currentTime);
  });
  /* 跳转（拖进度条 / 点歌词行 / 直接改 currentTime）时补一次。
     光靠 timeupdate 不够：暂停状态下改 currentTime 不一定触发它，
     表现是「拖了进度条，歌词却还停在上一条」（踩过）。 */
  音频.addEventListener("seeked", function () { 标歌词(音频.currentTime); });
  音频.addEventListener("error", function () {
    // 音频源坏了：别在那儿干等着，跳过这首继续放（用户体验优先）
    设态(false);
    var 歌 = 态.队列[态.当前];
    if (歌) 歌手.textContent = "这首放不出来（文件可能丢了）";
  });
  音频.addEventListener("ended", function () {
    if (态.循环 === "单曲循环") {
      音频.currentTime = 0;
      放();
    } else if (态.循环 === "随机") {
      /* 随机播放：放完这一首就抽下一首没放过的（见 随机下一首 的说明）。
         注意不要用 换到(当前+1) —— 那就是顺序播放了，随机等于没做。 */
      换到(随机下一首(), true);
    } else if (态.循环 === "顺序" && 态.当前 >= 态.队列.length - 1) {
      设态(false);                     // 顺序播到头就停
    } else {
      换到(态.当前 + 1, true);
    }
  });

  // 进度条拖动
  进度条.addEventListener("input", function () {
    拖动中 = true;
    if (音频.duration) 已放.textContent = 秒转字(进度条.value / 1000 * 音频.duration);
  });
  进度条.addEventListener("change", function () {
    拖动中 = false;
    if (音频.duration) 音频.currentTime = 进度条.value / 1000 * 音频.duration;
    存();
  });

  // 离开页面前记一下放到哪了（刷新后能接着放）
  window.addEventListener("pagehide", 存);
  document.addEventListener("visibilitychange", function () {
    if (document.visibilityState === "hidden") 存();
  });

  // 空格键 = 暂停 / 继续（输入框、按钮里打字不抢）
  // 守卫挂在 window 上：这个监听只该有一份，重复挂会按一次空格切换好几次。
  if (!window.__播放器_空格已挂) {
    window.__播放器_空格已挂 = true;
    document.addEventListener("keydown", function (事) {
      if (事.code !== "Space") return;
      var 标 = 事.target;
      if (标 && /INPUT|TEXTAREA|SELECT|BUTTON/.test(标.tagName)) return;
      if (标 && 标.isContentEditable) return;
      if (条.dataset.有歌 !== "是") return;      // 没在放歌，空格留给页面
      事.preventDefault();
      播放钮.click();
    });
  }

  // ---------------------------------------------------------- 对外接口
  /* emo时间 的列表要能「点一首就放进队列并开始放」。它通过 播放器.播(歌, 队列)
     调进来 —— 这样列表不用自己管 audio，也不需要知道播放器内部结构。 */
  function 播(歌, 队列, 起播秒) {
    if (队列 && 队列.length) {
      态.队列 = 队列;
      // 队列换了就清随机记忆：新队列里的歌不该被当成「已经放过」
      清随机记忆();
      var 序 = 0;
      for (var i = 0; i < 队列.length; i++) {
        if (String(队列[i].编号) === String(歌.编号)) { 序 = i; break; }
      }
      态.当前 = 序;
    } else if (歌) {
      // 没有给队列：就把这首单插到当前后面（只放这一首的场景）
      态.队列 = [歌];
      态.当前 = 0;
      清随机记忆();
    }
    画歌卡();
    换到(态.当前, true, 起播秒);
  }

  /* 把新 DOM 里的引用重新抓一遍。
     书页.js 换页时只换 .主区，播放条本身没动，理论上不需要这个；
     但「收藏/取消收藏」这类会改播放条内部状态的功能以后可能加，
     留着这个钩子省得以后又踩「DOM 变了但闭包还指着旧的」。 */
  function 重挂() {
    if (条.dataset.有歌 === "是") document.body.classList.add("有播放条");
  }

  /* 装载：只把队列摆好、界面画出来，**不开始放**。
     emo 页一进来就用它（浏览器会拦没交互的自动播放，硬播只会在控制台留红错）。
     队列和当前歌都可能是用户刚点的那一单，所以和 播() 的分工是：
       装载 = 摆好但不出声；播 = 摆好并且立刻放。 */
  function 装载(队列, 当前歌, 起播秒) {
    if (队列 && 队列.length) {
      态.队列 = 队列;
      // 队列换了就清随机记忆（理由同 播）
      清随机记忆();
      态.当前 = 0;
      if (当前歌) {
        for (var i = 0; i < 队列.length; i++) {
          if (String(队列[i].编号) === String(当前歌.编号)) { 态.当前 = i; break; }
        }
      }
    } else if (当前歌) {
      态.队列 = [当前歌];
      态.当前 = 0;
      清随机记忆();
    }
    var 歌 = 态.队列[态.当前];
    if (!歌) return;
    /* 待跳的起播点：装载不播放，所以只记下来，等用户第一次点「读信」时
       由 放() 用掉（见 放）。用「待跳」而不是每次 换到 都跳，
       是为了让「再听一次」从头开始，而不是又弹回随机位置。 */
    待跳秒 = parseFloat(起播秒 || 0) || 0;
    画歌卡();
    总长.textContent = 歌.时长 ? 秒转字(歌.时长) : "0:00";
    已放.textContent = 待跳秒 > 0.5 ? 秒转字(待跳秒) : "0:00";
    进度条.value = 0;
    if (歌.音频 && 音频.getAttribute("src") !== 歌.音频) {
      音频.src = 歌.音频;
      音频.load();
    }
    露出来();
    设态(false);
    存();
  }

  window.__播放器 = {
    播: 播,
    装载: 装载,
    重挂: 重挂,
    态: 态,
    画歌卡: 画歌卡,
    设取词前缀: 设取词前缀,
  };

  // ---------------------------------------------------------- 恢复上次状态
  var 上次 = 读();
  if (上次) {
    态.队列 = 上次.队列;
    态.当前 = Math.min(上次.当前 || 0, 上次.队列.length - 1);
    态.循环 = 上次.循环 || "列表循环";
    态.位置 = 上次.位置 || 0;
    // 取词地址也存了：换到别的页面（没有 播放数据）时仍能取词
    if (上次.取词) 取词前缀 = 上次.取词;
    画循环钮();
    露出来();
    画歌卡();
    var 歌 = 态.队列[态.当前];
    if (歌 && 歌.音频) {
      音频.src = 歌.音频;
      音频.load();
      // 等元数据到了再跳到上次的位置：直接设 currentTime 会被忽略
      音频.addEventListener("loadedmetadata", function 跳一次() {
        音频.removeEventListener("loadedmetadata", 跳一次);
        if (态.位置 > 0 && 态.位置 < (音频.duration || Infinity)) {
          音频.currentTime = 态.位置;
        }
      });
      // 不自动 play：浏览器多半会以「没有用户交互」为由拦掉，
      // 拦了还会在控制台留个红错让人以为坏了。停在原处，等用户点播放。
      设态(false);
      播放钮.title = "继续上次（" + 秒转字(态.位置) + "）";
    }
    存();
  } else {
    总长.textContent = "0:00";
    // 头一次来、没有存过状态：按钮也要有个开头的样子，不然它是模板里那个硬写的图标
    画循环钮();
  }

  window.__站名 = window.__站名 || document.title;

  /* 换页以后重新判断一次该不该收起。
     书页.js 换完 DOM 会发这个事件（见那边 收尾()）。
     为什么要等事件而不是轮询：换页那一刻 .台纸 还没进 DOM，
     当场判断会误判成「不在音乐台」，于是刚进 emo 也被收起来。 */
  document.addEventListener("书:换页完成", function () {
    按页面调整();
  });

  // 首屏也判断一次（直接打开 /文章/ 时没有换页事件）
    按页面调整();
})();

