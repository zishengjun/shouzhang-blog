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
  var 测4k = document.getElementById("测4k");
  var 测卡 = document.getElementById("测卡");
  var 测灯 = document.getElementById("测灯");
  var 测题 = document.getElementById("测题");
  var 测说 = document.getElementById("测说");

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
    测4k.hidden = true;
  }

  /* ============================================================
     「测一下能不能出 4K」

     为什么要这个按钮：
       4K 能不能拿到，取决于「你的账号是不是大会员」——
       这个只有 B 站知道，代码猜不出来。与其让用户回去试播、
       对着画质菜单发呆，不如在这里直接问一次，当场给结果。

     测法：拿一部**已知有 4K 源**的片子问 playurl，看返回里最高的轨。
       有 2160 → 你的账号能用 4K
       只有 1080 → 不是大会员（或者没登录）
     ============================================================ */
  async function 测能不能4K() {
    测卡.hidden = false;
    测灯.className = "灯";
    测题.textContent = "正在问 B 站……";
    测说.textContent = "先把缓存清掉，再用你的身份问一次（大概要几秒，解分片表比较慢）。";

    await 问后台({ 要: "清缓存" });
    var 回 = await 问后台({ 要: "取地址", bv: "BV11i421a7K5", 高: 0 });

    if (!回 || 回.错) {
      测灯.className = "灯 差";
      测题.textContent = "测不了";
      测说.textContent = (回 && 回.错) || "扩展没应答";
      return;
    }

    var 档们 = 回.档们 || [];
    var 最高 = 回.高 || 0;
    var 有4K = 档们.indexOf(2160) >= 0 || 最高 >= 2160;

    if (有4K) {
      测灯.className = "灯 好";
      测题.textContent = "能出 4K！";
      测说.innerHTML = "拿到的档位：" + 档们.map(function (h) { return h + "P"; }).join(" · ") +
        "<br>回放映室开映，画质菜单里就能选 <b>2160P</b>。";
      return;
    }

    测灯.className = "灯 差";
    if (!回.带账号) {
      测题.textContent = "没带上账号（mid=0）";
      测说.innerHTML = "B 站把这次请求当成了访客。<br>" +
        "请确认：<b>这个浏览器里登录过 bilibili.com</b>，而且没被无痕模式/广告拦截插件挡掉 Cookie。<br>" +
        "登录好之后点「重新检查」，再来测一次。";
    } else {
      测题.textContent = "账号带上了，但这片最高只有 " + 最高 + "P";
      测说.innerHTML = "档位：" + (档们.map(function (h) { return h + "P"; }).join(" · ") || "(空)") +
        "<br>这说明 <b>你的账号还不是大会员</b> —— B 站的 4K 是会员专属。" +
        "<br>1080P 一样看，不影响。";
    }
  }

  测4k.addEventListener("click", 测能不能4K);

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
      测4k.hidden = false;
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
      /* ★ 必须在这里申请，不能转到后台。
         chrome.permissions.request 要求「有用户手势的页面」，
         service worker 里没有手势，调了会直接失败。
         所以设置页自己申请，申请完再让后台清缓存重取。 */
      var 给 = await chrome.permissions.request({ permissions: ["cookies"] });
      if (!给) {
        说("差", "没有授权",
           "没关系，不影响看片，还是 1080P。想反悔随时点下面的按钮。");
        给权限.hidden = false;
        重查.hidden = false;
        return;
      }
      // 权限变了，上次按「访客身份」缓存的地址就作废了 ——
      // 不清的话会出现「明明授权了还是 1080P」。
      await 问后台({ 要: "清缓存" });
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
      await 问后台({ 要: "清缓存" });
    } catch (错) { /* 本来就没有 */ }
    await 看状态();
  });

  重查.addEventListener("click", 看状态);

  看状态();
})();
