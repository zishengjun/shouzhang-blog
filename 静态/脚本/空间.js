/* ============================================================
   网站空间 —— 档案袋的行为（第五版）
   ------------------------------------------------------------
   只做五件事：
     1. 点索引签 → 旧的那张塞回袋里，这张抽出来
     2. 滚轮在袋子 / 签排上滚、签上按 ← → Home End → 换一张
     3. 绕线扣 → 全部收进袋里 / 再抽出来
     4. 商店 → 决定袋里装哪些纸（装好的多一枚签）
     5. 换纸印章 → 换纸的底色

   踩过的坑：
     · 滚轮必须 preventDefault，否则会连页面一起滚；还要节流，
       触控板一划能来十几个事件，不节流一下翻过五六张
     · 用鼠标点签以后，焦点要交给 iframe —— 不然玩贪吃蛇按方向键，
       键盘事件落在签上，变成了「换一张纸」
   ============================================================ */
(function () {
  "use strict";

  var 空间 = document.getElementById("空间");
  if (!空间) return;

  var 存键_已装 = "空间.已装";
  var 存键_衬纸 = "空间.衬纸";

  var 纸叠 = document.getElementById("纸叠");
  var 签排 = document.getElementById("签排");
  var 袋面 = document.getElementById("袋面");
  var 店签 = document.getElementById("签-商店");
  var 店纸 = document.getElementById("纸-商店");
  var 袋正 = document.getElementById("袋正");
  var 袋份数 = document.getElementById("袋份数");
  // 袋面「作者 某某」那行：没有作者的应用会把整行收起来
  // 注意 id 用「袋」不用「档」—— 和模板 空间.html 里的 id="袋作行"/"袋作者" 必须一字不差，
  // 差一个字 getElementById 就返回 null，整行永远不显示（坑过一次）
  var 档作行 = document.getElementById("袋作行");
  var 档作者 = document.getElementById("袋作者");
  var 收好了 = document.getElementById("收好了");
  var 绕线扣 = document.getElementById("绕线扣");
  var 扣字 = document.getElementById("扣字");
  var 钟 = document.getElementById("空间钟");
  var 空间注 = document.getElementById("空间注");
  if (!纸叠 || !签排 || !袋面 || !店签 || !店纸) return;

  var 少动 = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var 默认提示 = 空间注 ? 空间注.textContent : "";

  // ---------------- 一句话提示（说完几秒后换回默认那句）
  var 说定时 = null;
  function 说(字) {
    if (!空间注) return;
    空间注.textContent = 字;
    空间注.classList.add("说");
    clearTimeout(说定时);
    说定时 = setTimeout(function () {
      空间注.classList.remove("说");
      空间注.textContent = 默认提示;
    }, 3400);
  }

  // ---------------- 应用清单
  var 应用们 = [];
  var 数据元素 = document.getElementById("空间应用数据");
  if (数据元素) {
    try {
      应用们 = JSON.parse(数据元素.textContent) || [];
    } catch (错) {
      应用们 = [];
    }
  }

  function 找应用(键) {
    for (var 序 = 0; 序 < 应用们.length; 序++) {
      if (应用们[序].键 === 键) return 应用们[序];
    }
    return null;
  }

  // ---------------- localStorage（隐私模式下可能整个不能用，全都包一层）
  function 读存(键) {
    try { return localStorage.getItem(键); } catch (错) { return null; }
  }

  function 写存(键, 值) {
    try { localStorage.setItem(键, 值); } catch (错) { /* 存不了就算了 */ }
  }

  function 读已装() {
    try {
      var 列 = JSON.parse(读存(存键_已装) || "[]");
      return Array.isArray(列) ? 列 : [];
    } catch (错) {
      return [];
    }
  }

  // ---------------- 和账号同步
  // 存两处的理由：
  //   localStorage 保底（没登录也能玩、断网也能玩）
  //   账号里存一份（换浏览器 / 换电脑 / 清缓存都还在）
  // 登录以后进这一页：先取账号里的，跟本地合并 —— 谁有谁没有，双向补齐。
  //   账号有、本地没有 → 补进本地
  //   本地有、账号没有 → POST 上去
  // 地址用模板给的（带 /zisheng 前缀），不自己拼。
  var 址_已装 = (window.__空间地址 || {}).已装 || "";
  var 址_装了 = (window.__空间地址 || {}).装了 || "";
  var 登录着 = false;

  function 同步到账号(键, 动作) {
    if (!登录着 || !址_装了 || !window.fetch) return;
    try {
      var 体 = new URLSearchParams();
      体.set("键", 键);
      体.set("动作", 动作);
      fetch(址_装了, {
        method: "POST",
        credentials: "same-origin",
        headers: { "X-CSRFToken": 令牌(), "Content-Type": "application/x-www-form-urlencoded" },
        body: 体.toString(),
      }).catch(function () { /* 网络不通就只留本地那份，下次进来再合并 */ });
    } catch (错) { /* 同上 */ }
  }

  // Django 的表单接口要 CSRF 令牌。页面里没有藏 input，就到 cookie 里取。
  function 令牌() {
    var 名 = "csrftoken=";
    var 段们 = (document.cookie || "").split(";");
    for (var 序 = 0; 序 < 段们.length; 序++) {
      var 段 = 段们[序].trim();
      if (段.indexOf(名) === 0) return decodeURIComponent(段.slice(名.length));
    }
    return "";
  }

  // 进来先跟账号对一次账
  function 对账() {
    if (!址_已装 || !window.fetch) { 清下架(); return; }
    fetch(址_已装, { credentials: "same-origin" })
      .then(function (回) { return 回.ok ? 回.json() : null; })
      .then(function (果) {
        if (!果 || !果.登录) { 清下架(); return; }   // 没登录：本地那份也要做下架清理
        登录着 = true;

        var 本地 = 读已装();
        var 账号 = Array.isArray(果.已装) ? 果.已装 : [];
        var 变了 = false;

        // 账号有、本地没有 → 补进来（下架的键在 应用们 里找不到，画不出纸，
        // 但记录留着 —— 重新上架就回来）
        账号.forEach(function (键) {
          if (本地.indexOf(键) < 0) { 本地.push(键); 变了 = true; }
        });

        // 本地有、账号没有 → 传上去。只传清单里真有的：
        // 下架的键服务器不收（400），别每次进页面都白撞一遍
        本地.forEach(function (键) {
          if (账号.indexOf(键) < 0 && 找应用(键)) 同步到账号(键, "装");
        });

        // 下架清理（登录与否都要做）
        if (清下架()) 变了 = true;
        写存(存键_已装, JSON.stringify(本地));

        // 补进来的那些要画成标签页（不然只在数据里，看不见）
        if (变了) {
          本地.forEach(function (键) {
            var 应用 = 找应用(键);
            if (应用 && !应用.自带 && 应用.地址) 装进(应用, false);
          });
          排一排();
          刷货架();
        }
      })
      .catch(function () { 清下架(); /* 取不到就算了，本地那份照常用 */ });
  }

  // 下架清理：清单（应用们）里已经没了的键，把画出来的签和纸收走。
  // 注意不能用 塞回纸()：那是「撕纸=卸载」，会把本地和账号记录删掉。
  // 下架要的是「纸收走、记录留着」—— 站长重新上架，纸自动回来。
  // 返回有没有真的收走东西。
  function 清下架() {
    var 收了 = false;
    读已装().forEach(function (键) {
      var 纸 = 找纸(键);
      if (!找应用(键) && 纸) {
        var 是不是当前 = 纸.classList.contains("当前");
        var 框 = 纸.querySelector("iframe");
        if (框) {
          框.removeAttribute("src");
          try { 框.src = "about:blank"; } catch (错) { /* 忽略 */ }
          框.removeAttribute("src");
        }
        var 签 = document.getElementById("签-" + 键);
        if (签) 签.remove();
        纸.remove();
        if (是不是当前) {
          标签状态("");
          填袋正("");
          重选一张();
        }
        收了 = true;
      }
    });
    if (收了) { 排一排(); 刷货架(); }
    return 收了;
  }

  // ---------------- 时钟
  function 走钟() {
    if (!钟) return;
    var 现在 = new Date();
    var 时 = 现在.getHours();
    var 分 = 现在.getMinutes();
    钟.textContent = (时 < 10 ? "0" : "") + 时 + ":" + (分 < 10 ? "0" : "") + 分;
  }
  走钟();
  // 定时器在文件末尾统一挂（带守卫，SPA 换页重跑时不会越积越多）

  // ================================================================ 签和纸
  // 顺序 = 签排里签的顺序（应用们在前，商店那枚永远在最后）
  function 签们() {
    return [].slice.call(签排.querySelectorAll(".签"));
  }

  function 找纸(键) {
    return document.getElementById("纸-" + 键);
  }

  function 当前键() {
    var 签 = 签排.querySelector(".签.当前");
    return 签 ? 签.dataset.纸 : "";
  }

  // 后面的纸各歪一点点，左右露出一丝纸边。角度很小（< 0.4°），
  // 再大的话纸的上沿会在两头翘出来，盖不住后面那些签的下半截
  var 斜度们 = [0.32, -0.26, 0.18, -0.36, 0.24];

  function 排一排() {
    var 列 = 签们();
    var 应用序 = 0;

    列.forEach(function (签) {
      if (签 !== 店签) {
        签.style.setProperty("--序", 应用序);
        应用序 += 1;
      }
      var 纸 = 找纸(签.dataset.纸);
      if (纸) {
        var 序 = 列.indexOf(签);
        纸.style.setProperty("--斜", 斜度们[序 % 斜度们.length] + "deg");
      }
    });

    if (袋份数) 袋份数.textContent = 应用序;

    // 手机上签排是可以横向滚的，但签是 position:absolute，
    // 绝对定位的元素不会把父容器撑宽 —— 滚动条根本不会出现。
    // 所以这里给签排塞一个「跑道」元素，按最右那枚签的右边缘把宽度撑出来。
    摆跑道(应用序);
  }

  var 跑道 = null;

  function 摆跑道(几个应用签) {
    if (!签排) return;

    // 只在「签排真的能滚」的手机布局里需要；电脑上不需要，塞了也无害（宽度 0）
    var 需要 = 几个应用签 > 0;
    if (!需要) {
      if (跑道 && 跑道.parentNode) 跑道.remove();
      跑道 = null;
      return;
    }

    if (!跑道) {
      跑道 = document.createElement("span");
      跑道.className = "签跑道";
      // 纯占位，不显示、不参与点击
      跑道.setAttribute("aria-hidden", "true");
    }
    if (跑道.parentNode !== 签排) 签排.insertBefore(跑道, 签排.firstChild);

    // 读出签的实际尺寸（--签宽 在不同断点不一样，直接量最准）
    var 一枚 = 签排.querySelector(".签:not(.店签)");
    var 宽 = 一枚 ? 一枚.getBoundingClientRect().width : 92;
    var 间 = parseFloat(getComputedStyle(签排).getPropertyValue("--签间") || "5") || 5;
    var 起 = parseFloat(getComputedStyle(签排).getPropertyValue("--签起") || "8") || 8;

    // 最后一枚的右边缘 = 起 + (n-1)*(宽+间) + 宽，再留一点右边距
    var 总宽 = 起 + 几个应用签 * (宽 + 间) + 8;
    跑道.style.width = Math.round(总宽) + "px";
    // 高度给 1px 就行，它只负责撑宽
    跑道.style.height = "1px";
  }

  // 袋面那行是「当前是哪个应用」的唯一显眼标识（应用内部已经不写名字了），
  // 所以名字单独包一层 <b>，CSS 放大加粗；前缀用小字，弱化。
  // 顺手把档案袋上那行「作者」也一起换掉 —— 署名跟着当前这张纸走。
  function 填袋正(键) {
    if (!袋正) return;
    if (!键) {
      袋正.textContent = "都收在袋里";
      袋正.classList.remove("有");
      填袋作者(null);
      return;
    }
    var 签 = document.getElementById("签-" + 键);
    var 名 = 签 ? 签.querySelector(".签字").textContent : 键;
    // textContent 赋纯文本、名字用 createElement 包，避免应用名里的 < > 被当标签
    袋正.textContent = "";
    var 前 = document.createElement("span");
    前.className = "袋正在";
    前.textContent = "正抽着";
    袋正.appendChild(前);
    var 名格 = document.createElement("b");
    名格.className = "袋正名";
    名格.textContent = 名;
    袋正.appendChild(名格);
    袋正.classList.add("有");
    填袋作者(找应用(键));
  }

  // 袋面「作者 某某」那行：跟着当前抽出来的应用走（模板里 id=袋作行，class=袋作）。
  // 没有作者（或商店那张说明纸）就整行收起来，不留一条空行。
  // 有作者链接就做成能点的，点了新窗口出去。
  function 填袋作者(应用) {
    if (!档作行 || !档作者) return;
    var 谁 = 应用 && 应用.作者 ? String(应用.作者).trim() : "";
    if (!谁) {
      档作行.hidden = true;
      档作者.textContent = "";
      return;
    }
    档作者.textContent = "";
    var 链 = 应用.作者链接 ? String(应用.作者链接).trim() : "";
    if (链) {
      var a = document.createElement("a");
      a.href = 链;
      a.target = "_blank";
      a.rel = "noopener noreferrer nofollow";
      a.textContent = 谁;
      档作者.appendChild(a);
    } else {
      // 没链接就只是名字，别做成 <a href="">（点了会跳回本页）
      档作者.textContent = 谁;
    }
    档作行.hidden = false;
  }

  // 懒加载：抽出来才给 iframe 设地址
  function 装地址(纸) {
    var 框 = 纸 && 纸.querySelector("iframe[data-地址]");
    if (框 && !框.getAttribute("src")) 框.src = 框.dataset.地址;
    return 框;
  }

  // 把一张纸关掉：真的停掉里面的东西，并把这张纸从版面上收走。
  // 为什么不是「只隐藏」：应用跑在 iframe 里，隐藏了照样在跑 ——
  // 贪吃蛇的 requestAnimationFrame 循环、几猫3A 的 WebGL 渲染、播放器，
  // 都会一直吃 CPU 和显卡。必须把 src 摘掉，让里面的文档被销毁。
  // 下次再点签，装地址() 会重新设上 src（等于重新打开，这是对的）。
  //
  // 为什么还要给纸加 .关掉（display:none）：
  //   .纸 是绝对定位叠在一起的，只做透明/隐藏的话，那张纸的白色底仍然铺在原处，
  //   用户看到的就是「点了关掉，纸没走，只是空了」—— 这是真出过的 bug，别再退回去。
  //   签也不留（签还在的话，纸没了、签还挂着，更乱）。
  //   但「已装」记录保留：袋子里的份数不变，商店里仍然显示「已在袋里」。
  // 「撕纸」= 撕下来就是不要了：真的卸载。
  // 三件事必须一起做，缺一件就是 bug（用户报过两个）：
  //   1. 停掉应用：摘掉 iframe 的 src，里面的文档被销毁
  //   2. 从「已装」记录里删掉：不然下次进页面又被装回来（bug：撕掉的应用会自己回来）
  //   3. 把纸和签的 DOM 一起删掉：签留着但 hidden，用户就找不到重新打开的入口（bug：撕掉以后打不开）
  // 想再用就去商店重新装 —— 这样「撕」和「装」是一对相反的操作，语义清楚。
  function 塞回纸(键, 安静) {
    var 纸 = 找纸(键);
    if (!纸) return;

    var 是不是当前 = 纸.classList.contains("当前");
    var 名字 = 名(键);

    function 收掉() {
      // ---- 1. 停掉应用
      var 框 = 纸.querySelector("iframe");
      if (框) {
        // 先把 src 清掉再彻底卸掉文档。
        // 只设 about:blank 再 removeAttribute("src") 的话，某些浏览器会把
        // 上一页留在历史里、音频继续响；直接 remove + 重设最干净。
        框.removeAttribute("src");
        try { 框.src = "about:blank"; } catch (错) { /* 忽略 */ }
        框.removeAttribute("src");
      }

      // ---- 2. 从「已装」里删掉（内存 + localStorage + 账号）
      var 已装 = 读已装();
      var 位置 = 已装.indexOf(键);
      if (位置 >= 0) {
        已装.splice(位置, 1);
        写存(存键_已装, JSON.stringify(已装));
        同步到账号(键, "卸");          // 登录用户：账号里那条也删掉
      }

      // ---- 3. DOM 一起删掉：纸和签都不留
      var 签 = document.getElementById("签-" + 键);
      if (签) 签.remove();
      纸.remove();

      // 它原来正是「当前」那张：现在没人在看了，把状态收拾干净。
       if (是不是当前) {
        标签状态("");
        填袋正("");
        if (收好了) 收好了.hidden = true;
      }

      // 挪到另一张还开着的纸上，免得撕掉以后一块空白干瞪眼。
      重选一张();

      // 商店里那格要变回「装进袋子」—— 现在真的没装了
      刷货架();
      排一排();
    }

    if (是不是当前 && !少动) {
      纸.classList.add("塞走");
      setTimeout(收掉, 330);
    } else {
      收掉();
    }

    if (!安静) 说("「" + 名字 + "」撕下来了，想再用就去商店重新装");
  }

  // 撕掉当前那张以后，自动抽一张还开着的出来（商店那张说明页也算），
  // 都没有就什么都不抽，让袋面显示「都收在袋里」。
  function 重选一张() {
    if (当前键()) return;                    // 已经有当前那张了，不用动

    var 候选 = 签们().filter(function (签) {
      return !签.hidden;
    });
    if (!候选.length) return;

    var 下一个 = 候选[0];
    // 它的纸可能已经被删了（撕掉的那种），那就先跳过
    if (!找纸(下一个.dataset.纸)) return;
    抽(下一个.dataset.纸);
  }

  function 名(键) {
    var 签 = document.getElementById("签-" + 键);
    return 签 ? 签.querySelector(".签字").textContent : 键;
  }

  function 标签状态(键) {
    签们().forEach(function (签) {
      var 是 = 签.dataset.纸 === 键;
      签.classList.toggle("当前", 是);
      签.setAttribute("aria-selected", 是 ? "true" : "false");
      // 只有当前那枚进 Tab 顺序，其余用方向键走 —— 标准的 tablist 做法
      签.tabIndex = 是 || (!键 && 签 === 签们()[0]) ? 0 : -1;
    });
  }

  var 正在换 = false;

  // 抽出某一张。选项.交焦点 = true 时把键盘交给里面的 iframe
  function 抽(键, 选项) {
    选项 = 选项 || {};
    var 新纸 = 找纸(键);
    // 撕掉的纸 DOM 已经删了，找纸 会返回 null —— 直接不做事。
    // （想再用是去商店重新装，不是点旧签，所以这里不需要任何"恢复"分支。）
    if (!新纸) return;

    if (纸叠.classList.contains("收起")) 展开(false);

    var 旧键 = 当前键();
    var 旧纸 = 旧键 ? 找纸(旧键) : null;

    标签状态(键);
    填袋正(键);

    if (旧纸 === 新纸 && 新纸.classList.contains("当前")) {
      if (选项.交焦点) 交焦点(新纸);
      return;
    }

    function 抽新的() {
      纸叠.querySelectorAll(".纸.当前").forEach(function (纸) {
        纸.classList.remove("当前");
      });
      新纸.classList.add("当前");
      装地址(新纸);
      if (!少动) {
        新纸.classList.remove("抽出");
        void 新纸.offsetWidth;          // 让动画能重放
        新纸.classList.add("抽出");
      }
      正在换 = false;
      if (选项.交焦点) 交焦点(新纸);
    }

    if (旧纸 && 旧纸 !== 新纸 && !少动) {
      正在换 = true;
      旧纸.classList.add("塞回");
      setTimeout(function () {
        旧纸.classList.remove("塞回", "当前");
        抽新的();
      }, 230);
    } else {
      抽新的();
    }
  }

  function 交焦点(纸) {
    var 框 = 纸.querySelector("iframe");
    if (!框) return;
    // iframe 刚设 src 时还没加载完，等它 load 再给一次
    try { 框.focus(); } catch (错) { /* 不行就算了 */ }
    框.addEventListener("load", function () {
      try { 框.focus(); } catch (错) { /* 同上 */ }
    }, { once: true });
  }

  // 前后翻一张（循环）
  function 翻(步) {
    // 只在「开着的」签之间翻：关掉的签 hidden 了，不该被滚轮/方向键翻到
    var 列 = 可见签们();
    if (!列.length) return;
    var 键 = 当前键();
    var 序 = -1;
    for (var 下标 = 0; 下标 < 列.length; 下标++) {
      if (列[下标].dataset.纸 === 键) { 序 = 下标; break; }
    }
    if (序 < 0) 序 = 步 > 0 ? -1 : 0;
    var 新序 = (((序 + 步) % 列.length) + 列.length) % 列.length;
    抽(列[新序].dataset.纸);
    return 列[新序];
  }

  // 还开着的签（关掉的那张纸，签也 hidden 了，不参与翻页和计数）
  function 可见签们() {
    return 签们().filter(function (签) { return !签.hidden; });
  }

  // ---------------- 收起 / 展开
  var 收起前键 = "";

  function 收起() {
    收起前键 = 当前键() || 收起前键;
    纸叠.classList.add("收起");
    纸叠.querySelectorAll(".纸.当前").forEach(function (纸) {
      纸.classList.remove("当前");
    });
    标签状态("");
    填袋正("");
    if (收好了) 收好了.hidden = false;
    if (绕线扣) 绕线扣.setAttribute("aria-pressed", "true");
    if (扣字) 扣字.textContent = "抽出";
  }

  // 自动抽 = true：把收起前那张抽回来；false：调用方自己会抽
  function 展开(自动抽) {
    纸叠.classList.remove("收起");
    if (收好了) 收好了.hidden = true;
    if (绕线扣) 绕线扣.setAttribute("aria-pressed", "false");
    if (扣字) 扣字.textContent = "收起";
    if (自动抽) {
      var 键 = 收起前键 && 找纸(收起前键) ? 收起前键 : 签们()[0].dataset.纸;
      抽(键);
    }
  }

  if (绕线扣) {
    绕线扣.addEventListener("click", function () {
      if (纸叠.classList.contains("收起")) {
        展开(true);
        说("又抽出来了");
      } else {
        收起();
        说("绕两圈线，都收好了");
      }
    });
  }

  // ---------------- 点签
  签排.addEventListener("click", function (事) {
    var 签 = 事.target.closest(".签");
    if (!签) return;
    // 刚刚撕过纸：这次的 click 是撕的动作带出来的，别再当成「抽出来」
    if (Date.now() - 撕了标记 < 400) return;
    // detail > 0 是鼠标点的；键盘回车/空格触发的 click detail 是 0，焦点留在签上
    抽(签.dataset.纸, { 交焦点: 事.detail > 0 });
  });

  // ---------------- 撕纸：抓住签往上拖，撕下来就把这张纸收进袋里
  // 为什么用「撕纸」而不是按钮：
  //   手帐里要「不要这一页」的动作就是撕下来 —— 这是纸本来就有的动作，
  //   比在纸上叠一个 × 或折角更贴风格（那两个用户都否掉了）。
  //
  // 交互：
  //   按住签往上拖 → 签跟着手走（纸也往上带一点，像真的被扯起来）
  //   拖够 撕掉距离 → 松手就撕掉：签飞出去、纸收进袋、iframe 的 src 摘掉（应用真停）
  //   没拖够 → 松手弹回原位，什么都不发生
  //
  // 为什么要 pointer 事件而不是鼠标事件：手机上也要能撕（手指按住往上划）。
  // 为什么要在 pointerdown 里 capture：拖出签的范围也要继续跟。

  var 撕 = null;                      // 正在撕的那一次
  var 撕掉距离 = 56;                  // 拖过这么多就算撕掉（px）
  var 撕了标记 = 0;

  // ---------------- 「签能撕」这件事得让人知道
  // 问题：撕纸是个隐藏手势，第一次来的人不会想到「往上拖一根签」。
  //
  // 教训：一开始我是去改袋面那行小字（空间注），但那条文案会被
  // 「装进袋子了」「撕下来了」这些即时反馈覆盖 —— 而新访客几乎必然是先点
  // 「装进袋子」，教学瞬间就被顶掉了，等于白做。
  //
  // 所以改成两条互不抢位置的：
  //   1. 签顶飘一道虚线（.教撕），持续几秒自己消失 —— 暗示"能往上提"
  //   2. 袋面加一行独立的教师签名（.空间教），不占用 空间注
  var 存键_教过 = "空间.教过撕纸";

  教一次怎么撕();

  function 教一次怎么撕() {
    if (读存(存键_教过) === "1") return;      // 教过了，别烦人
    写存(存键_教过, "1");

    // 等页面稳定一点再加，免得和首屏动画撞
    setTimeout(function () {
      签们().forEach(function (签) {
        if (!签.hidden) 签.classList.add("教撕");
      });

      // 独立的教师签名：不复用 空间注，所以不会被操作反馈覆盖
      var 教 = document.createElement("p");
      教.className = "空间教";
      教.textContent = "顺手：按住签往上拖一下，松手就是撕掉它";
      var 盒子 = document.querySelector(".袋中");
      if (盒子) 盒子.appendChild(教);

      // 8 秒后自己收走，不长期占地方
      setTimeout(function () {
        签们().forEach(function (签) { 签.classList.remove("教撕"); });
        if (教 && 教.parentNode) {
          教.classList.add("走");
          setTimeout(function () { 教.remove(); }, 400);
        }
      }, 8000);
    }, 1400);
  }

  签排.addEventListener("pointerdown", function (事) {
    if (事.button !== 0 && 事.pointerType === "mouse") return;

    var 签 = 事.target.closest(".签");
    if (!签) return;
    // 商店那张是说明页，不参与撕纸（撕了就没商店了）
    if (签.dataset.纸 === "商店") return;
    // 关掉的签是隐藏的，点不到；这里只处理可见的
    if (签.hidden) return;

    撕 = {
      签: 签,
      键: 签.dataset.纸,
      起y: 事.clientY,
      起x: 事.clientX,
      偏移: 0,
      已撕: false,
      指针: 事.pointerId
    };

    签.classList.add("在撕");
    try { 签.setPointerCapture(事.pointerId); } catch (错) { /* 不支持就算了 */ }
  });

  签排.addEventListener("pointermove", function (事) {
    if (!撕 || 事.pointerId !== 撕.指针) return;

    // 往上拖、往右拖都算撕。
    // 为什么加"往右"：手机上签排横着排，往右拖是顺着签的方向，
     // 比往上更顺手（往上容易顶到浏览器顶栏）；而且不少人第一反应就是往旁边撕。
    // 往下、往左不认 —— 那和「点一下抽出来」容易混，也不符合撕东西的方向感。
    var 上 = Math.max(0, 撕.起y - 事.clientY);
    var 右 = Math.max(0, 事.clientX - 撕.起x);
    var 力度 = Math.max(上, 右);

    撕.偏移 = 力度;
    撕.方向 = 右 > 上 ? "右" : "上";

    var 纸 = 找纸(撕.键);
    var 比例 = Math.min(1, 力度 / 撕掉距离);

    // 签已经在页面最顶上了（签排顶 = 袋子台顶），往上拖会跑到屏幕外、
    // 被浏览器顶栏吃掉 —— 实测拖到 80px 时签基本看不见了，用户不知道自己拎着什么。
    // 所以签原地「拎起来」不动位置，用放大 + 转 + 变红表达；
    // 往右拖时额外让签往右偏一点（那里有空间，偏出去才像被抽走）。
    var 右偏 = 撕.方向 === "右" ? Math.min(右, 撕掉距离) * 0.55 : 0;
    撕.签.style.setProperty("--撕转", (比例 * (撕.方向 === "右" ? 6 : -7)) + "deg");
    撕.签.style.setProperty("--撕淡", (1 - 比例 * 0.25));
    撕.签.style.setProperty("--撕大", (1 + 比例 * 0.12).toFixed(3));
    撕.签.style.setProperty("--撕影", (比例 * 16).toFixed(1) + "px");
    撕.签.style.setProperty("--撕偏", 右偏.toFixed(1) + "px");

    // 纸跟着带一点，像被扯起来
    if (纸) {
      纸.style.setProperty("--扯", (比例 * (撕.方向 === "右" ? 4 : 10)) + "px");
      纸.style.setProperty("--扯横", (撕.方向 === "右" ? 比例 * 8 : 0) + "px");
      纸.classList.toggle("要撕", 力度 >= 撕掉距离);
    }

    // 越过阈值：给个明确的提示
    var 刚够 = 力度 >= 撕掉距离 && !撕.已够;
    撕.已够 = 力度 >= 撕掉距离;
    撕.签.classList.toggle("够撕", 撕.已够);
    if (刚够) 说("松手就撕下来了");

    if (力度 > 6) 事.preventDefault();
  }, { passive: false });

  function 结束撕(事, 撕不撕) {
    if (!撕) return;
    var 那 = 撕;
    撕 = null;

    那.签.classList.remove("在撕", "够撕");
    那.签.style.removeProperty("--撕转");
    那.签.style.removeProperty("--撕淡");
    那.签.style.removeProperty("--撕大");
    那.签.style.removeProperty("--撕影");
    那.签.style.removeProperty("--撕偏");
    签排.style.removeProperty("--撕");

    var 纸 = 找纸(那.键);
    if (纸) {
      纸.style.removeProperty("--扯");
      纸.style.removeProperty("--扯横");
    }

    try { 那.签.releasePointerCapture(那.指针); } catch (错) { /* 忽略 */ }

    if (纸) {
      if (撕不撕) {
        纸.classList.remove("要撕");
        纸.classList.add("撕走");
        // 撕掉的动画放完再真正收掉（这时候才摘 iframe 的 src）
        setTimeout(function () {
          纸.classList.remove("撕走");
          塞回纸(那.键, true);
        }, 380);
        说("「" + 名(那.键) + "」撕下来了");
      } else {
        纸.classList.remove("要撕");
      }
    }

    // 撕完别让这次 pointerup 再触发一次「点一下抽出来」
    if (那.偏移 > 6) 撕了标记 = Date.now();
  }

  签排.addEventListener("pointerup", function (事) {
    if (!撕 || 事.pointerId !== 撕.指针) return;
    结束撕(事, 撕.偏移 >= 撕掉距离);
  });

  签排.addEventListener("pointercancel", function (事) {
    if (!撕 || 事.pointerId !== 撕.指针) return;
    结束撕(事, false);
  });

  // 签上的方向键：标准 tablist 行为
  签排.addEventListener("keydown", function (事) {
    var 列 = 签们();
    var 目标 = null;
    if (事.key === "ArrowRight" || 事.key === "ArrowDown") {
      目标 = 翻(1);
    } else if (事.key === "ArrowLeft" || 事.key === "ArrowUp") {
      目标 = 翻(-1);
    } else if (事.key === "Home") {
      目标 = 列[0];
      抽(目标.dataset.纸);
    } else if (事.key === "End") {
      目标 = 列[列.length - 1];
      抽(目标.dataset.纸);
    }
    if (目标) {
      事.preventDefault();
      目标.focus();
    }
  });

  // ---------------- 滚轮换纸（袋子上、签排上）
  var 上次翻 = 0;
  function 滚轮换(事) {
    if (Math.abs(事.deltaY) < Math.abs(事.deltaX)) return;   // 左右划不管
    事.preventDefault();
    var 现在 = Date.now();
    if (现在 - 上次翻 < 380 || 正在换) return;
    上次翻 = 现在;
    if (纸叠.classList.contains("收起")) {
      展开(true);
      return;
    }
    翻(事.deltaY > 0 ? 1 : -1);
  }
  袋面.addEventListener("wheel", 滚轮换, { passive: false });
  签排.addEventListener("wheel", 滚轮换, { passive: false });

  // ---------------- 装应用：画一枚签 + 一张纸
  function 画签(应用, 刚装) {
    var 签 = document.createElement("button");
    签.type = "button";
    签.className = "签" + (刚装 ? " 刚装" : "");
    签.id = "签-" + 应用.键;
    签.dataset.纸 = 应用.键;
    签.setAttribute("role", "tab");
    签.setAttribute("aria-controls", "纸-" + 应用.键);
    签.setAttribute("aria-selected", "false");
    签.tabIndex = -1;
    签.style.setProperty("--色", 应用.色);

    var 点 = document.createElement("span");
    点.className = "签点";
    点.textContent = 应用.符号;

    var 字 = document.createElement("span");
    字.className = "签字";
    字.textContent = 应用.名;

    签.appendChild(点);
    签.appendChild(字);
    if (刚装) {
      setTimeout(function () { 签.classList.remove("刚装"); }, 700);
    }
    // 插在商店那枚前面，商店永远最后
    签排.insertBefore(签, 店签);
    return 签;
  }

  function 画纸(应用) {
    var 纸 = document.createElement("section");
    纸.className = "纸";
    纸.id = "纸-" + 应用.键;
    纸.dataset.纸 = 应用.键;
    纸.setAttribute("role", "tabpanel");
    纸.setAttribute("aria-labelledby", "签-" + 应用.键);
    纸.style.setProperty("--色", 应用.色);

    var 面 = document.createElement("div");
    面.className = "纸面";

    if (应用.地址) {
      var 框 = document.createElement("iframe");
      框.className = "纸框";
      框.dataset.地址 = 应用.地址;
      框.title = 应用.名;
      面.appendChild(框);
    } else {
      var 空 = document.createElement("div");
      空.className = "纸空";
      var 图 = document.createElement("span");
      图.className = "纸空图";
      图.textContent = 应用.符号;
      var 名 = document.createElement("p");
      名.className = "纸空字";
      名.textContent = 应用.名;
      var 说明 = document.createElement("p");
      说明.className = "纸空说";
      说明.textContent = "这张还是白纸，过些天再来看。";
      空.appendChild(图);
      空.appendChild(名);
      空.appendChild(说明);
      面.appendChild(空);
    }

    纸.appendChild(面);
    纸叠.insertBefore(纸, 店纸);
    return 纸;
  }

  function 装进(应用, 刚装) {
    if (!document.getElementById("签-" + 应用.键)) 画签(应用, 刚装);
    if (!找纸(应用.键)) 画纸(应用);
  }

  // ---------------- 装进袋子 = 先下载，下好了才算装上
  // 为什么现在才下载：商店里的应用有些很大（几猫3A 是 1.4 MB）。
  // 以前是「抽出来时才给 iframe 设 src」，等于用户点开一片白等着。
  // 现在点「装进袋子」就先把这个文件整个拉到浏览器缓存里，拉的过程给一条进度条；
  // 拉完再挂标签页 —— 之后抽出来就是秒开（文件已经在缓存里）。
  //
  // 进度用 fetch + 读流实现（XHR 也行，fetch 更好读）：
  //   Content-Length 有 → 按字节算百分比
  //   没有（gzip 分块传输常见）→ 按「已收 K 字节」走一个不确定进度，不假装知道百分比
  function 下载应用(应用, 进度回调) {
    return new Promise(function (成, 败) {
      if (!window.fetch || !window.AbortController) { 成(); return; }

      var 控制器 = new AbortController();
      应用._下载中 = 控制器;

      fetch(应用.地址, { credentials: "same-origin", signal: 控制器.signal })
        .then(function (回) {
          if (!回.ok) throw new Error("HTTP " + 回.status);

          var 总 = parseInt(回.headers.get("Content-Length") || "0", 10);
          var 有总长 = 总 > 0;

          if (!回.body || !回.body.getReader) {
            // 老浏览器读不了流：只能等它下完
            进度回调(有总长 ? 1 : null, 0, 总);
            return 回.blob();
          }

          var 读 = 回.body.getReader();
          var 收到 = 0;
          var 块们 = [];

          function 下一块() {
            return 读.read().then(function (果) {
              if (果.done) return;
              块们.push(果.value);
              收到 += 果.value.length;
              进度回调(有总长 ? 收到 / 总 : null, 收到, 总);
              return 下一块();
            });
          }

          return 下一块().then(function () {
            return new Blob(块们);
          });
        })
        .then(function () {
          应用._下载中 = null;
          成();
        })
        .catch(function (错) {
          应用._下载中 = null;
          if (错 && 错.name === "AbortError") { 败({ 取消: true }); return; }
          败({ 错: 错 });
        });
    });
  }

  // 商店里那张卡片上的进度条（模板里有 <span class="货进">）
  function 刷卡片进度(键, 比例, 已收, 总长, 状态) {
    var 卡 = 店纸.querySelector('.货[data-应用="' + CSS.escape(键) + '"]');
    if (!卡) return;
    var 条 = 卡.querySelector(".货进");
    if (!条) return;

    if (状态 === "完") {
      卡.classList.remove("在装");
      条.removeAttribute("style");
      条.textContent = "";
      return;
    }
    if (状态 === "败") {
      卡.classList.remove("在装");
      条.style.setProperty("--比", "0%");
      条.textContent = "下载失败，再点一次试试";
      return;
    }

    卡.classList.add("在装");
    if (比例 === null) {
      // 不知道总长：走一条来回扫的光带，并报已收多少
      条.style.setProperty("--比", "100%");
      条.classList.add("不定");
      条.textContent = "下载中 " + Math.round(已收 / 1024) + " KB";
    } else {
      条.classList.remove("不定");
      条.style.setProperty("--比", Math.round(比例 * 100) + "%");
      条.textContent = Math.round(比例 * 100) + "%" +
        (总长 ? "（" + Math.round(总长 / 1024) + " KB）" : "");
    }
  }

  // ---------------- 商店
  // 三种状态分开：已装 / 还没做 / 可装。混着写会互相盖（踩过）。
  function 刷货架() {
    var 已装 = 读已装();
    店纸.querySelectorAll("[data-装]").forEach(function (钮) {
      var 应用 = 找应用(钮.dataset.装);
      if (!应用 || !应用.地址) {
        钮.classList.add("装过");
        钮.textContent = "还没做";
        钮.disabled = true;
        return;
      }
      var 装了 = 已装.indexOf(应用.键) >= 0;
      钮.classList.toggle("装过", 装了);
      钮.textContent = 装了 ? "已在袋里" : "装进袋子";
      钮.disabled = 装了;
    });
  }

  店纸.addEventListener("click", function (事) {
    var 钮 = 事.target.closest("[data-装]");
    if (!钮) return;

    var 应用 = 找应用(钮.dataset.装);
    if (!应用) return;
    if (!应用.地址) {
      说("「" + 应用.名 + "」还没做");
      return;
    }

    // 已经在下了：再点一下当作取消（大文件用户可能反悔）
    if (应用._下载中) {
      应用._下载中.abort();
      应用._下载中 = null;
      刷卡片进度(应用.键, 0, 0, 0, "败");
      说("不装了");
      return;
    }
    if (钮.disabled) return;

    钮.disabled = true;
    钮.textContent = "下载中…";
    刷卡片进度(应用.键, 0, 0, 0, "始");

    下载应用(应用, function (比例, 已收, 总长) {
      刷卡片进度(应用.键, 比例, 已收, 总长, "中");
    }).then(function () {
      // 下载成功 → 才算装上
      刷卡片进度(应用.键, 0, 0, 0, "完");

      var 已装 = 读已装();
      if (已装.indexOf(应用.键) < 0) 已装.push(应用.键);
      写存(存键_已装, JSON.stringify(已装));

      装进(应用, true);
      排一排();
      刷货架();
      抽(应用.键);
      说("「" + 应用.名 + "」装进袋子了");

      // 登录了就同时记到账号里（失败不影响本地：下次进页面会再合并一次）
      同步到账号(应用.键, "装");
    }).catch(function (果) {
      刷卡片进度(应用.键, 0, 0, 0, 果 && 果.取消 ? "完" : "败");
      钮.disabled = false;
      刷货架();
      if (果 && 果.取消) {
        说("不装了");
      } else {
        说("「" + 应用.名 + "」下载失败，再点一次试试");
      }
    });
  });

  // ---------------- 换纸
  var 衬纸们 = [
    { 键: "米", 名: "米白" },
    { 键: "青", 名: "淡青" },
    { 键: "粉", 名: "浅粉" },
    { 键: "灰", 名: "暖灰" },
  ];

  function 设衬纸(键) {
    var 有 = 衬纸们.some(function (项) { return 项.键 === 键; });
    纸叠.dataset.衬 = 有 ? 键 : 衬纸们[0].键;
    写存(存键_衬纸, 纸叠.dataset.衬);
  }

  var 标换纸 = document.getElementById("标换纸");
  if (标换纸) {
    标换纸.addEventListener("click", function () {
      var 序 = 0;
      for (var 下标 = 0; 下标 < 衬纸们.length; 下标++) {
        if (衬纸们[下标].键 === 纸叠.dataset.衬) { 序 = 下标; break; }
      }
      var 下一张 = 衬纸们[(序 + 1) % 衬纸们.length];
      设衬纸(下一张.键);
      说("纸换成了「" + 下一张.名 + "」");
    });
  }

  // ---------------- 铺开三档：0 袋里 / 1 铺满 / 2 整本
  // 整本 = 侧栏也收走（html.整本）+ 浏览器全屏。全屏是「锦上添花」：
  // 浏览器不给（iframe 里、权限、老浏览器）就只做页面里的整本，不报错。
  var 铺开 = document.getElementById("铺开");
  var 档名们 = ["插回袋里了", "袋子收起来，纸铺满了", "整本摊开了 · Esc 退回"];

  function 当前档() {
    return parseInt(空间.dataset.档 || "0", 10) || 0;
  }

  function 设档(档, 安静) {
    档 = Math.max(0, Math.min(2, 档));
    var 旧档 = 当前档();
    if (档 === 旧档) return;

    // 纸都收在袋里时要铺开，先抽一张出来
    if (档 > 0 && 纸叠.classList.contains("收起")) 展开(true);

    空间.dataset.档 = 档;
    document.documentElement.classList.toggle("整本", 档 === 2);

    if (铺开) {
      铺开.querySelectorAll(".铺档").forEach(function (钮) {
        var 是 = parseInt(钮.dataset.档, 10) === 档;
        钮.classList.toggle("当前", 是);
        钮.setAttribute("aria-pressed", 是 ? "true" : "false");
      });
    }

    // 手机上那个循环键也要跟着变：文字写「下一档是什么」最直观
    刷循环键(档);

    var 全屏中 = !!document.fullscreenElement;
    if (档 === 2 && !全屏中 && document.documentElement.requestFullscreen) {
      document.documentElement.requestFullscreen().catch(function () { /* 不给就算了 */ });
    } else if (档 < 2 && 全屏中 && document.exitFullscreen) {
      document.exitFullscreen().catch(function () { /* 同上 */ });
    }

    if (!安静 && 档 < 2) 说(档名们[档]);
  }

  // 手机上的循环键：显示"下一档会变成什么"，点一下就过去
  // 三档在手机上并排放不下（袋面被档案签/印章/绕线扣占满，实测三处都压住东西），
  // 所以合并成一个键：袋里 → 铺满 → 整本 → 袋里。
  var 循环键字 = ["铺满", "整本", "收起"];

  function 刷循环键(档) {
    var 字 = document.getElementById("铺一字");
    if (字) 字.textContent = 循环键字[档] || "展开";
    if (循环键) 循环键.classList.toggle("到整本", 档 === 2);
  }

  var 循环键 = document.getElementById("铺一");
  if (循环键) {
    循环键.addEventListener("click", function () {
      设档((当前档() + 1) % 3);
      var 纸 = 纸叠.querySelector(".纸.当前");
      if (纸) 交焦点(纸);
    });
  }
  // 初始文案跟上（默认档 0 → 显示「铺满」）
  刷循环键(当前档());

  if (铺开) {
    铺开.addEventListener("click", function (事) {
      var 钮 = 事.target.closest(".铺档");
      if (!钮) return;
      设档(parseInt(钮.dataset.档, 10));
      // 鼠标点的：键盘交回给纸里的应用（玩贪吃蛇不用再点一下）
      var 纸 = 纸叠.querySelector(".纸.当前");
      if (事.detail > 0 && 纸) 交焦点(纸);
    });
  }

  // 在浏览器全屏里按 Esc：浏览器自己先退出全屏，页面收不到按键，只能收到这个事件 → 退到铺满
  // 守卫：SPA 换页会重跑这个脚本，document 上的监听不自动清，不加守卫会越积越多。
  // 监听里先确认「当前页还是网站空间」，离开这页以后就不管。
  if (!window.__空间_按键已挂) {
    window.__空间_按键已挂 = true;

    document.addEventListener("fullscreenchange", function () {
      if (!document.getElementById("空间")) return;
      if (!document.fullscreenElement && 当前档() === 2) 设档(1, true);
    });

    // 不在浏览器全屏里（比如浏览器不给全屏）时，Esc 一档一档退
    document.addEventListener("keydown", function (事) {
      if (事.key !== "Escape") return;
      if (!document.getElementById("空间")) return;
      if (当前档() === 0) return;
      if (document.documentElement.classList.contains("抽屉开")) return;
      设档(当前档() - 1);
    });
  }

  // 时钟：每进一次这页不能多一个 20 秒的定时器
  if (window.__空间_钟) clearInterval(window.__空间_钟);
  window.__空间_钟 = setInterval(function () {
    var 一个 = document.getElementById("空间钟");
    if (!一个) return;
    var 现在 = new Date();
    一个.textContent = (现在.getHours() < 10 ? "0" : "") + 现在.getHours() + ":" +
      (现在.getMinutes() < 10 ? "0" : "") + 现在.getMinutes();
  }, 20000);

  // ---------------- 启动
  空间.dataset.档 = "0";
  设衬纸(读存(存键_衬纸) || "米");

  读已装().forEach(function (键) {
    var 应用 = 找应用(键);
    if (应用 && !应用.自带 && 应用.地址) 装进(应用, false);
  });
  排一排();
  刷货架();

  // 模板已经给默认那张标了 .当前，这里补上 iframe 地址和袋上的字
  var 起始键 = 当前键() || 签们()[0].dataset.纸;
  标签状态(起始键);
  填袋正(起始键);
  装地址(找纸(起始键));

  // 最后跟账号对一次账（异步，不挡上面的首屏）：
  // 登了录就把两边补齐，没登录只留本机那份。
  对账();
})();
