/* ============================================================
   文章里的 B 站视频 —— 装了扩展就用我们自己的播放器
   
   为什么要单独写一个：
     文章正文里的 `@[bilibili](BVxxx)` 渲染成的是 B 站官方 iframe，
     那个播放器**我们控制不了**，永远只有 480P，装了扩展也没用。
     用户明确要求「文章里嵌的 B 站视频不要变回 B 站那个」。
   
     所以：检测到扩展在，就把 iframe 换成自己的 <video> + MSE，
     跟放映室一个路子（直连 B 站，4K 也能出）。
     没装扩展？**不动它**，继续用官方 iframe —— 那条路不占服务器带宽。
   
   为什么不直接复用 放映室.js：
     那个文件是给「放映室」整个页面写的（排片表、票根、场次、
     画质盒……），体积和耦合都太大，拽进文章页会带来一堆用不上的东西。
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

    Array.prototype.forEach.call(框们, function (框, 序) {
      var 源 = 框.getAttribute("src") || "";
      var 匹 = /[?&]bvid=(BV[0-9A-Za-z]{10})/.exec(源);
      if (!匹) return;                       // 不是 B 站视频，别碰

      var bv = 匹[1];
      // 每个框给一个独立的容器，避免多个视频抢同一个 id
      var 位 = document.createElement("div");
      位.className = "媒体框 视频框 自播";
      位.setAttribute("data-自播", 序);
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
    var 视频 = document.createElement("video");
    视频.className = "自播片";
    视频.controls = false;           // 用自己那条控制条
    视频.setAttribute("playsinline", "");
    视频.preload = "auto";
    位.appendChild(视频);
    装条(视频, 位);

    var 状态 = 位.parentNode ? 位 : null;

    问扩展("取地址", { bv: bv, 高: 0 })
      .then(function (外) {
        if (!外 || !外.画面直连) throw new Error("扩展没给地址");
        拼MSE(视频, 外)
          .then(function () { 显示画质(位, 外); })
          .catch(function (错) {
            if (window.console) console.warn("文章视频播放失败：", 错 && 错.message);
            退回官方(bv, 位);
          });
      })
      .catch(function () {
        // 扩展自己都失败（没授权/网络），退回官方
        退回官方(bv, 位);
      });
  }

  function 显示画质(位, 外) {
    var 标 = 位.querySelector(".自播质");
    if (标) {
      标.textContent = (外.清晰 || "高清");
    }
  }

  /* ---------------- 一条极简控制条 ----------------
     文章里不需要放映室那么多东西（排片、上一场下一场都没意义），
     只要有：播放/暂停、进度、时间、音量、全屏。
     ================================================ */
  function 装条(视频, 位) {
    var 条 = document.createElement("div");
    条.className = "自播控";
    /* 图标为什么用 SVG 不用 emoji：
       🔊 这类 emoji 在 KaiTi / 宋体 这些中文字体下会掉进别的字体，
       渲染出来是黑白小方块或者奇怪形状（实测过，用户截图里
       那个音量钮看起来像个喇叭怪）。SVG 是矢量，什么字体环境下都一样。
       播放/暂停两个状态各画一条 path，切换时只换 path，不换元素。 */
    条.innerHTML =
      '<button class="自播钮 放" type="button" aria-label="播放">' +
      '  <svg viewBox="0 0 24 24" aria-hidden="true"><path class="形放" d="M8 5v14l11-7z"/></svg>' +
      '</button>' +
      '<span class="自播路" role="slider" tabindex="0" aria-label="进度">' +
      '  <span class="自播轨"><i></i></span>' +
      '</span>' +
      '<span class="自播时"><b>0:00</b><i>/</i><span>0:00</span></span>' +
      '<span class="自播质">加载中…</span>' +
      '<button class="自播钮 音" type="button" aria-label="静音">' +
      '  <svg viewBox="0 0 24 24" aria-hidden="true">' +
      '    <path d="M4 9v6h4l5 4V5L8 9H4z"/>' +
      '    <path class="音波" d="M16 8.5a4.5 4.5 0 0 1 0 7"/>' +
      '    <path class="音叉" d="M17 4l4 16" style="display:none"/>' +
      '  </svg>' +
      '</button>' +
      '<button class="自播钮 全" type="button" aria-label="全屏">' +
      '  <svg viewBox="0 0 24 24" aria-hidden="true">' +
      '    <path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5" ' +
      '          fill="none" stroke="currentColor" stroke-width="2"/>' +
      '  </svg>' +
      '</button>';
    位.appendChild(条);

    var 放钮 = 条.querySelector(".放");
    var 路 = 条.querySelector(".自播路");
    var 轨 = 条.querySelector(".自播轨 i");
    var 已 = 条.querySelector(".自播时 b");
    var 总 = 条.querySelector(".自播时 span");
    var 音钮 = 条.querySelector(".音");
    var 全钮 = 条.querySelector(".全");

    function 秒字(s) {
      if (!isFinite(s) || s < 0) s = 0;
      var 时 = Math.floor(s / 3600);
      var 分 = Math.floor(s % 3600 / 60);
      var 余 = Math.floor(s % 60);
      return (时 ? 时 + ":" + (分 < 10 ? "0" : "") : "") + 分 +
             ":" + (余 < 10 ? "0" : "") + 余;
    }

    function 刷时间() {
      已.textContent = 秒字(视频.currentTime);
      总.textContent = 秒字(视频.duration);
      var 比 = 视频.duration ? 视频.currentTime / 视频.duration : 0;
      轨.style.width = Math.max(0, Math.min(1, 比)) * 100 + "%";
    }

    function 画放停() {
      // 播放时显示两条竖杠，暂停时显示三角。只换 path 的 d，
      // 不重建元素 —— 重建会让按钮闪一下。
      var 形 = 放钮.querySelector(".形放");
      if (!形) return;
      形.setAttribute("d", 视频.paused
        ? "M8 5v14l11-7z"
        : "M7 5h3.5v14H7zM13.5 5H17v14h-3.5z");
    }

    放钮.addEventListener("click", function () {
      if (视频.paused) { var p = 视频.play(); if (p && p.catch) p.catch(function () {}); }
      else 视频.pause();
    });
    视频.addEventListener("play", 画放停);
    视频.addEventListener("pause", 画放停);
    视频.addEventListener("timeupdate", 刷时间);
    视频.addEventListener("loadedmetadata", 刷时间);

    /* 进度条：点哪儿跳哪儿 */
    路.addEventListener("click", function (事) {
      var 框 = 路.getBoundingClientRect();
      var 比 = (事.clientX - 框.left) / 框.width;
      if (视频.duration) 视频.currentTime = Math.max(0, Math.min(1, 比)) * 视频.duration;
    });

    音钮.addEventListener("click", function () {
      视频.muted = !视频.muted;
      // 静音时把「音波」藏起来、显示一道斜杠，比换 emoji 稳
      var 波 = 音钮.querySelector(".音波");
      var 叉 = 音钮.querySelector(".音叉");
      if (波) 波.style.display = 视频.muted ? "none" : "";
      if (叉) 叉.style.display = 视频.muted ? "" : "none";
    });

    全钮.addEventListener("click", function () {
      if (document.fullscreenElement) document.exitFullscreen();
      else if (位.requestFullscreen) 位.requestFullscreen();
    });

    视频.addEventListener("dblclick", function () {
      if (document.fullscreenElement) document.exitFullscreen();
      else if (位.requestFullscreen) 位.requestFullscreen();
    });

    /* 点画面也能暂停 —— 跟常见播放器一致 */
    视频.addEventListener("click", function () {
      if (视频.paused) { var p = 视频.play(); if (p && p.catch) p.catch(function () {}); }
      else 视频.pause();
    });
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
            // 没分片表就整段拉（短片子也能用，但会很慢）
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

      // 兜底：40 秒一次都没能播，就当失败（让调用方退回 iframe）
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
