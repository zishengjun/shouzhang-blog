/* ============================================================
   文章里的 B 站视频 —— 装了扩展就用我们自己的播放器
   
   为什么要单独写一个：
     文章正文里的 `@[bilibili](BVxxx)` 渲染成的是 B 站官方 iframe，
     那个播放器**我们控制不了**，永远只有 480P，装了扩展也没用。
     用户明确要求「文章里嵌的 B 站视频不要变回 B 站那个」。
   
     所以：检测到扩展在，就把 iframe 换成自己的 <video> + MSE，
     跟放映室一个路子（直连 B 站，4K 也能出）。
     没装扩展？**不动它**，继续用官方 iframe —— 那条路不占服务器带宽。
   
   ===== 为什么控制条不复用放映室那套 =====
     试过。放映室的 .院控 是给「整页银幕」设计的：
       · 它有上一场/下一场、倍速卡、画质卡、邮路+纸飞机
       · 那套东西塞进一篇文章中间，比正文还抢眼，而且很多按钮
         在文章里根本没意义（上一场？文章里只有这一个视频）
       · 更要紧的是它跟 .院画面 强绑定（绝对定位、16:9、z-index
         全靠外层），文章里的容器结构不一样，硬套就得改一堆选择器
   
     所以这里写一条**长得像、但更轻**的：同样的纸色、同样的胶带、
     同样的圆形纸按钮，只是去掉文章里用不上的东西。
     视觉上是一家人，功能上各管各的。
   
   为什么不直接复用 放映室.js 整个文件：
     那个是给「放映室」页面写的（排片表、票根、场次、清单…），
     体积和耦合都太大，拽进文章页会带来一堆用不上的东西。
     这里只挑必要的部分重写一遍：取地址 → 分片下载 → appendBuffer。
   ============================================================ */
(function () {
  "use strict";

  /* 没有扩展就什么都不做 —— 让官方 iframe 安安静静待着 */
  function 有扩展() {
    try {
      return document.documentElement.getAttribute("data-梦夏手账") === "1";
    } catch (错) {
      return false;
    }
  }

  if (!有扩展()) return;

  /* 等 DOM 好了再动，文章正文这时候才在 */
  function 开工() {
    var 框们 = document.querySelectorAll(".媒体框.视频框 iframe");
    if (!框们.length) return;

    Array.prototype.forEach.call(框们, function (框) {
      var 源 = 框.getAttribute("src") || "";
      var 匹 = /[?&]bvid=(BV[0-9A-Za-z]{10})/.exec(源);
      if (!匹) return;                       // 不是 B 站视频，别碰

      var bv = 匹[1];

      /* 关键：容器直接穿 .院画面 这件衣服。
         用户要的是「跟视频推荐的一模一样」。与其再写一套长得像的，
         不如**用同一套**：
           .院画面  给的是 16:9 + relative + overflow:hidden
                    （控制条靠它绝对定位，这一步不能少）
           .院控    就是放映室那条控制条本身
         这样两边共用一份 CSS，以后放映室改了样子，文章这边自动跟着变，
         不会出现「改了这边忘了那边」的适配问题。
         媒体框 那层留着，是文章正文的通用外框（圆角、上下留白）。 */
      var 位 = document.createElement("div");
      位.className = "媒体框 视频框 院画面";
      框.parentNode.replaceChild(位, 框);

      起播(bv, 位);
    });
  }

  /* ---------------- 和扩展说话 ---------------- */
  var 桥序号 = 0;
  var 桥等着 = {};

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
      var 序 = ++桥序号;
      桥等着[序] = { 好: 好, 错: 错 };
      var 钟 = setTimeout(function () {
        if (桥等着[序]) { delete 桥等着[序]; 错(new Error("扩展没应答")); }
      }, 等多少 || 20000);
      var 原好 = 桥等着[序].好, 原错 = 桥等着[序].错;
      桥等着[序].好 = function (v) { clearTimeout(钟); 原好(v); };
      桥等着[序].错 = function (v) { clearTimeout(钟); 原错(v); };
      window.postMessage(
        Object.assign({ 类型: "梦夏手账:问", 序号: 序, 要: 要 }, 额外 || {}),
        location.origin
      );
    });
  }

  /* 扩展不行就退回官方 iframe（文章里不能像放映室那样什么都不显示） */
  function 退回官方(bv, 位) {
    位.innerHTML = "";
    var 框 = document.createElement("iframe");
    框.src = "//player.bilibili.com/player.html?bvid=" + bv + "&autoplay=0";
    框.setAttribute("scrolling", "no");
    框.setAttribute("frameborder", "0");
    框.setAttribute("allowfullscreen", "true");
    位.appendChild(框);
  }

  /* ---------------- 主流程 ---------------- */
  function 起播(bv, 位) {
    /* ===== 换画质的回调要能被反复用，所以提成一个具名函数 =====
       之前这里写的是 arguments.callee —— 在 "use strict" 下会直接抛
       TypeError（严格模式禁用它）。结果就是：点画质 → 换挡回调炸 →
       一路冒到最外层的 catch → 判定失败 → 退回 B 站官方 iframe。
       用户看到的就是「切换画质立刻掉回 b 站那里」。
       现在改成具名函数，递归调用也用名字，不再碰 arguments.callee。 */
    var 视频 = null;
    var 控 = null;

    function 换到(新高) {
      var 进度 = 视频.currentTime || 0;
      var 在放 = !视频.paused;

      问扩展("取地址", { bv: bv, 高: 新高 })
        .then(function (新外) {
          if (!新外 || !新外.画面直连) throw new Error("扩展没给新地址");

          /* 换掉 <video>：MSE 的 SourceBuffer 绑死了一条轨，
             换轨只能换整个元素，这是 MSE 的规矩。
             新的插在旧的前面，播起来以后再删旧的，避免闪一下黑屏。 */
          var 新片 = document.createElement("video");
          新片.className = "自播片";
          新片.controls = false;
          新片.setAttribute("playsinline", "");
          新片.preload = "auto";
          位.insertBefore(新片, 视频);

          var 旧片 = 视频;
          视频 = 新片;
          控.换片(视频);

          return 拼MSE(视频, 新外).then(function () {
            控.设画质(新外.清晰, 新外.档们, 新外.高, 换到);
            // 接上原来的进度，别让人从头看
            if (进度 > 0) {
              var 接 = function () {
                try { 视频.currentTime = 进度; } catch (错) {}
                if (在放) { var p = 视频.play(); if (p && p.catch) p.catch(function () {}); }
              };
              if (视频.readyState >= 1) 接();
              else 视频.addEventListener("loadedmetadata", 接, { once: true });
            } else if (在放) {
              var p2 = 视频.play(); if (p2 && p2.catch) p2.catch(function () {});
            }
            // 新片接上了，再把旧的收掉（放后面删，先让画面出来）
            try { 旧片.pause(); 旧片.removeAttribute("src"); 旧片.load(); } catch (错) {}
            if (旧片.parentNode) 旧片.parentNode.removeChild(旧片);
          });
        })
        .catch(function (错) {
          /* 换挡失败**不要**退回官方 iframe —— 原来那一版就是在这里
             直接跳回 B 站的。换个画质没成功，把原来那个接着放就行了，
             比整块换成 iframe 好得多。 */
          if (window.console) console.warn("换画质失败，保持原样：", 错 && 错.message);
          var 提示 = 位.querySelector(".院控时");
          if (提示) {
            var 原 = 提示.getAttribute("data-原") || 提示.textContent;
            提示.setAttribute("data-原", 原);
          }
          // 把画质钮恢复成换之前的档位，别显示一个其实没生效的数字
          控.设画质(控.现在清晰, 控.可选档, 控.现在高, 换到);
        });
    }

    视频 = document.createElement("video");
    视频.className = "自播片";
    视频.controls = false;
    视频.setAttribute("playsinline", "");
    视频.preload = "auto";
    位.appendChild(视频);

    控 = 装条(视频, 位);

    问扩展("取地址", { bv: bv, 高: 0 })
      .then(function (外) {
        if (!外 || !外.画面直连) throw new Error("扩展没给地址");
        控.设画质(外.清晰, 外.档们, 外.高, 换到);
        return 拼MSE(视频, 外);
      })
      .catch(function (错) {
        if (window.console) console.warn("文章视频播放失败：", 错 && 错.message);
        退回官方(bv, 位);
      });
  }

  /* ---------------- 控制条 ----------------
     **直接用放映室那一套**（.院控 / .院钮 / .院邮路 / .院纸机 …）。

     用户的原话是「这个框就不能跟视频推荐的一模一样吗，这样就没有
     适配问题了」。所以不再自己造一套长得像的 —— 直接用同一个。
     好处是样式只有一份，以后放映室改样子，文章这边自动跟着变。

     只是把文章里用不上的按钮去掉（上一场 / 下一场 / 倍速卡）：
     一篇文章只有一个视频，没有「场」可换，也没有必要调倍速。
     ============================================ */
  function 装条(视频, 位) {
    var 条 = document.createElement("div");
    条.className = "院控";
    条.innerHTML =
      '<span class="院控胶带" aria-hidden="true"></span>' +
      '<div class="院控行">' +
      '  <button class="院钮 主" type="button" aria-label="播放" title="放 / 停">▶</button>' +
      '  <span class="院邮路" role="slider" tabindex="0" aria-label="播放进度">' +
      '    <span class="院路线"><i></i></span>' +
      '    <svg class="院纸机" viewBox="0 0 24 24" aria-hidden="true">' +
      '      <path d="M2 12 21 4l-5.2 16-4.3-6.1L2 12z" fill="currentColor"/>' +
      '    </svg>' +
      '  </span>' +
      '  <span class="院控时"><b>0:00</b><i>/</i><span>0:00</span></span>' +
      '  <span class="院音量">' +
      '    <button class="院钮 音" type="button" aria-label="静音" title="静音 / 开声">🔊</button>' +
      '    <span class="院音条" role="slider" tabindex="0" aria-label="音量">' +
      '      <span class="院音轨"><i></i></span>' +
      '      <span class="院音点"></span>' +
      '    </span>' +
      '  </span>' +
      '  <span class="院质盒">' +
      '    <button class="院钮 质" type="button" aria-label="画质" title="换画质">1080P</button>' +
      '    <span class="院质卡" hidden><b>放映画质</b><span class="院质们"></span></span>' +
      '  </span>' +
      '  <button class="院钮 全屏" type="button" aria-label="全屏" title="全屏">⛶</button>' +
      '</div>';
    位.appendChild(条);

    var 放钮 = 条.querySelector(".主");
    var 邮路 = 条.querySelector(".院邮路");
    var 路实 = 条.querySelector(".院路线 i");
    var 纸机 = 条.querySelector(".院纸机");
    var 已 = 条.querySelector(".院控时 b");
    var 总 = 条.querySelector(".院控时 span");
    var 音钮 = 条.querySelector(".音");
    var 音条 = 条.querySelector(".院音条");
    var 音实 = 条.querySelector(".院音轨 i");
    var 音点 = 条.querySelector(".院音点");
    var 质盒 = 条.querySelector(".院质盒");
    var 质钮 = 条.querySelector(".质");
    var 质卡 = 条.querySelector(".院质卡");
    var 档们 = 条.querySelector(".院质们");
    var 全钮 = 条.querySelector(".全屏");
    var 换挡回调 = null;
    /* 记住当前档位。为什么不用 控.现在清晰 那种写法：
       控 是下面 return 出去的对象，函数体里引用它还拿不到它
       （装条 执行到这句时 return 还没发生），会直接 ReferenceError。
       用闭包变量最稳，外面通过 return 出去的 getter 读。 */
    var 记住清晰 = "";
    var 记住档们 = [];
    var 记住高 = 0;

    function 秒字(s) {
      if (!isFinite(s) || s < 0) s = 0;
      var 时 = Math.floor(s / 3600);
      var 分 = Math.floor(s % 3600 / 60);
      var 余 = Math.floor(s % 60);
      return (时 ? 时 + ":" + (分 < 10 ? "0" : "") : "") + 分 +
             ":" + (余 < 10 ? "0" : "") + 余;
    }

    function 刷新时间() {
      已.textContent = 秒字(视频.currentTime);
      总.textContent = 秒字(视频.duration);
      var 比 = 视频.duration ? 视频.currentTime / 视频.duration : 0;
      比 = Math.max(0, Math.min(1, 比));
      路实.style.width = 比 * 100 + "%";
      // 纸飞机跟着进度飞（样式里它是 absolute，位置由 left 决定）
      纸机.style.left = 比 * 100 + "%";
    }

    function 画放停() {
      放钮.textContent = 视频.paused ? "▶" : "❚❚";
      条.classList.toggle("在放", !视频.paused);
    }

    function 刷新音() {
      var 比 = 视频.muted ? 0 : 视频.volume;
      音实.style.width = 比 * 100 + "%";
      音点.style.left = 比 * 100 + "%";
      音钮.textContent = 视频.muted ? "🔇" : "🔊";
    }

    function 点画面() {
      if (视频.paused) { var p = 视频.play(); if (p && p.catch) p.catch(function () {}); }
      else 视频.pause();
    }

    function 双击全屏() {
      if (document.fullscreenElement) document.exitFullscreen();
      else if (位.requestFullscreen) 位.requestFullscreen();
    }

    /* 换片（换画质时会换掉 <video>）要重新绑一遍 */
    function 挂视频() {
      视频.addEventListener("play", 画放停);
      视频.addEventListener("pause", 画放停);
      视频.addEventListener("timeupdate", 刷新时间);
      视频.addEventListener("loadedmetadata", 刷新时间);
      视频.addEventListener("click", 点画面);
      视频.addEventListener("dblclick", 双击全屏);
      画放停();
      刷新时间();
    }

    放钮.addEventListener("click", 点画面);

    /* 进度：点哪儿跳哪儿 */
    邮路.addEventListener("click", function (事) {
      var 框 = 邮路.getBoundingClientRect();
      var 比 = (事.clientX - 框.left) / 框.width;
      if (视频.duration) 视频.currentTime = Math.max(0, Math.min(1, 比)) * 视频.duration;
    });

    音钮.addEventListener("click", function () {
      视频.muted = !视频.muted;
      刷新音();
    });

    音条.addEventListener("click", function (事) {
      var 框 = 音条.getBoundingClientRect();
      var 比 = Math.max(0, Math.min(1, (事.clientX - 框.left) / 框.width));
      视频.muted = false;
      视频.volume = 比;
      刷新音();
    });

    全钮.addEventListener("click", 双击全屏);

    /* ===== 鼠标不动就淡出，动一下回来 =====
       用户反馈「挡住画面了这个不会消失一直都在」。
       放映室那边早就有这个行为（见 放映室.js 的 露出来），
       我照抄控制条的时候漏了这一段 —— 所以条一直压在画面底边。

       规则跟放映室一样：
         · 鼠标在容器里动 → 露出来，并重新开始计时
         · 停 2.5 秒且正在播 → 淡出（.隐 那一类就是放映室定义的）
         · 暂停着 → 不淡出（暂停时用户多半要看控制条）
         · 画质卡开着 / 正在拖 → 不淡出
       容器是 .院画面，.控隐 是放映室给「连带隐藏鼠标指针」用的，一起加。 */
    var 隐计时 = null;
    var 画质卡开着 = function () { return !质卡.hidden; };

    /* 停多久淡出。放映室那边是 2.5 秒，文章里画面更小、
       控制条占的比例更大，用户要求快一点 —— 用 1.5 秒。 */
    var 淡出毫秒 = 1500;

    function 露出来() {
      条.classList.remove("隐");
      位.classList.remove("控隐");
      clearTimeout(隐计时);
      隐计时 = setTimeout(function () {
        if (!视频.paused && !画质卡开着()) {
          条.classList.add("隐");
          位.classList.add("控隐");
        }
      }, 淡出毫秒);
    }

    位.addEventListener("mousemove", 露出来);
    位.addEventListener("touchstart", 露出来, { passive: true });
    位.addEventListener("mouseleave", function () {
      if (!视频.paused && !画质卡开着()) {
        条.classList.add("隐");
        位.classList.add("控隐");
      }
    });

    /* 播放/暂停时重算一次：暂停要露出、开播要重新开始计时 */
    视频.addEventListener("play", 露出来);
    视频.addEventListener("pause", function () {
      条.classList.remove("隐");
      位.classList.remove("控隐");
      clearTimeout(隐计时);
    });

    露出来();

    /* 画质卡：点开选档 */
    质钮.addEventListener("click", function (事) {
      事.stopPropagation();
      if (!质卡.hidden) { 质卡.hidden = true; return; }
      var 列 = 质钮.可选档 || [];
      if (!列.length) return;
      档们.innerHTML = "";
      列.forEach(function (高) {
        var 项 = document.createElement("button");
        项.type = "button";
        项.setAttribute("data-高", 高);
        项.textContent = 高 + "P";
        if (高 === (质钮.当前 || 0)) 项.classList.add("当前");
        档们.appendChild(项);
      });
      质卡.hidden = false;
    });
    档们.addEventListener("click", function (事) {
      var 项 = 事.target.closest("[data-高]");
      if (!项) return;
      事.stopPropagation();
      质卡.hidden = true;
      var 高 = parseInt(项.getAttribute("data-高"), 10) || 0;
      if (高 === (质钮.当前 || 0)) return;
      质钮.当前 = 高;
      if (换挡回调) 换挡回调(高);
    });
    document.addEventListener("click", function () {
      if (!质卡.hidden) 质卡.hidden = true;
    });

    刷新音();
    挂视频();

    return {
      设画质: function (清晰, 可档们, 当前, 回调) {
        质钮.textContent = 清晰 || "高清";
        质钮.可选档 = 可档们 || [];
        质钮.当前 = 当前 || 0;
        质盒.hidden = !(可档们 && 可档们.length);
        换挡回调 = 回调 || null;
        // 记住这次的档位，换挡失败时要能恢复
        记住清晰 = 清晰 || "";
        记住档们 = 可档们 || [];
        记住高 = 当前 || 0;
      },
      换片: function (新视频) {
        视频 = 新视频;
        挂视频();
      },
      // 给「换挡失败要恢复」用（getter，拿到的是最新值）
      get 现在清晰() { return 记住清晰; },
      get 可选档() { return 记住档们; },
      get 现在高() { return 记住高; },
    };
  }

  /* ---------------- MSE 拼接 ----------------
     和放映室同一套思路：B 站高清是分片 MP4，
     appendBuffer 必须一次吃完整的 moof+mdat，
     否则报 "Failed to execute 'appendBuffer'"。
     分片表由扩展算好给过来（它解了 sidx）。 */
  function 挑型(MSE, 编, 高) {
    var 支持 = function (t) { return !MSE.isTypeSupported || MSE.isTypeSupported(t); };
    var 选;
    if (编 === "hev1") {
      选 = 高 >= 2160
        ? ['video/mp4; codecs="hev1.2.6.L153.90"', 'video/mp4; codecs="hev1.1.6.L153.90"']
        : ['video/mp4; codecs="hev1.1.6.L120.90"'];
    } else if (编 === "av01") {
      选 = 高 >= 2160
        ? ['video/mp4; codecs="av01.0.13M.08"', 'video/mp4; codecs="av01.0.12M.08"']
        : ['video/mp4; codecs="av01.0.08M.08"'];
    } else {
      选 = 高 >= 2160
        ? ['video/mp4; codecs="avc1.640034"', 'video/mp4; codecs="avc1.640033"']
        : ['video/mp4; codecs="avc1.640028"'];
    }
    for (var i = 0; i < 选.length; i++) if (支持(选[i])) return 选[i];
    return 选[选.length - 1];
  }

  function 拼MSE(视频, 外) {
    var MSE = window.MediaSource || window.ManagedMediaSource;
    if (!MSE) throw new Error("浏览器不支持 MediaSource");

    var 源 = new MSE();
    视频.src = URL.createObjectURL(源);

    var 是否高清 = (外.高 || 0) >= 2160;

    return new Promise(function (好, 坏) {
      var 出过错 = false;
      function 报错(错) {
        if (出过错) return;
        出过错 = true;
        坏(错);
      }

      视频.addEventListener("canplay", function () { if (!出过错) 好(); }, { once: true });

      源.addEventListener("sourceopen", function () {
        var 任务 = [];
        if (外.画面直连) 任务.push({ 名: "画面", 址: 外.画面直连, 片: 外.画面片 || [], 编: 外.编码 });
        if (外.声音直连) 任务.push({ 名: "声音", 址: 外.声音直连, 片: 外.声音片 || [], 编: "" });
        if (!任务.length) return 报错(new Error("没有轨道"));

        var 全部完 = 0;

        任务.forEach(function (务) {
          var 型 = 务.名 === "画面"
            ? 挑型(MSE, 务.编 || "avc1", 外.高 || 0)
            : 'audio/mp4; codecs="mp4a.40.2"';

          var 缓冲;
          try {
            缓冲 = 源.addSourceBuffer(型);
          } catch (错) {
            return 报错(new Error(务.名 + " 加不进 MSE：" + 错.message));
          }

          function 塞(数据) {
            return new Promise(function (塞好, 塞坏) {
              function 成() {
                缓冲.removeEventListener("updateend", 成);
                缓冲.removeEventListener("error", 败);
                塞好();
              }
              function 败() {
                缓冲.removeEventListener("updateend", 成);
                缓冲.removeEventListener("error", 败);
                塞坏(new Error(务.名 + " 追加失败"));
              }
              缓冲.addEventListener("updateend", 成);
              缓冲.addEventListener("error", 败);
              缓冲.appendBuffer(数据);
            });
          }

          var 表 = 务.片;
          if (!表.length) {
            fetch(务.址)
              .then(function (回) { return 回.arrayBuffer(); })
              .then(塞)
              .then(function () {
                全部完 += 1;
                if (全部完 === 任务.length && !出过错) {
                  try { if (源.readyState === "open") 源.endOfStream(); } catch (错) {}
                }
              })
              .catch(报错);
            return;
          }

          var 序 = 0;
          var 在飞 = 0;
          var 预取 = 是否高清 ? 2 : 3;
          var 塞队 = Promise.resolve();

          function 取一片() {
            if (出过错 || 序 >= 表.length) {
              if (在飞 === 0 && 序 >= 表.length) {
                全部完 += 1;
                if (全部完 === 任务.length && !出过错) {
                  塞队.then(function () {
                    try { if (源.readyState === "open") 源.endOfStream(); } catch (错) {}
                  });
                }
              }
              return;
            }
            var 段 = 表[序];
            var 我 = 序;
            序 += 1;
            在飞 += 1;

            fetch(务.址, { headers: { Range: "bytes=" + 段.起 + "-" + 段.止 } })
              .then(function (回) {
                在飞 -= 1;
                if (!回.ok && 回.status !== 206) throw new Error("片 " + 我 + " " + 回.status);
                return 回.arrayBuffer();
              })
              .then(function (块) {
                塞队 = 塞队.then(function () { return 塞(块); }).catch(报错);
                取一片();
              })
              .catch(function (错) {
                在飞 -= 1;
                报错(错);
              });
          }

          for (var k = 0; k < Math.min(预取, 表.length); k++) 取一片();
        });
      });

      setTimeout(function () {
        if (!出过错 && 视频.readyState < 2) 报错(new Error("等了 40 秒还没出画面"));
      }, 40000);
    });
  }

  /* 走起 */
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", 开工);
  } else {
    开工();
  }
})();
