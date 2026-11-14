/* ============================================================
   分类树的折叠 / 展开
   ------------------------------------------------------------
   两处用到：写文章页的分类选择、内容管理的分类筛选侧栏。
   逻辑一样，抽成一个文件，改一次两边都生效。

   为什么需要折叠：
    分类一多（比如「学习」下面挂前端、考研英语学习、考研单词…），
     侧栏会挤成很长一列，找分类得一直往下翻；写文章页那个
     还会因为名字太长被挤成两行。折叠起来只留主干，清爽很多。

   设计选择：
     · 默认全部展开 —— 选分类时一般想一眼看到全部；
       收起状态记在 localStorage，下次打开保持上次的样子
     · 折叠父分类时，把它的所有下级（不只直接子级）一起藏起来
     · 三角形 ▾ / ▸ 表示状态，点它只折叠不选中（和点名字区分开）
   ============================================================ */
(function () {
  "use strict";

  // 页面上可能有两棵树（理论上不会同时出现，写在这里兼容）
  var 树们 = document.querySelectorAll(".分类树, .分类筛树");
  if (!树们.length) return;

  // 存哪个键：只认「页面类型」，不带文章 id。
  // 之前用 pathname 前四段，写文章页是 /写/文章/新/、编辑页是 /写/文章/5/，
  // 每篇文章一个键，等于记不住 —— 刷新一次就恢复全展开了（踩过）。
  // 现在统一成 /写/文章/，两处页面共用一份折叠偏好。
  var 路径段 = location.pathname.split("/").filter(Boolean);
  var 存键 = "分类折叠:" + 路径段.slice(0, 2).join("/");
  if (document.querySelector(".分类筛树")) 存键 += ":内容管理";

  /* ---------------------------------------------------------- 读/写收起状态 */
  function 读状态() {
    try {
      var 原 = localStorage.getItem(存键);
      return 原 ? JSON.parse(原) : {};
    } catch (错) {
      return {};
    }
  }

  function 写状态(状) {
    try {
      localStorage.setItem(存键, JSON.stringify(状));
    } catch (错) {
      /* 隐身模式存不了，无所谓，只是下次不记住 */
    }
  }

  var 收起着 = 读状态();   // { 分类id: true } 表示这个分类的下一级被收起来了

  /* ---------------------------------------------------------- 一棵树 */
  树们.forEach(function (树) {
    // 这一棵树里所有行，按数据取它们的父子关系
    var 行们 = Array.prototype.slice.call(树.querySelectorAll("[data-编号]"));
    if (!行们.length) return;

    // 建 id → 行 的索引，方便找子孙
    var 索引 = {};
    行们.forEach(function (行) {
      索引[行.dataset.编号] = 行;
    });

    // 收集某个分类的所有子孙（含孙辈，递归）
    function 子孙们(编号) {
      var 结果 = [];
      行们.forEach(function (行) {
        if (行.dataset.父 === 编号) {
          结果.push(行);
          结果 = 结果.concat(子孙们(行.dataset.编号));
        }
      });
      return 结果;
    }

    // 按当前的收起状态，重新算每一行该显示还是藏起来
    function 重排() {
      行们.forEach(function (行) {
        var 应藏 = false;
        // 往上找祖先，只要有一个祖先收起来了，这一行就藏
        var 上 = 行.dataset.父;
        var 层 = 0;
        while (上 && 层 < 12) {
          if (收起着[上]) { 应藏 = true; break; }
          var 父行 = 索引[上];
          上 = 父行 ? 父行.dataset.父 : "";
          层 += 1;
        }
        行.classList.toggle("折着", 应藏);
      });

      // 三角方向由 CSS 根据 aria-expanded 画（不靠字符，字符渲染大小不好控）
      树.querySelectorAll("[data-折]").forEach(function (钮) {
        var 收 = !!收起着[钮.dataset.折];
        钮.setAttribute("aria-expanded", 收 ? "false" : "true");
        钮.title = 收 ? "展开子分类" : "收起子分类";
      });
    }

    // 点三角：只折叠，不触发选中
    树.addEventListener("click", function (事) {
      var 钮 = 事.target.closest("[data-折]");
      if (!钮) return;
      事.preventDefault();
      事.stopPropagation();          // 别让 label / a 收到这一下
      var 号 = 钮.dataset.折;
      收起着[号] = !收起着[号];
      if (!收起着[号]) delete 收起着[号];
      写状态(收起着);
      重排();
    });

    树._重排 = 重排;
    重排();
  });

  /* ---------------------------------------------------------- 全部展开 / 收起 */
  // 「全部收起」= 把所有「有子分类的」都标记为收起来
  // 「全部展开」= 清空状态
  document.querySelectorAll("[data-全开], [data-全收]").forEach(function (钮) {
    钮.addEventListener("click", function () {
      if (钮.hasAttribute("data-全开")) {
        收起着 = {};
      } else {
        收起着 = {};
        document.querySelectorAll("[data-折]").forEach(function (折钮) {
          收起着[折钮.dataset.折] = true;
        });
      }
      写状态(收起着);
      树们.forEach(function (树) { if (树._重排) 树._重排(); });
    });
  });
})();
