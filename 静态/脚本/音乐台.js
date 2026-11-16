/* ============================================================
   emo时间 · 深夜音乐台
   ------------------------------------------------------------
   · 本地音频：用 <audio> 放，自己画进度条，唱片转不转跟着真实播放状态走
   · 网易云：外链播放器是跨域 iframe，拿不到它的播放状态，
     所以按 ▶ 时才插入 iframe（auto=1），按 ❚❚ 时整个拿掉 —— 拿掉就等于停
   · 点歌单卡不刷新页面直接换歌，并把地址栏改成 ?首=编号，刷新后还是这首
   ============================================================ */
(function () {
  "use strict";

  var 数据元素 = document.getElementById("播放清单数据");
  var 台 = document.querySelector(".台纸");
  if (!数据元素 || !台) return;

  var 清单 = JSON.parse(数据元素.textContent);
  if (!清单.length) return;

  var 音频 = document.getElementById("台音频");
  var 播放钮 = document.getElementById("播放钮");
  var 外链 = document.getElementById("台外链");
  var 进度区 = document.getElementById("台进度");
  var 进度条 = document.getElementById("进度条");
  var 已放 = document.getElementById("已放");
  var 总长 = document.getElementById("总长");
  var 唱片标 = document.getElementById("唱片标");
  var 磁带们 = Array.prototype.slice.call(document.querySelectorAll(".歌卡"));

  var 当前序 = 0;
  for (var 序 = 0; 序 < 清单.length; 序++) {
    if (String(清单[序].编号) === 台.dataset.当前) 当前序 = 序;
  }

  var 拖动中 = false;

  function 秒转字(秒) {
    if (!isFinite(秒) || 秒 < 0) return "0:00";
    var 分 = Math.floor(秒 / 60);
    var 余 = Math.floor(秒 % 60);
    return 分 + ":" + (余 < 10 ? "0" : "") + 余;
  }

  function 设状态(放着) {
    台.dataset.状态 = 放着 ? "放" : "停";
    播放钮.textContent = 放着 ? "❚❚" : "▶";
    播放钮.setAttribute("aria-label", 放着 ? "暂停" : "播放");
  }

  function 外链说明() {
    外链.innerHTML = "";
    var 说明 = document.createElement("p");
    说明.className = "台外链说明";
    说明.textContent = "网易云外链 · 按唱机上的 ▶ 开始放";
    外链.appendChild(说明);
  }

  function 填歌卡(歌) {
    document.getElementById("歌名").textContent = 歌.歌名;
    document.getElementById("歌手").textContent = 歌.歌手;
    document.getElementById("心情").textContent = 歌.心情;
    document.getElementById("想说").textContent = 歌.想说的话;

    if (歌.封面) {
      唱片标.style.backgroundImage = "url('" + 歌.封面 + "')";
      唱片标.classList.add("有封面");
    } else {
      唱片标.style.backgroundImage = "";
      唱片标.classList.remove("有封面");
    }

    进度区.hidden = !歌.本地;
    已放.textContent = "0:00";
    总长.textContent = "0:00";
    进度条.value = 0;
    if (歌.本地) 外链.innerHTML = "";
    else 外链说明();

    磁带们.forEach(function (带) {
      带.classList.toggle("当前", 带.dataset.编号 === String(歌.编号));
    });
    台.dataset.当前 = String(歌.编号);
    if (window.history && history.replaceState) {
      // 只换 ?首=，把 页= / 心情= 这些原样留着：
      // 换歌以后刷新还是这首，但心情筛选和翻到第几页不该被这一步清掉。
      // 不用 URLSearchParams —— 它会把中文参数名（心情=?心情=）也转成百分号编码，
      // 地址栏变成 ?%E9%A6%96=28 这种看不懂的样子，没必要。
      var 留下 = location.search.replace(/^[?]/, "").split("&").filter(function (对) {
        if (!对) return false;
        var 键 = 对.split("=")[0];
        return 键 !== "首" && 键 !== encodeURIComponent("首");
      });
      留下.push("首=" + encodeURIComponent(歌.编号));
      history.replaceState(null, "", "?" + 留下.join("&"));
    }
  }

  function 放() {
    var 歌 = 清单[当前序];
    if (歌.本地) {
      if (音频.getAttribute("src") !== 歌.本地) 音频.src = 歌.本地;
      var 结果 = 音频.play();
      if (结果 && 结果.catch) 结果.catch(function () { 设状态(false); });
    } else {
      外链.innerHTML = "";
      var 框 = document.createElement("iframe");
      框.src = "//music.163.com/outchain/player?type=2&id=" + encodeURIComponent(歌.网易云) + "&auto=1&height=66";
      框.setAttribute("allow", "autoplay");
      框.setAttribute("frameborder", "0");
      框.title = "网易云音乐播放器";
      外链.appendChild(框);
      设状态(true);
    }
  }

  function 停() {
    var 歌 = 清单[当前序];
    音频.pause();
    if (!歌.本地) 外链说明();
    设状态(false);
  }

  function 换到(序号, 接着放) {
    停();
    音频.removeAttribute("src");
    音频.load();
    当前序 = (序号 + 清单.length) % 清单.length;
    填歌卡(清单[当前序]);
    if (接着放) 放();
  }

  播放钮.addEventListener("click", function () {
    if (台.dataset.状态 === "放") 停();
    else 放();
  });

  document.getElementById("上一首").addEventListener("click", function () {
    换到(当前序 - 1, 台.dataset.状态 === "放");
  });
  document.getElementById("下一首").addEventListener("click", function () {
    换到(当前序 + 1, 台.dataset.状态 === "放");
  });

  磁带们.forEach(function (带) {
    带.addEventListener("click", function (事件) {
      事件.preventDefault();
      for (var 序 = 0; 序 < 清单.length; 序++) {
        if (String(清单[序].编号) === 带.dataset.编号) {
          // 点的就是正在放的那首：当作暂停 / 继续
          if (序 === 当前序) {
            if (台.dataset.状态 === "放") 停();
            else 放();
          } else {
            换到(序, true);
          }
          return;
        }
      }
    });
  });

  // ---- 本地音频的状态同步：唱片转不转，以真实播放为准
  音频.addEventListener("play", function () { 设状态(true); });
  音频.addEventListener("pause", function () { 设状态(false); });
  音频.addEventListener("ended", function () { 换到(当前序 + 1, 清单.length > 1); });
  音频.addEventListener("loadedmetadata", function () { 总长.textContent = 秒转字(音频.duration); });
  音频.addEventListener("timeupdate", function () {
    已放.textContent = 秒转字(音频.currentTime);
    if (!拖动中 && 音频.duration) 进度条.value = Math.round(音频.currentTime / 音频.duration * 1000);
  });

  进度条.addEventListener("input", function () {
    拖动中 = true;
    if (音频.duration) 已放.textContent = 秒转字(进度条.value / 1000 * 音频.duration);
  });
  进度条.addEventListener("change", function () {
    拖动中 = false;
    if (音频.duration) 音频.currentTime = 进度条.value / 1000 * 音频.duration;
  });

  // ---- 按心情筛歌单：现在是服务端筛的（?心情=），这里不再藏卡片。
  //      歌单四百多首、一页只铺 24 张，在浏览器里 hidden 只能藏掉当前这一页，
  //      翻到下一页又全冒出来 —— 那是假筛选。索引贴和目录都已经是链接了。

  // 空格键 = 播放 / 暂停（输入框里打字时不抢）
  // 守卫：这个脚本会随 SPA 换页重跑（书页.js 每次重插页面脚本），
  // document 上的监听不会自动消失，不加守卫的话每进一次 emo 页就多一个，
  // 最后按一次空格触发好几次。用 window 上的标记认「只挂一次」。
  // 监听里现找一个可见的播放钮，换页以后旧的 DOM 没了也不会报错。
  if (!window.__音乐台_空格已挂) {
    window.__音乐台_空格已挂 = true;
    document.addEventListener("keydown", function (事件) {
      var 目标 = 事件.target;
      if (事件.code !== "Space" || /INPUT|TEXTAREA|BUTTON/.test(目标.tagName)) return;
      var 钮 = document.getElementById("播放钮");
      if (!钮) return;                    // 当前页不是音乐台，不管
      事件.preventDefault();
      钮.click();
    });
  }
})();
