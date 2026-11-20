/* 写作后台的零碎交互 */
(function () {
  "use strict";

  // 消息提示 4 秒后自己消失
  var 堆 = document.querySelector(".提示堆");
  if (堆) {
    setTimeout(function () {
      堆.style.transition = "opacity .3s, transform .3s";
      堆.style.opacity = "0";
      堆.style.transform = "translateY(-6px)";
      setTimeout(function () {
        堆.remove();
      }, 320);
    }, 4000);
  }

  // 列表页上点状态按钮就切换发布，不刷新页面
  document.querySelectorAll(".切换发布").forEach(function (钮) {
    钮.addEventListener("click", function () {
      var 编号 = 钮.dataset.编号;
      var 原字 = 钮.textContent.trim();

      钮.disabled = true;
      fetch("/写/文章/" + 编号 + "/切换/", {
        method: "POST",
        headers: { "X-CSRFToken": 取CSRF() },
      })
        .then(function (r) {
          return r.json();
        })
        .then(function (数据) {
          if (数据.ok) {
            钮.textContent = 数据.已发布 ? "已发布" : "草稿";
            if (数据.已发布) {
              钮.style.background = "#eafaf3";
              钮.style.borderColor = "#c6efdd";
              钮.style.color = "#1a7f5a";
            } else {
              钮.style.background = "";
              钮.style.borderColor = "";
              钮.style.color = "";
            }
          } else {
            钮.textContent = 原字;
          }
        })
        .catch(function () {
          钮.textContent = 原字;
        })
        .finally(function () {
          钮.disabled = false;
        });
    });
  });

  function 取CSRF() {
    var 枚 = document.cookie.split("; ");
    for (var i = 0; i < 枚.length; i += 1) {
      if (枚[i].indexOf("csrftoken=") === 0) return 枚[i].slice(10);
    }
    // cookie 里没有就从表单里找
    var 藏 = document.querySelector('input[name="csrfmiddlewaretoken"]');
    return 藏 ? 藏.value : "";
  }

  // ------------------------------------------------------------ 手机上的抽屉菜单
  // 桌面是左边一整列侧栏，手机上没那一列，十几个菜单项横着铺在顶上
  // 会把屏幕撑到一千多像素宽（整页左右晃）。所以手机上收成一个左侧抽屉：
  //   点汉堡键 / 从屏幕左边缘往右滑 → 拉出来；点遮罩 / 往左滑 / Esc → 收起。
  // 样式在 后台.css 的 max-width:860px 段里。
  (function () {
    var 体 = document.querySelector(".后台体");
    var 键 = document.querySelector(".顶菜单");
    var 幕 = document.querySelector(".菜单幕");
    var 抽屉 = document.querySelector(".后侧栏");
    if (!体 || !键 || !抽屉) return;

    function 是手机() { return window.innerWidth <= 860; }

    function 开(要开) {
      体.classList.toggle("菜单开着", 要开);
      // body 上也挂一份：给不支持 :has() 的老浏览器用 ——
      // 抽屉开着时音乐小邮票/播放条要 display:none 让位（见 后台.css），
      // 那条规则按 body.抽屉开着 兜底。
      document.body.classList.toggle("抽屉开着", 要开);
      键.setAttribute("aria-expanded", 要开 ? "true" : "false");
      // 抽屉开了就别让底下的内容跟着滚（手机上很好用）
      document.body.style.overflow = 要开 && 是手机() ? "hidden" : "";
    }

    键.addEventListener("click", function () {
      开(!体.classList.contains("菜单开着"));
    });

    if (幕) 幕.addEventListener("click", function () { 开(false); });

    document.addEventListener("keydown", function (事) {
      if (事.key === "Escape") 开(false);
    });

    // 点了菜单里的链接先收起，别让跳转前那一下还开着
    抽屉.addEventListener("click", function (事) {
      if (事.target.closest("a")) 开(false);
    });

    // ---- 手势：从左边往右滑拉出来，在抽屉上往左滑收起
    // 阈值 60px 且横向位移要明显大于纵向，免得上下滚动时误触
    var 起X = 0, 起Y = 0, 在滑 = false;

    document.addEventListener("touchstart", function (事) {
      if (!是手机() || 事.touches.length !== 1) return;
      var 指 = 事.touches[0];
      起X = 指.clientX;
      起Y = 指.clientY;
      // 只在「屏幕左边缘 28px 内」起手才算拉抽屉，否则正常滚页面
      在滑 = !体.classList.contains("菜单开着") && 起X < 28;
    }, { passive: true });

    document.addEventListener("touchmove", function (事) {
      if (!在滑 || 事.touches.length !== 1) return;
      var 指 = 事.touches[0];
      var 横 = 指.clientX - 起X;
      var 纵 = 指.clientY - 起Y;
      if (横 > 60 && Math.abs(横) > Math.abs(纵) * 1.5) {
        在滑 = false;
        开(true);
      }
    }, { passive: true });

    document.addEventListener("touchend", function () { 在滑 = false; }, { passive: true });

    // 抽屉上往左滑 = 收起
    var 抽屉起X = 0;
    抽屉.addEventListener("touchstart", function (事) {
      if (!是手机() || 事.touches.length !== 1) return;
      抽屉起X = 事.touches[0].clientX;
    }, { passive: true });
    抽屉.addEventListener("touchend", function (事) {
      if (!是手机() || !事.changedTouches.length) return;
      if (抽屉起X - 事.changedTouches[0].clientX > 60) 开(false);
    }, { passive: true });

    // 转成宽屏时把状态清掉，不然桌面会受影响
    window.addEventListener("resize", function () {
      if (!是手机()) 开(false);
    });
  })();
})();
