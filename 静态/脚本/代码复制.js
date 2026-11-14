/* ============================================================
   正文代码块的「复制」按钮
   ------------------------------------------------------------
   按钮是 JS 动态插进每个 <div class="代码块"> 的右上角，
   不参与 Markdown 渲染，所以旧文章不用重新生成。
   复制用 navigator.clipboard；它只在 https / localhost 下可用，
   所以要留一条 execCommand 的退路（内网 http 访问时用得上）。
   ============================================================ */
(function () {
  "use strict";

  var 块们 = document.querySelectorAll(".帐正文 .代码块");
  if (!块们.length) return;

  function 抓文字(块) {
    // 只取代码本身，别把行号、按钮文字带进去
    var 码 = 块.querySelector("pre code") || 块.querySelector("pre");
    return 码 ? 码.innerText.replace(/\n+$/, "") : "";
  }

  function 退路复制(文字) {
    var 框 = document.createElement("textarea");
    框.value = 文字;
    // 放到屏幕外，别让页面抖一下
    框.style.cssText = "position:fixed;top:-9999px;left:-9999px;opacity:0";
    document.body.appendChild(框);
    框.select();
    var 成 = false;
    try {
      成 = document.execCommand("copy");
    } catch (错) {
      成 = false;
    }
    document.body.removeChild(框);
    return 成;
  }

  function 复制(文字) {
    if (navigator.clipboard && window.isSecureContext) {
      return navigator.clipboard.writeText(文字).then(function () { return true; }, function () {
        return 退路复制(文字);
      });
    }
    return Promise.resolve(退路复制(文字));
  }

  function 变字(钮, 字, 类) {
    钮.textContent = 字;
    钮.classList.add(类);
    clearTimeout(钮._定时);
    钮._定时 = setTimeout(function () {
      钮.textContent = "复制";
      钮.classList.remove(类);
    }, 1800);
  }

  块们.forEach(function (块) {
    var 钮 = document.createElement("button");
    钮.type = "button";
    钮.className = "复制码钮";
    钮.textContent = "复制";
    钮.setAttribute("aria-label", "复制这段代码");

    钮.addEventListener("click", function () {
      if (钮.dataset.忙) return;
      钮.dataset.忙 = "1";
      复制(抓文字(块))
        .then(function (成) {
          if (成) 变字(钮, "已复制", "成");
          else 变字(钮, "复制失败", "败");
        })
        .then(function () {
          delete 钮.dataset.忙;
        });
    });

    块.appendChild(钮);
  });
})();
