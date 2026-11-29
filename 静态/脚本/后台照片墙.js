/* ============================================================
   后台 · 照片墙的交互（2026-11-27）

   这一页的重活都在模板和后端，JS 只干四件小事：
     1. 拖文件到投放区 → 填进 input，并告诉你有几张
     2. 勾选卡片 → 计数、点亮批量条、给卡片描边
     3. 拖 ⠿ 换顺序 → 松手就存（存完刷新，因为角标要重算）
     4. 提交后保住滚动位置 —— 不然改一句话就弹回页顶，没法连着改
   ============================================================ */
(function () {
  "use strict";

  /* ---------------------------------------------------------- 滚动位置 */
  /* 卡片上的输入框 onchange 就提交，整页刷新会跳回顶部。
     48 张照片改到第 30 张被弹回页顶是很折磨人的，所以记一下位置。 */
  var 滚位键 = "照片墙滚动位置";

  document.addEventListener("submit", function () {
    try {
      sessionStorage.setItem(滚位键, String(window.scrollY));
    } catch (e) { /* 隐私模式下存不进去，算了 */ }
  });

  try {
    var 旧位 = sessionStorage.getItem(滚位键);
    if (旧位 !== null) {
      sessionStorage.removeItem(滚位键);
      var 数 = parseInt(旧位, 10);
      if (数 > 0) {
        // 等图片把高度撑起来再滚，否则滚不到那么远
        window.addEventListener("load", function () {
          window.scrollTo(0, 数);
        });
        setTimeout(function () { window.scrollTo(0, 数); }, 260);
      }
    }
  } catch (e) { /* 同上 */ }

  /* ---------------------------------------------------------- 版式预览小图
     用户要「能不能给个预览图」。这里给两处挂上：
       · 上传条那个「传完怎么摆」下拉
       · 每一组的「一键铺开」下拉（每组各一张，选哪套画哪套）
     画图的部分在 版式预览.js，三个页面共用一份。 */
  var 版式们 = [];
  try {
    var 版牌 = document.getElementById("版式数据");
    if (版牌 && 版牌.textContent.trim()) 版式们 = JSON.parse(版牌.textContent) || [];
  } catch (错) { 版式们 = []; }

  if (window.挂版式预览 && 版式们.length) {
    window.挂版式预览(
      document.querySelector('.传设 input[name="版式"], .传设 select[name="版式"]'),
      document.getElementById("传预览"),
      版式们, 124
    );

    document.querySelectorAll(".组套").forEach(function (表) {
      window.挂版式预览(
        表.querySelector('select[name="版式"]'),
        表.querySelector(".组预览"),
        版式们, 108
      );
    });
  }

  /* ---------------------------------------------------------- 投放区 */
  var 投放 = document.getElementById("投放");
  var 文件框 = document.getElementById("图片们");

  function 说张数() {
    if (!投放 || !文件框) return;
    var 数 = 文件框.files ? 文件框.files.length : 0;
    var 标 = 投放.querySelector(".投放标");
    var 副 = 投放.querySelector(".投放副");
    if (数 > 0) {
      投放.classList.add("有货");
      标.textContent = "已选 " + 数 + " 张";
      副.textContent = "点右边的「传上去」就开始传";
    } else {
      投放.classList.remove("有货");
      标.textContent = "＋ 丢照片进来";
      副.textContent = "可以一次选几十张，也可以从这里整个拖进来";
    }
  }

  if (文件框) 文件框.addEventListener("change", 说张数);

  if (投放) {
    ["dragenter", "dragover"].forEach(function (名) {
      投放.addEventListener(名, function (e) {
        e.preventDefault();
        e.stopPropagation();
        投放.classList.add("拖到");
      });
    });
    ["dragleave", "dragend"].forEach(function (名) {
      投放.addEventListener(名, function (e) {
        e.preventDefault();
        投放.classList.remove("拖到");
      });
    });
    投放.addEventListener("drop", function (e) {
      e.preventDefault();
      e.stopPropagation();
      投放.classList.remove("拖到");
      var 来 = e.dataTransfer;
      if (!来 || !来.files || !来.files.length) return;
      // 把拖进来的文件塞给 input：这样提交还是走原来那条表单，不用另写一套上传
      try {
        文件框.files = 来.files;
      } catch (err) {
        投放.querySelector(".投放副").textContent = "这个浏览器不让直接拖，点一下选文件吧";
        return;
      }
      说张数();
    });
  }

  /* ---------------------------------------------------------- 勾选 */
  var 批条 = document.getElementById("批表");
  var 已选数 = document.getElementById("已选数");
  var 全选框 = document.getElementById("全选");

  function 更新勾选() {
    var 勾们 = document.querySelectorAll(".片选框:checked");
    var 数 = 勾们.length;

    document.querySelectorAll(".片卡").forEach(function (卡) {
      var 框 = 卡.querySelector(".片选框");
      卡.classList.toggle("勾了", !!(框 && 框.checked));
    });

    if (已选数) {
      已选数.textContent = 数 ? ("勾了 " + 数 + " 张") : "没勾选";
      已选数.classList.toggle("亮", 数 > 0);
    }
    if (批条) 批条.classList.toggle("亮", 数 > 0);

    var 全部 = document.querySelectorAll(".片选框");
    if (全选框) {
      全选框.checked = 数 > 0 && 数 === 全部.length;
      全选框.indeterminate = 数 > 0 && 数 < 全部.length;
    }
  }

  document.addEventListener("change", function (e) {
    if (e.target && e.target.classList && e.target.classList.contains("片选框")) {
      更新勾选();
    }
  });

  if (全选框) {
    全选框.addEventListener("change", function () {
      var 要 = 全选框.checked;
      document.querySelectorAll(".片选框").forEach(function (框) {
        框.checked = 要;
      });
      更新勾选();
    });
  }

  更新勾选();

  /* ---------------------------------------------------------- 拖动换顺序 */
  /* 只挂在卡片左上角那把 ⠿ 上。
     整张卡片可拖的话，在输入框里选段文字都会变成拖卡片，很难用。 */
  var 拖卡 = null;
  var 拖网 = null;

  function 取令牌() {
    var 藏 = document.querySelector("input[name=csrfmiddlewaretoken]");
    return 藏 ? 藏.value : "";
  }

  function 提交顺序(网) {
    var 号们 = [].slice.call(网.querySelectorAll(".片卡"))
      .map(function (卡) { return 卡.dataset.号; })
      .join(",");

    var 体 = new FormData();
    体.append("csrfmiddlewaretoken", 取令牌());
    体.append("动作", "重排");
    体.append("序们", 号们);

    fetch(location.pathname + location.search, {
      method: "POST",
      body: 体,
      headers: { "X-CSRFToken": 取令牌() },
      credentials: "same-origin"
    }).then(function (回) {
      if (!回.ok) throw new Error("存不上");
      return 回.json();
    }).then(function () {
      // 角标（P几·几）是后端按新顺序算的，刷新一次才对得上
      location.reload();
    }).catch(function () {
      var 数 = document.getElementById("已选数");
      if (数) {
        数.textContent = "顺序没存上，刷新一下再试";
        数.classList.add("亮");
      }
    });
  }

  /* 鼠标在这一格里，该插到哪张卡前面 */
  function 找位置(网, x, y) {
    var 卡们 = [].slice.call(网.querySelectorAll(".片卡")).filter(function (卡) {
      return 卡 !== 拖卡;
    });
    for (var i = 0; i < 卡们.length; i++) {
      var 框 = 卡们[i].getBoundingClientRect();
      // 还在这一行：看左半/右半；已经到下一行：看顶边
      if (y < 框.bottom && (y < 框.top || x < 框.left + 框.width / 2)) {
        return 卡们[i];
      }
    }
    return null;
  }

  document.querySelectorAll(".片把").forEach(function (把) {
    把.addEventListener("dragstart", function (e) {
      var 卡 = 把.closest(".片卡");
      if (!卡) return;
      拖卡 = 卡;
      拖网 = 卡.closest(".片网");
      卡.classList.add("拖着");
      e.dataTransfer.effectAllowed = "move";
      // 不给 dataTransfer 设数据的话，Firefox 不肯开始拖
      try { e.dataTransfer.setData("text/plain", 卡.dataset.号); } catch (err) { }
    });

    把.addEventListener("dragend", function () {
      if (拖卡) 拖卡.classList.remove("拖着");
      拖卡 = null;
      拖网 = null;
    });
  });

  document.querySelectorAll(".片网").forEach(function (网) {
    网.addEventListener("dragover", function (e) {
      if (!拖卡 || 网 !== 拖网) return;
      e.preventDefault();
      e.dataTransfer.dropEffect = "move";
      var 前 = 找位置(网, e.clientX, e.clientY);
      if (前 === null) {
        网.appendChild(拖卡);
      } else if (前 !== 拖卡.nextSibling) {
        网.insertBefore(拖卡, 前);
      }
    });

    网.addEventListener("drop", function (e) {
      if (!拖卡 || 网 !== 拖网) return;
      e.preventDefault();
      拖卡.classList.remove("拖着");
      var 卡 = 拖卡;
      拖卡 = null;
      拖网 = null;
      if (卡) 提交顺序(网);
    });
  });
})();
