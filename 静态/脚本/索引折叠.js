/* ============================================================
   索引折叠（2026-11-25）

   为什么要有这个：
     这两处「分类标签」都是 flex-wrap 的，标签一多就一路换行，把内容挤没：
       · 视频/文章页的索引贴：34 枚时从 40px 长到 148px（4 行）
       · emo 页的歌单分隔卡：26 张时从 51px 长到 378px（8 行），
         把信插（歌单列表）从 485px 压到 158px —— 列表只剩一首能看见
     分类只会越来越多，这两条路都走不通。

   两套结构，展开方式不一样：
     · .帐索引（视频/文章页）：行内展开 —— 点开就铺开成几行
     · .台分隔们（emo 页）：浮层展开 —— 点开在下面浮起一块纸片
       为什么音乐用浮层：行内铺开时，信插会被推下去一截，展开那一瞬间很难看。
       浮层是 absolute，不占布局，信插一动不动（用户明确要求「展开不要有第二行」）。

   规则：
     · 卡不超过 下限（7 张）  → 原样，不插任何东西（不打扰现在的样子）
     · 超过                  → 只露前几张，其余收进「更多 N」
     · 当前选中的那张（.当前）永远露出来 —— 不能把用户正在看的那类藏起来
     · 默认收起；列表变化（换页、切歌单、追加）会重新判断
   ============================================================ */
(function () {
  "use strict";

  var 下限 = 7;      // 到这个数以内就不折叠，保持原样
  var 最少留 = 3;
  /* 量不出宽度时的兜底张数。必须定义在 算留几张 之前 ——
     var 有提升，但赋值不提升，写在后面会拿到 undefined。 */
  var 保留兜底 = 5;

  /* 两套结构：容器类名 → 单张卡的类名 + 展开方式。 */
  var 结构们 = [
    {
      容器: "帐索引", 卡: "帐索引贴", 外包: "帐索引格",
      更多: "帐索引更多", 盒: "帐索引余", 展开类: "已展开",
      浮层: false
    },
    {
      容器: "台分隔们", 卡: "台分隔", 外包: null,
      更多: "台分隔更多", 盒: "台分隔余", 展开类: "已展开",
      浮层: true
    }
  ];

  /* 取「一张卡」对应的外层元素：有的是卡本身，有的包在 .帐索引格 里。 */
  function 外套(元素, 结构) {
    if (!结构.外包) return 元素;
    return 元素.parentElement && 元素.parentElement.classList.contains(结构.外包)
      ? 元素.parentElement
      : 元素;
  }

  /* 估算「这一排一张卡大概多宽」：拿已经渲染出来的卡量。
     量不到（比如全都隐藏着）就退回一个保守值。 */
  function 量一张(卡们) {
    var 总 = 0, 数 = 0;
    for (var i = 0; i < 卡们.length && i < 8; i++) {
      var 宽 = 卡们[i].getBoundingClientRect().width;
      if (宽 > 0) { 总 += 宽; 数++; }
    }
    return 数 ? 总 / 数 : 90;
  }

  /* 这一排能放下几张（给「更多」预留一张的位置）。
     为什么按宽度算而不是写死：卡有宽有窄（「全部收藏」比「纯音乐」宽一截），
     写死数字时正好卡在换行边缘，多出来的那张被顶到第二行，
     「留 6 张」就变成了「留 5 张 + 一行空位」，还是有 2 行。 */
  function 算留几张(容器, 卡们) {
    var 容器宽 = 容器.getBoundingClientRect().width;
    if (!容器宽) return 保留兜底;
    var 单宽 = 量一张(卡们);
    // 间距按 6px 估（两套结构的 gap 都是 4~6px）
    var 能放 = Math.floor((容器宽 + 6) / (单宽 + 6)) - 1;   // 减 1 是给「更多」
    if (能放 < 最少留) 能放 = 最少留;
    if (能放 > 卡们.length - 1) 能放 = 卡们.length - 1;
    return 能放;
  }

  function 收拾(容器, 结构) {
    /* 已经折过了就别重复插按钮。但**必须能重新判断**：
       踩过的坑 —— 原来只看一个「折叠好=是」的标记就 return，
       结果页面刚打开时卡只有 4 张（不折叠，打了标记），
       之后换页 / 追加了新的卡，永远不再重算，永远不会折叠。
       现在改成：已经折过就跳过，没折过就每次重新数。 */
    if (容器.dataset.折叠好 === "是") return;

    var 卡们 = [].slice.call(容器.querySelectorAll("." + 结构.卡));
    if (卡们.length <= 下限) return;   // 不够多，这次不折（下次还有机会）

    /* 先算出「哪些必须露出来」：前 N 张 + 当前选中的那张。
       N 是按容器宽度算出来的（见 算留几张）——写死数字会在换行边缘翻车。 */
    var 外套们 = 卡们.map(function (卡) { return 外套(卡, 结构); });
    var 留几张 = 算留几张(容器, 卡们);
    var 必露 = 外套们.slice(0, 留几张);

    var 当前 = 容器.querySelector("." + 结构.卡 + ".当前");
    if (当前) {
      var 当前外套 = 外套(当前, 结构);
      if (必露.indexOf(当前外套) < 0) 必露.push(当前外套);
    }

    var 收起 = [];
    外套们.forEach(function (外) {
      if (必露.indexOf(外) < 0) 收起.push(外);
    });
    if (!收起.length) {
      容器.dataset.折叠好 = "是";
      return;
    }

    /* 「更多」这张卡，风格和其它卡一致。
       不用 <a>：它不跳转，用 <button> 才语义正确、也能被键盘操作。 */
    var 更多 = document.createElement("button");
    更多.type = "button";
    更多.className = 结构.卡 + " " + 结构.更多;
    更多.setAttribute("aria-expanded", "false");
    更多.innerHTML = '更多 <i>' + 收起.length + '</i>'
      + '<b class="帐索引箭" aria-hidden="true">▾</b>';
    更多.title = "还有 " + 收起.length + " 类，点开看全部";

    /* 收起的那些装进一个盒子。
       为什么用盒子包一层而不是逐个隐藏：
         逐个隐藏的话，展开状态要靠一堆循环去改；
         一个盒子只切一个类，简单、也不会漏。 */
    var 盒 = document.createElement("span");
    盒.className = 结构.盒;
    收起.forEach(function (外) { 盒.appendChild(外); });

    /* 浮层模式：盒子装进一块浮起来的纸片里。
       纸片是 absolute，不占布局 —— 展开时信插一动不动（用户要的就是这个）。 */
    var 浮层 = null;
    if (结构.浮层) {
      浮层 = document.createElement("div");
      浮层.className = "台分隔浮层";
      浮层.setAttribute("role", "group");
      浮层.appendChild(盒);
      容器.appendChild(浮层);
    } else {
      容器.appendChild(盒);
    }
    容器.appendChild(更多);

    var 开着 = false;
    function 切(开) {
      开着 = 开;
      容器.classList.toggle(结构.展开类, 开);
      更多.setAttribute("aria-expanded", 开 ? "true" : "false");
      更多.innerHTML = (开 ? "收起" : "更多")
        + ' <i>' + 收起.length + '</i>'
        + '<b class="帐索引箭" aria-hidden="true">' + (开 ? "▴" : "▾") + "</b>";
      更多.title = 开 ? "收起" : ("还有 " + 收起.length + " 类，点开看全部");
    }

    更多.addEventListener("click", function (事) {
      事.stopPropagation();
      切(!开着);
    });

    /* 浮层模式下：点别处、按 Esc 都收起来。
       为什么要 stopPropagation：不拦的话，点「更多」这个动作本身
       也会被下面那个 document 监听收到，于是「点开」立刻又被「点别处」关掉。 */
    if (结构.浮层) {
      document.addEventListener("click", function (事) {
        if (!开着) return;
        if (容器.contains(事.target)) return;
        切(false);
      });
      document.addEventListener("keydown", function (事) {
        if (开着 && 事.key === "Escape") 切(false);
      });
    }

    容器.dataset.折叠好 = "是";
  }

  function 全部收拾() {
    结构们.forEach(function (结构) {
      var 容器们 = document.querySelectorAll("." + 结构.容器);
      for (var i = 0; i < 容器们.length; i++) {
        收拾(容器们[i], 结构);
      }
    });
  }

  /* 书页.js 换页（SPA 式）时只换 .主区，不会重新执行这个脚本 ——
     所以既要在首次加载时跑，也要在换页后跑。
     监听方式是轻量的：换页会改 .主区 内容，用 MutationObserver 盯它。 */
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", 全部收拾);
  } else {
    全部收拾();
  }

  /* 换页后重跑。
     为什么不用 setInterval 轮询：轮询会一直在跑，白烧 CPU；
     这里只在 .主区 的子节点变化时触发一次，本来就该在这时候做。 */
  var 主区 = document.querySelector(".主区");
  if (主区 && !window.__索引折叠已挂) {
    window.__索引折叠已挂 = true;
    var 待 = null;
    new MutationObserver(function () {
      /* 防抖：一次换页会触发几十条 mutation，攒一下再跑 */
      if (待) clearTimeout(待);
      待 = setTimeout(全部收拾, 60);
    }).observe(主区, { childList: true, subtree: true });
  }
})();
