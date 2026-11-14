/* ============================================================
   写文章的本地自动保存（防丢稿）
   ------------------------------------------------------------
   为什么单独做一个：草稿功能本来就有（「立即发布」关掉就是草稿，存进数据库），
   但那只在你点了保存之后才生效。真正会丢稿的场景是：

     · 写了两千字，手滑按了刷新 / 关了标签页
     · 浏览器崩了、电脑断电
     · 网络断了，点保存转圈然后失败

   这些情况下数据库里什么都没有。所以这里每隔几秒把
   「标题 + 正文 + 标签 + 摘要」存一份到浏览器本地（localStorage），
   下次打开同一篇文章时提示「上次还有没保存的内容，要恢复吗」。

   为什么用 localStorage 而不是定时往服务器提交：
     定时提交会产生一堆无意义的草稿版本，而且网络一断就堆失败请求。
     本地存是零成本、零风险的兜底。要真保存还是得点按钮。
   ============================================================ */
(function () {
  "use strict";

  var 编辑器 = window.写文章编辑器;
  var 标题框 = document.querySelector('input[name="标题"]');
  if (!编辑器 || !标题框) return;

  // 用「哪篇文章」当存储键：新建是 new，编辑是 post-<id>
  // 从网址里取，避免和别的页面串
  var 键径 = location.pathname;
  var 键 = "写稿暂存:" + 键径;

  var 状态条 = null;      // 「已自动保存 14:32」那行小字
  var 最后存的内容 = null;
  var 定时器 = null;
  var 保存中 = false;

  /* ---------------------------------------------------------- 取当前内容 */
  function 现在的内容() {
    return {
      标题: 标题框.value,
      正文: 编辑器.getValue(),
      标签: (document.querySelector('input[name="标签"]') || {}).value || "",
      摘要: (document.querySelector('textarea[name="摘要"]') || {}).value || "",
      时间: Date.now(),
    };
  }

  function 是空的(内容) {
    return !内容.标题.trim() && !内容.正文.trim();
  }

  /* ---------------------------------------------------------- 状态提示 */
  function 造状态条() {
    if (状态条) return 状态条;
    var 侧卡 = document.querySelector(".写侧");
    if (!侧卡) return null;

    状态条 = document.createElement("div");
    状态条.className = "暂存条";
    状态条.setAttribute("role", "status");
    状态条.innerHTML =
      '<span class="暂存字">还没有改动</span>' +
      '<button type="button" class="暂存清" title="清掉本地暂存的这一份">清掉</button>';
    侧卡.insertBefore(状态条, 侧卡.firstChild);

    状态条.querySelector(".暂存清").addEventListener("click", function () {
      if (!confirm("清掉本地暂存？之后如果没点保存，内容就真没了。")) return;
      try { localStorage.removeItem(键); } catch (错) { /* 隐身模式可能不让用 */ }
      最后存的内容 = null;
      画面("已清掉本地暂存");
    });
    return 状态条;
  }

  function 画面(文字, 类) {
    var 条 = 造状态条();
    if (!条) return;
    var 字 = 条.querySelector(".暂存字");
    字.textContent = 文字;
    条.classList.toggle("刚存过", 类 === "存");
    条.classList.toggle("有问题", 类 === "坏");
  }

  /* ---------------------------------------------------------- 存 */
  function 存() {
    if (保存中) return;
    var 内容 = 现在的内容();

    // 什么都没写就别占地方，也别让「已自动保存」的提示吓人
    if (是空的(内容)) {
      画面("还没有改动");
      return;
    }

    // 内容和上次一样就不重复写，省得一直闪
    var 指纹 = 内容.标题 + "\u0000" + 内容.正文 + "\u0000" + 内容.标签 + "\u0000" + 内容.摘要;
    if (指纹 === 最后存的内容) return;

    保存中 = true;
    try {
      localStorage.setItem(键, JSON.stringify(内容));
      最后存的内容 = 指纹;
      var 时 = new Date();
      画面(
        "已自动保存 " +
          时.getHours() + ":" + ("0" + 时.getMinutes()).slice(-2) +
          "（只存在这台浏览器里，记得点保存）",
        "存"
      );
    } catch (错) {
      // 本地存储满了（5MB 左右）或者被禁用
      画面("自动保存失败（浏览器存储不可用）", "坏");
    } finally {
      保存中 = false;
    }
  }

  /* ---------------------------------------------------------- 恢复提示 */
  function 检查残留() {
    var 原样 = null;
    try {
      原样 = localStorage.getItem(键);
    } catch (错) {
      return;   // 隐身模式拿不到，直接跳过，不影响写字
    }
    if (!原样) return;

    var 旧;
    try {
      旧 = JSON.parse(原样);
    } catch (错) {
      localStorage.removeItem(键);   // 存坏了，清掉别卡住
      return;
    }
    if (!旧 || 是空的(旧)) return;

    // 和服务器上已经存的一样，说明上次保存成功了，不用打扰
    var 当前 = 现在的内容();
    if (旧.标题 === 当前.标题 && 旧.正文 === 当前.正文) {
      localStorage.removeItem(键);
      return;
    }

    造恢复条(旧);
  }

  function 造恢复条(旧) {
    var 侧卡 = document.querySelector(".写侧");
    if (!侧卡) return;

    var 过 = Date.now() - (旧.时间 || 0);
    var 多久 =
      过 < 60000 ? "刚刚"
        : 过 < 3600000 ? Math.round(过 / 60000) + " 分钟前"
          : 过 < 86400000 ? Math.round(过 / 3600000) + " 小时前"
            : Math.round(过 / 86400000) + " 天前";

    var 条 = document.createElement("div");
    条.className = "恢复条";
    条.innerHTML =
      '<b>发现没保存的内容</b>' +
      '<p>' + 多久 + '写的那一版，比现在服务器上的新。</p>' +
      '<div class="恢复钮们">' +
      '<button type="button" class="按钮 主 恢复用">恢复那一版</button>' +
      '<button type="button" class="按钮 次 恢复丢">不要了</button>' +
      "</div>";
    侧卡.insertBefore(条, 侧卡.firstChild);

    条.querySelector(".恢复用").addEventListener("click", function () {
      标题框.value = 旧.标题 || "";
      编辑器.setValue(旧.正文 || "");
      var 标签 = document.querySelector('input[name="标签"]');
      if (标签 && 旧.标签) 标签.value = 旧.标签;
      var 摘要 = document.querySelector("textarea[name='摘要']");
      if (摘要 && 旧.摘要) 摘要.value = 旧.摘要;
      条.remove();
      画面("已恢复，记得点保存", "存");
    });

    条.querySelector(".恢复丢").addEventListener("click", function () {
      try { localStorage.removeItem(键); } catch (错) { /* 不管 */ }
      条.remove();
      最后存的内容 = null;
      画面("已丢弃那一版");
    });
  }

  /* ---------------------------------------------------------- 保存成功后清本地 */
  // 表单提交成功后页面会跳走，所以「存进数据库」和「清掉本地」之间没有机会沟通。
  // 这里在提交时先记一个标记，下次打开时如果服务器内容和本地一样，检查残留会自动清掉
  // （见 检查残留 里那段比对），不用额外做跳转后的回执。

  /* ---------------------------------------------------------- 关页提醒 */
  var 真的要走 = false;

  window.addEventListener("beforeunload", function (事) {
    if (真的要走) return;
    var 内容 = 现在的内容();
    var 指纹 = 内容.标题 + "\u0000" + 内容.正文 + "\u0000" + 内容.标签 + "\u0000" + 内容.摘要;
    // 有改动、而且和上次自动存的不一样，才拦一下
    if (!是空的(内容) && 指纹 !== 最后存的内容) {
      存();
      事.preventDefault();
      事.returnValue = "";
      return "";
    }
  });

  // 点了保存按钮就不拦了（提交本身就是要走）
  var 表单 = 标题框.form;
  if (表单) {
    表单.addEventListener("submit", function () {
      真的要走 = true;
      // 保存成功后理论上内容已进数据库，但还是留一份：
      // 万一提交失败，本地还能救回来。下次打开时自动比对，一样就清掉。
      存();
    });
  }

  /* ---------------------------------------------------------- 启动 */
  function 起() {
    检查残留();
    // 每 5 秒看一次；有改动就存。
    // 用定时轮询而不是每次按键都存：打字时不卡，5 秒的损失也能接受。
    定时器 = setInterval(存, 5000);

    // 手动保存前也存一次（Ctrl+S 会直接提交，得先把最新内容落本地）
    编辑器.addKeyMap({
      "Ctrl-S": function () {
        存();
      },
    });
  }

  if (document.readyState === "complete" || document.readyState === "interactive") {
    setTimeout(起, 300);
  } else {
    window.addEventListener("DOMContentLoaded", function () { setTimeout(起, 300); });
  }
})();
