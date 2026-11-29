/* ============================================================
   后台 · 手账排版编辑器（2026-11-27）

   这一页要做的事：把跨页上的图片框、文字框、胶带、便签
   用鼠标拖着摆，摆完保存。所以核心只有三件：
     ① 把数据渲染成画布上的块（所见即所得，和前台长得一样）
     ② 拖 / 拉手柄改位置和大小，实时写回内存里的坐标
     ③ 保存时把整页坐标一次提交（服务端按「没提交的就删」处理）

   为什么坐标全用「相对画布的百分比」：
     画布是固定 1500x900，但编辑台宽度随浏览器变。
     用百分比存、用百分比画，缩放多少都不会跑偏。

   为什么拖拽用 Pointer Events 而不是 mouse：
     一套代码同时管鼠标、触摸屏、手写笔，平板也能摆。
   ============================================================ */
(function () {
  "use strict";

  var 环境 = window.__编环境 || {};
  var 台 = document.getElementById("编排台");
  var 布 = document.getElementById("编排布");
  var 属空 = document.getElementById("编属空");
  var 属组 = document.getElementById("编属组");
  var 属题 = document.getElementById("编属题");
  var 提示 = document.getElementById("编排提示");
  var 传图框 = document.getElementById("编传图");
  if (!台 || !布) return;

  var 设计宽 = 1500;
  var 设计高 = 900;

  /* ---------------- 读初始数据 ---------------- */
  var 元素们 = [];
  try {
    var 数据牌 = document.getElementById("编数据");
    if (数据牌 && 数据牌.textContent.trim()) {
      元素们 = JSON.parse(数据牌.textContent) || [];
    }
  } catch (错) {
    元素们 = [];
  }

  var 选号 = -1;        /* 当前选中的下标，-1 = 没选 */
  var 待传类型 = "";     /* 「加图片/加贴纸」点开的文件框，选完要变成什么类型 */

  /* 默认槽位（服务端从模板里扒出来的那 8 个照片位）。
     上传后懒得摆就直接按槽位落下去 —— 用户原话：
     「如果我不想摆放的话，上传图片直接就是默认有几个摆法随机到默认摆放就行了」。 */
  var 槽位们 = [];
  try {
    var 槽牌 = document.getElementById("编槽位");
    if (槽牌 && 槽牌.textContent.trim()) 槽位们 = JSON.parse(槽牌.textContent) || [];
  } catch (错) { 槽位们 = []; }

  /* ---------------- 撤销 / 重做 ----------------
     每做一次改动就往栈里压一份快照（坐标、框、文字全在）。
     为什么整份快照而不是记「哪一项变了」：
       编辑器里一次拖动就会改坐标，记差异要处理合并、要处理顺序，
       很容易出现「撤销一次只退半个动作」。快照最笨但绝对不会错，
       一页也就几十个元素，一份 JSON 几十 KB，压 40 步完全没问题。 */
  var 历史 = [];
  var 历史位 = -1;
  var 最多历史 = 40;

  function 快照() {
    return JSON.stringify(元素们);
  }

  function 压历史() {
    var 现在 = 快照();
    /* 和栈顶一样就不重复压，否则拖动时的 pointerup 会塞一堆重复 */
    if (历史位 >= 0 && 历史[历史位] === 现在) return;
    历史 = 历史.slice(0, 历史位 + 1);
    历史.push(现在);
    if (历史.length > 最多历史) 历史.shift();
    历史位 = 历史.length - 1;
    刷新撤销钮();
  }

  function 刷新撤销钮() {
    var 撤 = document.getElementById("编撤销");
    var 重 = document.getElementById("编重做");
    if (撤) 撤.disabled = 历史位 <= 0;
    if (重) 重.disabled = 历史位 >= 历史.length - 1;
  }

  function 跳历史(位) {
    if (位 < 0 || 位 >= 历史.length) return;
    历史位 = 位;
    元素们 = JSON.parse(历史[历史位]);
    if (选号 >= 元素们.length) 选号 = -1;
    画();
    刷新撤销钮();
  }

  function 撤销() {
    跳历史(历史位 - 1);
    说("撤销了");
  }

  function 重做() {
    跳历史(历史位 + 1);
    说("重做了");
  }

  /* 框样式改成缩略图网格了（用户要求「不要写文字，要能直接看出长什么样」）。
     这个网格管两件事：
       · 给「＋ 图片」定上传时要套的框（记在 localStorage）
       · 给当前选中的元素换框
     点一下两件事同时生效 —— 少一个「我到底改了哪个」的疑问。 */
  var 框格 = document.getElementById("编框格");
  var 上传框 = "拍立得";
  try {
    var 记住的框 = window.localStorage.getItem("手账.上传框");
    if (记住的框) 上传框 = 记住的框;
  } catch (错) { /* 隐私模式下 localStorage 会抛，忽略 */ }

  function 当前框(类型) {
    /* 贴纸永远不用框 —— 贴纸就是「剪下来直接贴」，
       给它加个白边就变成小照片了。 */
    if (类型 === "贴纸") return "无框";
    return 上传框 || "拍立得";
  }

  /* 高亮当前这个框（选中的元素优先，没有选中就是「上传用的框」）。
     ★ 2026-11-27：框格子收进浮层了，收起状态下要能看出「现在是哪个框」，
     所以顺手把按钮上的小样和名字一起换掉 —— 小样直接抄网格里那一格的内容。 */
  function 亮框(值) {
    var 选中钮 = null;
    if (框格) {
      Array.prototype.slice.call(框格.querySelectorAll(".编框样")).forEach(function (钮) {
        var 是 = 钮.dataset.框 === 值;
        钮.classList.toggle("选中", 是);
        if (是) 选中钮 = 钮;
      });
    }

    var 名牌 = document.getElementById("编框名");
    var 小样 = document.getElementById("编框小样");
    if (名牌) {
      名牌.textContent = 选中钮
        ? (选中钮.querySelector(".框样名").textContent || 值)
        : (值 || "不套框");
    }
    if (小样) {
      小样.className = "框样片 自块" + (值 ? " 框-" + 值 : "");
      小样.innerHTML = 选中钮
        ? 选中钮.querySelector(".框样框").innerHTML
        : '<i class="框样图"></i>';
    }
  }

  /* 浮层的开合：点按钮开、点外面关、按 Esc 关 */
  var 框开钮 = document.getElementById("编框开");
  var 框层 = document.getElementById("编框层");

  function 收框层(收) {
    if (!框层) return;
    框层.hidden = 收;
    if (框开钮) 框开钮.classList.toggle("开", !收);
  }

  if (框开钮 && 框层) {
    框开钮.addEventListener("click", function (事) {
      事.stopPropagation();
      收框层(!框层.hidden);
    });
    document.addEventListener("pointerdown", function (事) {
      if (框层.hidden) return;
      if (框层.contains(事.target) || 框开钮.contains(事.target)) return;
      收框层(true);
    });
    document.addEventListener("keydown", function (事) {
      if (事.key === "Escape" && !框层.hidden) 收框层(true);
    });
  }

  if (框格) {
    框格.addEventListener("click", function (事) {
      var 钮 = 事.target.closest(".编框样");
      if (!钮) return;
      var 值 = 钮.dataset.框;

      /* ① 记成「上传时用这个框」 */
      上传框 = 值;
      try { window.localStorage.setItem("手账.上传框", 值); }
      catch (错) { /* 同上 */ }

      /* ② 要是正选着某个元素，直接给它换框 */
      var 元 = 元在();
      if (元) {
        元.框 = 值;
        /* 圆形框必须正方形，否则画出来是椭圆 */
        if (值 === "圆形") {
          元.高 = Math.round((元.宽 || 10) * (1500 / 900) * 100) / 100;
        }
        画();
        压历史();
        说("这个元素换成「" + 钮.querySelector(".框样名").textContent + "」了", "好");
      } else {
        亮框(值);
        说("新传的图片会用「" + 钮.querySelector(".框样名").textContent + "」", "好");
      }
      /* 挑完就把浮层收了 —— 接着多半要拖东西，别挡着画布 */
      收框层(true);
    });
  }

  /* ---------------- 缩放 ----------------
     ★ 2026-11-27 改：不只按宽度缩，还看一屏放不放得下。
     原来只按宽度算：宽屏下 1680 的窗口能算出 0.75 倍、画布 678px 高，
     加上顶部三条工具条正好卡在窗口底 —— 用户截图里画布下半截被切掉了，
     原话「部分露出来，看上去也杂乱」。
     现在再跟「窗口里还剩多少高度」比一次，取小的那个，
     一进页面整张跨页就完整躺在屏幕上。
     用「文档绝对位置」而不是「视口相对位置」算剩余高度：
     否则一滚动剩余高度就变，画布会跟着忽大忽小。 */
  function 量缩放() {
    var 宽 = 台.clientWidth;
    if (!(宽 > 0)) return 0.4;
    var 倍 = 宽 / 设计宽;

    var 顶在文档里 = 台.getBoundingClientRect().top + (window.scrollY || 0);
    var 剩 = window.innerHeight - 顶在文档里 - 14;
    if (剩 > 240) {
      /* 最小 0.55：再小就点不准了，宁可让它稍微滚一下 */
      倍 = Math.min(倍, Math.max(0.55, 剩 / 设计高));
    }
    return 倍;
  }

  function 缩() {
    var 倍 = 量缩放();
    布.style.transform = "scale(" + 倍 + ")";
    /* 台子的高度得自己设：CSS 里是 padding-top:60% 撑出来的比例，
       一旦改成按高度缩，那个 60% 就不对了，画布底下会空一大块。 */
    台.style.paddingTop = "0px";
    台.style.height = Math.round(设计高 * 倍) + "px";

    /* 画布比台子窄的话（按高度缩的时候会这样），左右居中，
       不然右边空一大条、看着像画布歪了。 */
    var 布宽 = 设计宽 * 倍;
    var 两边 = Math.max(0, (台.clientWidth - 布宽) / 2);
    布.style.left = Math.round(两边) + "px";
  }

  /* ---------------- 渲染 ---------------- */
  function 建块(元, 序) {
    var 块 = document.createElement("div");
    块.className = "编块 类-" + (元.类型 || "图片") + " 框-" + (元.框 || "无框");
    块.dataset.序 = 序;
    块.style.left = (元.x || 0) + "%";
    块.style.top = (元.y || 0) + "%";
    块.style.width = (元.宽 || 10) + "%";
    块.style.height = (元.高 || 10) + "%";
    块.style.transform = "rotate(" + (元.旋转 || 0) + "deg)";
    块.style.zIndex = String(元.层级 || 10);

    var 身 = document.createElement("div");
    身.className = "块身";

    if (元.类型 === "图片" || 元.类型 === "贴纸") {
      if (元.图址) {
        var 图 = document.createElement("img");
        图.src = 元.图址;
        图.alt = "";
        图.draggable = false;
        身.appendChild(图);
      } else {
        身.style.background =
          "repeating-linear-gradient(45deg,#eee 0 8px,#e3e3e3 8px 16px)";
      }
    } else if (元.类型 === "文字" || 元.类型 === "便签") {
      var 字 = document.createElement("div");
      字.className = "块字";
      字.textContent = 元.文字 || "";
      /* 字号 0 = 用框样式自带的；大于 0 就压一个行内字号上去。
         老排版那几张纸条是 10.5px，不单独给字号会撑破框。 */
      if (元.字号 > 0) 字.style.fontSize = 元.字号 + "px";
      身.appendChild(字);
    } else if (元.类型 === "胶带") {
      身.style.background = 胶带底色(元.色);
    } else if (元.类型 === "色块") {
      身.style.background = 色块底色(元.色);
    }

    块.appendChild(身);

    /* 四个角各一个小手柄。
       用户说「没有放大放小的能力」—— 原来只有一个右下角 14px 的点，
       缩到 0.75 倍只剩 10px，基本看不见也抓不住。
       现在四角都能拉，而且手柄加大、带白边。 */
    ["nw", "ne", "sw", "se"].forEach(function (向) {
      var 柄 = document.createElement("span");
      柄.className = "编手柄 柄-" + 向;
      柄.dataset.向 = 向;
      块.appendChild(柄);
    });

    /* 顶上那个转角度的手柄。
       用户说「没有做旋转」—— 属性面板里其实有滑条，但藏在右边那栏里，
       而且拖着一个东西转比在面板里找滑条直观得多。
       这里直接给一个可以拖着转的圆点。 */
    var 转柄 = document.createElement("span");
    转柄.className = "编转柄";
    转柄.title = "按住拖动：旋转";
    块.appendChild(转柄);

    if (序 === 选号) 块.classList.add("选中");
    return 块;
  }

  function 胶带底色(色) {
    var 表 = {
      薄荷: "rgba(186, 226, 210, .85)",
      樱粉: "rgba(248, 205, 214, .9)",
      杏橙: "rgba(250, 215, 180, .9)",
      牛皮: "rgba(214, 196, 164, .9)",
      柠檬: "rgba(246, 232, 168, .9)"
    };
    var 底 = 表[色] || "rgba(227, 214, 180, .85)";
    return "repeating-linear-gradient(96deg," +
      "rgba(255,255,255,.6) 0 1px, transparent 1px 3px)," + 底;
  }

  /* 色块是实色纸片（底纸、卡其方贴纸、印章底），不是半透明的胶带 */
  function 色块底色(色) {
    var 表 = {
      白: "#FDFBF6",
      牛皮: "#D8B98F",
      卡其: "#D8B98F",
      深卡其: "#C9A472",
      墨: "#2b2823",
      薄荷: "#BAE2D2",
      樱粉: "#F8CDD6",
      杏橙: "#FAD7B4",
      柠檬: "#F6E8A8"
    };
    return 表[色] || "#D8B98F";
  }

  function 画() {
    /* 只清掉块，保留背景那三层（纸纹/中缝/内框） */
    Array.prototype.slice.call(布.querySelectorAll(".编块"))
      .forEach(function (块) { 块.remove(); });
    元素们.forEach(function (元, 序) {
      布.appendChild(建块(元, 序));
    });
    同步属性();
  }

  /* ---------------- 属性面板 ---------------- */
  function 元在() {
    return 选号 >= 0 && 选号 < 元素们.length ? 元素们[选号] : null;
  }

  function 同步属性() {
    var 元 = 元在();
    if (!元) {
      属空.hidden = false;
      属组.hidden = true;
      /* 没选中东西时，框按钮回到「新传的图用哪个框」——
         否则会一直停在上一个选中元素的框上，看着像改了没生效 */
      亮框(上传框);
      return;
    }
    属空.hidden = true;
    属组.hidden = false;
    属题.textContent = "第 " + (选号 + 1) + " 个 · " + (元.类型 || "图片");

    document.getElementById("编框现").textContent = 元.框 || "（不套框）";
    亮框(元.框 || "");
    document.getElementById("编文字").value = 元.文字 || "";
    document.getElementById("编色").value = 元.色 || "";
    document.getElementById("编旋转").value = String(元.旋转 || 0);
    document.getElementById("编旋转值").textContent = String(元.旋转 || 0);
    document.getElementById("编层级").value = String(元.层级 || 10);
    document.getElementById("编层级值").textContent = String(元.层级 || 10);
    var 字滑 = document.getElementById("编字号");
    if (字滑) {
      字滑.value = String(元.字号 || 0);
      document.getElementById("编字号值").textContent =
        元.字号 > 0 ? (元.字号 + "px") : "默认";
    }

    /* 只有文字/便签才显示「写点什么」和字号；只有胶带才显示颜色 */
    document.getElementById("编文字行").hidden =
      !(元.类型 === "文字" || 元.类型 === "便签");
    document.getElementById("编字号行").hidden =
      !(元.类型 === "文字" || 元.类型 === "便签");
    document.getElementById("编色行").hidden =
      !(元.类型 === "胶带" || 元.类型 === "色块");

    /* 「换一张照片 / 对换」只对图片和贴纸有意义 */
    var 换行 = document.getElementById("编换图行");
    if (换行) 换行.hidden = !(元.类型 === "图片" || 元.类型 === "贴纸");
    var 样 = document.getElementById("编换图样");
    if (样) {
      样.src = 元.图址 || "";
      样.alt = "";
    }
  }

  /* ---------------- 选中 ---------------- */
  function 选(序) {
    选号 = 序;
    Array.prototype.slice.call(布.querySelectorAll(".编块")).forEach(function (块) {
      块.classList.toggle("选中", Number(块.dataset.序) === 选号);
    });
    同步属性();
  }

  /* ---------------- 拖动 / 缩放 ---------------- */
  var 拖 = null;

  布.addEventListener("pointerdown", function (事) {
    var 转柄 = 事.target.closest(".编转柄");
    var 柄 = 事.target.closest(".编手柄");
    var 块 = 事.target.closest(".编块");
    if (!块) {
      /* 点空白处 = 取消选中 */
      选(-1);
      return;
    }

    var 序 = Number(块.dataset.序);
    选(序);
    var 元 = 元素们[序];
    if (!元) return;

    事.preventDefault();
    拖 = {
      模式: 转柄 ? "旋转" : (柄 ? "大小" : "移动"),
      向: 柄 ? 柄.dataset.向 : "",
      序: 序,
      起X: 事.clientX,
      起Y: 事.clientY,
      起x: 元.x || 0,
      起y: 元.y || 0,
      起宽: 元.宽 || 10,
      起高: 元.高 || 10,
      倍: 量缩放()
    };
    /* 旋转要从「元素中心」算角度，先把中心存下来 */
    if (转柄) {
      var r = 块.getBoundingClientRect();
      拖.心X = r.left + r.width / 2;
      拖.心Y = r.top + r.height / 2;
    }
    块.setPointerCapture && 块.setPointerCapture(事.pointerId);
  });

  window.addEventListener("pointermove", function (事) {
    if (!拖) return;
    var 元 = 元素们[拖.序];
    if (!元) return;

    /* 旋转：鼠标相对元素中心的角度，减 90 度是因为手柄在正上方 */
    if (拖.模式 === "旋转") {
      var 角 = Math.atan2(事.clientY - 拖.心Y, 事.clientX - 拖.心X) * 180 / Math.PI + 90;
      /* 归一到 -180~180，再四舍到 0.5 度，拖出来不会有一堆小数 */
      while (角 > 180) 角 -= 360;
      while (角 < -180) 角 += 360;
      元.旋转 = Math.round(角 * 2) / 2;
      var 转块 = 布.querySelector('.编块[data-序="' + 拖.序 + '"]');
      if (转块) 转块.style.transform = "rotate(" + 元.旋转 + "deg)";
      var 滑 = document.getElementById("编旋转");
      if (滑) {
        滑.value = String(元.旋转);
        document.getElementById("编旋转值").textContent = String(元.旋转);
      }
      return;
    }

    /* 屏幕像素 → 画布百分比：先除缩放得到设计像素，再除以 1500/900 */
    var 横 = (事.clientX - 拖.起X) / 拖.倍;
    var 纵 = (事.clientY - 拖.起Y) / 拖.倍;

    if (拖.模式 === "移动") {
      元.x = 四舍(拖.起x + 横 / 设计宽 * 100);
      元.y = 四舍(拖.起y + 纵 / 设计高 * 100);
    } else {
      /* 从哪个角拉的，就往哪边改：
         拉左上角 → 宽变小的同时 x 往右移（右下角不动），四角都这样才自然。 */
      var 向 = 拖.向 || "se";
      var 宽 = 拖.起宽;
      var 高 = 拖.起高;
      var x = 拖.起x;
      var y = 拖.起y;
      var 横比 = 横 / 设计宽 * 100;
      var 纵比 = 纵 / 设计高 * 100;
      var 最小宽 = 2;
      var 最小高 = 1;

      if (向.indexOf("e") >= 0) {
        宽 = Math.max(最小宽, 拖.起宽 + 横比);
      }
      if (向.indexOf("w") >= 0) {
        var 新宽 = Math.max(最小宽, 拖.起宽 - 横比);
        宽 = 新宽;
        x = 拖.起x + (拖.起宽 - 新宽);
      }
      if (向.indexOf("s") >= 0) {
        高 = Math.max(最小高, 拖.起高 + 纵比);
      }
      if (向.indexOf("n") >= 0) {
        var 新高 = Math.max(最小高, 拖.起高 - 纵比);
        高 = 新高;
        y = 拖.起y + (拖.起高 - 新高);
      }

      /* 圆形框必须保持正方形，不然拉着拉着就变椭圆了 */
      if (元.框 === "圆形") {
        高 = Math.round(宽 * (设计宽 / 设计高) * 100) / 100;
        if (向.indexOf("n") >= 0) y = 拖.起y + (拖.起高 - 高);
      }

      元.宽 = 四舍(宽);
      元.高 = 四舍(高);
      元.x = 四舍(x);
      元.y = 四舍(y);
    }

    /* 直接改现有 DOM，不整块重画 —— 重画会在拖动时闪 */
    var 块 = 布.querySelector('.编块[data-序="' + 拖.序 + '"]');
    if (块) {
      块.style.left = 元.x + "%";
      块.style.top = 元.y + "%";
      块.style.width = 元.宽 + "%";
      块.style.height = 元.高 + "%";
    }
  });

  window.addEventListener("pointerup", function () {
    if (!拖) return;
    var 动过 = 拖.模式;
    拖 = null;
    /* 拖完才压一次历史 —— 拖动过程中每一帧都压的话，
       撤销一次只退一个像素，根本没法用。 */
    if (动过) 压历史();
  });

  function 四舍(数) {
    return Math.round(数 * 100) / 100;
  }

  /* ---------------- 属性面板的改动 ---------------- */
  function 改(键, 值) {
    var 元 = 元在();
    if (!元) return;
    元[键] = 值;
    画();
    压历史();
  }

  document.getElementById("编文字").addEventListener("input", function (事) {
    var 元 = 元在();
    if (!元) return;
    元.文字 = 事.target.value;
    /* 文字是边打边变的，只更新那一个块的字，不整块重画（否则光标会跳） */
    var 块 = 布.querySelector('.编块[data-序="' + 选号 + '"] .块字');
    if (块) 块.textContent = 元.文字;
  });
  document.getElementById("编色").addEventListener("change", function (事) {
    改("色", 事.target.value.trim());
  });
  document.getElementById("编旋转").addEventListener("input", function (事) {
    var 元 = 元在();
    if (!元) return;
    元.旋转 = Number(事.target.value);
    document.getElementById("编旋转值").textContent = String(元.旋转);
    var 块 = 布.querySelector('.编块[data-序="' + 选号 + '"]');
    if (块) 块.style.transform = "rotate(" + 元.旋转 + "deg)";
  });
  document.getElementById("编层级").addEventListener("input", function (事) {
    var 元 = 元在();
    if (!元) return;
    元.层级 = Number(事.target.value);
    document.getElementById("编层级值").textContent = String(元.层级);
    var 块 = 布.querySelector('.编块[data-序="' + 选号 + '"]');
    if (块) 块.style.zIndex = String(元.层级);
  });

  /* 字号：边拖边变，只改那一个块的字号，不整块重画 */
  var 字滑 = document.getElementById("编字号");
  if (字滑) {
    字滑.addEventListener("input", function (事) {
      var 元 = 元在();
      if (!元) return;
      元.字号 = Number(事.target.value);
      document.getElementById("编字号值").textContent =
        元.字号 > 0 ? (元.字号 + "px") : "默认";
      var 字 = 布.querySelector('.编块[data-序="' + 选号 + '"] .块字');
      if (字) 字.style.fontSize = 元.字号 > 0 ? (元.字号 + "px") : "";
    });
  }

  /* 「导入当前默认排版」：把模板里写死的那套坐标搬成可拖动的元素 */
  var 导钮 = document.getElementById("编导入");
  if (导钮) {
    导钮.addEventListener("click", function () {
      var 已有 = 元素们.length;
      if (已有 && !window.confirm(
          "这一页已经有 " + 已有 + " 个元素了。\n" +
          "导入会先清空它们，再按前台现在的默认排版重新铺一遍。\n\n确定吗？")) {
        return;
      }
      var 单 = new FormData();
      单.append("动作", "导入默认");
      单.append("册", 环境.册 || "");
      单.append("页", String(环境.页 || 1));
      带令牌(单);

      导钮.disabled = true;
      说("正在导入默认排版…");

      fetch(环境.保存址, { method: "POST", body: 单, credentials: "same-origin" })
        .then(function (回) { return 回.json(); })
        .then(function (果) {
          if (!果 || !果.好) throw new Error((果 && 果.错) || "导入失败");
          元素们 = 果.元素们 || [];
          选号 = -1;
          画();
          /* 导入是「重新来过」：把历史清空，以导入后的样子作为新起点。
             不清的话，撤销会把整页元素撤成空 —— 那不是用户想要的「撤销」。 */
          历史 = [];
          历史位 = -1;
          压历史();
          说("导入了 " + 果.建了 + " 个元素，现在可以拖着改了", "好");
        })
        .catch(function (错) {
          说("导入失败：" + 错.message, "错");
        })
        .then(function () {
          导钮.disabled = false;
        });
    });
  }

  document.getElementById("编置顶").addEventListener("click", function () {
    var 最大 = 10;
    元素们.forEach(function (元) { 最大 = Math.max(最大, 元.层级 || 10); });
    改("层级", 最大 + 1);
  });

  document.getElementById("编删除").addEventListener("click", function () {
    删掉选中的();
  });

  function 删掉选中的() {
    if (!元在()) return;
    元素们.splice(选号, 1);
    选号 = -1;
    画();
    压历史();
    说("删掉了");
  }

  /* ---------------------------------------------------------- 键盘
     用户要求「选中图片不能按 del 键删除」。
     顺手把 Ctrl+Z / Ctrl+Shift+Z 也接上 —— 有了撤销按钮，
     手总是会去摸这两个键。 */
  document.addEventListener("keydown", function (事) {
    /* 在输入框里打字时不要抢键：那是在写字，不是在操作画布 */
    var 目 = 事.target;
    var 在输入 = 目 && (目.tagName === "INPUT" || 目.tagName === "TEXTAREA"
                        || 目.isContentEditable);
    if (在输入) return;

    var 苹果 = 事.metaKey;
    var 控 = 事.ctrlKey || 苹果;

    if (控 && (事.key === "z" || 事.key === "Z")) {
      事.preventDefault();
      if (事.shiftKey) 重做(); else 撤销();
      return;
    }
    if (控 && (事.key === "y" || 事.key === "Y")) {
      事.preventDefault();
      重做();
      return;
    }
    if (控 && (事.key === "s" || 事.key === "S")) {
      /* Ctrl+S 直接存排版，省得每次去点按钮 */
      事.preventDefault();
      var 存 = document.getElementById("编排保存");
      if (存) 存.click();
      return;
    }
    if (事.key === "Delete" || 事.key === "Backspace") {
      if (元在()) {
        事.preventDefault();
        删掉选中的();
      }
      return;
    }
    if (事.key === "Escape") {
      选(-1);
    }
  });

  /* ---------------- 加东西 ---------------- */
  function 新位置(宽, 高) {
    /* 一个个往下错开，免得新加的叠在同一个点上找不着 */
    var 偏移 = (元素们.length % 8) * 3;
    return {
      x: 12 + 偏移,
      y: 12 + 偏移,
      宽: 宽,
      高: 高
    };
  }

  document.querySelectorAll("[data-加]").forEach(function (钮) {
    钮.addEventListener("click", function () {
      var 类 = 钮.dataset.加;

      if (类 === "图片" || 类 === "贴纸") {
        待传类型 = 类;
        传图框.value = "";
        传图框.click();
        return;
      }

      var 位 = 新位置(20, 14);
      var 元 = {
        编号: 0,
        类型: 类,
        图址: "",
        文字: 类 === "文字" ? "点右边写字" : (类 === "便签" ? "写点什么…" : ""),
        /* 文字默认不套框（就是「写下去」），便签默认套便签纸。 */
        框: 类 === "文字" ? "素字" : (类 === "便签" ? "便签" : ""),
        色: "",
        x: 位.x, y: 位.y, 宽: 位.宽, 高: 位.高,
        旋转: 类 === "胶带" ? -3 : 0,
        层级: 类 === "胶带" ? 40 : 20
      };
      if (类 === "胶带") { 元.宽 = 16; 元.高 = 2.8; 元.色 = "杏橙"; }
      if (类 === "色块") { 元.宽 = 9; 元.高 = 7; 元.色 = "牛皮"; 元.旋转 = 2; }

      元素们.push(元);
      选(元素们.length - 1);
      画();
      压历史();
    });
  });

  /* 上传后落在哪个位置：按「这一页已经放了几张照片」取下一个默认槽位。
     用户不想手动摆的时候，传一张就自动排进默认版式，不用拖。
     槽位用完了就回到第一个（叠加），至少位置是整齐的。 */
  function 自动槽位() {
    if (!槽位们.length) return null;
    var 已用 = 元素们.filter(function (元) {
      return 元.类型 === "图片" || 元.类型 === "贴纸";
    }).length;
    return 槽位们[已用 % 槽位们.length];
  }

  /* 选完图片：先传上去（服务端要落库才有图址），再把它加到画布上 */
  传图框.addEventListener("change", function () {
    var 文 = 传图框.files && 传图框.files[0];
    if (!文) return;

    var 槽 = 自动槽位();
    var 位 = 槽 ? { x: 槽.x, y: 槽.y, 宽: 槽.宽, 高: 槽.高 } : 新位置(22, 26);
    var 单 = new FormData();
    单.append("动作", "传图");
    单.append("册", 环境.册 || "");
    单.append("页", String(环境.页 || 1));
    单.append("图", 文);
    单.append("框", 槽 ? 槽.框 : 当前框(待传类型));
    单.append("x", String(位.x));
    单.append("y", String(位.y));
    单.append("宽", String(位.宽));
    单.append("高", String(位.高));
    单.append("层级", "20");
    带令牌(单);

    说("正在上传图片…");
    fetch(环境.传图址, { method: "POST", body: 单, credentials: "same-origin" })
      .then(function (回) { return 回.json(); })
      .then(function (果) {
        if (!果 || !果.元素) throw new Error((果 && 果.错) || "上传失败");
        var 元 = 果.元素;
        元.类型 = 待传类型 === "贴纸" ? "贴纸" : "图片";
        元素们.push(元);
        选(元素们.length - 1);
        画();
        说("图片放上来了，拖着摆吧", "好");
      })
      .catch(function (错) {
        说("上传失败：" + 错.message, "错");
      });
  });

  /* ---------------- 保存 ---------------- */
  function 带令牌(单) {
    var 牌 = document.querySelector("input[name=csrfmiddlewaretoken]");
    if (牌) 单.append("csrfmiddlewaretoken", 牌.value);
  }

  function 说(文, 态) {
    if (!提示) return;
    提示.textContent = 文;
    /* 提示条限宽会截断，全文挂到 title 上，鼠标停一下能看全 */
    提示.title = 文;
    提示.className = "编排提示" + (态 ? " " + 态 : "");
  }

  var 存钮 = document.getElementById("编排保存");
  存钮.addEventListener("click", function () {
    var 单 = new FormData();
    单.append("动作", "保存");
    单.append("册", 环境.册 || "");
    单.append("页", String(环境.页 || 1));
    单.append("元素们", JSON.stringify(元素们));
    带令牌(单);

    存钮.disabled = true;
    说("保存中…");

    fetch(环境.保存址, { method: "POST", body: 单, credentials: "same-origin" })
      .then(function (回) { return 回.json(); })
      .then(function (果) {
        if (!果 || !果.好) throw new Error((果 && 果.错) || "保存失败");
        /* 服务端会把新建的那些配上真编号，拿回来替换，免得再点一次保存又建一遍 */
        if (果.元素们) {
          var 旧选 = 选号;
          元素们 = 果.元素们;
          选号 = Math.min(旧选, 元素们.length - 1);
          画();
        }
        说("保存好了 · 留下 " + 果.留下 + " 个" +
           (果.删除 ? "，删掉 " + 果.删除 + " 个" : ""), "好");
      })
      .catch(function (错) {
        说("保存失败：" + 错.message, "错");
      })
      .then(function () {
        存钮.disabled = false;
      });
  });

  /* 滑条和文字框都是「连续输入」的：input 时已经实时改了，
     所以历史只在 change（松手 / 失焦）时压一次，否则撤销要按几十下。 */
  ["编旋转", "编层级", "编字号", "编文字", "编色"].forEach(function (号) {
    var 元 = document.getElementById(号);
    if (元) 元.addEventListener("change", function () { 压历史(); });
  });

  /* ---------------------------------------------------------- 套用版式
     用户：「也没有默认模板整理」，加上「这里排版没有解决，看上去也杂乱」。

     三套版式在**后端** 排版本式们 里定好坐标：
       · 槽位之间至少留 2% 的缝，不会你压我我压你
       · 全部落在 3.5%~93% 之间，离书页边远远的，不会「露出去」
       · 左右两页分开排，48% 那道书脊绝对不踩
       · 底部统一留白给便签
     前端只负责把这一页的图片按槽位一个个放进去。
     文字、便签、胶带、贴纸一律不动 —— 站长摆过的装饰不能被冲掉。 */
  var 版式们 = [];
  try {
    var 版牌 = document.getElementById("编版式数据");
    if (版牌 && 版牌.textContent.trim()) 版式们 = JSON.parse(版牌.textContent) || [];
  } catch (错) { 版式们 = []; }

  var 版选 = document.getElementById("编版式选");
  var 套钮 = document.getElementById("编套版");

  function 取版式() {
    var 值 = 版选 ? 版选.value : "0";
    return 版式们[Number(值)] || null;
  }

  /* 选中「★ 我的模板」时，旁边冒出一个「删模板」按钮。
     内置版式没有 data-自定，所以那个按钮平时是藏着的。 */
  var 删模钮 = document.getElementById("编删模板");

  function 刷删模板钮() {
    if (!删模钮 || !版选) return;
    var 项 = 版选.selectedOptions && 版选.selectedOptions[0];
    var 号 = 项 ? (项.dataset.自定 || "") : "";
    删模钮.hidden = !号;
    删模钮.dataset.号 = 号;
  }

  if (版选) 版选.addEventListener("change", 刷删模板钮);
  刷删模板钮();

  /* 下拉旁边那张小预览图：选哪套画哪套，不用点开试了才知道长什么样 */
  if (window.挂版式预览) {
    window.挂版式预览(版选, document.getElementById("编预览"), 版式们, 112);
  }

  if (套钮) {
    套钮.addEventListener("click", function () {
      var 式 = 取版式();
      var 槽们 = (式 && 式.槽) || [];
      if (!槽们.length) {
        说("这套版式没拿到坐标，换一个试试", "错");
        return;
      }

      /* 模板里带「装饰」= 这是站长自己存的一整页。
         那种情况下先把这一页原有的便签、胶带、小卡全清掉 ——
         模板自带一整套，不清就会叠成两份。 */
      var 有装饰 = Object.prototype.hasOwnProperty.call(式, "装饰");
      if (有装饰) {
        元素们 = 元素们.filter(function (元) {
          return 元.类型 === "图片" && (元.宽 || 0) >= 13;
        });
        选号 = -1;
      }

      var 序号们 = [];
      元素们.forEach(function (元, 序) {
        if (元.类型 === "贴纸") { 序号们.push(序); return; }
        if (元.类型 !== "图片") return;
        /* ★ 只排「真正的照片」。
           踩过：一页 8 张照片 + 3 张小卡，11 个图片元素全按槽位循环，
           多出来的 3 张从槽位 0 开始又铺一遍，正好盖在照片脸上 ——
           用户看到的就是「有东西露出来、很杂乱」。
           判据用大小：照片最小也有 15% 宽，小卡/角贴那种只有 5~7%。 */
        if ((元.宽 || 0) >= 13 && (元.高 || 0) >= 16) 序号们.push(序);
      });
      if (!序号们.length) {
        说("这一页还没有照片，先点「＋ 图片」传一张", "错");
        return;
      }

      /* 分配槽位之前先按「现在的视觉顺序」排一遍：
         从上到下分带、带内从左到右。
         不然直接按数组顺序排，重排完照片会互相串位，看着很突然。 */
      序号们.sort(function (甲, 乙) {
        var 元甲 = 元素们[甲], 元乙 = 元素们[乙];
        var 带甲 = Math.round((元甲.y || 0) / 25);
        var 带乙 = Math.round((元乙.y || 0) / 25);
        if (带甲 !== 带乙) return 带甲 - 带乙;
        return (元甲.x || 0) - (元乙.x || 0);
      });

      var 放了几 = 0;
      序号们.forEach(function (序, i) {
        /* 槽位用完就停手：剩下的照片保持原样，不要叠回第一个槽位 */
        if (i >= 槽们.length) return;
        var 槽 = 槽们[i];
        var 元 = 元素们[序];
        元.x = 槽.x;
        元.y = 槽.y;
        元.宽 = 槽.宽;
        元.高 = 槽.高;
        元.旋转 = 槽.旋转 || 0;
        /* 贴纸不套框，其他照槽位来 */
        if (元.类型 !== "贴纸" && 槽.框) 元.框 = 槽.框;
        放了几 += 1;
      });

      /* 胶带跟着照片走。
         胶带本来就是「把照片贴到纸上的那截胶布」，照片换了位置它留在原地，
         就变成一条凭空浮着、什么都没粘的胶布 —— 这正是用户说的「看上去也杂乱」。
         一条胶带对一张照片，按顺序贴在上沿偏左一点。
         模板自带装饰的话就不自动加，不然会和模板里的胶带重成两条。 */
      if (!有装饰) {
        var 带们 = 元素们.filter(function (元) { return 元.类型 === "胶带"; });
        带们.forEach(function (带, i) {
          var 槽 = 槽们[i % 槽们.length];
          if (!槽) return;
          带.x = Math.round((槽.x + 槽.宽 * 0.2) * 100) / 100;
          带.y = Math.round((槽.y - 1.6) * 100) / 100;
        });
      }

      /* 模板里的便签/胶带/小色块：原样复刻进来。
         编号给 0 = 后端当新元素建（保存时按「没编号就新建」处理）。 */
      if (有装饰) {
        (式.装饰 || []).forEach(function (饰) {
          元素们.push({
            编号: 0,
            类型: 饰.类型 || "便签",
            /* 小卡那种图片装饰带图址；便签这类是空字符串 */
            图址: 饰.图址 || "",
            文字: 饰.文字 || "",
            框: 饰.框 || "",
            色: 饰.色 || "",
            x: 饰.x || 0,
            y: 饰.y || 0,
            宽: 饰.宽 || 10,
            高: 饰.高 || 10,
            旋转: 饰.旋转 || 0,
            层级: 饰.层级 || 20,
            字号: 饰.字号 || 0,
            排序: 饰.排序 || 0,
          });
        });
      }

      画();
      压历史();

      var 名 = (版选 && 版选.selectedOptions && 版选.selectedOptions[0])
        ? 版选.selectedOptions[0].textContent : "版式";
      var 剩 = 序号们.length - 放了几;
      说("摆了 " + 放了几 + " 张 · " + 名 +
         (剩 > 0 ? " · 多出的 " + 剩 + " 张没动" : "") +
         (有装饰
           ? "（连便签小卡一起照模板复刻了 " + (式.装饰 || []).length + " 个）"
           : "（胶带已跟着贴回照片上沿，便签没动）"),
         "好");
    });
  }

  /* ---------------------------------------------------------- 存成模板 / 删模板
     用户要求：「可以把自己摆的某一页可以存储为模板」。

     存的时候后端会拆成两堆：
       照片 → 只留位置/框/旋转/尺寸（模板要能套到别的册，不能记住是哪张照片）
       便签/胶带/色块 → 连文字颜色字号一起留（这样套用是整页复现）
     存完刷新一次 —— 下拉是服务端渲染的，不刷新看不到新模板。 */
  var 存模钮 = document.getElementById("编存模板");

  if (存模钮) {
    存模钮.addEventListener("click", function () {
      var 名 = window.prompt("给这套模板起个名字，比如「春日四格」", "");
      if (名 === null) return;
      名 = (名 || "").trim();
      if (!名) {
        说("没名字存不了", "错");
        return;
      }

      var 单 = new FormData();
      单.append("动作", "存模板");
      单.append("册", 环境.册 || "");
      单.append("页", String(环境.页 || 1));
      单.append("名", 名);
      带令牌(单);

      存模钮.disabled = true;
      说("正在把这一页存成模板…");

      fetch(环境.保存址, { method: "POST", body: 单, credentials: "same-origin" })
        .then(function (回) { return 回.json(); })
        .then(function (果) {
          if (!果 || !果.好) throw new Error((果 && 果.错) || "存不上");
          说("存好了：「" + 果.名 + "」" + 果.位 + " 个照片位、" +
            果.装饰 + " 个装饰。刷新一下就能在下拉里选到", "好");
          setTimeout(function () { window.location.reload(); }, 1500);
        })
        .catch(function (错) {
          说("存模板失败：" + 错.message, "错");
          存模钮.disabled = false;
        });
    });
  }

  if (删模钮) {
    删模钮.addEventListener("click", function () {
      var 号 = 删模钮.dataset.号;
      if (!号) return;
      if (!window.confirm("删掉这套模板？已经用它摆好的页不受影响。")) return;

      var 单 = new FormData();
      单.append("动作", "删模板");
      单.append("编号", 号);
      带令牌(单);

      删模钮.disabled = true;
      fetch(环境.保存址, { method: "POST", body: 单, credentials: "same-origin" })
        .then(function (回) { return 回.json(); })
        .then(function (果) {
          if (!果 || !果.好) throw new Error((果 && 果.错) || "删不掉");
          说("模板「" + 果.名 + "」删掉了", "好");
          setTimeout(function () { window.location.reload(); }, 900);
        })
        .catch(function (错) {
          说("删模板失败：" + 错.message, "错");
          删模钮.disabled = false;
        });
    });
  }

  /* ---------------------------------------------------------- 换一张照片 / 两张对换
     用户要的「切换图片，和照片对换」。

     一个挑板干两件事：
       · 点一张页面上没人用的 → 换上去
       · 点一张页面上已经在用的 → 两张对换（图跟着换，位置不动）
     挑板里放两批图：这一册的照片（后端传的）+ 这一页上已有的图
     （老排版可能引用了别的册的照片，不列出来就没法对换）。
     改完只是改了内存，还要点「保存排版」才落库。 */
  var 册照片们 = [];
  try {
    var 册牌 = document.getElementById("编册照片");
    if (册牌 && 册牌.textContent.trim()) 册照片们 = JSON.parse(册牌.textContent) || [];
  } catch (错) { 册照片们 = []; }

  var 挑板 = document.getElementById("编挑板");
  var 挑格 = document.getElementById("编挑格");
  var 换图钮 = document.getElementById("编换图钮");

  function 换图(片) {
    var 元 = 元在();
    if (!元) return;

    /* 页面上已经有元素在用这张图 → 对换 */
    var 对号 = -1;
    元素们.forEach(function (一, 序) {
      if (序 !== 选号 && 一.类型 === "图片" && 一.图址 && 一.图址 === 片.图址) 对号 = 序;
    });

    if (对号 >= 0) {
      var 乙 = 元素们[对号];
      var 旧址 = 元.图址;
      var 旧图 = 元.图;
      元.图址 = 乙.图址;
      元.图 = 乙.图;
      乙.图址 = 旧址;
      乙.图 = 旧图;
      说("两张照片对换了位置，记得点「保存排版」", "好");
    } else {
      元.图址 = 片.图址;
      元.图 = 片.图 || "";
      说("换好了，记得点「保存排版」", "好");
    }

    画();
    压历史();
    if (挑板) 挑板.hidden = true;
  }

  function 开挑板() {
    if (!挑板 || !挑格) return;
    var 元 = 元在();
    if (!元) return;

    /* 这一页上已经用了哪些图 —— 用来标「在用」，点它就是换 */
    var 在用 = {};
    元素们.forEach(function (一) {
      if (一.类型 === "图片" && 一.图址) 在用[一.图址] = true;
    });

    var 见过 = {};
    var 片们 = [];
    册照片们.forEach(function (片) {
      if (!片.图址 || 见过[片.图址]) return;
      见过[片.图址] = true;
      片们.push({ 图: 片.图, 图址: 片.图址, 话: 片.话 || "" });
    });
    /* 页面上有、但这一册里没有的（老排版从别处带过来的），也列出来 */
    元素们.forEach(function (一) {
      if (一.类型 !== "图片" || !一.图址 || 见过[一.图址]) return;
      见过[一.图址] = true;
      片们.push({ 图: 一.图 || "", 图址: 一.图址, 话: "（这一页上的）" });
    });

    挑格.innerHTML = "";
    if (!片们.length) {
      var 空 = document.createElement("p");
      空.className = "编挑空";
      空.textContent = "这一册还没有别的照片 —— 先去「照片墙」传几张，再回来换。";
      挑格.appendChild(空);
    }

    片们.forEach(function (片) {
      var 钮 = document.createElement("button");
      钮.type = "button";
      钮.className = "编挑块"
        + (片.图址 === 元.图址 ? " 当前" : "")
        + (在用[片.图址] ? " 在用" : "");
      钮.title = (片.话 || "（没写说明）")
        + (在用[片.图址] ? " —— 已经贴在页面上，点它就是两张对换" : "");
      var 图 = document.createElement("img");
      图.src = 片.图址;
      图.alt = "";
      钮.appendChild(图);
      钮.addEventListener("click", function () { 换图(片); });
      挑格.appendChild(钮);
    });

    挑板.hidden = false;
  }

  if (换图钮) 换图钮.addEventListener("click", 开挑板);

  var 挑关 = document.getElementById("编挑关");
  if (挑关) 挑关.addEventListener("click", function () { 挑板.hidden = true; });

  if (挑板) {
    /* 点挑板外面关掉 */
    document.addEventListener("pointerdown", function (事) {
      if (挑板.hidden) return;
      if (挑板.contains(事.target)) return;
      if (换图钮 && 换图钮.contains(事.target)) return;
      挑板.hidden = true;
    });
  }

  /* 撤销 / 重做按钮 */
  var 撤钮 = document.getElementById("编撤销");
  var 重钮 = document.getElementById("编重做");
  if (撤钮) 撤钮.addEventListener("click", 撤销);
  if (重钮) 重钮.addEventListener("click", 重做);

  /* ---------------------------------------------------------- 顶部导航：切相册 / 新建相册
     换相册和跳页都走 GET 表单，刷新不丢状态。
     新建相册要 POST 一下，建完再带着新相册名回到这一页。 */
  var 册选 = document.getElementById("编册选");
  if (册选) {
    册选.addEventListener("change", function () {
      /* 换相册直接回到第 1 页 —— 停在第 37 页换一本多半是空的，很困惑 */
      window.location.href = "?册=" + encodeURIComponent(册选.value) + "&页=1";
    });
  }

  var 建钮 = document.getElementById("编建册");
  if (建钮) {
    建钮.addEventListener("click", function () {
      var 名框 = document.getElementById("编新名");
      var 名 = (名框 && 名框.value || "").trim();
      if (!名) {
        说("先写个相册名，比如「旅行」", "错");
        名框 && 名框.focus();
        return;
      }
      var 单 = new FormData();
      单.append("动作", "建相册");
      单.append("名", 名);
      带令牌(单);

      建钮.disabled = true;
      说("正在新建相册…");

      fetch(环境.保存址, { method: "POST", body: 单, credentials: "same-origin" })
        .then(function (回) { return 回.json(); })
        .then(function (果) {
          if (!果 || !果.好) throw new Error((果 && 果.错) || "新建失败");
          /* 建好了直接切过去，省得再去下拉里找一遍 */
          window.location.href = "?册=" + encodeURIComponent(果.名) + "&页=1";
        })
        .catch(function (错) {
          说("新建失败：" + 错.message, "错");
          建钮.disabled = false;
        });
    });
  }

  /* ---------------------------------------------------------- 起跑 */
  function 开跑() {
    缩();
    画();
    /* ★ 打开页面先压一份快照当「起点」。
       踩过 —— 不压的话，第一次操作才压，
       而那时状态已经被改过了，撤销就只能退回到「改完的样子」，
       表现出来就是「点了撤销没反应」。 */
    压历史();
  }

  开跑();
  window.addEventListener("resize", 缩);

  /* 字体加载完宽度会变一点，再对一次 */
  if (document.fonts && document.fonts.ready) {
    document.fonts.ready.then(缩).catch(function () {});
  }

  /* 有没保存的改动就关页面，提醒一下（只提醒，不拦） */
  window.addEventListener("beforeunload", function (事) {
    if (元素们.length && 提示 && 提示.classList.contains("好")) return;
    /* 这里不做真正拦截 —— 编辑器里经常要切册/切页，拦了很烦 */
  });
})();