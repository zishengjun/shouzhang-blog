/* ============================================================
   留言板（2026-11-26）

   这点脚本只做两件事，都很小但都影响手感：
     1. 写字的时候实时显示「还可以写多少字」，快满的时候变红。
        不显示的话，人写到 300 字被服务端打回来，那一段就白写了 ——
        所以 textarea 上还有 maxlength 兜底，这个计数器是提前预警。
     2. 提交时把按钮按下去、转成「正在贴…」，防止手快点两下投出两张。
        （服务端也有一分钟 3 张的限制，但那是兜底，体验上应该先挡住。）
   ============================================================ */
(function () {
  "use strict";

  var 表单 = document.getElementById("写表单");
  if (!表单) return;   // 没登录的时候没有表单，直接退出

  var 区 = 表单.querySelector(".写区");
  var 计数 = document.getElementById("写字数");
  var 钮 = 表单.querySelector(".写钮");
  var 上限 = parseInt(区 && 区.getAttribute("maxlength"), 10) || 300;

  /* 字数：按「字符」算，不是字节。中文一个字算一个，
     这样和用户心里的「写了多少字」一致。 */
  function 刷新字数() {
    if (!区 || !计数) return;
    var 长 = Array.from(区.value).length;
    计数.textContent = 长 + " / " + 上限;
    // 剩下不到 20 个字就变红提醒
    计数.dataset.满 = 长 >= 上限 - 20 ? "1" : "0";
  }

  if (区) {
    区.addEventListener("input", 刷新字数);
    刷新字数();
  }

  /* 提交锁：只锁一次，不真的改 action ——
     如果因为校验没过又被服务端退回，页面会重新加载，锁自然就解了。
     为什么不用 disabled：disabled 的按钮在表单提交时不会有问题，
     但有些浏览器会因为按钮 disabled 而不带 name，这里无所谓，
     不过用 CSS 的「正在贴」状态更安全，也能保留点击语义。 */
  var 已交 = false;
  表单.addEventListener("submit", function (事) {
    if (已交) {
      事.preventDefault();
      return;
    }
    // 内容空的就交给浏览器自己的 required 拦，不在这儿重复判断
    if (区 && !区.value.trim()) return;
    已交 = true;
    if (钮) {
      钮.dataset.忙 = "1";
      钮.textContent = "正在贴…";
    }
  });

  /* 从别的页面回来时（浏览器「后退」会恢复表单内容），
     把按钮状态重置 —— 不然会一直是「正在贴…」。 */
  window.addEventListener("pageshow", function (事) {
    if (!事.persisted) return;
    已交 = false;
    if (钮) {
      钮.dataset.忙 = "";
      钮.textContent = "贴上纸条";
    }
    刷新字数();
  });
})();
