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

  // 「我的站点」那一栏
  var 站点 = document.getElementById("站点");
  var 存站点 = document.getElementById("存站点");
  var 站点灯 = document.getElementById("站点灯");
  var 站点说 = document.getElementById("站点说");

  document.getElementById("版本").textContent =
    chrome.runtime.getManifest().version;

  /* ============================================================
     「我的站点」

     扩展要知道「哪个网页有资格调我」—— 否则任何网站都能借用户的
     B 站身份去取流、读大会员状态。原来这个清单写死在 后台.js 里，
     别人部署自己的站点就得改代码重新打包；现在做成一个输入框。

     规范化：没写协议就补 https，去掉末尾斜杠和路径，只留 origin。
     这样用户填 "blog.example.com/" 和 "https://blog.example.com"
     是同一件事，不会因为少个斜杠就「不是本站」。
     ============================================================ */
  function 规范化站点(址) {
    var 原 = String(址 || "").trim();
    if (!原) return "";
    if (!/^https?:\/\//i.test(原)) 原 = "https://" + 原;
    原 = 原.replace(/\/+$/, "");
    try {
      var u = new URL(原);
      if (!u.hostname) return "";
      return u.protocol + "//" + u.host;
    } catch (错) {
      return "";
    }
  }

  function 画站点状态(另附) {
    var 值 = 规范化站点(站点.value);
    if (!值) {
      站点灯.className = "灯 差";
      站点说.textContent = "还没填。现在只有本机（127.0.0.1 / localhost）能用扩展，线上站点调不动它。";
      return;
    }
    站点灯.className = "灯 好";
    站点说.textContent = "只认 " + 值 + " 这一个站点。" + (另附 || "");
  }

  function 读站点() {
    try {
      chrome.storage.local.get({ 站点地址: "" }, function (项) {
        站点.value = (项 && 项.站点地址) || "";
        画站点状态();
      });
    } catch (错) {
      站点说.textContent = "读不到设置：" + String(错);
    }
  }

  站点.addEventListener("input", function () { 画站点状态(); });

  存站点.addEventListener("click", function () {
    var 值 = 规范化站点(站点.value);
    if (String(站点.value).trim() && !值) {
      站点灯.className = "灯 差";
      站点说.textContent = "这个地址看不懂。写成 https://你的域名 这样试试。";
      return;
    }
    try {
      chrome.storage.local.set({ 站点地址: 值 }, function () {
        站点.value = 值;   // 顺手把规范化的结果写回输入框，用户能看到实际存的是什么
        画站点状态(" 已保存，刷新站点页面就生效。");
      });
    } catch (错) {
      站点说.textContent = "保存失败：" + String(错);
    }
  });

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
    测说.textContent = "先把缓存清掉，再用你的身份问一次（大概几秒，解分片表比较慢）。";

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

    /* 把 B 站**实际返回的每一条轨**列出来。
       这是判断问题的第一手材料 —— 只看「最高 1080」没法知道
       是「B 站真没给 4K」还是「给了但我们挑错了」。列出来一眼分清。 */
    var 轨们 = 回.全部轨 || [];
    var 表 = "";
    if (轨们.length) {
      表 = "<div style='margin-top:9px;padding-top:8px;border-top:1px dashed rgba(110,90,60,.2);font-size:12px;line-height:1.75;font-family:Consolas,monospace;color:#6c6257;'>" +
        "<span style='opacity:.7'>B 站实际给了这些轨：</span><br>";
      轨们.forEach(function (t) {
        表 += "&nbsp;" + t.高 + "p &nbsp;" + t.编码 + " &nbsp;" +
              (t.码率 / 1000000).toFixed(2) + " Mbps<br>";
      });
      表 += "</div>";
    }

    // 把关键信息都摆出来，别让用户猜
    var 详情 =
      "<br><span style='opacity:.75'>身份 mid=" + (回.mid || 0) +
      (回.mid ? "（认出来了）" : "（访客）") +
      " · 参数「" + (回.用了参数 || "?") + "」" +
      "<br>B 站说这片支持：" + ((回.支持描述 || []).join(" / ") || "?") + "</span>";

    if (有4K) {
      测灯.className = "灯 好";
      测题.textContent = "能出 4K！";
      测说.innerHTML = "拿到的档位：" +
        档们.map(function (h) { return h + "P"; }).join(" · ") +
        "<br>回放映室开映，画质菜单里就能选 <b>2160P</b>。" + 详情 + 表;
      return;
    }

    测灯.className = "灯 差";
    if (!回.带账号) {
      测题.textContent = "没带上账号（mid=0）";
      测说.innerHTML = "B 站把这次请求当成了访客，所以只给 1080P。<br>" +
        "请确认：<b>这个浏览器里登录过 bilibili.com</b>，" +
        "而且没被无痕模式 / 广告拦截插件挡掉 Cookie。<br>" +
        "登录好之后点「重新检查」，再来测一次。" + 详情 + 表;
    } else {
      测题.textContent = "账号认出来了，但 B 站只给到 " + 最高 + "P";
      测说.innerHTML = "档位：" +
        (档们.map(function (h) { return h + "P"; }).join(" · ") || "(空)") +
        "<br><b>这是 B 站当前的答复，不是本站的问题。</b>" +
        "<br>可能是：这片最高就是 1080P，或者 4K 要更高等级的会员。" +
        详情 + 表;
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
      测4k.hidden = false;   // 这种情况也要能测
      return;
    }
    if (!回.登录) {
      说("差", "浏览器里没有 B 站登录状态",
         "请先在这个浏览器里登录 <b>bilibili.com</b>，再回来点「重新检查」。<br>" +
         "扩展只读你已登录的 Cookie，不会替你登录。");
      撤权限.hidden = false;
      重查.hidden = false;
      测4k.hidden = false;
      return;
    }

    if (回.大会员) {
      说("好", "已接入：" + (回.名 || "你的账号") + "（大会员）",
         "理论上能给到 <b>4K</b>。但「理论」不算数 —— " +
         "点下面「测一下能不能出 4K」，当场问 B 站要一次答案。");
    } else {
      说("好", "已接入：" + (回.名 || "你的账号"),
         "但这个账号<b>不是大会员</b>，所以还是 1080P 封顶 —— " +
         "B 站的 4K 要大会员。");
    }
    撤权限.hidden = false;
    重查.hidden = false;
    // ★ 这里原来漏了：授权成功以后测4k 反而藏起来了，
    //   用户明明最需要这个按钮的时候看不到它。
    测4k.hidden = false;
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
  读站点();
})();
