/*
 * 设置.js —— 设置页的逻辑
 *
 * 页面只有一件事要保证：**授权是用户自己点的**。
 *   chrome.permissions.request 必须在「用户手势」的调用栈里，
 *   不能在页面加载时自动调 —— 那样浏览器会直接拒绝。
 *   所以这里只在按钮的 click 里申请。
 */
(function () {
  "use strict";

  var 账号灯 = document.getElementById("账号灯");
  var 账号题 = document.getElementById("账号题");
  var 账号说 = document.getElementById("账号说");
  var 给权限 = document.getElementById("给权限");
  var 撤权限 = document.getElementById("撤权限");
  var 重查 = document.getElementById("重查");

  document.getElementById("版本").textContent =
    chrome.runtime.getManifest().version;

  function 说(灯状态, 题, 体) {
    账号灯.className = "灯 " + 灯状态;
    账号题.textContent = 题;
    账号说.innerHTML = 体;
  }

  function 收按钮() {
    给权限.hidden = true;
    撤权限.hidden = true;
    重查.hidden = true;
  }

  async function 看状态() {
    收按钮();
    var 有权限 = false;
    try {
      有权限 = await chrome.permissions.contains({ permissions: ["cookies"] });
    } catch (错) {
      说("差", "查不了权限", String(错));
      return;
    }

    if (!有权限) {
      说("差", "还没接入账号",
         "现在最高 <b>1080P</b>，直连照常工作。<br>" +
         "想看到 4K 的话，点下面的按钮授权。");
      给权限.hidden = false;
      重查.hidden = false;
      return;
    }

    // 有权限：问账号
    var 回 = await 问后台({ 要: "状态" });
    if (!回 || 回.错) {
      说("差", "问不到后台", (回 && 回.错) || "扩展刚装好时可能还没起来，点「重新检查」");
      重查.hidden = false;
      撤权限.hidden = false;
      return;
    }
    if (!回.登录) {
      说("差", "浏览器里没有 B 站登录状态",
         "请先在这个浏览器里登录 <b>bilibili.com</b>，再回来点「重新检查」。<br>" +
         "扩展只读你已登录的 Cookie，不会替你登录。");
      撤权限.hidden = false;
      重查.hidden = false;
      return;
    }

    if (回.大会员) {
      说("好", "已接入：" + (回.名 || "你的账号") + "（大会员）",
         "这片最高能给到 <b>4K</b>。放映室打开时会自动问一次。");
    } else {
      说("好", "已接入：" + (回.名 || "你的账号"),
         "但这个账号<b>不是大会员</b>，所以还是 1080P 封顶 —— " +
         "B 站的 4K 要大会员。");
    }
    撤权限.hidden = false;
    重查.hidden = false;
  }

  function 问后台(消息) {
    return new Promise(function (好) {
      try {
        chrome.runtime.sendMessage(消息, function (回) {
          var 错 = chrome.runtime.lastError;
          if (错) { 好({ 错: String(错.message || 错) }); return; }
          好(回);
        });
      } catch (错) {
        好({ 错: String(错) });
      }
    });
  }

  给权限.addEventListener("click", async function () {
    给权限.disabled = true;
    try {
      // 必须在 click 的调用栈里，不能包在 setTimeout 里
      var 给 = await chrome.permissions.request({ permissions: ["cookies"] });
      if (!给) {
        说("差", "没有授权",
           "没关系，不影响看片，还是 1080P。想反悔随时点下面的按钮。");
        给权限.hidden = false;
        重查.hidden = false;
        return;
      }
    } catch (错) {
      说("差", "授权失败", String(错));
      给权限.hidden = false;
      return;
    } finally {
      给权限.disabled = false;
    }
    await 看状态();
  });

  撤权限.addEventListener("click", async function () {
    try {
      await chrome.permissions.remove({ permissions: ["cookies"] });
    } catch (错) { /* 本来就没有 */ }
    await 看状态();
  });

  重查.addEventListener("click", 看状态);

  看状态();
})();
