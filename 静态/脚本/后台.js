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
})();
