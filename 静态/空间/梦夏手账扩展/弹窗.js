/*
 * 弹窗.js —— 工具栏那个小面板的逻辑
 *
 * 跟 设置.js 的区别：
 *   设置页是「一次性配置」的地方，占一整屏；
 *   弹窗是「点开看一眼现在什么状态」的地方，要短。
 *   所以弹窗只显示三样：直连在不在、账号接没接、测一下能不能 4K。
 *
 * 权限申请还是得在**有用户手势的页面**里做，
 * 弹窗里点按钮正好算，所以这里可以直接 request。
 */
(function () {
  "use strict";

  var 账号灯 = document.getElementById("账号灯");
  var 账号题 = document.getElementById("账号题");
  var 账号说 = document.getElementById("账号说");
  var 给权限 = document.getElementById("给权限");
  var 撤权限 = document.getElementById("撤权限");
  var 测4k = document.getElementById("测4k");
  var 硬刷新 = document.getElementById("硬刷新");
  var 测框 = document.getElementById("测框");
  var 打开设置 = document.getElementById("打开设置");

  document.getElementById("版本").textContent =
    chrome.runtime.getManifest().version;

  function 问后台(消息) {
    return new Promise(function (好) {
      try {
        chrome.runtime.sendMessage(消息, function (回) {
          var 错 = chrome.runtime.lastError;
          if (错) { 好({ 错: String(错.message || 错) }); return; }
          好(回 || {});
        });
      } catch (错) {
        好({ 错: String(错) });
      }
    });
  }

  function 说(灯状, 题, 体) {
    账号灯.className = "灯 " + 灯状;
    账号题.textContent = 题;
    账号说.innerHTML = 体;
  }

  function 收按钮() {
    给权限.hidden = true;
    撤权限.hidden = true;
    测4k.hidden = true;
  }

  /* ---------------- 看现在什么状态 ---------------- */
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
      说("差", "没接账号",
         "现在最高 <b>1080P</b>，直连照常。<br>" +
         "想看到 4K 就点下面的按钮（B 站的 4K 要大会员）。");
      给权限.hidden = false;
      测4k.hidden = false;
      return;
    }

    var 回 = await 问后台({ 要: "状态" });
    if (回.错) {
      说("差", "后台没应答", (回.错 || "") + "<br>重开一下面板试试。");
      撤权限.hidden = false;
      测4k.hidden = false;
      return;
    }

    if (!回.登录) {
      说("醒", "浏览器里没登录 B 站",
         "先登录 <b>bilibili.com</b>，再回来看。<br>扩展不会替你登录。");
      撤权限.hidden = false;
      测4k.hidden = false;
      return;
    }

    if (回.大会员) {
      说("好", "已接：" + (回.名 || "你的账号"),
         "<b>大会员</b>，片子能到 4K。点下面测一下。");
    } else {
      说("好", "已接：" + (回.名 || "你的账号"),
         "不是大会员，所以还是 1080P 封顶。");
    }
    撤权限.hidden = false;
    测4k.hidden = false;
  }

  /* ---------------- 测能不能出 4K ---------------- */
  async function 测能不能4K() {
    测框.hidden = false;
    测框.innerHTML = "正在问 B 站……";
    测4k.disabled = true;

    await 问后台({ 要: "清缓存" });
    var 回 = await 问后台({ 要: "取地址", bv: "BV11i421a7K5", 高: 0 });
    测4k.disabled = false;

    if (回.错) {
      测框.innerHTML = "<b>测不了</b><br>" + 回.错;
      return;
    }

    var 档们 = 回.档们 || [];
    var 最高 = 回.高 || 0;
    var 有4K = 档们.indexOf(2160) >= 0 || 最高 >= 2160;

    // 轨道清单：一眼看清 B 站到底给了什么
    var 轨们 = (回.全部轨 || []).slice(0, 8).map(function (t) {
      return "<span>" + t.高 + "p &nbsp;" + t.编码 + " &nbsp;" +
             (t.码率 / 1000000).toFixed(2) + " Mbps</span>";
    }).join("");

    var 详情 = "<br><span style='opacity:.72'>mid=" + (回.mid || 0) +
      " · " + (回.用了参数 || "?") + "</span>";

    if (有4K) {
      测框.innerHTML = "<b>能出 4K！</b> 档位：" +
        档们.map(function (h) { return h + "P"; }).join(" · ") +
        "<br>回放映室开映，画质菜单里能选 <b>2160P</b>。" + 详情 +
        "<div class='轨们'>" + 轨们 + "</div>";
      return;
    }

    if (!回.带账号) {
      测框.innerHTML = "<b>没带上账号（mid=0）</b><br>" +
        "B 站按访客给的，只有 1080P。确认这个浏览器登录过 bilibili.com。" +
        "<div class='轨们'>" + 轨们 + "</div>";
    } else {
      测框.innerHTML = "<b>账号认出来了，但只给到 " + 最高 + "P</b><br>" +
        "这是 B 站的答复，不是本站的问题。" +
        "<div class='轨们'>" + 轨们 + "</div>";
    }
  }

  /* ---------------- 按钮 ---------------- */
  给权限.addEventListener("click", async function () {
    给权限.disabled = true;
    try {
      // 必须在 click 里直接调，弹窗本身就有用户手势
      var 给 = await chrome.permissions.request({ permissions: ["cookies"] });
      if (!给) {
        说("差", "没授权", "不影响看片，还是 1080P。随时可以点下面的按钮改。");
        给权限.hidden = false;
        测4k.hidden = false;
        return;
      }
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
    测框.hidden = true;
    await 看状态();
  });

  测4k.addEventListener("click", 测能不能4K);

  /* ============================================================
     「清缓存并硬刷新」

     为什么要这个：
       改完站里的 JS/CSS，浏览器常常还用缓存里那份旧的，
       用户看到「明明改了却没变」。手动按 Ctrl+F5 能解决，
       但一是要记得按，二是手机上根本没有这个组合键。
       所以做成一个按钮，让人不用记。

     怎么做到「真的清掉」：
       · chrome.browsingData.remove 清这个站（不是整个浏览器）的
         cache / cacheStorage，粒度到 origin，别的地方不受影响
       · 再把这个 tab 重新 load。重新加载时它会去服务器拿新文件，
         因为缓存刚刚清掉了

     为什么需要 browsingData 权限：
       这是唯一能主动清 HTTP 缓存的扩展接口。清单里放在
       optional_permissions 之外 —— 它不涉及隐私数据（只是清缓存，
       读不到任何浏览记录），所以安装时就带上，不用再让用户多走一步。
     ============================================================ */
  硬刷新.addEventListener("click", async function () {
    var 原字 = 硬刷新.textContent;
    硬刷新.disabled = true;
    硬刷新.textContent = "清着……";
    try {
      // 先问当前是哪个标签页 —— 只清这个站的缓存，不碰别人的
      var 页们 = await chrome.tabs.query({ active: true, currentWindow: true });
      var 页 = 页们 && 页们[0];

      if (页 && 页.url && /^https?:/i.test(页.url)) {
        var 源 = new URL(页.url).origin;

        // 清这个站的 HTTP 缓存 + CacheStorage（Service Worker 缓存也在这）
        await chrome.browsingData.remove(
          { origins: [源] },
          { cache: true, cacheStorage: true }
        );

        // 清完再刷新。reload(true) 的『硬』是靠上面的清缓存实现的 ——
        // 扩展没有直接对应 Ctrl+F5 的接口，先清再load 效果一样。
        await chrome.tabs.reload(页.id, { bypassCache: true });
      } else {
        // 当前页不是网站（比如扩展页、设置页），就给所有本站标签刷新
        var 都们 = await chrome.tabs.query({});
        for (var i = 0; i < 都们.length; i++) {
          var t = 都们[i];
          if (!t.url) continue;
          if (/^https?:\/\/(127\.0\.0\.1|localhost|zishumengxia\.xyz)/.test(t.url)) {
            await chrome.tabs.reload(t.id, { bypassCache: true });
          }
        }
      }

      硬刷新.textContent = "好了";
      setTimeout(function () {
        硬刷新.textContent = 原字;
        硬刷新.disabled = false;
      }, 1200);
    } catch (错) {
      硬刷新.textContent = "没刷成";
      硬刷新.disabled = false;
      测框.hidden = false;
      测框.innerHTML = "<b>清缓存失败</b><br>" + String(错 && 错.message || 错) +
        "<br>手动按 <b>Ctrl + F5</b> 也行。";
    }
  });

  打开设置.addEventListener("click", function (事) {
    事.preventDefault();
    chrome.runtime.openOptionsPage();
  });

  看状态();
})();
