/* ============================================================
   后台「一排分组」拖拽排序（2026-11-26 第二版）

   为什么要有这个：
     歌单 / 片单 / 分类 原来只能在每行填一个数字调顺序。
     想把「爱情公寓」放到「闭眼聆听」前面，得先知道对方是几、
     还得连带改一串，实际上没人愿意用。用户明确要「拖动移动位置」。

   怎么接入：
     给 <tbody>（或任何包着一排的容器）加：
         data-可拖="歌单"      ← 种类，后端按它选表（白名单）
         data-排序址="..."     ← 提交地址
     每个直接子元素带：
         data-排序行  data-编号="12"
     里面放一个 <span class="拖把">⋮⋮</span> 当抓取点。

   第一版踩的坑（用户反馈「拖动有问题」）：
     那时候只是「松手后瞬间跳格」—— 手在动、东西不跟着动，
     看不出自己在拖什么；而且拖动中整行被刷成米黄，
     td 之间有空隙，看着碎成一块块。
     现在改成：被拖的那行跟手走（transform）、原位置留虚线占位、
     目标位置画一条插入线，松手才真正重排。

   为什么用 pointer 事件而不是 HTML5 的 dragstart：
     拖拽事件在触屏上根本不触发（手机平板完全没有），
     pointer 事件鼠标和手指走同一条路，一套代码到处能用。
   ============================================================ */
(function () {
  "use strict";

  var 令牌名 = "csrfmiddlewaretoken";

  function 取令牌() {
    var 域 = document.querySelector("input[name=" + 令牌名 + "]");
    if (域) return 域.value;
    var 匹配 = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/);
    return 匹配 ? decodeURIComponent(匹配[1]) : "";
  }

  function 取编号(行) {
    var 号 = 行.dataset.编号;
    if (号 === undefined || 号 === null || 号 === "") return null;
    return 号;
  }

  /* 容器里所有「可排的行」，按当前 DOM 顺序。 */
  function 取行们(容器) {
    var 结果 = [];
    for (var i = 0; i < 容器.children.length; i++) {
      var 行 = 容器.children[i];
      if (行.hasAttribute && 行.hasAttribute("data-排序行")) 结果.push(行);
    }
    return 结果;
  }

  function 读顺序(容器) {
    return 取行们(容器).map(取编号).filter(function (号) { return 号 !== null; });
  }

  /* ---------------------------------------------------------- 提交 */
  function 提交(容器, 顺序, 回滚) {
    var 种 = 容器.dataset.可拖;
    var 地址 = 容器.dataset.排序址 || "/写/排序/";

    if (window.__拖排序) {
      window.__拖排序.提交 = { 种类: 种, 地址: 地址, 编号们: 顺序 };
    }

    try {
      fetch(地址, {
        method: "POST",
        credentials: "same-origin",
        headers: {
          "Content-Type": "application/json; charset=utf-8",
          "X-CSRFToken": 取令牌(),
        },
        body: JSON.stringify({ 种类: 种, 编号们: 顺序 }),
      })
        .then(function (回) {
          if (!回.ok) throw new Error("HTTP " + 回.status);
          return 回.json();
        })
        .then(function (数据) {
          if (!数据 || !数据.ok) throw new Error((数据 && 数据.错) || "保存失败");
          闪一下("顺序已保存", true);
          if (回滚) 回滚.已保存 = 顺序.slice();
        })
        .catch(function (错) {
          if (window.__拖排序) window.__拖排序.失败 = String(错 && 错.message || 错);
          闪一下("顺序没保存上：" + 错.message, false);
          if (回滚 && 回滚.原来) 还原顺序(容器, 回滚.原来);
        });
    } catch (错) {
      /* fetch 本身就抛了（地址不合法、被拦、代码写错）：
         一定要留痕并提示，否则界面变了却没保存，人完全无从察觉。 */
      if (window.__拖排序) window.__拖排序.抛错 = String(错 && 错.message || 错);
      闪一下("顺序没保存上：" + 错.message, false);
      if (回滚 && 回滚.原来) 还原顺序(容器, 回滚.原来);
    }
  }

  function 闪一下(话, 好) {
    var 盒 = document.getElementById("拖拽提示");
    if (!盒) {
      盒 = document.createElement("div");
      盒.id = "拖拽提示";
      盒.className = "拖拽提示";
      document.body.appendChild(盒);
    }
    盒.textContent = 话;
    盒.dataset.态 = 好 ? "好" : "坏";
    盒.classList.add("显");
    clearTimeout(盒._定时);
    盒._定时 = setTimeout(function () { 盒.classList.remove("显"); }, 2200);
  }

  function 还原顺序(容器, 顺序) {
    var 表 = {};
    取行们(容器).forEach(function (行) {
      var 号 = 取编号(行);
      if (号 !== null) 表[号] = 行;
    });
    顺序.forEach(function (号) {
      var 行 = 表[String(号)];
      if (行) 容器.appendChild(行);
    });
  }

  /* ---------------------------------------------------------- 插入线 */
  function 建插入线() {
    var 线 = document.getElementById("拖插入线");
    if (!线) {
      线 = document.createElement("div");
      线.id = "拖插入线";
      线.className = "拖插入线";
      document.body.appendChild(线);
    }
    return 线;
  }

  function 画插入线(线, 上沿, 左, 宽) {
    线.style.top = Math.round(上沿) + "px";
    线.style.left = Math.round(左) + "px";
    线.style.width = Math.round(宽) + "px";
    线.classList.add("显");
  }

  function 藏插入线() {
    var 线 = document.getElementById("拖插入线");
    if (线) 线.classList.remove("显");
  }

  /* ---------------------------------------------------------- 拖一个容器 */
  function 收拾(容器) {
    if (容器.dataset.拖已挂 === "是") return;
    容器.dataset.拖已挂 = "是";

    var 拖着 = null;        // 正在拖的那一行
    var 起点Y = 0;
    var 位移 = 0;
    var 动了 = false;
    var 原序 = null;
    var 目标位 = 0;         // 松手后要插到第几个（在「去掉自己」的列表里）
    var 插入线 = 建插入线();

    /* 算「松手应该插在哪」。
       返回 0..n（n = 其它行的个数），意思是「插到其它行里的第几个之前」。

       为什么不用「被拖行的中心」而用「指针位置」：
         被拖行自己是跟着 pointerY 平移的，用它的中心算等于绕圈子 ——
         指针在上半就永远判定「往上一格」，指针在下半就永远「往下一格」，
         拖到哪儿都跳不过一格。直接用指针的 y 最直。

       为什么要减去「被拖行原来占的位置」：
         其它行是「去掉自己之后」的列表，序号天然错开一位，
         不减的话往下一格会多挪一格（踩过）。 */
    function 算目标位(事) {
      var 全部 = 取行们(容器);
      var 其它 = 全部.filter(function (行) { return 行 !== 拖着; });
      if (!其它.length) return 0;

      var 指针 = 事.clientY;
      /* 找到指针落在「其它行」里哪一个的上面，就从那一个之前插入。
         如果指针已经越过最后一行，就插到最后。 */
      var 位 = 其它.length;
      for (var i = 0; i < 其它.length; i++) {
        var 框 = 其它[i].getBoundingClientRect();
        if (指针 < 框.top + 框.height / 2) { 位 = i; break; }
      }
      return 位;
    }

    /* 按目标位画插入线。
       插入线要画在「如果现在松手，这一行会插到哪儿」的那条缝上。
       注意被拖的那行自己带着 translateY 在跟着手走，
       所以它的原位置空着 —— 插入线不该画在它自己的空位上，
       那样看起来像是「插到自己原来那里」，很迷惑。 */
    function 画线() {
      var 其它 = 取行们(容器).filter(function (行) { return 行 !== 拖着; });
      if (!其它.length) { 藏插入线(); return; }

      var 参考, 上沿;
      if (目标位 <= 0) {
        参考 = 其它[0];
        上沿 = 参考.getBoundingClientRect().top;
      } else if (目标位 >= 其它.length) {
        参考 = 其它[其它.length - 1];
        var 框 = 参考.getBoundingClientRect();
        上沿 = 框.bottom;
      } else {
        参考 = 其它[目标位];
        上沿 = 参考.getBoundingClientRect().top;
      }
      var 框2 = 参考.getBoundingClientRect();
      画插入线(插入线, 上沿 - 1, 框2.left, 框2.width);
    }

    /* 拖起来：记住起始位置，给行加「被拎起」的样式。
       位移用 transform 记在行上 —— 为什么不用 position:fixed：
       <tr> 脱离表格流会让列宽当场全变，表格散架。 */
    function 开始(事, 行) {
      拖着 = 行;
      动了 = false;
      位移 = 0;
      起点Y = 事.clientY;
      原序 = 读顺序(容器);
      目标位 = 取行们(容器).indexOf(行);
      行.classList.add("正在拖");
      document.body.classList.add("拖排序中");
      画线();
      try { 容器.setPointerCapture(事.pointerId); } catch (e) { /* 老浏览器没有就算了 */ }
    }

    function 移动(事) {
      if (!拖着) return;
      位移 = 事.clientY - 起点Y;
      if (Math.abs(位移) > 3) 动了 = true;
      // 「拎起来」：整行跟着手走一点点，但不会真的脱离表格
      拖着.style.transform = "translateY(" + 位移 + "px)";
      目标位 = 算目标位(事);
      画线();
      事.preventDefault();
    }

    function 结束(事) {
      if (!拖着) return;
      var 行 = 拖着;
      拖着 = null;

      行.classList.remove("正在拖");
      行.style.transform = "";
      document.body.classList.remove("拖排序中");
      藏插入线();
      try { 容器.releasePointerCapture(事.pointerId); } catch (e) { /* 同上 */ }

      window.__拖排序 = { 动了: 动了, 目标位: 目标位, 原序: 原序 };

      if (!动了) return;      // 只是点了一下，没真拖

      /* 松手这一刻才真的重排：把这一行放到「目标位」。
         注意：目标位 是「去掉自己之后」的序号，所以要先把自己摘出来。 */
      var 其它 = 取行们(容器).filter(function (x) { return x !== 行; });
      if (!其它.length) return;

      if (目标位 <= 0) {
        容器.insertBefore(行, 其它[0]);
      } else if (目标位 >= 其它.length) {
        容器.appendChild(行);
      } else {
        容器.insertBefore(行, 其它[目标位]);
      }

      var 新序 = 读顺序(容器);
      window.__拖排序.新序 = 新序;
      if (原序 && 原序.join(",") === 新序.join(",")) return;   // 顺序没变，不用提交
      提交(容器, 新序, { 原来: 原序 });
    }

    /* 只在「把手」上按下才开始拖 ——
       表格行里全是输入框和按钮，整行可拖的话点一下输入框就变成拖动了。 */
    容器.addEventListener("pointerdown", function (事) {
      var 把 = 事.target.closest(".拖把");
      if (!把 || !容器.contains(把)) return;
      var 行 = 把.closest("[data-排序行]");
      if (!行 || 行.parentElement !== 容器) return;
      if (事.pointerType === "mouse" && 事.button !== 0) return;   // 只认左键
      开始(事, 行);
      事.preventDefault();       // 别让浏览器顺便选文字 / 手机上滚动
    });

    容器.addEventListener("pointermove", 移动);
    容器.addEventListener("pointerup", 结束);
    容器.addEventListener("pointercancel", 结束);

    /* 键盘也能排：把手获得焦点后按上下方向键。
       为什么不只做鼠标拖动：手机上没有「拖」的手感，
       而且用键盘的人根本拖不了。 */
    容器.addEventListener("keydown", function (事) {
      var 把 = 事.target.closest(".拖把");
      if (!把) return;
      if (事.key !== "ArrowUp" && 事.key !== "ArrowDown") return;
      var 行 = 把.closest("[data-排序行]");
      if (!行) return;

      var 兄弟 = 取行们(容器);
      var 位 = 兄弟.indexOf(行);
      if (位 < 0) return;

      var 目标 = 事.key === "ArrowUp" ? 位 - 1 : 位 + 1;
      if (目标 < 0 || 目标 >= 兄弟.length) return;

      var 原 = 读顺序(容器);
      if (事.key === "ArrowUp") 容器.insertBefore(行, 兄弟[目标]);
      else 容器.insertBefore(兄弟[目标], 行);
      把.focus();
      提交(容器, 读顺序(容器), { 原来: 原 });
      事.preventDefault();
    });
  }

  function 全部收拾() {
    var 容器们 = document.querySelectorAll("[data-可拖]");
    for (var i = 0; i < 容器们.length; i++) 收拾(容器们[i]);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", 全部收拾);
  } else {
    全部收拾();
  }
})();
