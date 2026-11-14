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
  var 录像带们 = Array.prototype.slice.call(document.querySelectorAll(".片卡"));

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

  function 开映() {
    var 片 = 清单[当前序];
    画面.innerHTML = "";
    var 播放器;
    if (片.本地) {
      播放器 = document.createElement("video");
      播放器.src = 片.本地;
      播放器.controls = true;
      播放器.autoplay = true;
      播放器.setAttribute("playsinline", "");
      if (片.封面) 播放器.poster = 片.封面;
    } else {
      播放器 = document.createElement("iframe");
      播放器.src = "//player.bilibili.com/player.html?bvid=" + encodeURIComponent(片.B站号) + "&autoplay=1&danmaku=0&high_quality=1";
      播放器.setAttribute("allowfullscreen", "true");
      播放器.setAttribute("allow", "autoplay; fullscreen; picture-in-picture");
      播放器.setAttribute("scrolling", "no");
      播放器.setAttribute("frameborder", "0");
      播放器.title = 片.标题;
    }
    画面.appendChild(播放器);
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
      带.classList.toggle("当前", 带.dataset.编号 === String(片.编号));
    });
    院.dataset.当前 = String(片.编号);
    if (window.history && history.replaceState) {
      history.replaceState(null, "", "?部=" + 片.编号);
    }
  }

  var 开映钮 = document.getElementById("开映钮");
  if (开映钮) 开映钮.addEventListener("click", 开映);

  录像带们.forEach(function (带) {
    带.addEventListener("click", function (事件) {
      事件.preventDefault();
      for (var 序 = 0; 序 < 清单.length; 序++) {
        if (String(清单[序].编号) === 带.dataset.编号) {
          if (序 === 当前序 && 院.dataset.状态 === "映") return;   // 正在放的就是它，不打断
          当前序 = 序;
          填票(清单[序]);
          挂海报(清单[序]);
          开映();
          // 换片后把银幕滚进视野：主区是内部滚动容器，scrollIntoView 会滚它
          画面.scrollIntoView({ behavior: "smooth", block: "center" });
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
})();
