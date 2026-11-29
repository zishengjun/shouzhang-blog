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

  // 列表页上点「谁能看」就在三档之间轮换（2026-11-25）：
  //   公开 → 一级可看 → 仅自己 → 公开 …
  // 为什么不弹下拉：一行一个的下拉在手机上难点，还要处理「点外面关掉」；
  // 循环点击最省事，误点再点两下就转回来了。
  // 颜色跟服务端模板里那三种保持一致，不然点完颜色对不上会显得没生效。
  var 可见色 = {
    "公开":     { 背景: "#eafaf3", 边: "#c6efdd", 字: "#1a7f5a" },
    "一级可看": { 背景: "#eaf2fb", 边: "#c6dcf5", 字: "#1f6fb2" },
    "仅自己":   { 背景: "#fff6e5", 边: "#ffe3b3", 字: "#a86a00" },
  };

  document.querySelectorAll(".切换可见").forEach(function (钮) {
    钮.addEventListener("click", function () {
      var 编号 = 钮.dataset.编号;
      var 原字 = 钮.textContent.trim();
      var 原色 = {
        背景: 钮.style.background, 边: 钮.style.borderColor, 字: 钮.style.color,
      };

      钮.disabled = true;
      fetch("/写/文章/" + 编号 + "/可见范围/", {
        method: "POST",
        headers: { "X-CSRFToken": 取CSRF() },
      })
        .then(function (r) {
          return r.json();
        })
        .then(function (数据) {
          if (!数据.ok) throw new Error("没成功");
          var 名 = 数据.短名 || "公开";
          钮.textContent = 名;
          钮.dataset.当前 = 数据.可见范围;
          var 色 = 可见色[名];
          if (色) {
            钮.style.background = 色.背景;
            钮.style.borderColor = 色.边;
            钮.style.color = 色.字;
          }
        })
        .catch(function () {
          // 失败就把外观还原，别让人以为已经改了
          钮.textContent = 原字;
          钮.style.background = 原色.背景;
          钮.style.borderColor = 原色.边;
          钮.style.color = 原色.字;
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

  // ------------------------------------------------------------ 侧栏分组折叠
  // 为什么有这一段：侧栏 21 个入口分 7 组，全展开时内容高 1392px，
  // 1080 屏只有 986px 可用 —— 溢出 406px，底部「进入前台 / 退出登录」
  // 和「站点」那一组直接被切到看不见（1366x768 的笔记本更惨）。
  // 现在的规则：
  //   1. 默认只展开「当前页所在的那一组」，进来第一眼就看得见自己在哪
  //   2. 点标题开合；同时只留一组开着（手风琴），省得全撑开又溢出
  //   3. 手动开合的结果记进 localStorage，跳页后保持 —— 不然每次换页
  //      都被打回默认，刚展开的组又收起来，白点
  //
  // 为什么要兼容「旧模板」：
  //   线上 DEBUG=0，Django 用 cached.Loader 把模板缓存在进程内存里，
  //   改模板必须重启进程才生效；但 CSS/JS 是静态文件，每次从磁盘现读。
  //   于是会出现「样式脚本都新、模板还是旧」的中间态 —— 那时侧栏里
  //   没有 .导航项们 这层包裹，也没有 data-组 和 <button>。
  //   这一段两个结构都认，旧模板也能折叠，不至于线上白改一场。
  (function () {
    var 组们 = document.querySelectorAll(".后导航 .导航组");
    if (!组们.length) return;

    var 存键 = "后台侧栏展开组";

    // 旧模板没有 .导航项们，也没有可点的标题：
    //   把标题换成 button、把标题后面的链接包进 .导航项们。
    // 只做一次（有 .导航项们 就说明是新模板，不动）。
    function 补成新结构(组) {
      var 标 = 组.querySelector(".后导航标");
      if (组.querySelector(".导航项们")) return 标;   // 新模板，不动

      // 旧模板的第 1 组（后台首页 / 撰写文章 / 内容管理）**根本没有标题**，
      // 三个链接直接挂在组上。不补一个标题它就折叠不了、也没名字可记。
      // 为什么补「写作」而不是留空：这组装的是写作相关的三页，起个名字
      // 才符合「每组有个说得出口的称谓」，也和别的组排在一起不突兀。
      if (!标) {
        标 = document.createElement("div");
        标.className = "后导航标";
        标.textContent = "写作";
        组.insertBefore(标, 组.firstChild);
      }

      // 标题换成 button：键盘能聚焦、读屏会念可展开
      var 钮 = document.createElement("button");
      钮.type = "button";
      钮.className = 标.className;
      // 旧模板的标题是纯文字，新模板里是 <span> + 箭头，这里补上同样的结构
      var 字 = document.createElement("span");
      字.textContent = 标.textContent.trim();
      钮.appendChild(字);
      var 箭 = document.createElementNS("http://www.w3.org/2000/svg", "svg");
      箭.setAttribute("class", "标箭");
      箭.setAttribute("viewBox", "0 0 24 24");
      箭.setAttribute("width", "12");
      箭.setAttribute("height", "12");
      箭.setAttribute("fill", "none");
      箭.setAttribute("stroke", "currentColor");
      箭.setAttribute("stroke-width", "2.6");
      箭.setAttribute("stroke-linecap", "round");
      箭.setAttribute("stroke-linejoin", "round");
      箭.setAttribute("aria-hidden", "true");
      var 路 = document.createElementNS("http://www.w3.org/2000/svg", "path");
      路.setAttribute("d", "m6 9 6 6 6-6");
      箭.appendChild(路);
      钮.appendChild(箭);

      // 标题后面那些 <a> 挪进一个包裹层
      var 包 = document.createElement("div");
      包.className = "导航项们";
      var 节点 = 标.nextSibling;
      while (节点) {
        var 下一个 = 节点.nextSibling;
        包.appendChild(节点);       // appendChild 会自动把节点从原位置摘走
        节点 = 下一个;
      }
      组.replaceChild(钮, 标);
      组.appendChild(包);
      return 钮;
    }

    // 组名：新模板有 data-组；旧模板没有，就取标题文字（「分类标签」等），
    // 同样稳定，能用来记忆和判断
    function 取组名(组, 标) {
      if (组.dataset.组) return 组.dataset.组;
      var 字 = 标 ? 标.textContent.trim() : "";
      if (字) { 组.dataset.组 = 字; return 字; }
      return "";
    }

    function 记为展开(组) {
      组.classList.add("展开");
      var 标 = 组.querySelector(".后导航标");
      if (标) 标.setAttribute("aria-expanded", "true");
    }

    function 记为收起(组) {
      组.classList.remove("展开");
      var 标 = 组.querySelector(".后导航标");
      if (标) 标.setAttribute("aria-expanded", "false");
    }

    // 先把每一组都补成「标题按钮 + 项包裹层」的结构，再继续
    Array.prototype.forEach.call(组们, function (组) {
      补成新结构(组);
    });

    // 当前页在哪一组：模板给有 .选中 的那一项所在的组
    var 当前组 = null;
    Array.prototype.forEach.call(组们, function (组) {
      if (!当前组 && 组.querySelector(".后导航项.选中")) 当前组 = 组;
    });

    // 上次手动展开过的组名（存的是 data-组，改名不影响；找不到就不展开）
    var 记着的 = "";
    try { 记着的 = localStorage.getItem(存键) || ""; } catch (e) { 记着的 = ""; }

    var 要展开 = 当前组;
    // 记住的那组存在、且不是当前组时才用它 ——
    // 当前组永远优先，否则在 A 组页面看着 B 组的菜单，会以为点错了
    if (!要展开 && 记着的) {
      Array.prototype.forEach.call(组们, function (组) {
        if (组.dataset.组 === 记着的) 要展开 = 组;
      });
    }

    Array.prototype.forEach.call(组们, function (组) {
      if (组 === 要展开) 记为展开(组);
      else 记为收起(组);
    });

    // 一个组都没有 .选中 时（比如「我的账户」这种不在侧栏里的页），
    // 至少把第一组打开，别留一个全空的侧栏
    if (!要展开 && 组们.length) 记为展开(组们[0]);

    组们.forEach(function (组) {
      var 标 = 组.querySelector(".后导航标");
      if (!标) return;
      标.addEventListener("click", function () {
        收起别的(组);
        var 开着 = 组.classList.contains("展开");
        if (开着) 记为收起(组);
        else { 记为展开(组); 记住(组.dataset.组 || ""); }
        // 收起时清掉记忆，下次进来回到「当前页那组」的默认行为
        if (开着) 记住("");
      });
    });

    function 收起别的(留这组) {
      Array.prototype.forEach.call(组们, function (组) {
        if (组 !== 留这组) 记为收起(组);
      });
    }

    function 记住(名字) {
      try { localStorage.setItem(存键, 名字); } catch (e) { /* 隐私模式禁用了就算了 */ }
    }
  })();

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
