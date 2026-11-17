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

  function 播高清(片, 容器) {
    var 播放器 = document.createElement("video");
    播放器.controls = true;
    播放器.autoplay = true;
    播放器.setAttribute("playsinline", "");
    if (片.封面) 播放器.poster = 片.封面;
    容器.appendChild(播放器);

    // 画质小标，让人一眼看到现在是多少 P
    var 标 = document.createElement("span");
    标.className = "院清晰";
    标.textContent = "加载中…";
    容器.appendChild(标);

    var 失败 = function (为什么) {
      if (window.console) console.warn("高清取流失败：", 为什么);
      // 回落官方 iframe（480P，但能看）
      容器.innerHTML = "";
      挂官方播放器(片, 容器);
    };

    fetch(取流前缀 + encodeURIComponent(片.B站号) + "/", { credentials: "same-origin" })
      .then(function (回) {
        if (!回.ok) throw new Error("取流接口 " + 回.status);
        return 回.json();
      })
      .then(function (包) {
        if (!包.画面) throw new Error(包.错 || "没有画面轨道");
        标.textContent = 包.清晰 || "高清";
        return 拼MSE(播放器, 包);
      })
      .catch(function (错) { 失败(错 && 错.message); });

    /* 用 MSE 把画面轨和声音轨拼进同一个 <video>。
       ===== 核心难点：MSE 只能吃「完整分片」=====
       B 站高清是分片 MP4（ftyp + moov + sidx + [moof+mdat]×N）。
       appendBuffer 必须一次吃下一条完整的 moof+mdat；
       按固定字节数硬切会把分片切散，浏览器直接报
       "Failed to execute 'appendBuffer'"（实测踩过）。
       所以后端把 sidx 里的分片表算好一起给过来，这里照着表一片片取。
       这样既不用整段下载（48MB 要等很久），也不会切碎。 */
    function 拼MSE(视频, 包) {
      if (!window.MediaSource && !window.ManagedMediaSource) {
        throw new Error("浏览器不支持 MediaSource");
      }
      var MSE = window.MediaSource || window.ManagedMediaSource;
      var 源 = new MSE();
      视频.src = URL.createObjectURL(源);

      return new Promise(function (好, 坏) {
        var 出过错 = false;
        var 能播了 = false;

        function 报错(错) {
          if (出过错) return;
          出过错 = true;
          坏(错);
        }

        视频.addEventListener("canplay", function () {
          if (!能播了 && !出过错) { 能播了 = true; 好(); }
        });

        源.addEventListener("sourceopen", function () {
          var 任务 = [];
          if (包.画面) 任务.push({ 名: "画面", 址: 包.画面, 片: 包.画面片 || [] });
          if (包.声音) 任务.push({ 名: "声音", 址: 包.声音, 片: 包.声音片 || [] });
          if (!任务.length) return 报错(new Error("没有轨道"));

          var 全部完 = 0;

          任务.forEach(function (务) {
            /* 画面用什么 codec，取决于后端选的是哪条轨（编码字段）。
               B 站同一分辨率有 H.265 / H.264 / AV1 三种，很多浏览器
               MSE 不支持 H.265，写错 codec 串会在 appendBuffer 时直接报错。 */
            var 型;
            if (务.名 === "画面") {
              var 编 = 包.编码 || "avc1";
              if (编 === "hev1") 型 = 'video/mp4; codecs="hev1.1.6.L120.90"';
              else if (编 === "av01") 型 = 'video/mp4; codecs="av01.0.08M.08"';
              else 型 = 'video/mp4; codecs="avc1.640028"';
            } else {
              型 = 'audio/mp4; codecs="mp4a.40.2"';
            }
            if (!MSE.isTypeSupported || !MSE.isTypeSupported(型)) {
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

            /** 追加一段，等 updateend */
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
                  塞坏(new Error(务.名 + " 追加失败（分片被切碎？）"));
                }
                缓冲.addEventListener("updateend", 成);
                缓冲.addEventListener("error", 败);
                缓冲.appendBuffer(数据);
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
               「塞进缓冲」还是要排队。 */
            var 序 = 0;
            var 在途 = 0;
            var 预取数 = 3;          // 同时抓 3 片
            var 塞队 = Promise.resolve();   // 追加要串行

            function 取一片() {
              if (出过错 || 序 >= 表.length) {
                if (在途 === 0 && 序 >= 表.length) {
                  全部完 += 1;
                  if (全部完 === 任务.length && !出过错) {
                    // 全部下完才允许 endOfStream
                    塞队.then(function () {
                      try { if (源.readyState === "open") 源.endOfStream(); } catch (错) { /* 已结束 */ }
                    });
                  }
                }
                return;
              }
              var 段 = 表[序];
              var 我 = 序;
              序 += 1;
              在途 += 1;

              /* 范围走查询参数，不走 Range 头 ——
                 线上前面有 nginx，Range 头会被吃掉，导致每个分片请求
                 都拖回整个文件（实测：19.8MB / 46 秒）。
                 用 ?起=&止= 把范围写进 URL，中间层没法忽略它。 */
              取(段, 我).then(function (块) {
                在途 -= 1;
                // 排队追加，保证顺序
                塞队 = 塞队.then(function () { return 塞(块); }).catch(报错);
                取一片();   // 立刻补一片
              }).catch(function (错) {
                在途 -= 1;
                报错(错);
              });
            }

            function 取(段, 序名) {
              var 址 = 务.址 + (务.址.indexOf("?") >= 0 ? "&" : "?") +
                "起=" + 段.起 + "&止=" + 段.止;
              return fetch(址, { credentials: "same-origin" }).then(function (回) {
                if (!回.ok && 回.status !== 206) throw new Error(务.名 + " 片 " + 序名 + " " + 回.status);
                return 回.arrayBuffer();
              });
            }

            // 先起 预取数 个，之后每个完成后自动补
            for (var k = 0; k < Math.min(预取数, 表.length); k++) 取一片();
          });
        });

        /* 兜底：真等不到就回落 official iframe。
           注意别误杀 —— 用户反馈「播一会儿自己跳回 B 站 360P」，
           除了长度线上的 Range 问题，这个超时钩子也有嫌疑：
           播放中途缓冲耗尽时 readyState 会暂时掉下来，
           如果这时候正好撞上计时器，就会被判成失败。
           所以判据改成「一直没开播过」（从来没到过 readyState>=2）。 */
        var 开播过 = false;
        视频.addEventListener("playing", function () { 开播过 = true; }, { once: true });
        setTimeout(function () {
          if (!开播过 && 视频.readyState < 2 && !出过错) 报错(new Error("超时"));
        }, 25000);
      });
    }
  }

  function 挂官方播放器(片, 容器) {
    var 播放器 = document.createElement("iframe");
    播放器.src = "//player.bilibili.com/player.html?bvid=" + encodeURIComponent(片.B站号) + "&autoplay=1&danmaku=0&high_quality=1";
    播放器.setAttribute("allowfullscreen", "true");
    播放器.setAttribute("allow", "autoplay; fullscreen; picture-in-picture");
    播放器.setAttribute("scrolling", "no");
    播放器.setAttribute("frameborder", "0");
    播放器.title = 片.标题;
    容器.appendChild(播放器);
  }

  function 开映() {
    var 片 = 清单[当前序];
    画面.innerHTML = "";
    if (片.本地) {
      var 播放器 = document.createElement("video");
      播放器.src = 片.本地;
      播放器.controls = true;
      播放器.autoplay = true;
      播放器.setAttribute("playsinline", "");
      if (片.封面) 播放器.poster = 片.封面;
      画面.appendChild(播放器);
    } else if (片.B站号) {
      // B 站的片：先试 1080P（本站代理），取不到再回落官方 iframe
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
    if (window.history && history.replaceState) {
      history.replaceState(null, "", "?部=" + 片.编号);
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

  录像带们.forEach(function (带) {
    带.addEventListener("click", function (事件) {
      事件.preventDefault();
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
    });
  });

  // ---- 按片单筛海报：上面的索引贴和右边的目录是同一组开关，点哪个都一起亮
  var 片单签们 = Array.prototype.slice.call(document.querySelectorAll("[data-片单]")).filter(function (元素) {
    return 元素.tagName === "BUTTON";
  });
  片单签们.forEach(function (签) {
    签.addEventListener("click", function () {
      var 选的 = 签.dataset.片单;
      片单签们.forEach(function (别的) { 别的.classList.toggle("当前", 别的.dataset.片单 === 选的); });
      录像带们.forEach(function (带) {
        带.hidden = !!选的 && 带.dataset.片单 !== 选的;
      });
    });
  });

  // 进来先按浏览器里记的把「已映」章盖上
  画看过();
})();
