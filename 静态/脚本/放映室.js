/* ============================================================
   视频推荐 · 梦夏放映室
   ------------------------------------------------------------
   · 银幕先放海报，按「开映」才插入播放器 —— B站 iframe 很重，不点不加载
   · 点海报：换电影票上的信息，并直接开映；地址栏改成 ?部=编号
   · 播放器全部用 createElement 拼，不拼 HTML 字符串，地址里有怪字符也不会注入
   ============================================================ */
(function () {
  "use strict";

  var 数据元素 = document.getElementById("放映清单数据");
  var 院 = document.querySelector(".院纸");
  if (!数据元素 || !院) return;

  var 清单 = JSON.parse(数据元素.textContent);
  if (!清单.length) return;

  var 画面 = document.getElementById("院画面");
  // 排片表上的每一张票根（原来是 .片卡 的拍立得墙，现在换成排片表）
  var 录像带们 = Array.prototype.slice.call(document.querySelectorAll(".场次"));

  /* ==== 看过的片：存浏览器里（和 emo 的「我的信箱」同一个做法，不用登录）
     为什么要记：票根上盖一枚「已映」章，一眼看得出哪些点开过、哪些还没看。
     这是排片表这类实物天然会有的信息 —— 换成网格卡片就没地方放它。 */
  var 看过键 = "梦夏看过的片";

  function 读看过() {
    try {
      var 表 = JSON.parse(localStorage.getItem(看过键) || "[]");
      return Array.isArray(表) ? 表.map(String) : [];
    } catch (错) { return []; }
  }

  function 记看过(编号) {
    try {
      var 表 = 读看过();
      var 键 = String(编号);
      if (表.indexOf(键) >= 0) return;
      表.push(键);
      if (表.length > 200) 表 = 表.slice(-200);   // 别让 localStorage 无限长
      localStorage.setItem(看过键, JSON.stringify(表));
      // 记完立刻把章盖上（只写存储不重画，界面上看不到）
      画看过();
    } catch (错) { /* 存不下就算了，不能影响开映 */ }
  }

  function 画看过() {
    var 表 = 读看过();
    录像带们.forEach(function (带) {
      带.classList.toggle("已映", 表.indexOf(String(带.dataset.编号)) >= 0);
    });
  }

  var 当前序 = 0;
  for (var 序 = 0; 序 < 清单.length; 序++) {
    if (String(清单[序].编号) === 院.dataset.当前) 当前序 = 序;
  }

  function 补零(数, 位) {
    var 字 = String(数);
    while (字.length < 位) 字 = "0" + 字;
    return 字;
  }

  // 海报（开映前的样子）
  function 挂海报(片) {
    画面.innerHTML = "";
    var 钮 = document.createElement("button");
    钮.type = "button";
    钮.className = "院海报" + (片.封面 ? "" : " 无封面");
    if (片.封面) 钮.style.backgroundImage = "url('" + 片.封面 + "')";
    var 字 = document.createElement("span");
    字.className = "院开映";
    var 圈 = document.createElement("i");
    圈.textContent = "▶";
    字.appendChild(圈);
    字.appendChild(document.createTextNode("开映"));
    钮.appendChild(字);
    钮.addEventListener("click", 开映);
    画面.appendChild(钮);
    院.dataset.状态 = "停";
  }

  /* ==== 高清：走本站代理的 1080P，不再用官方 iframe 的 480P ====
     背景：B 站官方嵌入播放器在不登录时只给 480P。但它的 playurl 接口带
     try_look=1 时会返回真实 1080P 轨道（已实测，1920×1080 能取到流）。
     本站后端 /视频/取流/<BV>/ 负责要地址，/视频/代理/ 负责同源转发。

     DASH 的麻烦：画面和声音是两个文件，<video> 只能吃一个。
     所以用 MSE 把两个 SourceBuffer（一个放画面、一个放声音）拼进同一个 <video>。
     取流失败（网络、B站改规则、视频下架）就回落到官方 iframe，不能让银幕白屏。 */
  var 取流前缀 = "/视频/取流/";

  /* 换一场：控制条上「‹ 上一场 / 下一场 ›」用。
     为什么单独一个函数：点击票根那条路带着撕票动画和出处更新，
     而这里只是「换下一部」，共用 填票 + 开映 就行，不走撕票。 */
  function 换一场(方向) {
    if (!清单.length) return;
    var 新序 = 当前序 + 方向;
    if (新序 < 0) 新序 = 清单.length - 1;
    if (新序 >= 清单.length) 新序 = 0;
    当前序 = 新序;
    填票(清单[当前序]);
    开映();
    记看过(清单[当前序].编号);
  }
  /* ==== 自制播放控制条 ====
     为什么不用原生 controls：浏览器那套黑灰控件和手帐纸完全不搭（用户两次反馈）。

     ===== 这一版的思路 =====
     不做什么「盖在画面上的一条黑条」，而是做成**贴在银幕下沿的一张纸工具条**：
       · 底边一条牛皮纸色的窄条，左边一截和纸胶带，像贴在票上的
       · 进度沿用 emo 页的那套语言 —— **虚线邮路 + 纸飞机**，飞过的地方变实
       · 按钮是纸上的小印章/小圆贴，不是发光图标

     ===== 功能（用户点名要的）=====
       上一场 / 放停（红色封蜡）/ 下一场
       倍速：0.5 0.75 1 1.25 1.5 2，做成一张「放映速度」小卡片弹出来
       音量：真的能拖的滑块（不是只能静音），带静音开关
       进度：点哪跳哪，可拖；时间在右边
       全屏
     键盘：空格放停，← → 前后 5 秒，↑ ↓ 音量
     鼠标停 2.5 秒淡出，动一下回来。 */
  function 装控制条(视频, 容器, 选项) {
    选项 = 选项 || {};
    /* 全局开关：所有挂在 document 上的监听都收在这一个对象后面，只挂一份。
       初始化必须放在函数最前面 —— 后面好几处都要用（收速卡、键盘、拖动）。
       这是踩过的坑：装控制条 每开映一次就跑一遍，直接挂 keydown 的话
       换 3 次片就有 3 个处理器，按一次空格被切换 3 次（放→停→放），
       表现就是「空格时灵时不灵」。 */
    var 键开关 = window.__放映室键控;
    if (!键开关) {
      键开关 = window.__放映室键控 = { 视频: null };
    }

    var 条 = document.createElement("div");
    条.className = "院控";
    条.innerHTML =
      '<span class="院控胶带" aria-hidden="true"></span>' +
      '<div class="院控行">' +
      '  <button class="院钮 上一" type="button" aria-label="上一场" title="上一场">‹</button>' +
      '  <button class="院钮 主" type="button" aria-label="播放" title="放 / 停（空格）">▶</button>' +
      '  <button class="院钮 下一" type="button" aria-label="下一场" title="下一场">›</button>' +
      '  <span class="院邮路" role="slider" tabindex="0" aria-label="播放进度">' +
      '    <span class="院路线"><i></i></span>' +
      '    <svg class="院纸机" viewBox="0 0 24 24" aria-hidden="true">' +
      '      <path d="M2 12 21 4l-5.2 16-4.3-6.1L2 12z" fill="currentColor"/>' +
      '    </svg>' +
      '  </span>' +
      '  <span class="院控时"><b>0:00</b><i>/</i><span>0:00</span></span>' +
      '  <span class="院音量">' +
      '    <button class="院钮 音" type="button" aria-label="静音" title="静音 / 开声">🔊</button>' +
      '    <span class="院音条" role="slider" tabindex="0" aria-label="音量" aria-valuemin="0" aria-valuemax="100" aria-valuenow="100">' +
      '      <span class="院音轨"><i></i></span>' +
      '      <span class="院音点"></span>' +
      '    </span>' +
      '  </span>' +
      '  <span class="院速盒">' +
      '    <button class="院钮 速" type="button" aria-label="播放速度" title="放映速度">1×</button>' +
      '    <span class="院速卡" hidden>' +
      '      <b>放映速度</b>' +
      '      <span class="院速们">' +
      '        <button type="button" data-速="0.5">0.5×</button>' +
      '        <button type="button" data-速="0.75">0.75×</button>' +
      '        <button type="button" data-速="1">1×</button>' +
      '        <button type="button" data-速="1.25">1.25×</button>' +
      '        <button type="button" data-速="1.5">1.5×</button>' +
      '        <button type="button" data-速="2">2×</button>' +
      '      </span>' +
      '    </span>' +
      '  </span>' +
      /* 画质：原来浮在画面右上角，用户要求挪到这条控制条里。
         显示「1080P · 直连」，点一下弹出一列可选档位。
         没装扩展的人根本不会看到这条（他们走的是官方 iframe），所以这里隐藏着等。 */
      '  <span class="院质盒" hidden>' +
      '    <button class="院钮 质" type="button" aria-label="画质" title="换画质">1080P · 直连</button>' +
      '    <span class="院质卡" hidden>' +
      '      <b>放映画质</b>' +
      '      <span class="院质们"></span>' +
      '    </span>' +
      '  </span>' +
      '  <button class="院钮 全屏" type="button" aria-label="全屏" title="全屏">⛶</button>' +
      '</div>';
    容器.appendChild(条);

    var 放钮 = 条.querySelector(".主");
    var 上钮 = 条.querySelector(".上一");
    var 下钮 = 条.querySelector(".下一");
    var 邮路 = 条.querySelector(".院邮路");
    var 路线 = 条.querySelector(".院路线");
    var 路实 = 条.querySelector(".院路线 i");
    var 纸机 = 条.querySelector(".院纸机");
    var 已放 = 条.querySelector(".院控时 b");
    var 总长 = 条.querySelector(".院控时 span");
    var 音钮 = 条.querySelector(".音");
    var 音条 = 条.querySelector(".院音条");
    var 音实 = 条.querySelector(".院音轨 i");
    var 音点 = 条.querySelector(".院音点");
    var 速钮 = 条.querySelector(".速");
    var 速卡 = 条.querySelector(".院速卡");
    var 速们 = Array.prototype.slice.call(条.querySelectorAll("[data-速]"));
    var 全钮 = 条.querySelector(".全屏");
    var 质盒 = 条.querySelector(".院质盒");
    var 质钮 = 条.querySelector(".质");
    var 质卡 = 条.querySelector(".院质卡");
    var 质们 = 条.querySelector(".院质们");

    /* 把画质钮交给外面（播高清 要拿它显示当前有几 P、点它换档）。
       这里只负责画和点，具体换档动作由 选项.换画质 传进来 ——
       因为换档要重新取流、重建 MSE，那是 播高清 那边的事。 */
    if (选项.画质钩子) 选项.画质钩子(质盒, 质钮, 质卡, 质们);

    function 秒转字(秒) {
      if (!isFinite(秒) || 秒 < 0) 秒 = 0;
      var 时 = Math.floor(秒 / 3600);
      var 分 = Math.floor(秒 % 3600 / 60);
      var 余 = Math.floor(秒 % 60);
      return (时 ? 时 + ":" + (分 < 10 ? "0" : "") : "") + 分 + ":" + (余 < 10 ? "0" : "") + 余;
    }

    function 刷新时间() {
      已放.textContent = 秒转字(视频.currentTime);
      总长.textContent = 秒转字(视频.duration);
      var 比 = 视频.duration ? (视频.currentTime / 视频.duration) : 0;
      var 百分 = Math.max(0, Math.min(1, 比)) * 100;
      路实.style.width = 百分 + "%";
      纸机.style.left = 百分 + "%";
      邮路.setAttribute("aria-valuenow", Math.round(百分));
    }

    function 刷新放停() {
      var 在放 = !视频.paused;
      放钮.textContent = 在放 ? "❚❚" : "▶";
      放钮.setAttribute("aria-label", 在放 ? "暂停" : "播放");
      条.classList.toggle("在放", 在放);
    }

    function 刷新音量() {
      var 比 = 视频.muted ? 0 : 视频.volume;
      var 百分 = Math.round(比 * 100);
      音实.style.width = 百分 + "%";
      音点.style.left = 百分 + "%";
      音条.setAttribute("aria-valuenow", 百分);
      音钮.textContent = 比 === 0 ? "🔇" : (比 < 0.5 ? "🔉" : "🔊");
    }

    function 放停() {
      if (视频.paused) 视频.play(); else 视频.pause();
    }

    放钮.addEventListener("click", function (事) { 事.stopPropagation(); 放停(); });
    视频.addEventListener("click", 放停);

    // 上一场 / 下一场：交给外面的换片逻辑（放映室.js 里已经有一份）
    上钮.addEventListener("click", function (事) { 事.stopPropagation(); 换一场(-1); });
    下钮.addEventListener("click", function (事) { 事.stopPropagation(); 换一场(1); });

    视频.addEventListener("play", 刷新放停);
    视频.addEventListener("pause", 刷新放停);
    视频.addEventListener("timeupdate", 刷新时间);
    视频.addEventListener("loadedmetadata", 刷新时间);
    视频.addEventListener("durationchange", 刷新时间);

    // ---- 进度：点哪跳哪，可拖（同样用 mouse + touch 双套）
    var 在拖 = false;
    function 拖到(事) {
      var 框 = 路线.getBoundingClientRect();
      var 横 = (事.touches && 事.touches[0]) ? 事.touches[0].clientX : 事.clientX;
      var 比 = Math.max(0, Math.min(1, (横 - 框.left) / 框.width));
      if (isFinite(视频.duration)) 视频.currentTime = 比 * 视频.duration;
      刷新时间();
    }
    邮路.addEventListener("mousedown", function (事) {
      事.preventDefault();
      事.stopPropagation();
      在拖 = true;
      拖到(事);
    });
    邮路.addEventListener("touchstart", function (事) {
      事.stopPropagation();
      在拖 = true;
      拖到(事);
    }, { passive: true });
    // 抬起时清掉拖动状态（真正的 mousemove 统一由上面那份 document 监听转发）
    键开关.清拖 = function () { 在拖 = false; 拖音 = false; };

    // ---- 音量：真的能拖
    /* 用 mouse + touch 双套事件，不用 pointer：
       实测 CDP 派发的 mouse 事件不会触发 pointerdown（有些环境里两者不通），
       而真机上手机又是 touch —— 两套都挂最稳。 */
    var 拖音 = false;
    function 音到(事) {
      var 框 = 音条.getBoundingClientRect();
      var 横 = (事.touches && 事.touches[0]) ? 事.touches[0].clientX : 事.clientX;
      var 比 = Math.max(0, Math.min(1, (横 - 框.left) / 框.width));
      视频.muted = 比 === 0;
      视频.volume = 比;
      刷新音量();
    }
    音条.addEventListener("mousedown", function (事) {
      事.preventDefault();
      事.stopPropagation();
      拖音 = true;
      音到(事);
    });
    音条.addEventListener("touchstart", function (事) {
      事.stopPropagation();
      拖音 = true;
      音到(事);
    }, { passive: true });

    音钮.addEventListener("click", function (事) {
      事.stopPropagation();
      视频.muted = !视频.muted;
      刷新音量();
    });

    // ---- 倍速：弹一张小卡片
    速钮.addEventListener("click", function (事) {
      事.stopPropagation();
      速卡.hidden = !速卡.hidden;
      条.classList.toggle("速开", !速卡.hidden);
    });
    速们.forEach(function (钮) {
      钮.addEventListener("click", function (事) {
        事.stopPropagation();
        var 速 = parseFloat(钮.dataset.速) || 1;
        视频.playbackRate = 速;
        速钮.textContent = (速 === 1 ? "1" : String(速)) + "×";
        速们.forEach(function (别) { 别.classList.toggle("当前", 别 === 钮); });
        速卡.hidden = true;
        条.classList.remove("速开");
      });
    });
    /* 点别处收掉速度卡：走同一个全局开关，只挂一份 */
    键开关.收速卡 = function () {
      速卡.hidden = true;
      条.classList.remove("速开");
    };
    if (!键开关.点了别处) {
      键开关.点了别处 = true;
      document.addEventListener("click", function () {
        var 关 = window.__放映室键控;
        if (关 && 关.收速卡) 关.收速卡();
      });
    }

    // ---- 全屏
    全钮.addEventListener("click", function (事) {
      事.stopPropagation();
      if (document.fullscreenElement) {
        document.exitFullscreen();
      } else if (容器.requestFullscreen) {
        容器.requestFullscreen();
      } else if (视频.webkitEnterFullscreen) {
        视频.webkitEnterFullscreen();
      }
    });
    视频.addEventListener("webkitbeginfullscreen", function () {
      容器.classList.add("院全屏");
    });

    /* ===== 把「当前这一场」的引用交给全局开关 =====
       （开关本身在函数开头建好；这里只更新指向，处理器不重复挂） */
    // 每次都把「当前这一场的引用」换掉，处理器本身不重复挂
    键开关.视频 = 视频;
    键开关.露 = 露出来;
    键开关.放停 = 放停;
    键开关.刷新音量 = 刷新音量;
    键开关.全屏 = function () { 全钮.click(); };
    键开关.拖进 = 拖到;
    键开关.拖音到 = 音到;
    键开关.取拖进 = function () { return 在拖; };
    键开关.取拖音 = function () { return 拖音; };

    if (!键开关.已挂) {
      键开关.已挂 = true;

      // ---- 键盘：只挂一份，永远操作「当前这一场」
      document.addEventListener("keydown", function (事) {
        var 片 = 键开关.视频;
        if (!片 || !document.body.contains(片)) return;
        var 标 = 事.target;
        if (标 && (/INPUT|TEXTAREA|SELECT/.test(标.tagName) || 标.isContentEditable)) return;

        if (事.code === "Space" || 事.key === " ") {
          事.preventDefault();
          事.stopPropagation();
          键开关.放停();
        } else if (事.key === "ArrowLeft") {
          事.preventDefault();
          片.currentTime = Math.max(0, 片.currentTime - 5);
        } else if (事.key === "ArrowRight") {
          事.preventDefault();
          片.currentTime = Math.min(片.duration || 0, 片.currentTime + 5);
        } else if (事.key === "ArrowUp") {
          事.preventDefault();
          片.volume = Math.min(1, 片.volume + 0.1);
          片.muted = false;
          键开关.刷新音量();
        } else if (事.key === "ArrowDown") {
          事.preventDefault();
          片.volume = Math.max(0, 片.volume - 0.1);
          键开关.刷新音量();
        } else if (事.key === "f" || 事.key === "F") {
          事.preventDefault();
          键开关.全屏();
        }
      });

      // ---- 拖动用的 document 级监听，也只挂一份
      document.addEventListener("mousemove", function (事) {
        if (键开关.取拖进 && 键开关.取拖进()) 键开关.拖进(事);
        if (键开关.取拖音 && 键开关.取拖音()) 键开关.拖音到(事);
      });
      document.addEventListener("touchmove", function (事) {
        if (键开关.取拖进 && 键开关.取拖进()) 键开关.拖进(事);
        if (键开关.取拖音 && 键开关.取拖音()) 键开关.拖音到(事);
      }, { passive: true });
      ["mouseup", "touchend", "touchcancel"].forEach(function (型) {
        document.addEventListener(型, function () {
          if (键开关.清拖) 键开关.清拖();
        });
      });
    }

    // ---- 鼠标停 2.5 秒淡出，动一下回来
    var 隐计时;
    function 露出来() {
      条.classList.remove("隐");
      容器.classList.remove("控隐");
      clearTimeout(隐计时);
      隐计时 = setTimeout(function () {
        // 速度卡开着、或者正在拖，就别淡出
        if (!视频.paused && !条.classList.contains("速开") && !在拖 && !拖音) {
          条.classList.add("隐");
          容器.classList.add("控隐");
        }
      }, 2500);
    }
    容器.addEventListener("mousemove", 露出来);
    容器.addEventListener("mouseleave", function () {
      if (!视频.paused && !条.classList.contains("速开")) {
        条.classList.add("隐");
        容器.classList.add("控隐");
      }
    });
    露出来();

    刷新放停();
    刷新时间();
    刷新音量();
  }

  /* 每次开映给一个「这一场」的序号。
     为什么要它：换片是「清空容器 + 重新装」。上一部片还在下载分片时
     用户点了下一场，旧的那串 Promise 里任何一步失败都会调 失败()，
     把**新装好的播放器**整个清掉换成 iframe（实测踩过：
     点下一场后掉回 480P）。
     除了认场号，还要**主动掐断旧的**（下面 收尾器）：留着它继续跑，
     它 append 到已经销毁的 SourceBuffer 上会报错，报错里带着
     「分片被切碎」这种误导人的话，排查时会一直往错的方向找。 */
  var 场号 = 0;
  var 旧场收尾 = null;

  /* 「这个浏览器装了梦夏手账扩展吗？」
     判据就一个：扩展的 打招呼.js 会在 document_start 给 <html> 打
     data-梦夏手账="1"。读属性不花钱，也不发请求。
     读不到（被 iframe 隔离 / 老版扩展 / 真没装）→ 一律按「没装」处理，
     走 B 站官方播放器，**不占本站带宽**。 */
  function 有扩展() {
    try {
      return document.documentElement.getAttribute("data-梦夏手账") === "1";
    } catch (错) {
      return false;
    }
  }

  /* ============================================================
     问扩展要播放地址（带着用户自己的 B 站账号）

     为什么地址不能全从本站后端拿：
        4K 是大会员专属，而且限制卡在 B 站 **playurl 接口**那一层 ——
        未登录时接口返回的轨道表里最高就只有 1080p，根本没有 4K 的地址。
        要拿 4K，必须用**用户自己的账号**去问一次接口。

     所以分工是这样：
        · 没装扩展 → 走 B 站官方 iframe（上一段的 有扩展 已经拦住了）
        · 装了扩展 → 问扩展要地址。扩展读它自己浏览器里 bilibili.com
          的 cookie，调一次 playurl，把地址交回来。
          **cookie 全程不出浏览器，本站服务器碰不到。**

     拿不到怎么办：扩展没给权限、没登录、接口报错 —— 一律退回
     本站后端那条 1080P 的路（它本来就有，不受影响）。
     ============================================================ */
  var 桥序号 = 0;
  var 桥等着 = {};

  // 扩展的 打招呼.js 会把答话转回来，这里统一收
  window.addEventListener("message", function (事) {
    if (事.source !== window) return;
    if (事.origin !== location.origin) return;
    var 包 = 事.data;
    if (!包 || 包.类型 !== "梦夏手账:答") return;
    var 等 = 桥等着[包.序号];
    if (!等) return;
    delete 桥等着[包.序号];
    if (包.错) 等.错(new Error(包.错));
    else 等.好(包.结果);
  });

  function 问扩展(要, 额外, 等多少) {
    return new Promise(function (好, 错) {
      if (!有扩展()) { 错(new Error("没有扩展")); return; }
      var 序 = ++桥序号;
      桥等着[序] = { 好: 好, 错: 错 };
      /* ===== 超时必须给够，这是踩过的坑 =====
         一开始写 3 秒，结果 4K 永远出不来。
         原因：扩展那边要做完这些才回话 ——
           ① 唤醒 service worker（浏览器闲置会回收它）
           ② 调 view 接口拿 cid
           ③ 调 playurl（带账号，4K 的轨道表比 1080P 大好几倍）
           ④ 对画面轨和声音轨各发 2 次 Range 请求解 sidx 算分片表
         光是 ④ 就要下好几 MB 的头（B 站的 sidx 在文件中段），
         3 秒根本不够，于是每次都超时 → 悄悄退回后端 1080P。
         用户看到的就是「明明是大会员，最高还是 1080P」。
         给到 20 秒，正常网络 3~6 秒就回来了。 */
      var 期限 = 等多少 || 20000;
      var 钟 = setTimeout(function () {
        if (桥等着[序]) {
          delete 桥等着[序];
          错(new Error("扩展没应答（等了 " + Math.round(期限 / 1000) + " 秒）"));
        }
      }, 期限);
      var 原好 = 桥等着[序].好;
      var 原错 = 桥等着[序].错;
      桥等着[序].好 = function (值) { clearTimeout(钟); 原好(值); };
      桥等着[序].错 = function (值) { clearTimeout(钟); 原错(值); };

      window.postMessage(
        Object.assign({ 类型: "梦夏手账:问", 序号: 序, 要: 要 }, 额外 || {}),
        location.origin
      );
    });
  }

  /* 把扩展给的地址包装成和后端一样的形状，后面 拼MSE 不用改。
   *
   * ===== 踩过的坑：分片表曾经在这里被丢掉 =====
   *   原来写的是 画面片: 包.画面片 || []，而调用方传的是
   *   换成扩展的包({}, 外) —— 第一个参数是个**空对象**，
   *   于是 包.画面片 永远是 undefined，分片表整个丢了。
   *   后果：拼MSE 拿到空的分片表，走「整段下载」那条退路，
   *   4K 一集 13 Mbps、几十 MB，要下十几秒才出头；
   *   而 拼MSE 里有 25 秒超时兜底，用户看到的就是
   *   「选 4K 等十几秒，然后自动跳回 B 站播放器」。
   *
   *   现在直接从 外（扩展返回的那个对象）里取分片表 —— 那才是它该来的地方。
   */
  function 换成扩展的包(外) {
    return {
      // 关键：址 直接用 B 站原址，拼MSE 会按 能直连=true 走 Range 请求
      画面: 外.画面直连,
      声音: 外.声音直连,
      画面直连: 外.画面直连,
      声音直连: 外.声音直连,
      // 分片表在扩展返回的对象上（它自己解 sidx 算的），别再从空包里取
      画面片: 外.画面片 || [],
      声音片: 外.声音片 || [],
      宽: 外.宽,
      高: 外.高,
      编码: 外.编码,
      清晰: 外.清晰,
      档们: 外.档们 || [],
      带账号: !!外.带账号,
    };
  }

  function 播高清(片, 容器) {
    // 先把上一场彻底停掉，再开始新的
    if (旧场收尾) { try { 旧场收尾(); } catch (错) { /* 已经停了 */ } 旧场收尾 = null; }

    /* ===== 先看有没有装扩展 =====
       用户明确要求：**没装插件的一律走 B 站官方播放器，不许来占本站带宽。**
       所以这里先判定，判不出来（或没装）就直接挂官方 iframe，
       连取流接口都不调 —— 服务器一个字节都不发。
       判定完全靠扩展打在 <html> 上的标记，不花额外请求。 */
    if (!有扩展()) {
      挂官方播放器(片, 容器);
      院.dataset.状态 = "映";
      return;
    }

    var 本场 = ++场号;
    var 作废 = false;
    var 还活着 = function () { return !作废 && 本场 === 场号; };

    /* 这一场所有的在途请求 + 定时器，收尾时要真的掐掉。
       只靠「还活着()」标志位不够：旧的下载还在往外发请求，
       那些请求回来时数据已经没用了，还会挤占带宽，
       更要紧的是 appendBuffer 打到已销毁的 SourceBuffer 上会报 error
       —— 那个 error 虽然是旧的、被过滤掉了，但它出现过一次
       就说明时序是乱的（实测换片偶发掉回 480P 就是这个）。
       所以：登记起来，换场时 abort 掉。 */
    var 在途 = [];
    var 定器 = [];

    function 记请求(控) { 在途.push(控); return 控; }
    function 记定时(号) { 定器.push(号); return 号; }

    var 播放器 = document.createElement("video");
    /* 关掉原生控件，换成站里自己的那一条 ——
       原生控件是浏览器的黑灰样式，和这套手帐纸完全不搭（用户反馈）。
       自制的放在画面底边上，像给片子配了一条「放映机操作条」。 */
    播放器.controls = false;
    播放器.autoplay = true;
    播放器.setAttribute("playsinline", "");
    if (片.封面) 播放器.poster = 片.封面;
    容器.appendChild(播放器);

    /* 这一场的画质状态。放在装控制条 之前，因为装的时候要把钩子递进去。
       换画质就是「用新档位重新取一次流、重建 MSE」，
       旧的播放进度顺手接上，看起来像原地切了一下。 */
    var 画质钮 = null;
    var 画质盒 = null;

    装控制条(播放器, 容器, {
      画质钩子: function (盒, 钮, 卡, 们) {
        画质钮 = 钮;
        画质盒 = 盒;      // 外面要拿它取消 hidden（见 如果画质标存在就更新它）

        function 画卡() {
          var 档们 = 钮.可选档 || [];
          if (!档们.length) { 卡.hidden = true; return; }
          们.innerHTML = "";
          档们.forEach(function (高) {
            var 项 = document.createElement("button");
            项.type = "button";
            项.setAttribute("data-高", 高);
            项.textContent = 高 + "P";
            if (高 === (钮.当前 || 0)) 项.classList.add("当前");
            们.appendChild(项);
          });
          卡.hidden = false;
        }

        钮.addEventListener("click", function (事) {
          事.stopPropagation();
          if (卡.hidden) { 画卡(); } else { 卡.hidden = true; }
        });

        /* 点某一档：记住选择，然后重新开这一场。
           为什么要重开而不是「切一下视频源」：
           MSE 里的 SourceBuffer 绑死了一条轨，换轨只能换掉整个 <video>，
           这是 MSE 的规矩，不是偷懒。 */
        们.addEventListener("click", function (事) {
          var 项 = 事.target.closest("[data-高]");
          if (!项) return;
          事.stopPropagation();
          var 高 = parseInt(项.getAttribute("data-高"), 10) || 0;
          卡.hidden = true;
          if (高 === (钮.当前 || 0)) return;

          片.要的画质 = 高;        // 记住，下一次开映也用它
          var 进度 = 视频.currentTime || 0;
          var 在放 = !视频.paused;
          开映();                  // 重新来一遍（会重新取流、重建 MSE）
          // 接上原来的进度，别让人从头看
          if (进度 > 0) {
            var 等到 = function () {
              if (视频.readyState >= 1) {
                视频.removeEventListener("loadedmetadata", 等到);
                try { 视频.currentTime = 进度; } catch (错) { /* 太靠前，忽略 */ }
                if (在放) { var p = 视频.play(); if (p && p.catch) p.catch(function () {}); }
              }
            };
            视频.addEventListener("loadedmetadata", 等到);
          }
        });

        // 点别处把卡收起来
        document.addEventListener("click", function () {
          if (!卡.hidden) 卡.hidden = true;
        });
      }
    });

    /* 这一场的收尾：把「下一场」要用到的资源收干净。 */
    旧场收尾 = function () {
      作废 = true;
      // 1) 掐掉所有没回来的请求
      在途.forEach(function (控) { try { 控.abort(); } catch (错) { /* 已完成 */ } });
      在途.length = 0;
      // 2) 清掉定时器（超时兜底那个不该在下一场里还响）
      定器.forEach(function (号) { clearTimeout(号); });
      定器.length = 0;
      // 3) 让 video 把 MSE 资源交回浏览器
      try {
        播放器.pause();
        播放器.removeAttribute("src");
        播放器.load();
      } catch (错) { /* 已经没了 */ }
    };

    /* 失败时怎么办：不再走本站代理。
       用户要求「没装插件的一律走 B 站，不要来占我的带宽」，
       代理那条路已经整个去掉了（开映时筛过，没扩展连取流都不调）。
       这里直连不成，就退回 B 站官方 iframe —— 流量全归 B 站。 */
    var 失败 = function (为什么) {
      if (!还活着()) return;              // 已经换到下一场了，别去动新画面
      // 双保险：这一场的 video 已经被移出文档或换掉了，
      // 说明是旧那一场的残留回调，不能拿它去改新画面。
      if (播放器 !== 容器.querySelector("video")) return;
      if (!document.body.contains(播放器)) return;
      if (window.console) console.warn("高清取流失败：", 为什么);
      容器.innerHTML = "";
      挂官方播放器(片, 容器);
    };

    function 取流(想要清) {
      var 取控 = new AbortController();
      记请求(取控);
      var 址 = 取流前缀 + encodeURIComponent(片.B站号) + "/" +
               (想要清 ? "?清=" + encodeURIComponent(想要清) : "");
      return fetch(址, { credentials: "same-origin", signal: 取控.signal })
        .then(function (回) {
          if (!回.ok) throw new Error("取流接口 " + 回.status);
          return 回.json();
        });
    }

    /* ===== 先问扩展（能拿 4K），拿不到再问本站后端（1080P）=====
       扩展那条路的好处：用用户自己的 B 站账号，能出 4K，
       而且分片表也是扩展自己算的 —— 本站服务器一个字节都不用动。
       扩展没给权限 / 没登录 / 接口抽风 → 静静退回后端，用户无感。 */
    要地址(片.要的画质)
      .then(function (包) {
        if (!还活着()) return;              // 已经换场，这条结果不要了
        if (!包.画面) throw new Error(包.错 || "没有画面轨道");

        /* 走到这里说明装了扩展（函数开头就筛过了），直接拉 B 站原址。
           数据完全走用户自己的网络 —— 本站服务器一个字节都不中转。 */
        如果画质标存在就更新它(包);
        return 拼MSE(播放器, 包, true);
      })
      .catch(function (错) {
        if (错 && 错.name === "AbortError") return;   // 主动取消，不算失败
        失败(错 && 错.message);
      });

    function 如果画质标存在就更新它(包) {
      if (!画质钮) return;
      画质钮.textContent = (包.清晰 || "高清") + " · 直连";
      画质钮.title = 包.带账号
        ? "点一下可以换画质（用的是你自己的 B 站账号）"
        : "点一下可以换画质（现在用的是你自己的网络直连 B 站）";
      画质钮.classList.add("直连");
      画质钮.可选档 = 包.档们 || [];
      画质钮.当前 = 包.高 || 0;
      // 盒子本身是 hidden 的（模板里先藏着，等真拿到流再露出来）——
      // 只改按钮不改盒子的话，按钮永远是隐形的，用户看不到画质。
      if (画质盒) 画质盒.hidden = false;
    }

    /* 取地址：扩展优先，后端兜底。
       两步都失败才真的算失败（那就回落官方 iframe）。 */
    function 要地址(想要清) {
      // ① 扩展（能 4K）
      var 靠扩展 = 问扩展("取地址", { bv: 片.B站号, 高: 想要清 || 0 })
        .then(function (外) {
          if (!外 || !外.画面直连) throw new Error(外 && 外.错 ? 外.错 : "扩展没给地址");
          return 换成扩展的包(外);
        });

      return 靠扩展.catch(function (扩展错) {
        // ② 后端（1080P 封顶，但一定能给）
        if (window.console) console.info("扩展取地址不行，退回本站后端：", 扩展错 && 扩展错.message);
        return 取流(想要清).then(function (包) {
          if (!包.画面) throw new Error(包.错 || "没有画面轨道");
          return 包;
        });
      });
    }

    function 取流(想要清) {
      var 取控 = new AbortController();
      记请求(取控);
      var 址 = 取流前缀 + encodeURIComponent(片.B站号) + "/" +
               (想要清 ? "?清=" + encodeURIComponent(想要清) : "");
      return fetch(址, { credentials: "same-origin", signal: 取控.signal })
        .then(function (回) {
          if (!回.ok) throw new Error("取流接口 " + 回.status);
          return 回.json();
        });
    }

    /* 挑一个浏览器能用的 MSE 型（MIME + codecs 串）。
   *
   * 为什么要试一串而不是写死一个：
   *   codec 串里的「等级（Level）」跟分辨率和码率挂钩。
   *   4K 的 H.264 通常是 L5.1/L5.2（avc1.640033 / avc1.640034），
   *   按 1080P 的 L4.0（avc1.640028）写，MSE 会判定不匹配而拒绝。
   *   HEVC 和 AV1 同理，等级写低了也加不进去。
   *
   *   所以这里按「编码 + 分辨率」给出一串候选，从最合适的往下试，
   *   第一个 isTypeSupported 通过的就用它。
   *   全都不支持时返回最后一个（让 addSourceBuffer 报出真实错误，
   *   比在这里瞎猜好排查）。 */
  function 挑画面型(MSE, 编, 高) {
    var 支持 = function (型) {
      return !MSE.isTypeSupported || MSE.isTypeSupported(型);
    };

    /* B 站没有 2K（1440P）。
       它的档位就是：360P / 480P / 720P / 1080P / 1080P60 / 4K(2160P)，
       1080P 和 4K 中间是空的。所以这里只分「4K」和「4K 以下」两档，
       别写 1440 那种不存在的分界（之前写了，是凭空的）。

       实测这台机器（Windows Edge，没装 HEVC 扩展）：
         avc1.640028/32/33/34  全支持 ✓
         hev1.*               全不支持 ✗
         av01.*               全支持 ✓
       所以 H.264 一定能解，4K 也有 avc1.640034 兜着。 */
    var 候选 = [];
    if (编 === "hev1") {
      // HEVC：4K 用 L153
      候选 = 高 >= 2160
        ? ['video/mp4; codecs="hev1.2.6.L153.90"',
           'video/mp4; codecs="hev1.1.6.L153.90"',
           'video/mp4; codecs="hvc1.2.4.L153.90"']
        : ['video/mp4; codecs="hev1.1.6.L120.90"',
           'video/mp4; codecs="hev1.1.6.L93.90"'];
    } else if (编 === "av01") {
      // AV1：4K 是 Main@L5.1
      候选 = 高 >= 2160
        ? ['video/mp4; codecs="av01.0.13M.08"',
           'video/mp4; codecs="av01.0.12M.08"',
           'video/mp4; codecs="av01.0.09M.08"']
        : ['video/mp4; codecs="av01.0.08M.08"',
           'video/mp4; codecs="av01.0.09M.08"'];
    } else {
      // H.264：4K 是 L5.1/L5.2（640033/640034），1080P 是 L4.0/L4.2
      候选 = 高 >= 2160
        ? ['video/mp4; codecs="avc1.640034"',
           'video/mp4; codecs="avc1.640033"',
           'video/mp4; codecs="avc1.640032"']
        : ['video/mp4; codecs="avc1.640028"',
           'video/mp4; codecs="avc1.640032"',
           'video/mp4; codecs="avc1.42E01E"'];
    }

    for (var i = 0; i < 候选.length; i++) {
      if (支持(候选[i])) return 候选[i];
    }
    return 候选[候选.length - 1];
  }

  /* 用 MSE 把画面轨和声音轨拼进同一个 <video>。
       ===== 核心难点：MSE 只能吃「完整分片」=====
       B 站高清是分片 MP4（ftyp + moov + sidx + [moof+mdat]×N）。
       appendBuffer 必须一次吃下一条完整的 moof+mdat；
       按固定字节数硬切会把分片切散，浏览器直接报
       "Failed to execute 'appendBuffer'"（实测踩过）。
       所以后端把 sidx 里的分片表算好一起给过来，这里照着表一片片取。
       这样既不用整段下载（48MB 要等很久），也不会切碎。

       ===== 直连 vs 中转 =====
       能直连（浏览器装了「梦夏手账」扩展）时，分片直接从 B 站拉，
       本站服务器零流量；否则走 /视频/代理/ 中转。
       切地址只需要换 务.址，取法完全一样。 */
    function 拼MSE(视频, 包, 能直连) {
      if (!window.MediaSource && !window.ManagedMediaSource) {
        throw new Error("浏览器不支持 MediaSource");
      }
      var MSE = window.MediaSource || window.ManagedMediaSource;
      var 源 = new MSE();
      视频.src = URL.createObjectURL(源);

      /* 挑地址：能直连就用 B 站原始地址，否则用本站代理。
         直连时范围参数和代理一样（?起=&止=）：B 站的 CDN 认这两个参数吗？
         不认 —— 所以直连时改用标准的 Range 头，这才是 B 站要的写法。 */
      var 画面址 = 能直连 ? 包.画面直连 : 包.画面;
      var 声音址 = 能直连 ? 包.声音直连 : 包.声音;

      /* 这片大不大？决定了首片预取几个。
         4K（2160）单分片约 3MB，跟 1080P 的 734KB 差了四倍，
         一上来就并行抓 3 片会把带宽堵死，观感是「等半天」。
         判据用高度：>=2160 就算高清。注意 B 站没有 2K(1440)，
         1080P 之后直接是 4K，所以这个分界不会错。 */
      var 是否高清 = (包.高 || 0) >= 2160;

      return new Promise(function (好, 坏) {
        var 出过错 = false;
        var 能播了 = false;
        var 最后一次错 = null;    // 诊断用：最后一条错是什么

        function 报错(错) {
          if (出过错 || !还活着()) return;   // 旧那一场的残留报错，直接丢掉
          出过错 = true;
          /* ===== 必须留痕，否则这种错会被静默吞掉 =====
             这里的 Promise 早就被 canplay 的 好() 兑现了，
             所以 坏(错) 是空操作，播高清 里那个 .catch 永远不会跑 ——
             也就是说：追加一旦失败，流水线当场死掉，
             但**控制台一个字都没有**，用户只看到「卡在某一秒」。

             实测踩过：画面追加到第 144 片时失败，
             缓冲停在 710 秒，之后再也不补片，日志空白，
             排查时完全无从下手。所以这里一定要打出来。 */
          if (window.console) console.warn("MSE 出错了：", 错 && 错.message, 错);
          最后一次错 = 错 && 错.message;
          坏(错);
        }

        视频.addEventListener("canplay", function () {
          if (!能播了 && !出过错) { 能播了 = true; 好(); }
        });

        源.addEventListener("sourceopen", function () {
          var 任务 = [];
          if (画面址) 任务.push({ 名: "画面", 址: 画面址, 片: 包.画面片 || [] });
          if (声音址) 任务.push({ 名: "声音", 址: 声音址, 片: 包.声音片 || [] });
          if (!任务.length) return 报错(new Error("没有轨道"));

          var 全部完 = 0;

          /* 换场时把上一场的轨道登记清掉，否则诊断出口里会混着旧轨。
             注意：只能在 sourceopen 里清，不能放在 拼MSE 开头 ——
             那时新轨还没建出来，清了就空了。 */
          window.__放映室各轨 = [];

          /* 跳转时要清缓冲，得先能拿到每条轨的 SourceBuffer。
             在任务循环外面建一个登记表，循环里往这里放。 */
          var 缓冲表 = {};

          任务.forEach(function (务) {
            /* 画面用什么 codec，取决于后端/扩展选的是哪条轨（编码字段）。
               B 站同一分辨率有 H.265 / H.264 / AV1 三种，很多浏览器
               MSE 不支持 H.265，写错 codec 串会在 appendBuffer 时直接报错。

               ===== 4K 为什么要把 codec 串写全 =====
               4K 常见的是 HEVC / AV1，而且码率等级比 1080P 高得多。
               codec 串里的等级写低了（还按 1080P 的 L120 写），
               MSE 会直接拒绝 addSourceBuffer，或者 append 时报错。
               所以按分辨率挑一组常见的等级组合，再用 isTypeSupported
               逐个试 —— 试不通就换下一个，最后还有兜底。 */
            var 型;
            if (务.名 === "画面") {
              var 编 = 包.编码 || "avc1";
              var 高 = 包.高 || 0;
              型 = 挑画面型(MSE, 编, 高);
            } else {
              型 = 'audio/mp4; codecs="mp4a.40.2"';
            }
            if (MSE.isTypeSupported && !MSE.isTypeSupported(型)) {
              // 兜底：换一个更常见的写法再试
              if (务.名 === "画面") {
                型 = MSE.isTypeSupported('video/mp4; codecs="avc1.42E01E"')
                  ? 'video/mp4; codecs="avc1.42E01E"'
                  : 'video/mp4; codecs="avc1.640028"';
              } else {
                型 = 'audio/mp4; codecs="mp4a.40.2"';
              }
            }
            var 缓冲;
            try {
              缓冲 = 源.addSourceBuffer(型);
            } catch (错) {
              return 报错(new Error(务.名 + " 加不进 MSE：" + 错.message));
            }
            缓冲表[务.名] = 缓冲;   // 登记：跳转清缓冲时要用

            /* ===== 配额满了怎么办（这是「卡在某一秒」的真凶）=====
               实测报错：
                 QuotaExceededError: The SourceBuffer is full,
                 and cannot free space to append additional buffers.

               原因是原来的流水线**没有上限**：从第 0 片一路往后抓，
               把整集 174 片（1080P 约 710 秒、约 140MB）全塞进 SourceBuffer。
               Chromium 给单个 SourceBuffer 的配额大概就是 150MB 量级，
               塞到第 144 片时爆掉 → 出过错 置 true → 整条流水线永久停摆
               → 播到缓冲尾巴就卡住，而且日志一片空白（错被 Promise 吞了）。

               对策有两层：
                 ① 窗口（见 补满 里的 窗口秒数）：只往前预取一小段，
                    不再贪心地抓完整集。
                 ② 回收（下面的 清旧货）：把播过去的删掉，把配额让出来。
               两层都做完，缓冲长度就稳定在一个滑动的窗口里，
               既够播，又永远不会碰到配额上限。 */

            /* 把播放点之前的数据删掉，给后面的分片腾配额。
               只删「已经播过去 30 秒以上」的部分，
               留一点余量，免得用户往回拖一点点就没数据了。 */
            function 清旧货() {
              if (!还活着()) return;
              var 到 = 视频.currentTime - 30;
              if (到 <= 1) return;
              try {
                if (缓冲.updating) return;
                if (!缓冲.buffered.length) return;
                if (缓冲.buffered.start(0) >= 到 - 1) return;   // 已经清过了
                缓冲.remove(0, 到);
              } catch (错) { /* 删不了就下一轮再说 */ }
            }

            /* 专门给 QuotaExceededError 用：尽力腾出空间，然后告诉调用方删没删到。
               和 清旧货 的区别：这里删得更狠（播过 5 秒以上就删），
               因为配额已经爆了，顾不上回头拖的体验了 —— 先让画面能继续。 */
            function 腾地方() {
              return new Promise(function (好) {
                var 到 = 视频.currentTime - 5;
                if (到 <= 1) { 好(false); return; }
                try {
                  if (!缓冲.buffered.length) { 好(false); return; }
                  if (缓冲.buffered.start(0) >= 到 - 1) { 好(false); return; }
                  if (缓冲.updating) { 好(false); return; }
                } catch (错) { 好(false); return; }

                function 完() {
                  缓冲.removeEventListener("updateend", 完);
                  好(true);
                }
                缓冲.addEventListener("updateend", 完);
                try {
                  缓冲.remove(0, 到);
                } catch (错) {
                  缓冲.removeEventListener("updateend", 完);
                  好(false);
                }
              });
            }

            /** 追加一段，等 updateend */
            function 塞(数据, 第几次) {
              var 次 = 第几次 || 0;
              return new Promise(function (塞好, 塞坏) {
                function 成() {
                  缓冲.removeEventListener("updateend", 成);
                  缓冲.removeEventListener("error", 败);
                  塞好();
                }
                function 败() {
                  缓冲.removeEventListener("updateend", 成);
                  缓冲.removeEventListener("error", 败);
                  塞坏(new Error(务.名 + " 追加失败（分片被切碎？）"));
                }
                缓冲.addEventListener("updateend", 成);
                缓冲.addEventListener("error", 败);
                try {
                  缓冲.appendBuffer(数据);
                } catch (错) {
                  缓冲.removeEventListener("updateend", 成);
                  缓冲.removeEventListener("error", 败);
                  /* 配额爆了：这**不是**致命错，绝不能整场判死。
                     删旧数据腾地方，然后重试同一片。 */
                  if (错 && 错.name === "QuotaExceededError" && 次 < 4) {
                    if (window.console) {
                      console.info(务.名 + " 配额满了，清旧数据后重试第 " + (次 + 1) + " 次");
                    }
                    腾地方().then(function (删到了) {
                      // 没地方可删 → 说明是塞得太快，等一拍再试
                      if (!删到了) {
                        return new Promise(function (等) { 记定时(setTimeout(等, 600)); });
                      }
                    }).then(function () {
                      return 塞(数据, 次 + 1);
                    }).then(塞好, 塞坏);
                  } else {
                    塞坏(错);
                  }
                }
              });
            }

            var 表 = 务.片;
            if (!表.length) {
              // 后端没给分片表：退回整段下载（片子短也能用）
              fetch(务.址, { credentials: "same-origin" })
                .then(function (回) { return 回.arrayBuffer(); })
                .then(function (全都) { return 塞(全都); })
                .then(function () {
                  全部完 += 1;
                  if (全部完 === 任务.length && !出过错) {
                    try { if (源.readyState === "open") 源.endOfStream(); } catch (错) { /* 已结束 */ }
                  }
                })
                .catch(报错);
              return;
            }

            /* 一片一片按顺序取，但**提前预取**：
               线上实测每片 1~2.8 秒，纯串行的话缓冲永远追不上播放，
               播到中间就卡。所以保持在途请求数 = 预取数，
               下完一片立刻补一片，让网络一直满着。
               注意：appendBuffer 必须按顺序追加，所以「下载」可以并行，
               「塞进缓冲」还是要排队。

               ===== 4K 为什么要少预取 =====
               1080P 单片平均 734 KB，预取 3 片 ≈ 2 MB，很快。
               4K 是 13 Mbps（约 1080P 的 4 倍），单片约 3 MB，
               预取 3 片一口要 9 MB —— 在家庭宽带上光是等这三片
               就要十几二十秒，用户看到的就是「选 4K 等半天」。
               所以首片只抓 1 个（先把第一个画面糊上屏），
               播起来以后再放开到 3 个。
               这不是玄学：MSE 只要攒够一小段就能 canplay，
               剩下的边播边补，观感比「攒一大坨再开」好得多。 */
            /* ===== 分片流水线 =====
               三个「应该做但原来没做」的事，都在这一块：

               ① 取完一片立刻补一片，并且在途数始终顶到目标并行度。
                  原来只有 canplay 里补一次（还 once），
                  递归链一断（abort / 一次异常）就再没人补，播到中间必卡。

               ② 缓冲快见底的时候主动加并发、往前补。
                  原来全文没有任何 waiting / buffered 监听，
                  播放器卡住了脚本根本不知道 —— 只能等用户手动拖。

               ③ 单个分片失败要重试，不能一次抖动就整场判死。
                  原来 catch 里直接 报错()，出过错 一置 true，
                  取一片() 开头就 return，整条流水线永久停摆。 */
            var 序 = 0;               // 下一个要取的片号
            var 在飞 = 0;             // 在途请求数（注意别和外层的 在途 数组重名）
            var 预取数 = 3;           // 常态并行数
            var 紧急数 = 5;           // 缓冲告急时的并行数
            var 首片数 = 是否高清 ? 1 : 2;   // 刚开局先抓几片
            var 已开播 = false;
            var 塞队 = Promise.resolve();   // 追加要串行
            var 已收尾 = false;       // endOfStream 只调一次

            /* 别一下打开太多连接：B 站 CDN 对同一 IP 的并发有限制，
               开太猛反而每个都变慢。紧急档也只到 5。 */
            var 当前并行 = function () { return 已开播 ? 预取数 : 首片数; };

            视频.addEventListener("canplay", function () { 已开播 = true; 补满(); }, { once: true });

            /* ===== 诊断出口 =====
               分片流水线全在闭包里，出问题时从外面一点都看不见 ——
               排查「卡在某一秒」时只能靠猜，浪费过大量时间。
               所以把每一轨的实时状态挂到 window.__放映室诊断 上，
               只读，不影响任何逻辑。线上出问题时在控制台敲
               __放映室诊断() 就能看到谁停了、卡在哪一片。

               曾经的真实故障就是靠它定位的：
               声音轨 序 停在 100、在飞 停在 2、到手池 里塞着一片，
               → 说明有一片的 Promise 既不成功也不失败，把并行名额占死了。 */
            if (!window.__放映室诊断) {
              window.__放映室诊断 = function () {
                var 出 = [];
                (window.__放映室各轨 || []).forEach(function (轨, 序) {
                  var 段 = [];
                  try {
                    for (var i = 0; i < 轨.缓冲.buffered.length; i++) {
                      段.push(+轨.缓冲.buffered.start(i).toFixed(1) + "-" +
                              +轨.缓冲.buffered.end(i).toFixed(1));
                    }
                  } catch (错) { /* 已销毁 */ }
                  出.push({
                    轨: 轨.名,
                    已取到: 轨.序,
                    总片数: 轨.表长,
                    在飞: 轨.在飞,
                    下一个要塞: 轨.下一个塞,
                    池里等着: Object.keys(轨.到手池).map(Number).sort(function (a, b) { return a - b; }),
                    已追加: 轨.已追加,
                    缓冲: 段,
                    // 下面这组是「为什么不再补片」的关键判据
                    出过错: 轨.取错了吗,
                    还活着: 轨.这场还在吗,
                    已开播: 轨.开播了吗,
                    目标并行: 轨.目标并行,
                    心跳还在: 轨.心跳还在吗,
                    心跳次数: 轨.心跳次数,
                    最后错误: 轨.最后错误,
                  });
                });
                return 出;
              };
            }
            window.__放映室各轨 = window.__放映室各轨 || [];

            /* 已缓冲到播放点的秒数：用来判断「快没了」。
               找不到覆盖 currentTime 的区间时返回 0，当作告急。

               ===== 这个函数一度被误删过（v40 事故）=====
               删掉定义但留着调用 → 每次 timeupdate 都抛
               ReferenceError: 前方缓冲秒数 is not defined，
               于是整个缓冲监测静默失效，表现是「还是卡」。
               改这里的时候务必确认定义和调用成对存在。 */
            function 前方缓冲秒数() {
              try {
                var 段们 = 视频.buffered;
                for (var i = 0; i < 段们.length; i++) {
                  if (段们.start(i) <= 视频.currentTime + 0.25 && 段们.end(i) > 视频.currentTime) {
                    return 段们.end(i) - 视频.currentTime;
                  }
                }
              } catch (错) { /* 还没 buffered，忽略 */ }
              return 0;
            }

            // （清缓冲 / 跳转对齐 已移除 —— fMP4 少了 init 段会废掉整条轨，
            //   跳转改由外层的 播高清 重建播放器来处理。）

            /* ===== 滑动窗口：只预取播放点前方一小段 =====
               为什么必须有它：原来 补满 是无上限的 —— 从第 0 片一路抓到末片，
               整集塞进 SourceBuffer，结果触发 QuotaExceededError 把流水线炸死
               （见上面 塞 里的长注释）。

               现在改成：只保证「播放点前方 窗口秒数 以内」的分片到齐，
               超出窗口的先不取。播放推进 → timeupdate → 窗口自然往后滑。
               这样缓冲始终是稳定的一段，永远不会顶到配额。
               中后段的缓冲秒数在 40 秒左右，对 1080P 是 8MB 上下，很安全。 */
            var 窗口秒数 = 是否高清 ? 25 : 30;

            /* 播放点已经缓冲到哪一秒了（缓冲区间的末尾）。
               用来判断「窗口的下一个分片是不是已经在缓冲里了」。 */
            function 已缓冲到() {
              try {
                if (!视频.buffered.length) return 0;
                return 视频.buffered.end(视频.buffered.length - 1);
              } catch (错) { return 0; }
            }

            /* 这一片还在窗口里吗？已经缓冲够了就不必再取。 */
            function 该取吗() {
              if (序 >= 表.length) return false;
              // 还没开播时一定要取（否则永远没有第一个画面）
              if (!已开播) return true;
              return 已缓冲到() < 视频.currentTime + 窗口秒数;
            }

            /* 补齐在途请求，让「在飞」顶到目标并行度。
               这是唯一的补片入口 —— 取完一片、开播、卡顿，都走这里，不会断链。 */
            function 补满() {
              if (出过错 || !还活着()) return;
              维持并行(当前并行());
            }

            function 维持并行(目标) {
              if (出过错 || !还活着()) return;
              while (在飞 < 目标 && 该取吗()) 取一片();
              收尾检查();
            }

            function 收尾检查() {
              if (已收尾 || 出过错 || !还活着()) return;
              if (在飞 === 0 && 序 >= 表.length) {
                全部完 += 1;
                已收尾 = true;
                if (全部完 === 任务.length) {
                  // 全部下完才允许 endOfStream
                  塞队.then(function () {
                    try { if (源.readyState === "open") 源.endOfStream(); } catch (错) { /* 已结束 */ }
                  });
                }
              }
            }
            /* ===== 为什么要有「到手池」 =====
               踩过的大坑（用户反馈「永远卡在某一秒」）：
                 原来的写法是「谁先下载完，谁就先进 塞队 排队」。
                 三片并发下载时，如果第 2 片比第 1 片先回来，
                 塞进缓冲的顺序就是 2、1、3 —— 于是 buffered 变成
                 0-20、25-65、70-80… 一堆**带空洞的碎片**。
                 有空洞的数据 MSE 不会自动补，播放到洞前面就停住，
                 表现就是「缓冲涨到某个数就再也不动」。

               对策：下载可以乱序完成，但**必须严格按分片序号追加**。
                 每片下完先放进「到手池」，然后从头检查：
                 下一个该塞的序号到了就塞，没到就等着。
                 这样追加顺序永远和分片顺序一致，缓冲是连续的一整段。 */
            var 到手池 = {};        // 序号 -> 已下载的数据（等前面的到齐）
            var 已追加 = 0;         // 已经真的塞进 SourceBuffer 的片数（诊断用）
            var 心跳停了 = false;   // 心跳定时器被清掉了没有（诊断用）
            var 心跳次数 = 0;       // 心跳跑了几轮（诊断用）
            /* ===== 这里踩过一个很贵的坑，务必看明白 =====
               分片表 表[0] 就是 **init 段**（ftyp + moov，本例 0-3085 字节），
               表[1] 起才是真正的媒体分片（moof + mdat）。
               也就是说「按序号从 0 开始塞」才是对的。

               曾经写成 下一个塞 = 1（心里以为 0 是占位、已经处理过了），
               后果是 init 段被永远留在 到手池[0] 里没人塞，
               而 moof+mdat 一片片直接进 SourceBuffer ——
               MSE 少了 moov 不知道轨道参数，appendBuffer 立刻报错，
               页面收到的就是「画面 追加失败（分片被切碎？）」
               然后整个回落 B 站官方 iframe。

               结论：init 段没有特殊待遇，它就是第 0 片，必须第一个塞。 */
            var 下一个塞 = 0;       // 下一个该塞进缓冲的分片序号（0 = init 段）

            function 试着塞() {
              if (!还活着()) return;
              while (到手池[下一个塞] !== undefined) {
                var 块 = 到手池[下一个塞];
                delete 到手池[下一个塞];
                下一个塞 += 1;
                (function (数据) {
                  塞队 = 塞队.then(function () {
                    if (!还活着()) return;
                    return 塞(数据).then(function () { 已追加 += 1; });
                  }).catch(报错);
                })(块);
              }
            }

            /* 把这一轨的状态登记进诊断出口（见上面的 window.__放映室诊断）。
               内部的 序 / 在飞 / 到手池 是普通变量，外部读不到，
               所以用 getter 包一层，每次调用都读最新值。 */
            (function () {
              var 轨 = { 名: 务.名, 缓冲: 缓冲, 表长: 表.length };
              Object.defineProperty(轨, "序", { get: function () { return 序; } });
              Object.defineProperty(轨, "在飞", { get: function () { return 在飞; } });
              Object.defineProperty(轨, "下一个塞", { get: function () { return 下一个塞; } });
              Object.defineProperty(轨, "到手池", { get: function () { return 到手池; } });
              Object.defineProperty(轨, "已追加", { get: function () { return 已追加; } });
              Object.defineProperty(轨, "取错了吗", { get: function () { return 出过错; } });
              Object.defineProperty(轨, "这场还在吗", { get: function () { return 还活着(); } });
              Object.defineProperty(轨, "开播了吗", { get: function () { return 已开播; } });
              Object.defineProperty(轨, "目标并行", {
                get: function () { return 当前并行(); },
              });
              Object.defineProperty(轨, "心跳还在吗", {
                get: function () { return !心跳停了; },
              });
              Object.defineProperty(轨, "心跳次数", {
                get: function () { return 心跳次数; },
              });
              Object.defineProperty(轨, "最后错误", {
                get: function () { return 最后一次错; },
              });
              window.__放映室各轨.push(轨);
            })();

            function 取一片() {
              if (出过错 || !还活着() || 序 >= 表.length) { 收尾检查(); return; }
              var 段 = 表[序];
              var 我 = 序;
              序 += 1;
              在飞 += 1;

              /* 范围走查询参数，不走 Range 头 ——
                 线上前面有 nginx，Range 头会被吃掉，导致每个分片请求
                 都拖回整个文件（实测：19.8MB / 46 秒）。
                 用 ?起=&止= 把范围写进 URL，中间层没法忽略它。 */
              取带重试(段, 我).then(function (块) {
                在飞 -= 1;
                if (!还活着()) return;            // 换场了，别再往旧缓冲里写
                /* 先放进池子，再按序号顺序塞 —— 不能「谁先到谁先塞」 */
                到手池[我] = 块;
                试着塞();
                补满();   // 取完立刻补，链子不断
              }).catch(function (错) {
                在飞 -= 1;
                if (错 && 错.name === "AbortError") return;   // 主动取消
                报错(错);
              });
            }

            /* 缓冲告急就往回调：卡顿的唯一自救手段。
               waiting / stalled / timeupdate 都可能是「要没货了」的信号，
               统一在这里判一次 —— 比只靠 canplay 一次性补稳得多。 */
            function 看看要不要加速() {
              if (出过错 || !还活着() || !已开播) return;
              var 余 = 前方缓冲秒数();
              // 剩不到 6 秒，或者根本没覆盖播放点：拉到紧急并行度补
              if (余 < 6) {
                维持并行(紧急数);
              } else if (余 > 20) {
                // 缓冲很足，收回常态，别一直占着 5 个连接
                维持并行(预取数);
              }
            }

            /* ===== 心跳保底（踩过的坑：缓冲停在 275 秒再也不动）=====
               现象：播放器 readyState=4 能播，但 currentTime 一直是 0，
               buffered 涨到某个值就停住，整场再也不前进。
               原因：补片全靠事件驱动（canplay / 取完一片 / waiting）。
               只要其中任何一环静默失败（比如 CDN 偶发
               ERR_CACHE_OPERATION_NOT_SUPPORTED 让请求既不成也不报），
               事件链就断了，之后再没人来叫「补一片」。

               对策：每 2 秒看一眼，只要还有没取的分片、且有并发空位，
               就主动补。这是纯保险，正常情况下它什么都不做。 */
            记定时(setInterval(function () {
              心跳次数 += 1;
              if (出过错 || !还活着()) return;
              /* 每轮都收一次旧数据。
                 这件事和补片一样重要：只补不收，配额迟早还是会被顶满，
                 只是从「一开场就爆」变成「播十几分钟才爆」，更难查。
                 清旧货 自己会判断该不该清，没到点它是空转。 */
              清旧货();
              if (序 >= 表.length) return;
              /* 窗口滑动全靠这一句：播放往前走了，窗口就跟着往前走。
                 没有它的话，序 到了窗口边界就再也不动了。 */
              if (在飞 < 当前并行()) {
                维持并行(当前并行());
              }
            }, 2000));

            视频.addEventListener("waiting", 看看要不要加速);
            视频.addEventListener("stalled", 看看要不要加速);
            视频.addEventListener("timeupdate", 看看要不要加速);

            function 取(段, 序名) {
              var 控 = new AbortController();
              记请求(控);
              var 请求;
              if (能直连) {
                /* 直连：直接向 B 站要，用标准 Range 头。
                   B 站的 CDN 不认 ?起=&止= 那种写法，只认 Range。 */
                请求 = fetch(务.址, {
                  signal: 控.signal,
                  headers: { Range: "bytes=" + 段.起 + "-" + 段.止 },
                });
              } else {
                /* 中转：走本站代理，范围写进查询参数。
                   为什么不发 Range 头 —— 线上前面有 nginx，会把 Range 头吃掉
                   （实测：带 Range 头回来的是 200 + 整个文件、46 秒）。
                   查询参数中间层忽略不掉。 */
                var 址 = 务.址 + (务.址.indexOf("?") >= 0 ? "&" : "?") +
                  "起=" + 段.起 + "&止=" + 段.止;
                请求 = fetch(址, { credentials: "same-origin", signal: 控.signal });
              }
              return 请求.then(function (回) {
                if (!回.ok && 回.status !== 206) throw new Error(务.名 + " 片 " + 序名 + " " + 回.status);
                return 回.arrayBuffer();
              });
            }

            /* 带重试的取片：单次抖动不判死。
               为什么要重试：分片是从 B 站 CDN（或本站代理）拉的，
               网络抖一下、CDN 偶发 5xx 都很常见。原来一次失败就整场判死，
               表现就是「播到一半画面停住再也不动」。
               现在最多试 3 次，间隔 0.4s / 1.2s 递增，仍失败才算真失败。 */
            function 取带重试(段, 序名, 试次) {
              var 第几次 = 试次 || 1;
              return 取(段, 序名).catch(function (错) {
                if (错 && 错.name === "AbortError") throw 错;     // 换场了，别再试
                if (!还活着()) throw 错;
                if (第几次 >= 3) throw 错;
                var 等 = 第几次 === 1 ? 400 : 1200;
                return new Promise(function (好) { 记定时(setTimeout(好, 等)); })
                  .then(function () { return 取带重试(段, 序名, 第几次 + 1); });
              });
            }

            // 开局只抓「首片数」个（4K 抓 1 个，1080P 抓 2 个），
            // 等 canplay 之后再补到 预取数，让带宽先用在一个画面上。
            var 开局数 = Math.min(首片数, 表.length);
            for (var k = 0; k < 开局数; k++) 取一片();
          });
        });

        /* 兜底：真等不到就回落 official iframe。
           ===== 这条判据反复改过，现在是第三版 =====
           用户报过两种情况：
             · 「播一会儿自己跳回 B 站 360P」
             · 「选 4K 等十几秒自动跳回 B 站」

           第一版用固定 25 秒超时 → 误杀（缓冲耗尽时 readyState 会暂时掉）。
           第二版改成「看 playing 事件有没有来过」→ 还是误杀 4K：
             4K 一集是 13 Mbps，单片约 3MB，MSE 里攒够第一个 canplay
             要好几秒；如果这几秒里网络抖一下，则 canplay 迟迟不来，
             25 秒一到就判失败。
             而且 playing 事件在「先 canplay 再卡住」时也不会来。

           现在改成：
             · 只要 canplay 或 playing 任一来过，就认为「这条链路是通的」，
               不再因为慢而判失败（慢是网络问题，不是代码问题，
               让它继续缓冲比跳走好）
             · 只有「从头到尾一次都没能播」才回落
             · 超时放宽到 40 秒（4K 首片确实慢，但能等） */
        var 通了一次 = false;
        var 标记通 = function () { 通了一次 = true; };
        视频.addEventListener("canplay", 标记通);
        视频.addEventListener("playing", 标记通);

        记定时(setTimeout(function () {
          if (!通了一次 && !出过错 && 还活着()) {
            报错(new Error("等了 40 秒还没出一个画面"));
          }
        }, 40000));
      });
    }
  }

  function 挂官方播放器(片, 容器) {
    var 播放器 = document.createElement("iframe");
    /* t= 是 B 站播放器的「从第几秒开始」参数，随机起播靠它。
       为什么不用 JS 去控制 iframe 里的播放进度：跨域 iframe 读不到也改不了，
       只能靠地址参数把起点带过去。 */
    var 起 = Math.max(0, Math.floor(parseFloat(片.__起播秒 || 0)));
    var 址 = "//player.bilibili.com/player.html?bvid="
      + encodeURIComponent(片.B站号)
      + "&autoplay=1&danmaku=0&high_quality=1";
    if (起 > 0) 址 += "&t=" + 起;
    片.__起播秒 = 0;   // 用过就清，避免「从头再看」又跳回老位置
    播放器.src = 址;
    // 不要写 allowfullscreen：它和下面那句 allow="… fullscreen …" 是同一件事，
    // 同时写 Chrome 控制台会警告「Allow attribute will take precedence」。
    // 现代浏览器只认 allow。
    播放器.setAttribute("allow", "autoplay; fullscreen; picture-in-picture");
    播放器.setAttribute("scrolling", "no");
    播放器.setAttribute("frameborder", "0");
    播放器.title = 片.标题;
    容器.appendChild(播放器);
  }

  /* 外站直链（2026-11-25）：把 m3u8 / mp4 直链塞给 <video>。
     流量全走资源站，我们一个视频字节都不发 —— 这正是用户要的「不用我们的宽带」。

     ===== 2026-11-27：另一台电脑报 video error，查清了 =====
     先排除了两个冤大头（都实测过）：
       · 不是网络：资源站 m3u8 和 .ts 分片都 200
       · 不是防盗链：m3u8 和分片都回 Access-Control-Allow-Origin: *，
         带不带本站 Referer 都 200
     真原因是「浏览器认不认识 m3u8」：
       Safari / iOS 一直原生支持；Chromium 是最近几个版本才在桌面端支持
       （本机 Edge 158 实测能直接播，1.3 秒出画面）；
       而老内核的 Chrome / Edge、360 这类双核浏览器、Firefox 桌面版，
       把 m3u8 交给 <video> 会立刻抛 error —— 就是用户看到的 video error。
     注意 canPlayType('application/vnd.apple.mpegurl') 不能用来判断：
       本机 Edge 158 对它返回 "maybe"，对 video/mp4 也返回 "maybe"，
       它只检查 MIME 字符串长得对不对，不代表真能解码。所以别拿它做开关。

     现在分两条路，按能力选，不是按浏览器名字猜：
       · 能挂 hls.js（浏览器有 MSE）→ 用 hls.js
         hls.js 自己拉 m3u8、拆 ts 分片、转封装成 fMP4 喂 MSE。
         分片全部由**用户浏览器直连资源站**，我们不转发一个字节 ——
         这跟原来「零我们的带宽」的要求一致，只是把「解析播放列表」这一步
         从浏览器原生搬到 JS 里做，好让老内核也能播。
       · 挂不了（iOS Safari 这类没有 MSE 的）→ 直接把地址给 <video>，
         它原生会放。

     为什么要回落：外站直链会失效（换域名、防盗链、下架）。
     失效时如果直接黑屏，用户只会觉得「这站的放映机坏了」。
     所以给它两条退路：
       1. 直链挂了 → 换成「外站播放页」iframe（还是一样的零流量）
       2. 连兜底都没有 → 在银幕上写清楚，别留一块黑。 */
  var 在用的流 = null;   // 当前挂着的 Hls 实例，换片时必须销毁，否则它会在后台一直拉分片

  function 收掉流() {
    if (!在用的流) return;
    try { 在用的流.destroy(); } catch (错) { /* 已经销毁过就算了 */ }
    在用的流 = null;
  }

  function 是流地址(址) {
    return /\.m3u8(\?|#|$)/i.test(String(址 || ""));
  }

  function 能挂流() {
    return !!(window.Hls && window.Hls.isSupported && window.Hls.isSupported());
  }

  function 播直链(片, 容器) {
    var 本场播放器 = null;   // 这一场挂上去的 <video>，用来判断「银幕上还是不是它」
    var 已回落 = false;

    /* 这一场还在银幕上吗？
       换片之后，上一场留下的 8 秒 / 25 秒定时器和 HLS 回调还会醒过来。
       没有这道闸，它们就会把「刚换上的新片」清掉、换成上一场的兜底页 ——
       表现是「点下一集，画面闪一下又跳回上一集的外站页」。 */
    function 还是本场() {
      return !!本场播放器 && 容器.querySelector("video") === 本场播放器;
    }

    function 回落(原因) {
      if (已回落) return;
      if (!还是本场()) return;   // 已经换场了，旧那场的失败不能去动新画面
      已回落 = true;
      if (window.console) console.info("外站直链放不出来，改用兜底：", 原因);
      if (片.外站兜底) {
        挂外站页(片, 容器, 片.外站兜底);
      } else {
        写银幕提示(容器, "这个外站源暂时放不了（可能换了地址），点「去原页」看原片。");
      }
    }

    /* ---- 一、m3u8 且浏览器有 MSE：交给 hls.js ---- */
    if (是流地址(片.放址) && 能挂流()) {
      // 播放器先建好，但地址不设 —— 由下面的 hls 接管（MediaSource 自己塞 blob 地址）
      var 播放器 = 装自家播放器(片, 容器, "");
      本场播放器 = 播放器;
      var 流 = new window.Hls({
        // 只调这一处：分片解析放 worker 里，4K 那种大分片不至于卡住主线程
        enableWorker: true,
      });
      在用的流 = 流;
      流.on(window.Hls.Events.ERROR, function (事, 数) {
        // 单组分片 404 这类是非致命的，hls.js 自己会重试，别急着替用户放弃
        if (!数 || !数.fatal) return;
        if (在用的流 === 流) 收掉流(); else { try { 流.destroy(); } catch (错) { /* 忽略 */ } }
        回落("HLS " + (数.type || "?") + " / " + (数.details || "?"));
      });
      流.on(window.Hls.Events.MANIFEST_PARSED, function () {
        if (在用的流 !== 流) return;   // 已经换场，别去播一个已经被摘掉的播放器
        var 放 = 播放器.play();
        // 自动播放被浏览器策略拦下不算错误：用户点一下控制条上的播放键就行
        if (放 && 放.catch) 放.catch(function () { /* 等用户点 */ });
      });
      播放器.addEventListener("error", function () { 回落("video error"); });
      流.loadSource(片.放址);
      流.attachMedia(播放器);
      // 兜底判据：25 秒连一个画面都没出（m3u8 很小，正常两三秒就该有 canplay）
      var 流计时 = setTimeout(function () {
        if (!播放器.readyState) 回落("25 秒还没出一个画面");
      }, 25000);
      播放器.addEventListener("loadeddata", function () { clearTimeout(流计时); });
      return;
    }

    /* ---- 二、mp4 直链，或浏览器自己就能吃 m3u8（Safari / iOS）---- */
    var 本地播放器 = 装自家播放器(片, 容器, 片.放址);
    本场播放器 = 本地播放器;
    本地播放器.addEventListener("error", function () { 回落("video error"); });
    // 8 秒还没起来也算失败 —— 直链被墙/超时的时候 error 不一定触发
    var 计时 = setTimeout(function () {
      if (!本地播放器.readyState) 回落("8 秒没加载出来");
    }, 8000);
    本地播放器.addEventListener("loadeddata", function () { clearTimeout(计时); });
  }

  /* 随机起播点（「像看电视」）：/视频/随机/ 抽中的片会带一个 起播秒。
     本地视频能精确跳，用 loadedmetadata 之后设 currentTime ——
     不能一挂上就设：元数据还没到，currentTime 会被浏览器忽略或弹回 0。
     设完就清掉，免得「从头再看」时又跳到老位置。 */
  function 挂起播点(播放器, 片) {
    var 起 = parseFloat(片.__起播秒 || 0);
    if (!(起 > 0.5)) return;
    播放器.addEventListener("loadedmetadata", function () {
      try { 播放器.currentTime = 起; } catch (错) { /* 超出范围就从头放 */ }
      片.__起播秒 = 0;
    }, { once: true });
    播放器.addEventListener("canplay", function () {
      if (片.__起播秒 && 播放器.duration && 起 < 播放器.duration) {
        try { 播放器.currentTime = 起; } catch (错) { /* 同上 */ }
      }
      片.__起播秒 = 0;
    }, { once: true });
  }

  /* 做一个「我们自己的」播放器：<video> + 站里那条放映机控制条。
     为什么关掉 controls（2026-11-25 用户第二次反馈）：
       浏览器原生那套黑灰控件和手帐纸完全不搭，而且没有倍速卡、没有纸飞机进度。
       站里早就写好 装控制条() 了（B 站那条路径一直在用），
       之前我把本地/外站直链写成 controls = true，等于绕过了自家控制条 ——
       所以用户看到的还是「默认的框」。
     现在三条路径（本地 / 外站直链 / B站高清）统一走 装控制条()。 */
  function 装自家播放器(片, 容器, 址) {
    var 播放器 = document.createElement("video");
    播放器.controls = false;       // 用自家的，不要浏览器原生
    播放器.autoplay = true;
    播放器.setAttribute("playsinline", "");
    // 有些资源站检查来源，不带 Referer 能少一类 403
    播放器.setAttribute("referrerpolicy", "no-referrer");
    if (片.封面) 播放器.poster = 片.封面;
    容器.appendChild(播放器);

    // 址 为空表示「这个地址由外面的 hls.js 接管」（它自己往 MediaSource 塞 blob 地址）。
    // 这时绝不能设 src：设一个空串会让浏览器去请求当前页面本身，反而添乱。
    if (址) 播放器.src = 址;
    挂起播点(播放器, 片);

    // 自家控制条：画质那套（MSE 才用得上）这里用不到，不传画质钩子
    装控制条(播放器, 容器, {});
    return 播放器;
  }

  function 挂外站页(片, 容器, 址) {
    容器.innerHTML = "";
    var 框 = document.createElement("iframe");
    框.src = 址;
    // 只写 allow（含 fullscreen），不写 allowfullscreen —— 两者同时出现会触发
    // 「Allow attribute will take precedence over 'allowfullscreen'」警告
    框.setAttribute("allow", "autoplay; fullscreen; picture-in-picture");
    框.setAttribute("scrolling", "no");
    框.setAttribute("frameborder", "0");
    框.setAttribute("referrerpolicy", "no-referrer");
    框.title = 片.标题;
    容器.appendChild(框);
  }

  /* 银幕上写一句人话，别留一块黑屏让人猜。 */
  function 写银幕提示(容器, 字) {
    容器.innerHTML = "";
    var 提 = document.createElement("p");
    提.className = "院放不了";
    提.textContent = 字;
    容器.appendChild(提);
  }

  function 开映() {
    var 片 = 清单[当前序];
    // 换片前先把上一条 HLS 流拆掉：不拆的话它会继续在后台下载分片，
    // 连着切几场就把带宽和内存都吞掉了
    收掉流();
    画面.innerHTML = "";
    if (片.本地) {
      /* 本地视频：同样用自家播放器。
         之前这里写的是 controls = true（浏览器原生控件），
         和手帐纸不搭，用户要的是「网站自带的那个框」—— 就是 装控制条() 那条。 */
      装自家播放器(片, 画面, 片.本地);
    } else if (片.方式 === "直链") {
      /* 外站直链：浏览器直接拉资源站的 m3u8/mp4，零我们的带宽。
         挂了会自动回落到 片.外站兜底（嵌对方播放页）。 */
      播直链(片, 画面);
    } else if (片.方式 === "嵌页") {
      /* 只有播放页、没有直链：直接嵌。 */
      挂外站页(片, 画面, 片.放址);
    } else if (片.B站号) {
      /* B 站的片：
         · 装了「梦夏手账」扩展 → 播高清（直连 B 站，本站零流量）
         · 没装 → 播高清 里第一步就会挂官方 iframe，不调取流接口
         默认 1080P；片.要的画质 记着用户点过哪一档。 */
      播高清(片, 画面);
    } else {
      挂官方播放器(片, 画面);
    }
    院.dataset.状态 = "映";
  }

  function 填票(片) {
    document.getElementById("片名").textContent = 片.标题;
    document.getElementById("片信息").textContent = [片.片单, 片.片长].filter(Boolean).join(" · ");
    document.getElementById("推荐语").textContent = 片.一句话;
    document.getElementById("票号").textContent = "No." + 补零(片.编号, 4);

    /* 出处：换片要跟着换作者和「去原页」的链接。
       没有原页（本地片）就把链改成不带 href 的样子，别留一个点了没反应的空链。 */
    var 出处 = document.getElementById("院出处");
    if (出处) {
      出处.innerHTML = "";
      var 字 = document.createElement("span");
      字.className = "院出处字";
      字.textContent = "出处";
      出处.appendChild(字);

      var 链;
      if (片.原页) {
        链 = document.createElement("a");
        链.className = "院出处链";
        链.href = 片.原页;
        链.target = "_blank";
        链.rel = "noopener noreferrer";
        链.title = "去原页面看（新标签打开）";
      } else {
        链 = document.createElement("span");
        链.className = "院出处链 静";
      }

      var 站 = document.createElement("i");
      站.className = "院出处站";
      站.textContent = 片.本地 ? "本地上传" : "B站";

      var 谁 = document.createElement("b");
      // 保留 id：上面那套「重建」依赖它，验收脚本也按它取作者名
      谁.id = "出处作者";
      谁.textContent = 片.作者 || (片.本地 ? "本地上传" : "B站原片");

      链.appendChild(站);
      链.appendChild(谁);

      if (片.原页) {
        链.id = "出处链";
        var 去 = document.createElement("span");
        去.className = "院出处去";
        去.textContent = "去原页 ↗";
        链.appendChild(去);
      }
      出处.appendChild(链);
    }

    // 我的感慨：按段落重排，标点原样（用 textContent + <br>，不拼 HTML 字符串）
    var 感慨 = document.getElementById("感慨");
    if (感慨) {
      感慨.innerHTML = "";
      var 标 = document.createElement("p");
      标.className = "院感慨标";
      标.textContent = "我的感慨";
      感慨.appendChild(标);
      var 段们 = 片.感慨们 || [];
      if (!段们.length) {
        var 空段 = document.createElement("p");
        空段.className = "院感慨段 空";
        空段.textContent = "（还没写感慨，等看完再补上～）";
        感慨.appendChild(空段);
      } else {
        段们.forEach(function (文字) {
          var 段 = document.createElement("p");
          段.className = "院感慨段";
          文字.split("\n").forEach(function (行, 序) {
            if (序) 段.appendChild(document.createElement("br"));
            段.appendChild(document.createTextNode(行));
          });
          感慨.appendChild(段);
        });
      }
    }

    var 星们 = document.querySelectorAll("#星章 i");
    for (var 序 = 0; 序 < 星们.length; 序++) 星们[序].classList.toggle("亮", 序 < 片.推荐指数);

    录像带们.forEach(function (带) {
      var 是这张 = 带.dataset.编号 === String(片.编号);
      带.classList.toggle("当前", 是这张);
      // 排片表上正在放的那一场：票根盖「放映中」章
      带.classList.toggle("在映", 是这张);
    });
    院.dataset.当前 = String(片.编号);
    /* 地址栏只换「部」，别把别的参数冲掉。
       踩过的坑：原来直接写 "?部=编号"，第 2 页点片后 页= 被抹掉，
       一刷新就跳回第 1 页，刚选的那部也不在列表里了。 */
    if (window.history && history.replaceState) {
      try {
        var 址 = new URL(window.location.href);
        址.searchParams.set("部", 片.编号);
        history.replaceState(null, "", 址.pathname + "?" + 址.searchParams.toString() + 址.hash);
      } catch (错) {
        history.replaceState(null, "", "?部=" + 片.编号);
      }
    }
  }

  var 开映钮 = document.getElementById("开映钮");
  if (开映钮) 开映钮.addEventListener("click", 开映);

  /* 撕票：把这一张从排片表上「撕下来」。
     用户反馈「没看到撕票，直接就传送上去了」—— 因为开映是同步的，
     银幕立刻换片 + 页面滚上去，撕票动画被整个盖掉了。
     所以现在分两步：先撕（这段动画能看见），撕到一半再开映。
     整段包 try：动画是锦上添花，不能因为它出岔子影响开映（踩过）。 */
  function 撕票(带) {
    try {
      var 少动 = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      if (少动) return 0;           // 不撕，立刻开映
      带.classList.remove("撕票");
      void 带.offsetWidth;
      带.classList.add("撕票");
      // 动画完自动摘掉，不然同一张再点一次不会重播
      setTimeout(function () { 带.classList.remove("撕票"); }, 700);
      return 380;                   // 撕到看得见了再开映
    } catch (错) { return 0; }
  }

  /* 点一张票：换银幕并开映。
     抽成函数，是因为翻页后新票根要重新绑 —— 新元素上没有旧监听器。 */
  function 点票(事件) {
    事件.preventDefault();
    var 带 = 事件.currentTarget;
    for (var 序 = 0; 序 < 清单.length; 序++) {
      if (String(清单[序].编号) === 带.dataset.编号) {
        if (序 === 当前序 && 院.dataset.状态 === "映") return;   // 正在放的就是它，不打断
        // 先撕票，撕到看得见了再换银幕 —— 否则开映一上来就把动画盖掉了（用户反馈）
        var 等 = 撕票(带);
        记看过(带.dataset.编号);
        当前序 = 序;
        填票(清单[序]);
        function 开() {
          开映();
          try { 画面.scrollIntoView({ behavior: "smooth", block: "center" }); } catch (错) { /* 滚不动就算了 */ }
        }
        if (等) setTimeout(开, 等); else 开();
        return;
      }
    }
  }

  录像带们.forEach(function (带) {
    带.addEventListener("click", 点票);
  });

  // ---- 按片单筛海报：上面的索引贴和右边的目录是同一组开关，点哪个都一起亮
  var 片单签们 = Array.prototype.slice.call(document.querySelectorAll("[data-片单]")).filter(function (元素) {
    return 元素.tagName === "BUTTON";
  });
  片单签们.forEach(function (签) {
    签.addEventListener("click", function () {
      var 选的 = 签.dataset.片单;
      片单签们.forEach(function (别的) { 别的.classList.toggle("当前", 别的 === 签); });
      录像带们.forEach(function (带) {
        带.hidden = !!选的 && 带.dataset.片单 !== 选的;
      });
    });
  });

  /* ==== 翻排片表：原地换一摞，不整页刷新 ====
     为什么要有这段：
       翻页链接上带 data-不换页，意思是「本页自己处理」。但原来没有任何脚本
       接这个点击，书页.js 就放行了 → 浏览器只能老实整页跳转，
       表现就是「点下一摞，整页刷一下、播放器全没了」（用户反馈）。

     做法：取回新一页的 HTML，只把排片表那部分（表头 + 票夹页 + 场次们）
     换掉，再把地址栏 replace 成新地址。银幕和播放器完全不动，片子继续放。 */
  var 票夹 = document.querySelector(".票夹页");
  var 排片 = document.querySelector(".排片");
  排片 = 排片 || (票夹 && 票夹.closest(".排片"));

  if (排片) {
    排片.addEventListener("click", function (事件) {
      var 链 = 事件.target.closest && 事件.target.closest("a[href]");
      if (!链 || !排片.contains(链)) return;
      事件.preventDefault();

      var 新址;
      try { 新址 = new URL(链.href, location.href); } catch (错) { location.href = 链.href; return; }

      排片.classList.add("翻页中");
      fetch(新址.href, { credentials: "same-origin" })
        .then(function (回) {
          if (!回.ok) throw new Error("HTTP " + 回.status);
          return 回.text();
        })
        .then(function (网页) {
          var 新doc = new DOMParser().parseFromString(网页, "text/html");
          var 新排片 = 新doc.querySelector(".排片");
          if (!新排片) throw new Error("新页没有排片表");

          /* 只换「票夹页 + 场次们」这两块，.排片 这层容器留着不动。
             为什么保留容器：点击监听绑在 .排片 上，整块换掉它监听就丢了；
             而且表头（今日排片 / 几场）也要跟着页码一起更新。 */
          更新块(".排片首");
          更新块(".票夹页");
          更新块(".场次们");
          排片.classList.remove("翻页中");

          // 地址栏换成新的一摞，但不产生整页加载
          if (window.history && history.replaceState) {
            history.replaceState(null, "", 新址.pathname + 新址.search);
          }

          /* 换完要让「点票开映」重新绑上 —— 新票根是刚创建的元素，
             原来那批监听器绑在旧元素上，已经随替换一起没了。 */
          重绑票根();

          function 更新块(选择器) {
            var 旧块 = 排片.querySelector(选择器);
            var 新块 = 新排片.querySelector(选择器);
            if (旧块 && 新块) {
              旧块.innerHTML = 新块.innerHTML;
            } else if (旧块 && !新块) {
              旧块.remove();                       // 比如翻到只剩 1 页，票夹页该消失
            } else if (!旧块 && 新块) {
              排片.appendChild(新块.cloneNode(true));
            }
          }
        })
        .catch(function (错) {
          排片.classList.remove("翻页中");
          // 取不到就老实整页跳，别让人点了没反应
          location.href = 新址.href;
        });
    });
  }

  /* 给新一批票根绑回点击 → 换片开映。
     逻辑和页面初始化时那段一致，所以抽成函数两处共用。 */
  function 重绑票根() {
    var 新带们 = Array.prototype.slice.call(document.querySelectorAll(".场次"));
    新带们.forEach(function (带) {
      带.addEventListener("click", 点票);
    });
    录像带们.length = 0;
    新带们.forEach(function (带) { 录像带们.push(带); });
    画看过();
  }

  // 进来先按浏览器里记的把「已映」章盖上
  画看过();

  /* ==== 随机播放（2026-11-25）====
     用户要的是「像看电视」：随便打开就有一段在演，而不是永远从片头。
     所以抽中之后还带一个随机起播秒 —— 60 分钟的片子可能正好从第 23 分钟接上。

     为什么走接口而不是在本地 清单 里抽：
       清单 只在当前这一摞（一页 12 部）里，而随机应该覆盖全部；
       起播秒也要按每部的真实时长算，那是后端才有的数据（时长秒）。

     拿不到接口怎么办：退回普通链接 ?随机=1，由服务端抽 —— 不能点了没反应。 */
  (function () {
    var 钮 = document.getElementById("随机开映");
    if (!钮) return;
    var 选 = document.getElementById("随机片单");

    function 跳服务端() {
      var 址 = 钮.dataset.兜底 || "?随机=1";
      if (选 && 选.value) 址 += "&片单=" + encodeURIComponent(选.value);
      location.href = 址;
    }

    钮.addEventListener("click", function () {
      钮.disabled = true;
      var 址 = "/视频/随机/";
      var 参 = [];
      if (选 && 选.value) 参.push("片单=" + encodeURIComponent(选.value));
      址 += 参.length ? "?" + 参.join("&") : "";

      fetch(址, { credentials: "same-origin" })
        .then(function (回) {
          if (!回.ok) throw new Error("HTTP " + 回.status);
          return 回.json();
        })
        .then(function(数据) {
          if (!数据 || !数据.ok) throw new Error("没抽到片子");

          // 1) 让票面和银幕切到这一部（和点票根走同一条路）
          var 带 = null;
          for (var 序 = 0; 序 < 录像带们.length; 序++) {
            if (String(录像带们[序].dataset.编号) === String(数据.编号)) { 带 = 录像带们[序]; break; }
          }
          if (带) {
            // 本页就有这一部的票：直接点它，走现成的换片流程
            带.click();
            // 起播点挂到当前清单项上，开映时会用它
            var 项 = 清单[当前序];
            if (项) 项.__起播秒 = 数据.起播秒 || 0;
            if (院.dataset.状态 === "映") 开映();   // 已经在放就重开一次，才能跳到起播点
          } else {
            // 不在本页：整页跳到它的地址，把起播秒一起带过去（?起=）
            var 跳 = "?部=" + encodeURIComponent(数据.编号);
            if (数据.起播秒 > 0) 跳 += "&起=" + 数据.起播秒;
            location.href = 跳;
          }
        })
        .catch(function (错) {
          if (window.console) console.info("随机接口不行，改用服务端抽：", 错 && 错.message);
          跳服务端();
        })
        .finally(function () {
          钮.disabled = false;
        });
    });
  })();

  /* ?起=N 进来时的起播点（服务端随机跳转 / 分享带过来的地址）。
     和上面随机按钮的区别：那个是页面内直接开映，这个是**整页刚加载完**，
     所以要在初始化时就把它塞进 清单，等用户点开映时才跳。 */
  (function () {
    var 问 = new URLSearchParams(location.search);
    var 起 = parseFloat(问.get("起") || 0);
    if (!(起 > 0.5)) return;
    var 项 = 清单[当前序];
    if (项) 项.__起播秒 = 起;
  })();
})();
