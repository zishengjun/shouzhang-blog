/* ============================================================
   聊天（2026-11-29）

   这张脚本管「说话的界面」，数据全在服务端：

     GET  聊天接口["取"]?会话=public&since=<id>          拉大厅
     GET  聊天接口["取"]?会话=私聊&对方=<id>&since=<id>   拉我和他的
     POST 聊天接口["发"]                                 发一条（文字 / 图片）

   规矩（用户 2026-11-29 定）：
     · 没登录：能看大厅，不能说话 —— 输入区模板里已经换成「去登录」了，这里不轮询
     · 大厅 = 所有人一起聊；点左栏的人名 = 只有我们俩能看见
     · 消息只留 30 天，界面上只说一句，不做局部删除动画
     · 发图前先在浏览器里压到 1600 宽：手机原图动辄 5MB，
       压过之后几百 KB，传得快、也省得撞服务端那个 8MB 上限

   为什么不用 WebSocket：
       这个站是 Django + 单进程 + 自己的 WSGI 入口，加 Channels 要改依赖、
       改部署脚本、还要常驻一个 asyncio worker —— 为了一间屋子的人聊天太重。
       3 秒轮询（页面藏起来就停）对个人站足够了，还省掉断线重连那套麻烦。
   ============================================================ */
(function () {
  "use strict";

  /* ---------------------------------------------------------- 小工具 */
  function 取(编号) { return document.getElementById(编号); }

  function 读JSON(编号, 默认) {
    var 节点 = 取(编号);
    if (!节点) return 默认;
    try { return JSON.parse(节点.textContent); } catch (错) { return 默认; }
  }

  /* CSRF：表单提交的接口都要带。从 cookie 读（站点设了 CSRF_COOKIE_HTTPONLY=False，就是为让前端能读到）。 */
  function 读CSRF() {
    var 对 = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/);
    return 对 ? decodeURIComponent(对[1]) : "";
  }

  /* 接口一律回 JSON。万一回的是 HTML（比如 CSRF 被拦时那段 403 页面），
     别让 JSON.parse 抛出去变成「网络断了一下」—— 那会把一个权限问题
     说成网线问题，排查方向全跑偏（自测时就是这样，发消息一直失败）。 */
  function 读回应(回) {
    return 回.text().then(function (原文) {
      try {
        return JSON.parse(原文);
      } catch (错) {
        return {
          成功: false,
          原因: 回.status === 403
            ? "登录状态过期了，刷新一下页面再发。"
            : "服务器回了 " + 回.status + "，再试一次。"
        };
      }
    });
  }

  var 画布 = 取("画布");
  var 对话卷 = 取("对话卷");
  var 卡片区 = 取("卡片区");
  var 纸带卷 = 取("纸带卷");
  var 输入 = 取("日志输入");
  var 送入按钮 = 取("送入按钮");
  var 照片按钮 = 取("照片按钮");
  var 照片选择 = 取("照片选择");
  var 提示条 = 取("提示条");
  var 主区标题 = 取("主区标题");
  var 记录文字 = 取("记录文字");
  var 回到最新 = 取("回到最新");
  var 在线人数 = 取("在线人数");
  var 今日句数 = 取("今日句数");
  var 数今日 = 取("数_今日");
  var 数在线 = 取("数_在线");
  var 数全部 = 取("数_全部");
  var 提示卡标题 = 取("提示卡标题");
  var 提示卡说明 = 取("提示卡说明");
  var 会话表 = 取("会话表");
  var 在线表 = 取("在线表");
  var 房间 = 取("聊天房");

  /* ---------------------------------------------------------- 身份与初始数据 */
  var 身份 = 读JSON("聊天身份", { 登录了: false, 我id: 0, 我名: "", 站长id: 0 });
  var 接口 = 读JSON("聊天接口", { 取: "", 发: "" });
  var 会话们 = 读JSON("会话数据", []);
  var 初始消息 = 读JSON("大厅消息", []);
  var 保留天数 = parseInt(房间 && 房间.getAttribute("data-保留天数"), 10) || 30;
  var 字数上限 = parseInt(房间 && 房间.getAttribute("data-字数上限"), 10) || 500;
  var 初始在线们 = 读JSON("在线名单", []);
  var 初始加急们 = 读JSON("加急数据", []);
  var 初始未打印们 = 读JSON("未打印数据", []);
  var 初始申请们 = 读JSON("好友申请数据", []);
  var 初始存根id们 = 读JSON("存根数据", []);

  var 状态 = {
    当前键: "public",     // public / u<id>
    对方id: 0,
    对方名: "",
    消息们: [],           // 按 id 升序
    已知id: {},           // 防重复：轮询和「自己发的那条」可能撞车
    未打印们: 初始未打印们,   // 左栏「未打印」：加急在前 + 别人发来我还没读的
    好友申请们: 初始申请们,   // 收到、还没处理的好友申请（好友面板顶部那一行）
    存根集: {},           // 消息 id -> true（我收藏了哪几条）
    加急开: false,        // 输入条那个「加急」勾没勾
    在线们: 初始在线们,
    在线数: parseInt(房间 && 房间.getAttribute("data-在线人数"), 10) || 初始在线们.length,
    定时: 0,
    在拉: false,
    送中: false
  };
  初始存根id们.forEach(function (号) { 状态.存根集[号] = 1; });

  /* ---------------------------------------------------------- 画布：等比铺满纸面 */
  /* 窄屏（手机，含空间里那张 344×604 的纸）不缩放 —— 交给 聊天.css 的
     手机版布局接管：画布拆成一列，消息流自己滚。缩到 0.24 倍的字只有 3px，
     那等于没适配（用户指出的问题）。 */
  function 是手机版() {
    var 宽 = window.innerWidth || 0;
    var 高 = window.innerHeight || 0;
    return 宽 <= 820 || 高 <= 500;
  }

  function 适配画布() {
    if (!画布) return;
    if (是手机版()) {
      画布.style.transform = "";
      return;
    }
    var 缩 = Math.min(window.innerWidth / 1440, window.innerHeight / 810);
    画布.style.transform = "translate(" +
      ((window.innerWidth - 1440 * 缩) / 2) + "px," +
      ((window.innerHeight - 810 * 缩) / 2) + "px) scale(" + 缩 + ")";
  }
  window.addEventListener("resize", 适配画布);
  适配画布();

  /* ---------------------------------------------------------- 提示条 */
  var 提示定时 = 0;
  function 提示(文字) {
    if (!提示条) return;
    提示条.textContent = 文字;
    提示条.classList.add("显示");
    clearTimeout(提示定时);
    提示定时 = setTimeout(function () { 提示条.classList.remove("显示"); }, 2600);
  }

  function 设状态(文字, 忙碌) {
    if (记录文字) 记录文字.textContent = 文字;
    var 灯 = 取("记录状态");
    if (灯) 灯.classList.toggle("忙碌", !!忙碌);
  }

  /* ---------------------------------------------------------- 会话列表 */
  function 当前会话() {
    for (var 序 = 0; 序 < 会话们.length; 序++) {
      if (会话们[序]["键"] === 状态.当前键) return 会话们[序];
    }
    return null;
  }

  /* 标题右边的条数角标。人/条多了，一眼看得出还有多少，
     不用去数滚到哪了。CSS 里 .栏数:empty 会自动隐藏。
     手机上同一个数字还出现在「好友 / 未打印」两枚按钮上（id 带「手机」后缀）。 */
  function 刷角标(编号, 数量) {
    [编号, 编号 + "手机"].forEach(function (号) {
      var 角 = 取(号);
      if (!角) return;
      角.textContent = 数量 > 0 ? String(数量) : "";
    });
  }

  /* ---------------------------------------------------------- 手机版：好友 / 未打印 弹层 */
  /* 手机上左栏只剩一行两枚按钮，点哪个弹哪个（用户 2026-11-29 定）。
     桌面版这两个按钮是隐藏的，函数调了也无害。 */
  function 开手机面板(哪个) {
    var 表 = 取(哪个 === "好友" ? "会话表" : "未打印表");
    var 遮 = 取("手机遮罩");
    关手机面板();
    if (表) 表.classList.add("显示");
    if (遮) 遮.classList.add("显示");
  }

  function 关手机面板() {
    ["会话表", "未打印表"].forEach(function (号) {
      var 表 = 取(号);
      if (表) 表.classList.remove("显示");
    });
    var 遮 = 取("手机遮罩");
    if (遮) 遮.classList.remove("显示");
  }

  (function 绑手机按钮() {
    var 好友钮 = 取("好友钮");
    var 未打印钮 = 取("未打印钮");
    var 遮 = 取("手机遮罩");
    if (好友钮) {
      好友钮.addEventListener("click", function (事) {
        事.stopPropagation();
        开手机面板("好友");
      });
    }
    if (未打印钮) {
      未打印钮.addEventListener("click", function (事) {
        事.stopPropagation();
        开手机面板("消息");
      });
    }
    if (遮) 遮.addEventListener("click", 关手机面板);
  })();

  function 画会话() {
    if (!会话表) return;
    会话表.innerHTML = "";

    /* 好友申请排最前面：谁想加我、同意还是拒绝，一进好友面板就看见 */
    (状态.好友申请们 || []).forEach(function (申) {
      var 条 = document.createElement("div");
      条.className = "申请条";
      条.setAttribute("data-申请", 申["id"]);

      var 头 = document.createElement("span");
      头.className = "申请头像";
      头.textContent = String(申["谁"] || "人").slice(0, 1);
      条.appendChild(头);

      var 文 = document.createElement("span");
      文.className = "申请文";
      var 名 = document.createElement("b");
      名.textContent = 申["谁"];
      文.appendChild(名);
      /* 左栏只有 230px，写「想加你好友」会把名字挤成省略号；
         这里只留名字，意思交给 title 和两个按钮 */
      文.title = 申["谁"] + " 想加你好友";
      条.appendChild(文);

      var 准 = document.createElement("button");
      准.type = "button";
      准.className = "申请钮 准";
      准.textContent = "同意";
      准.addEventListener("click", function (事) {
        事.stopPropagation();
        处理申请(申, "同意");
      });
      条.appendChild(准);

      var 拒 = document.createElement("button");
      拒.type = "button";
      拒.className = "申请钮";
      拒.textContent = "拒绝";
      拒.addEventListener("click", function (事) {
        事.stopPropagation();
        处理申请(申, "拒绝");
      });
      条.appendChild(拒);

      会话表.appendChild(条);
    });

    /* 角标：会话数 + 申请数（有申请时用砖红，一眼看得出该处理） */
    刷角标("好友数", 会话们.length + (状态.好友申请们 || []).length);
    if (!身份.登录了 || !会话们.length) {
      if (!(状态.好友申请们 || []).length) {
        var 空 = document.createElement("p");
        空.className = "左空";
        空.textContent = "登录以后，这里会排着「大厅」和「站长」。点谁的名字，就跟谁说话。";
        会话表.appendChild(空);
      }
      return;
    }
    会话们.forEach(function (会话) {
      var 条 = document.createElement("div");
      条.className = "好友条" +
        (会话["键"] === 状态.当前键 ? " 选中" : "") +
        (会话["键"] === "public" ? " 大厅" : "") +
        (会话["置顶"] ? " 置顶" : "");
      条.setAttribute("data-键", 会话["键"]);
      条.setAttribute("data-对方", 会话["对方id"] || 0);
      条.setAttribute("data-名", 会话["名"]);
      条.setAttribute("role", "button");
      条.setAttribute("tabindex", "0");

      var 头 = document.createElement("div");
      头.className = "好友头像";
      头.style.background = 会话["色"] || "#3e7c78";
      头.textContent = 会话["符号"] || "人";
      条.appendChild(头);

      var 信息 = document.createElement("div");
      信息.className = "好友信息";
      var 名行 = document.createElement("div");
      名行.className = "好友名行";
      var 名 = document.createElement("span");
      名.className = "好友名";
      名.textContent = 会话["名"];
      名行.appendChild(名);
      if (会话["置顶"]) {
        var 钉 = document.createElement("span");
        钉.className = "钉";
        钉.textContent = "置顶";
        名行.appendChild(钉);
      }
      信息.appendChild(名行);
      var 预览 = document.createElement("div");
      预览.className = "好友预览";
      预览.textContent = 会话["预览"] || "";
      信息.appendChild(预览);
      条.appendChild(信息);

      条.addEventListener("click", function () { 切会话(会话); });
      条.addEventListener("keydown", function (事) {
        if (事.key === "Enter" || 事.key === " ") { 事.preventDefault(); 切会话(会话); }
      });
      会话表.appendChild(条);
    });
  }

  /* 换个会话的预览文字（说完一句话，左栏那一行要跟着变） */
  function 刷新会话预览(键, 文字) {
    会话们.forEach(function (会话) {
      if (会话["键"] === 键) 会话["预览"] = 文字;
    });
    var 条 = 会话表 && 会话表.querySelector('[data-键="' + 键 + '"] .好友预览');
    if (条) 条.textContent = 文字;
  }

  /* ---------------------------------------------------------- 在线的人 */
  function 画在线() {
    if (!在线表) return;
    在线表.innerHTML = "";
    if (!状态.在线们.length) {
      var 空 = document.createElement("p");
      空.id = "在线空";
      空.textContent = "此刻只有你在这间屋子里。等一会儿，也许有人来。";
      在线表.appendChild(空);
      return;
    }
    状态.在线们.forEach(function (人) {
      var 卡 = document.createElement("button");
      卡.className = "在线卡";
      卡.type = "button";
      卡.addEventListener("click", function () { 打开私聊(人["id"], 人["名"]); });

      var 点 = document.createElement("span");
      点.className = "点";
      卡.appendChild(点);

      var 名 = document.createElement("span");
      名.className = "名";
      名.textContent = 人["名"];
      卡.appendChild(名);

      if (人["id"] === 身份.我id) {
        var 我标 = document.createElement("span");
        我标.className = "我标";
        我标.textContent = "是我";
        卡.appendChild(我标);
      }
      在线表.appendChild(卡);
    });
  }

  function 刷新在线(人, 数) {
    if (typeof 数 === "number") {
      状态.在线数 = 数;
      if (在线人数) 在线人数.textContent = 数;
      if (数在线) 数在线.textContent = 数;
    }
    if (人 && 人.length !== undefined) {
      状态.在线们 = 人;
      画在线();
    }
  }

  /* ---------------------------------------------------------- 消息卡片 */
  function 建消息卡(条, 入场) {
    var 行 = document.createElement("div");
    行.className = "对话条 " + (条["是我"] ? "我" : "对方") + (入场 ? " 新入" : "");
    行.setAttribute("data-消息id", 条["id"]);

    var 卡 = document.createElement("div");
    卡.className = "日志卡 带签 " + (条["是我"] ? "黄" : "蓝") + (条["加急"] ? " 加急" : "");

    /* 左边那条竖标签：我说的话是砖红，别人说的是青绿；加急的一律金黄。
       （加急是「这条被顶起来了」，跟谁说的无关，所以颜色要压过说话人。） */
    var 签 = document.createElement("div");
    签.className = "竖标签 " + (条["加急"] ? "金" : (条["是我"] ? "红" : "青"));
    签.innerHTML = '<span class="虚线撕口"></span><span class="回执圈"></span>';
    卡.appendChild(签);

    var 内 = document.createElement("div");
    内.className = "卡内";

    /* 标题行：谁 | 几点。大厅里点别人的名字 = 单独跟他说 */
    var 标题 = document.createElement("div");
    标题.className = "标题行";
    var 谁 = document.createElement("span");
    谁.className = "名";
    谁.textContent = 条["是我"] ? (身份.我名 || 条["谁"]) : 条["谁"];
    if (!条["是我"] && 状态.当前键 === "public") {
      谁.classList.add("可点");
      谁.title = "单独跟 " + 条["谁"] + " 说话";
      谁.addEventListener("click", function () { 打开私聊(条["谁id"], 条["谁"]); });
    }
    标题.appendChild(谁);

    var 竖 = document.createElement("span");
    竖.className = "竖";
    竖.textContent = "|";
    标题.appendChild(竖);

    var 时 = document.createElement("span");
    时.className = "时";
    时.textContent = 条["时"];
    标题.appendChild(时);

    var 胶囊 = document.createElement("span");
    胶囊.className = "胶囊";
    胶囊.textContent = 条["是我"] ? "我" : "听到";
    标题.appendChild(胶囊);

    if (条["加急"]) {
      var 急 = document.createElement("span");
      急.className = "胶囊 急";
      急.textContent = "加急";
      标题.appendChild(急);
    }

    内.appendChild(标题);

    if (条["内容"]) {
      var 正文 = document.createElement("div");
      正文.className = "正文行" + (是纯表情(条["内容"]) ? " 大写表情" : "");
      正文.textContent = 条["内容"];
      内.appendChild(正文);
    }

    if (条["图"]) {
      var 框 = document.createElement("div");
      框.className = "照片框";
      var 图 = document.createElement("img");
      图.src = 条["图"];
      图.alt = "照片";
      图.loading = "lazy";
      图.addEventListener("click", function () {
        开灯箱(条["图"], 条["谁"] + " 发的图片");
      });
      框.appendChild(图);
      内.appendChild(框);
    }

    var 底 = document.createElement("div");
    底.className = "底行";
    var 点 = document.createElement("span");
    点.className = "圆点 青";
    底.appendChild(点);
    var 底时 = document.createElement("span");
    底时.textContent = "• " + 条["时"] + " •";
    底.appendChild(底时);

    /* 存入存根：用户说的「存根就是收藏这句话」。
       已收藏的显示成实心 ★，再点一下取消。 */
    if (身份.登录了) {
      var 存钮 = document.createElement("button");
      存钮.type = "button";
      存钮.className = "存根钮 存根小钮" + (状态.存根集[条["id"]] ? " 已存" : "");
      存钮.textContent = 状态.存根集[条["id"]] ? "★ 已存" : "☆ 存入存根";
      存钮.title = 状态.存根集[条["id"]]
        ? "再点一下从存根里移走" : "把这句话收进存根（30 天后跟消息一起清掉）";
      存钮.addEventListener("click", function (事) {
        事.stopPropagation();
        切换存根(条["id"], 存钮);
      });
      底.appendChild(存钮);
    }

    内.appendChild(底);

    卡.appendChild(内);
    行.appendChild(卡);
    return 行;
  }

  /* 日期变了就插一条横线（不然跨天的消息混在一起看不出先后） */
  function 建日期条(日) {
    var 条 = document.createElement("div");
    条.className = "记日期";
    条.textContent = 日;
    return 条;
  }

  /* ---------------------------------------------------------- 左栏「未打印」 */
  /* 用户 2026-11-29 定的摆放：这一块在左栏原来「最近照片」的位置（好友下面）。
     内容 = 加急（排最前）+ 别人发来、我还没读到的话，合成一张列表。
     「未打印」是日志机自己的说法：还没打进纸带的都算。 */
  function 画未打印() {
    var 表 = 取("未打印表");
    if (!表) return;
    表.innerHTML = "";
    var 条们 = 状态.未打印们 || [];
    刷角标("未打印数", 条们.length);
    if (!条们.length) {
      var 空 = document.createElement("p");
      空.className = "提醒空";
      空.textContent = "都打印过了。";
      表.appendChild(空);
      return;
    }
    条们.forEach(function (条) {
      var 行 = document.createElement("div");
      行.className = "提醒条" + (条["加急"] ? " 是加急" : "");
      行.title = 条["加急"] ? "加急 · 点一下跳过去" : "点一下切过去";
      行.setAttribute("role", "button");
      行.setAttribute("tabindex", "0");

      var 前 = document.createElement("span");
      if (条["加急"]) {
        前.className = "提醒签";
        前.textContent = "加急";
      } else {
        前.className = "提醒数";
        前.textContent = 条["数"] || 1;
      }
      行.appendChild(前);

      var 谁 = document.createElement("span");
      谁.className = "提醒谁";
      谁.textContent = 条["谁"] || 条["名"];
      行.appendChild(谁);

      var 文 = document.createElement("span");
      文.className = "提醒文";
      文.textContent = 条["摘要"] || "（图片）";
      行.appendChild(文);

      行.addEventListener("click", function () {
        if (条["加急"] && 条["消息"]) {
          if (状态.当前键 === 条["键"]) {
            跳到消息(条["消息"]);
          } else {
            切到键(条["键"]);
            setTimeout(function () { 跳到消息(条["消息"]); }, 700);
          }
          return;
        }
        切到键(条["键"]);
      });
      表.appendChild(行);
    });
  }

  function 跳到消息(号) {
    关手机面板();
    var 行 = 对话卷 && 对话卷.querySelector('[data-消息id="' + 号 + '"]');
    if (!行) return;
    if (行.scrollIntoView) 行.scrollIntoView({ block: "center", behavior: "smooth" });
    行.classList.add("高亮");
    setTimeout(function () { 行.classList.remove("高亮"); }, 1800);
  }

  /* ---------------------------------------------------------- 存根（收藏一句话） */
  function 切换存根(号) {
    if (!身份.登录了) { 提示("登录以后才能存。"); return; }
    var 已存 = !!状态.存根集[号];
    var 数据 = new FormData();
    数据.append("消息", 号);
    数据.append("动作", 已存 ? "去" : "加");

    fetch(接口["存根"], {
      method: "POST",
      headers: { "X-CSRFToken": 读CSRF() },
      body: 数据,
      credentials: "same-origin"
    })
      .then(读回应)
      .then(function (结果) {
        if (!结果 || !结果["成功"]) {
          提示((结果 && 结果["原因"]) || "没存上");
          return;
        }
        if (结果["已存"]) 状态.存根集[号] = 1;
        else delete 状态.存根集[号];
        刷存根按钮(号);
        提示(结果["已存"] ? "收进存根了" : "从存根里移走了");
      })
      .catch(function () { 提示("网络断了一下，没存上。"); });
  }

  /* 同一条消息可能同时出现在置顶区和消息流里，两处的 ★ 一起刷 */
  function 刷存根按钮(号) {
    var 已 = !!状态.存根集[号];
    Array.prototype.forEach.call(
      document.querySelectorAll('[data-消息id="' + 号 + '"] .存根小钮'),
      function (钮) {
        钮.className = "存根钮 存根小钮" + (已 ? " 已存" : "");
        钮.textContent = 已 ? "★ 已存" : "☆ 存入存根";
        钮.title = 已 ? "再点一下从存根里移走"
                     : "把这句话收进存根（30 天后跟消息一起清掉）";
      });
  }

  var 存根缓存 = [];

  function 打开存根() {
    if (!身份.登录了) { 提示("登录以后才能用存根。"); return; }
    var 罩 = 取("存根遮罩"), 板 = 取("存根面板");
    if (罩) 罩.classList.add("显示");
    if (板) 板.classList.add("显示");
    拉存根("");
  }

  function 关存根() {
    var 罩 = 取("存根遮罩"), 板 = 取("存根面板");
    if (罩) 罩.classList.remove("显示");
    if (板) 板.classList.remove("显示");
  }

  function 拉存根(词) {
    fetch(接口["存根"] + "?q=" + encodeURIComponent(词 || ""),
          { credentials: "same-origin", cache: "no-store" })
      .then(读回应)
      .then(function (结果) {
        if (!结果 || !结果["成功"]) return;
        存根缓存 = 结果["存根们"] || [];
        画存根(存根缓存);
      })
      .catch(function () {});
  }

  function 画存根(行们) {
    var 列表 = 取("存根列表"), 统计 = 取("存根统计");
    if (!列表) return;
    列表.innerHTML = "";
    if (统计) 统计.textContent = "共 " + 行们.length + " 条";
    if (!行们.length) {
      var 空 = document.createElement("p");
      空.className = "记空";
      空.textContent = "还没有存根。在消息底下点「☆ 存入存根」，那句话就收在这里。";
      列表.appendChild(空);
      return;
    }
    行们.forEach(function (行) {
      var 条 = document.createElement("div");
      条.className = "记条目 存条目";

      var 时 = document.createElement("span");
      时.className = "记时";
      时.textContent = 行["时"];
      条.appendChild(时);

      var 谁 = document.createElement("span");
      谁.className = "记谁";
      谁.textContent = 行["谁"];
      条.appendChild(谁);

      /* 带图的存根：给一张缩略图，点一下开灯箱（用户说「看不到图片」） */
      var 图址 = 行["图"] || "";
      if (图址) {
        var 缩 = document.createElement("img");
        缩.className = "存缩略";
        缩.src = 图址;
        缩.alt = "图片";
        缩.loading = "lazy";
        缩.addEventListener("click", function (事) {
          事.stopPropagation();
          开灯箱(图址, 行["谁"] + " 的图片");
        });
        条.appendChild(缩);
      }

      var 文 = document.createElement("span");
      文.className = "记文";
      文.textContent = 行["摘要"] || "（图片）";
      条.appendChild(文);

      /* 复制这句话（用户要求「存根可以进行复制」） */
      var 抄 = document.createElement("button");
      抄.type = "button";
      抄.className = "存抄";
      抄.textContent = "复制";
      抄.title = "复制这句话的文字";
      抄.addEventListener("click", function (事) {
        事.stopPropagation();
        复制文字(行["摘要"] || "", 图址);
      });
      条.appendChild(抄);

      var 去 = document.createElement("button");
      去.type = "button";
      去.className = "存移出";
      去.textContent = "×";
      去.title = "移出存根";
      去.addEventListener("click", function (事) {
        事.stopPropagation();
        切换存根(行["id"]);
        行们.splice(行们.indexOf(行), 1);
        画存根(行们);
      });
      条.appendChild(去);

      条.addEventListener("click", function () {
        关存根();
        切到键(行["键"]);
        setTimeout(function () { 跳到消息(行["id"]); }, 500);
      });
      列表.appendChild(条);
    });
  }

  /* ---------------------------------------------------------- 复制 */
  function 复制文字(文, 图址) {
    var 要 = String(文 || "").trim();
    if (!要 || 要 === "[图片]") {
      提示(图址 ? "这句只有图，没有文字可复制；点缩略图可以放大看。"
                : "这句是空的，没东西复制。");
      return;
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(要)
        .then(function () { 提示("复制好了"); })
        .catch(function () { 老办法复制(要); });
      return;
    }
    老办法复制(要);
  }

  /* 老浏览器 / 非 https 下没有 clipboard API，退回到选中 + execCommand */
  function 老办法复制(文) {
    var 盒 = document.createElement("textarea");
    盒.value = 文;
    盒.style.position = "fixed";
    盒.style.top = "-1000px";
    盒.style.opacity = "0";
    document.body.appendChild(盒);
    盒.select();
    try {
      document.execCommand("copy");
      提示("复制好了");
    } catch (错) {
      提示("复制不了，长按手动选一下吧。");
    }
    document.body.removeChild(盒);
  }

  /* ---------------------------------------------------------- 加好友 / 找人 */
  function 打开找人() {
    if (!身份.登录了) { 提示("登录以后才能加好友。"); return; }
    var 罩 = 取("找人遮罩"), 板 = 取("找人面板");
    if (罩) 罩.classList.add("显示");
    if (板) 板.classList.add("显示");
    拉找人("");
  }

  function 关找人() {
    var 罩 = 取("找人遮罩"), 板 = 取("找人面板");
    if (罩) 罩.classList.remove("显示");
    if (板) 板.classList.remove("显示");
  }

  function 拉找人(词) {
    fetch(接口["找人"] + "?q=" + encodeURIComponent(词 || ""),
          { credentials: "same-origin", cache: "no-store" })
      .then(读回应)
      .then(function (结果) {
        if (!结果 || !结果["成功"]) {
          提示((结果 && 结果["原因"]) || "找不到人");
          return;
        }
        画找人(结果["人们"] || []);
      })
      .catch(function () {});
  }

  function 画找人(人们) {
    var 列表 = 取("找人列表"), 统计 = 取("找人统计");
    if (!列表) return;
    列表.innerHTML = "";
    if (统计) 统计.textContent = "共 " + 人们.length + " 人";
    if (!人们.length) {
      var 空 = document.createElement("p");
      空.className = "记空";
      空.textContent = "没有找到人。名字可以少打几个字再试。";
      列表.appendChild(空);
      return;
    }
    人们.forEach(function (人) {
      var 行 = document.createElement("div");
      行.className = "找人行";

      var 头像 = document.createElement("span");
      头像.className = "找人头像";
      头像.textContent = String(人["名"] || "人").slice(0, 1);
      行.appendChild(头像);

      var 名 = document.createElement("span");
      名.className = "找人名";
      名.textContent = 人["名"];
      行.appendChild(名);

      var 钮 = document.createElement("button");
      钮.type = "button";
      钮.className = "存根钮" + (人["已加"] ? "" : " 青");
      钮.textContent = 人["已加"] ? "已加 · 移出" : "加好友";
      钮.addEventListener("click", function () { 加好友(人, 钮); });
      行.appendChild(钮);

      列表.appendChild(行);
    });
  }

  function 加好友(人, 钮) {
    var 已 = 人["已加"];
    var 数据 = new FormData();
    数据.append("对方", 人["id"]);
    数据.append("动作", 已 ? "去" : "加");

    fetch(接口["好友"], {
      method: "POST",
      headers: { "X-CSRFToken": 读CSRF() },
      body: 数据,
      credentials: "same-origin"
    })
      .then(读回应)
      .then(function (结果) {
        if (!结果 || !结果["成功"]) {
          提示((结果 && 结果["原因"]) || "没成");
          return;
        }
        人["已加"] = !已;
        钮.className = "存根钮" + (人["已加"] ? "" : " 青");
        钮.textContent = 人["已加"] ? "已加 · 移出" : "加好友";
        if (人["已加"]) 本地加好友(人["id"], 人["名"]);
        else 本地去好友(人["id"]);
        提示(人["已加"] ? "加进好友了" : "移出好友");
      })
      .catch(function () { 提示("网络断了一下。"); });
  }

  /* ---------------------------------------------------------- 好友申请：同意 / 拒绝 */
  function 处理申请(申, 动作) {
    var 数据 = new FormData();
    数据.append("申请", 申["id"]);
    数据.append("动作", 动作);

    fetch(接口["申请"], {
      method: "POST",
      headers: { "X-CSRFToken": 读CSRF() },
      body: 数据,
      credentials: "same-origin"
    })
      .then(读回应)
      .then(function (结果) {
        if (!结果 || !结果["成功"]) {
          提示((结果 && 结果["原因"]) || "没处理成");
          return;
        }
        状态.好友申请们 = (状态.好友申请们 || []).filter(function (项) {
          return 项["id"] !== 申["id"];
        });
        if (动作 === "同意") {
          本地加好友(申["谁id"], 申["谁"]);
          提示("已经和 " + 申["谁"] + " 成为好友");
        } else {
          提示("拒绝了 " + 申["谁"] + " 的申请");
        }
        画会话();
      })
      .catch(function () { 提示("网络断了一下。"); });
  }

  function 本地加好友(编号, 名) {
    var 键 = "u" + 编号, 有 = null;
    会话们.forEach(function (项) { if (项["键"] === 键) 有 = 项; });
    if (有) {
      有["好友"] = true;
      有["说明"] = "好友";
    } else {
      会话们.push({
        "键": 键, "名": 名, "符号": String(名 || "人").slice(0, 1),
        "色": "#3e7c78", "对方id": 编号, "置顶": false,
        "说明": "好友", "预览": "还没说过话", "好友": true
      });
    }
    画会话();
  }

  function 本地去好友(编号) {
    var 键 = "u" + 编号;
    for (var 序 = 0; 序 < 会话们.length; 序++) {
      if (会话们[序]["键"] !== 键) continue;
      会话们[序]["好友"] = false;
      会话们[序]["说明"] = "单独聊";
      /* 没说过话的，移出好友就整条拿掉；聊过的留着（还能继续看历史） */
      if (!会话们[序]["预览"] || 会话们[序]["预览"] === "还没说过话") {
        会话们.splice(序, 1);
      }
      break;
    }
    if (状态.当前键 === 键) 回大厅();
    画会话();
  }

  function 回大厅() {
    if (!会话们.length) return;
    切会话(会话们[0]);
  }

  /* 按会话键切过去（存根里点一条时用：它可能在别的会话里） */
  function 切到键(键) {
    var 目标 = null;
    会话们.forEach(function (项) { if (项["键"] === 键) 目标 = 项; });
    if (目标) {
      切会话(目标);
      return;
    }
    /* 列表里还没有这个会话（比如跟某人的私聊但没加好友）—— 直接按 id 开 */
    if (键 === "public") {
      回大厅();
    } else if (/^u\d+$/.test(键)) {
      打开私聊(parseInt(键.slice(1), 10), "");
    }
  }

  function 画全部(入场最后一条) {
    if (!对话卷) return;
    对话卷.innerHTML = "";
    if (!身份.登录了) {
      var 要 = document.createElement("div");
      要.className = "要登录";
      要.innerHTML = "<b>登录以后才能说话</b>" +
        "<span>大厅里现在在聊什么，你都能看见。</span>" +
        "<span>想看全、想插一句，先去登录。</span>";
      对话卷.appendChild(要);
      return;
    }
    if (!状态.消息们.length) {
      var 空 = document.createElement("div");
      空.className = "要登录";
      空.innerHTML = "<b>纸带还是空的</b>" +
        "<span>这里还没有人说话。敲一句，日志机就会开始走纸。</span>";
      对话卷.appendChild(空);
      return;
    }
    var 上日 = "";
    状态.消息们.forEach(function (条, 序) {
      if (条["日"] && 条["日"] !== 上日) {
        对话卷.appendChild(建日期条(条["日"]));
        上日 = 条["日"];
      }
      对话卷.appendChild(建消息卡(条, 入场最后一条 && 序 === 状态.消息们.length - 1));
    });
  }

  function 追加消息(新条们, 播放动画) {
    if (!新条们 || !新条们.length) return;
    var 真新 = 新条们.filter(function (条) { return !状态.已知id[条["id"]]; });
    if (!真新.length) return;

    真新.forEach(function (条) { 状态.已知id[条["id"]] = 1; 状态.消息们.push(条); });
    状态.最后id = 状态.消息们[状态.消息们.length - 1]["id"];

    var 贴底 = 接近底();
    var 上日 = "";
    if (状态.消息们.length > 真新.length) {
      var 前条 = 状态.消息们[状态.消息们.length - 真新.length - 1];
      上日 = (前条 && 前条["日"]) || "";
    }
    var 要清空提示 = 对话卷.querySelector(".要登录");
    if (要清空提示) 对话卷.innerHTML = "";

    真新.forEach(function (条, 序) {
      if (条["日"] && 条["日"] !== 上日) {
        对话卷.appendChild(建日期条(条["日"]));
        上日 = 条["日"];
      }
      对话卷.appendChild(建消息卡(条, 播放动画 && 序 === 真新.length - 1));
    });

    if (贴底) {
      滚到底();
      /* 图片是异步解码的：刚插进 DOM 时还没有高度，这时候滚到底其实没到底。
         过一会儿等它撑开卡片再滚一次，否则新发的图会被输入条压掉一半。 */
      setTimeout(滚到底, 400);
    } else {
      亮回到最新();
    }

    画纸带(播放动画);
    更新提示卡();
    更新统计(真新[真新.length - 1]);

    /* 左栏预览跟着最后一条走 */
    var 末 = 状态.消息们[状态.消息们.length - 1];
    if (末) 刷新会话预览(状态.当前键, 末["摘要"]);
  }

  /* ---------------------------------------------------------- 滚动 */
  function 接近底() {
    if (!卡片区) return true;
    return 卡片区.scrollHeight - 卡片区.scrollTop - 卡片区.clientHeight < 90;
  }
  function 滚到底() {
    if (!卡片区) return;
    卡片区.scrollTop = 卡片区.scrollHeight;
    回到最新.style.display = "none";
  }
  function 亮回到最新() { 回到最新.style.display = "block"; }

  if (回到最新) {
    回到最新.addEventListener("click", 滚到底);
  }
  if (卡片区) {
    卡片区.addEventListener("scroll", function () {
      if (接近底()) 回到最新.style.display = "none";
      else 亮回到最新();
    });
  }

  /* ---------------------------------------------------------- 纸带 */
  function 画纸带(播动画) {
    if (!纸带卷) return;
    /* 只放最近 3 条：纸带窗口高 142px、每段 44px，放多了最新那条会被下边缘裁掉 */
    var 最近 = 状态.消息们.slice(-3);
    纸带卷.innerHTML = "";
    if (!最近.length) {
      var 空白 = document.createElement("div");
      空白.className = "纸带段 空";
      空白.innerHTML = '<span class="边孔 左"></span><span class="边孔 右"></span>' +
        '<span class="竖色带"></span><span class="段文">等待第一句话</span>';
      纸带卷.appendChild(空白);
      return;
    }
    最近.forEach(function (条) {
      var 段 = document.createElement("div");
      段.className = "纸带段" + (条["是我"] ? " 我" : "");
      var 文 = document.createElement("span");
      文.className = "段文";
      var 时 = document.createElement("span");
      时.className = "段时间";
      时.textContent = 条["时"];
      文.appendChild(时);
      文.appendChild(document.createTextNode(条["摘要"] || "（图片）"));
      段.innerHTML = '<span class="边孔 左"></span><span class="边孔 右"></span>' +
        '<span class="竖色带"></span>';
      段.appendChild(文);
      纸带卷.appendChild(段);
    });
    if (播动画) {
      纸带卷.classList.remove("吐纸");
      void 纸带卷.offsetWidth;   // 强制重排，动画才能重播
      纸带卷.classList.add("吐纸");
      var 机器 = 取("机身");
      if (机器) {
        机器.classList.add("打印中");
        setTimeout(function () { 机器.classList.remove("打印中"); }, 700);
      }
    }
  }

  /* ---------------------------------------------------------- 提示卡 / 统计 */
  function 截短(文, 长) {
    文 = String(文 || "");
    return 文.length > 长 ? 文.slice(0, 长) + "…" : 文;
  }

  function 更新提示卡() {
    if (!提示卡标题) return;
    var 末 = 状态.消息们[状态.消息们.length - 1];
    if (末) {
      提示卡标题.textContent = 末["谁"] + " | " + 末["时"] + " | " + 截短(末["摘要"], 26);
      提示卡说明.textContent = "在线 " + 状态.在线数 + " 人 · 消息只留在纸带上 " +
        保留天数 + " 天 · 敲一句就接着走纸";
    } else {
      提示卡标题.textContent = (状态.对方名 || "大厅") + " | 待机 | 纸带匀速走动中";
      提示卡说明.textContent = "敲一句话，日志机会把它打在纸带上，再回你一帧回执。";
    }
  }

  function 更新统计(末条) {
    if (末条 && 数今日) {
      var 今 = parseInt(数今日.textContent, 10) || 0;
      数今日.textContent = 今 + 1;
      if (今日句数) 今日句数.textContent = 今 + 1;
    }
    if (数全部) {
      var 全 = parseInt(数全部.textContent, 10) || 0;
      数全部.textContent = 全 + 1;
    }
  }

  /* 「最近照片」那块 2026-11-29 按用户要求撤掉了：
     左栏本来就不宽，相册占掉一大块还把「这条纸带」的说明挤下去。
     要看图直接在消息流里点（点开有灯箱放大）。 */

  /* ---------------------------------------------------------- 照片灯箱 */
  function 开灯箱(地址, 说明) {
    var 箱 = 取("照片灯箱");
    var 图 = 取("灯箱图");
    var 注 = 取("灯箱注");
    if (!箱 || !图) return;
    图.src = 地址;
    注.textContent = 说明 || "点击任意处关闭";
    箱.classList.add("显示");
  }
  function 关灯箱() {
    var 箱 = 取("照片灯箱");
    if (箱) 箱.classList.remove("显示");
  }
  var 关灯箱钮 = 取("关灯箱");
  if (关灯箱钮) 关灯箱钮.addEventListener("click", function (事) {
    事.stopPropagation();
    关灯箱();
  });
  var 灯箱 = 取("照片灯箱");
  if (灯箱) 灯箱.addEventListener("click", 关灯箱);

  /* ---------------------------------------------------------- 切会话 */
  function 切会话(会话) {
    if (!会话) return;
    关手机面板();
    状态.当前键 = 会话["键"];
    状态.对方id = 会话["对方id"] || 0;
    状态.对方名 = 会话["键"] === "public" ? "" : 会话["名"];
    状态.消息们 = [];
    状态.已知id = {};
    状态.最后id = 0;

    主区标题.textContent = 状态.当前键 === "public" ? "大厅" : "与 " + 状态.对方名 + " 的对话";
    对话卷.innerHTML = "";
    画会话();

    if (!身份.登录了) {
      画全部(false);
      return;
    }
    if (卡片区) 卡片区.scrollTop = 0;
    if (记录文字) 记录文字.textContent = "正在从日志机取纸带…";
    拉消息(true);
  }

  /* 大厅里点一个人的名字 / 右栏点在线的人 → 私聊。没有这个人就先加进左栏。 */
  function 打开私聊(对方id, 名) {
    if (!对方id || 对方id === 身份.我id) return;
    var 键 = "u" + 对方id;
    var 有 = null;
    会话们.forEach(function (会话) { if (会话["键"] === 键) 有 = 会话; });
    if (!有) {
      有 = { "键": 键, "名": 名, "符号": (名 || "人").slice(0, 1), "色": "#3e7c78",
             "对方id": 对方id, "置顶": false, "说明": "单独聊", "预览": "还没说过话" };
      会话们.push(有);
    }
    切会话(有);
  }

  /* ---------------------------------------------------------- 拉消息 */
  function 拉消息(是否重来) {
    if (!身份.登录了 || 状态.在拉) return;
    状态.在拉 = true;
    if (记录文字) 记录文字.textContent = "正在走纸…";

    var 址 = 接口["取"];
    if (状态.当前键 === "public") {
      址 += "?会话=public";
    } else {
      址 += "?会话=私聊&对方=" + 状态.对方id;
    }
    if (!是否重来 && 状态.最后id) 址 += "&since=" + 状态.最后id;
    址 += "&_=" + Date.now();

    fetch(址, { credentials: "same-origin", cache: "no-store" })
      .then(读回应)
      .then(function (结果) {
        if (!结果 || !结果["成功"]) {
          var 原因 = (结果 && 结果["原因"]) || "取不到消息";
          if (记录文字) 记录文字.textContent = "日志机没响应：" + 原因;
          if (结果 && 结果["要登录"]) 身份.登录了 = false;
          return;
        }
        if (结果["会话"] !== 状态.当前键) return;   // 这中间切走了，丢掉这批

        if (是否重来) {
          状态.消息们 = [];
          状态.已知id = {};
          状态.最后id = 0;
          (结果["消息们"] || []).forEach(function (条) { 状态.已知id[条["id"]] = 1; });
          状态.消息们 = 结果["消息们"] || [];
          if (状态.消息们.length) 状态.最后id = 状态.消息们[状态.消息们.length - 1]["id"];
          画全部(false);
          刷帧();
          滚到底();
        } else {
          追加消息(结果["消息们"] || [], true);
        }
        状态.未打印们 = 结果["未打印们"] || [];
        画未打印();
        刷新在线(结果["在线们"], 结果["在线人数"]);
        if (记录文字) 记录文字.textContent = 状态.当前键 === "public" ? "大厅 · 记录中" : "私聊 · 记录中";
      })
      .catch(function () {
        if (记录文字) 记录文字.textContent = "网络断了一下，下一轮再试";
      })
      .then(function () { 状态.在拉 = false; });
  }

  /* 刷新提示卡 / 纸带（不进动画） */
  function 刷帧() {
    画纸带(false);
    更新提示卡();
  }

  /* ---------------------------------------------------------- 表情 */
  /* 全是字符，不用图片资源：连不上外网、素材没上传也能用。
     选一个插到输入框光标处；只发一两个表情的消息会放大显示（见 .大写表情）。 */
  var 表情表 = {
    "常用": ["😀", "😄", "😁", "😂", "🤣", "😊", "😍", "😘", "😜", "😅",
             "😭", "😡", "👍", "👎", "👏", "🙏", "💪", "🤝", "❤️", "💔",
             "🎉", "🔥", "✨", "⭐"],
    "心情": ["😆", "😋", "😎", "🤩", "🥳", "😴", "🤤", "😱", "😨", "😰",
             "🥺", "😢", "😤", "😠", "🤯", "😇", "🙃", "😏", "😬", "🤗",
             "🤔", "😷", "🥶", "🤐"],
    "手势": ["👌", "✌️", "🤞", "🤟", "👋", "🙌", "👐", "🤲", "☝️", "👆",
             "👇", "👈", "👉", "🖐️", "✋", "🤙", "🤘", "👊", "✊", "🫡",
             "🤝", "💪", "🙏", "👏"],
    "食物": ["🍜", "🍚", "🍰", "🍣", "🍦", "☕", "🍵", "🧋", "🍺", "🍻",
             "🍉", "🍓", "🍎", "🍖", "🥟", "🍞", "🍕", "🍔", "🍟", "🍿",
             "🥤", "🍶", "🍷", "🍹"],
    "动物": ["🐱", "🐶", "🐼", "🐰", "🦊", "🐻", "🐨", "🐯", "🦁", "🐷",
             "🐸", "🐔", "🦄", "🐟", "🦋", "🐢", "🐧", "🐮", "🐭", "🐹",
             "🦉", "🐌", "🐝", "🦋"]
  };
  var 表情面板 = 取("表情面板");
  var 表情格 = 取("表情格");
  var 表情分类 = 取("表情分类");

  function 画表情(类名) {
    if (!表情格) return;
    表情格.innerHTML = "";
    (表情表[类名] || 表情表["常用"]).forEach(function (字) {
      var 按 = document.createElement("button");
      按.type = "button";
      按.className = "表情格";
      按.textContent = 字;
      按.title = 字;
      按.addEventListener("click", function (事) {
        事.stopPropagation();
        插入表情(字);
      });
      表情格.appendChild(按);
    });
    if (表情分类) {
      Array.prototype.forEach.call(表情分类.children, function (钮) {
        钮.classList.toggle("选中", 钮.getAttribute("data-类") === 类名);
      });
    }
    表情面板.setAttribute("data-类", 类名);
  }

  /* 面板摆哪：贴着「表情」按钮正上方弹出。
     为什么不用 CSS 写死坐标 —— 写死过一次（left:283px），结果弹在消息流左边、
     还压住输入框，看着跟按钮毫无关系（用户：怎么跑到那边去了）。
     按钮在输入条里，左边那个输入框是 flex:1，按钮的横坐标随字体和窗口宽度浮动，
     所以开的时候现量一次。画布整体 transform:scale，量到的是缩过的尺寸，
     要先按 画布宽/1440 换算回画布坐标，写进 right/bottom 才不会错位。 */
  function 摆表情面板() {
    if (!表情面板 || !表情按钮) return;
    if (是手机版()) {
      /* 手机上 CSS 用 fixed 铺满一行，别让量出来的像素盖掉它 */
      表情面板.style.right = "";
      表情面板.style.bottom = "";
      return;
    }
    if (表情面板.hidden) return;          // 藏着的时候量不到尺寸
    var 布 = 画布.getBoundingClientRect();
    if (!布.width || !布.height) return;
    var 比 = 布.width / 1440;
    var 钮 = 表情按钮.getBoundingClientRect();
    var 右 = (布.right - 钮.right) / 比;                 // 面板右边缘对齐按钮右边缘
    var 底 = (布.bottom - 钮.top) / 比 + 8;              // 按钮上沿再让 8，别贴着
    表情面板.style.right = Math.max(8, Math.round(右)) + "px";
    表情面板.style.bottom = Math.max(8, Math.round(底)) + "px";
  }
  window.addEventListener("resize", 摆表情面板);

  function 开表情() {
    if (!表情面板) return;
    关表情();
    表情面板.hidden = false;
    if (表情按钮) 表情按钮.classList.add("开");
    画表情(表情面板.getAttribute("data-类") || "常用");
    摆表情面板();
  }

  function 关表情() {
    if (表情面板) 表情面板.hidden = true;
    if (表情按钮) 表情按钮.classList.remove("开");
  }

  function 插入表情(字) {
    if (!输入) return;
    var 起 = 输入.selectionStart;
    var 止 = 输入.selectionEnd;
    if (typeof 起 !== "number") 起 = 止 = 输入.value.length;
    输入.value = 输入.value.slice(0, 起) + 字 + 输入.value.slice(止);
    输入.selectionStart = 输入.selectionEnd = 起 + 字.length;
    输入.focus();
    输入框高度();
  }

  /* 纯表情判定：去掉 emoji、空白、连接符之后什么都不剩，并且不太长 */
  function 是纯表情(文) {
    var 去空 = String(文 || "").replace(/\s/g, "");
    if (!去空 || 去空.length > 8) return false;
    var 剩 = 去空.replace(
      /[\u{1F000}-\u{1FAFF}\u{2600}-\u{27BF}\u{2B00}-\u{2BFF}\u{FE0F}\u{200D}\u{20E3}]/gu,
      "");
    return 剩.length === 0;
  }

  if (表情分类) {
    Object.keys(表情表).forEach(function (类名) {
      var 钮 = document.createElement("button");
      钮.type = "button";
      钮.className = "表情类钮";
      钮.textContent = 类名;
      钮.setAttribute("data-类", 类名);
      钮.addEventListener("click", function (事) {
        事.stopPropagation();
        画表情(类名);
      });
      表情分类.appendChild(钮);
    });
  }

  var 表情按钮 = 取("表情按钮");
  if (表情按钮) {
    表情按钮.addEventListener("click", function (事) {
      事.stopPropagation();
      if (表情面板 && 表情面板.hidden) 开表情();
      else 关表情();
    });
  }
  var 关表情钮 = 取("关表情");
  if (关表情钮) 关表情钮.addEventListener("click", 关表情);

  document.addEventListener("click", function (事) {
    if (!表情面板 || 表情面板.hidden) return;
    if (表情面板.contains(事.target)) return;
    if (表情按钮 && 表情按钮.contains(事.target)) return;
    关表情();
  });

  /* ---------------------------------------------------------- 发送 */
  function 输入框高度() {
    if (!输入) return;
    输入.style.height = "36px";
    /* 手机上封顶 60px：再高就把消息流压没了 */
    var 顶 = 是手机版() ? 60 : 96;
    输入.style.height = Math.min(下拉高(输入), 顶) + "px";
  }
  function 下拉高(区) {
    try { return 区.scrollHeight + 4; } catch (错) { return 36; }
  }

  function 发送(图片文件) {
    if (!身份.登录了) { 提示("登录以后才能说话。"); return; }
    if (状态.送中) return;
    var 文 = (输入 && 输入.value || "").trim();
    if (!文 && !图片文件) return;
    if (文.length > 字数上限) {
      提示("一条最多 " + 字数上限 + " 字，这条有 " + 文.length + " 字。");
      return;
    }

    状态.送中 = true;
    if (送入按钮) { 送入按钮.classList.add("忙碌"); 送入按钮.textContent = "走纸中…"; }
    if (记录文字) 记录文字.textContent = "正在打进纸带…";

    var 数据 = new FormData();
    数据.append("会话", 状态.当前键 === "public" ? "public" : "私聊");
    if (状态.当前键 !== "public") 数据.append("对方", 状态.对方id);
    数据.append("内容", 文);
    数据.append("加急", 状态.加急开 ? "1" : "0");
    if (图片文件) 数据.append("图片", 图片文件, 图片文件.name || "照片.jpg");

    fetch(接口["发"], {
      method: "POST",
      headers: { "X-CSRFToken": 读CSRF() },
      body: 数据,
      credentials: "same-origin"
    })
      .then(读回应)
      .then(function (结果) {
        if (!结果 || !结果["成功"]) {
          提示((结果 && 结果["原因"]) || "没发出去，再试一次。");
          if (记录文字) 记录文字.textContent = "发送失败";
          return;
        }
        if (输入) { 输入.value = ""; 输入框高度(); }
        追加消息([结果["消息"]], true);
        /* 加急的那条立刻排到左栏「未打印」最前面（用户：加急在最前面） */
        if (结果["消息"] && 结果["消息"]["加急"]) {
          var 新条 = 结果["消息"];
          状态.未打印们.unshift({
            "消息": 新条["id"], "加急": true, "谁": 新条["谁"],
            "名": 新条["谁"], "摘要": 新条["摘要"], "数": 1,
            "键": 状态.当前键
          });
          画未打印();
        }
        刷新在线(结果["在线们"], 结果["在线人数"]);
        滚到底();
        if (记录文字) 记录文字.textContent = "已打进纸带";
      })
      .catch(function () {
        提示("网络断了一下，消息没发出去。");
        if (记录文字) 记录文字.textContent = "发送失败";
      })
      .then(function () {
        状态.送中 = false;
        if (送入按钮) { 送入按钮.classList.remove("忙碌"); 送入按钮.textContent = "发送"; }
      });
  }

  /* ---------------------------------------------------------- 图片：选、粘贴、拖入 */
  function 压图片(文件, 回调) {
    if (!文件 || String(文件.type || "").indexOf("image/") !== 0) { 回调(null); return; }

    /* GIF / 动图绝对不能过 canvas —— 重画一次只剩第一帧，动图就死了。
       PNG 也绕开：canvas 转 JPEG 会把透明底变成黑底。
       这几种原样上传，浏览器 <img> 自己会播动画。 */
    var 动图 = /^image\/(gif|webp)$/i.test(文件.type);
    var 透明 = /^image\/png$/i.test(文件.type);
    if (动图) { 回调(文件); return; }
    if (透明 && 文件.size <= 4 * 1024 * 1024) { 回调(文件); return; }
    if (文件.size <= 900 * 1024) { 回调(文件); return; }   // 本来就小，不折腾

    var 读 = new FileReader();
    读.onload = function () {
      var 图 = new Image();
      图.onload = function () {
        var 最宽 = 1600;
        var 比 = Math.min(1, 最宽 / (图.width || 最宽));
        var 布 = document.createElement("canvas");
        布.width = Math.max(1, Math.round((图.width || 最宽) * 比));
        布.height = Math.max(1, Math.round((图.height || 最宽) * 比));
        布.getContext("2d").drawImage(图, 0, 0, 布.width, 布.height);
        布.toBlob(function (块) {
          if (!块) { 回调(文件); return; }
          var 名 = String(文件.name || "照片").replace(/\.[^.]+$/, "") + ".jpg";
          回调(new File([块], 名, { type: "image/jpeg" }));
        }, "image/jpeg", 0.86);
      };
      图.onerror = function () { 回调(文件); };
      图.src = 读.result;
    };
    读.onerror = function () { 回调(文件); };
    读.readAsDataURL(文件);
  }

  function 发图片文件(文件) {
    if (!文件) return;
    if (!/^image\//.test(文件.type || "")) { 提示("只能发图片。"); return; }
    var 动图 = /^image\/gif$/i.test(文件.type);
    提示(动图 ? "GIF 原样发出去，动画会保留…" : "正在把图片压小一点…");
    压图片(文件, function (压好) {
      if (!压好) { 提示("这张图读不出来，换一张。"); return; }
      发送(压好);
    });
  }

  if (照片按钮 && 照片选择) {
    照片按钮.addEventListener("click", function () { 照片选择.click(); });
    照片选择.addEventListener("change", function () {
      var 文件 = 照片选择.files && 照片选择.files[0];
      照片选择.value = "";
      发图片文件(文件);
    });
  }

  /* 直接往输入框里粘贴 / 拖入图片 */
  if (输入) {
    输入.addEventListener("paste", function (事) {
      var 项们 = (事.clipboardData && 事.clipboardData.items) || [];
      for (var 序 = 0; 序 < 项们.length; 序++) {
        if (项们[序].type && 项们[序].type.indexOf("image/") === 0) {
          var 文件 = 项们[序].getAsFile();
          if (文件) { 事.preventDefault(); 发图片文件(文件); return; }
        }
      }
    });
  }
  if (主区标题 && 主区标题.ownerDocument) {
    /* 拖到主区任意位置都能发（拖拽高亮交给 照片按钮 那圈提示） */
    var 主区 = 取("主区");
    if (主区) {
      ["dragenter", "dragover"].forEach(function (名) {
        主区.addEventListener(名, function (事) {
          if (事.dataTransfer && 事.dataTransfer.items && 事.dataTransfer.items.length) {
            事.preventDefault();
            if (照片按钮) 照片按钮.classList.add("拖入");
          }
        });
      });
      ["dragleave", "drop"].forEach(function (名) {
        主区.addEventListener(名, function (事) {
          if (照片按钮) 照片按钮.classList.remove("拖入");
          if (名 !== "drop") return;
          事.preventDefault();
          var 文件们 = 事.dataTransfer && 事.dataTransfer.files;
          if (文件们 && 文件们[0]) 发图片文件(文件们[0]);
        });
      });
    }
  }

  /* ---------------------------------------------------------- 输入框 */
  if (输入) {
    /* 手机屏幕窄，那句长占位文字会折成两行、把输入框撑高 —— 换个短的 */
    if (是手机版()) 输入.placeholder = "说点什么…";
    输入.addEventListener("input", 输入框高度);
    输入.addEventListener("keydown", function (事) {
      if (事.key !== "Enter") return;
      if (事.isComposing || 事.keyCode === 229) return;   // 中文输入法选词时的回车，不能发
      if (事.shiftKey) return;                            // Shift+Enter 换行
      事.preventDefault();
      发送(null);
    });
    输入框高度();
  }
  if (送入按钮) 送入按钮.addEventListener("click", function () { 发送(null); });

  /* ---------------------------------------------------------- 加急 / 存根 / 加好友 */
  var 加急框 = 取("加急框");
  var 加急字 = 取("加急字");

  function 切加急() {
    if (!身份.登录了) return;
    状态.加急开 = !状态.加急开;
    if (加急框) {
      加急框.classList.toggle("勾", 状态.加急开);
      加急框.setAttribute("aria-checked", 状态.加急开 ? "true" : "false");
    }
  }

  if (加急框) {
    加急框.addEventListener("click", 切加急);
    加急框.addEventListener("keydown", function (事) {
      if (事.key === "Enter" || 事.key === " ") { 事.preventDefault(); 切加急(); }
    });
  }
  if (加急字) 加急字.addEventListener("click", 切加急);

  var 存根钮 = 取("存根钮");
  if (存根钮) 存根钮.addEventListener("click", 打开存根);
  var 关存根钮 = 取("关存根");
  if (关存根钮) 关存根钮.addEventListener("click", 关存根);
  var 存根罩 = 取("存根遮罩");
  if (存根罩) 存根罩.addEventListener("click", 关存根);
  var 存根搜索 = 取("存根搜索");
  if (存根搜索) {
    存根搜索.addEventListener("input", function () {
      var 词 = 存根搜索.value.trim();
      if (!词) { 画存根(存根缓存); return; }
      画存根(存根缓存.filter(function (行) {
        return String(行["摘要"] || "").indexOf(词) >= 0
            || String(行["谁"] || "").indexOf(词) >= 0;
      }));
    });
  }

  var 加好友钮 = 取("加好友按钮");
  if (加好友钮) 加好友钮.addEventListener("click", 打开找人);
  var 关找人钮 = 取("关找人");
  if (关找人钮) 关找人钮.addEventListener("click", 关找人);
  var 找人罩 = 取("找人遮罩");
  if (找人罩) 找人罩.addEventListener("click", 关找人);
  var 找人搜索 = 取("找人搜索");
  var 找人定时 = 0;
  if (找人搜索) {
    找人搜索.addEventListener("input", function () {
      clearTimeout(找人定时);
      找人定时 = setTimeout(function () { 拉找人(找人搜索.value.trim()); }, 260);
    });
  }

  document.addEventListener("keydown", function (事) {
    if (事.key !== "Escape") return;
    关存根();
    关找人();
    关灯箱();
  });

  /* ---------------------------------------------------------- 轮询 */
  function 起轮询() {
    if (!身份.登录了) return;
    clearInterval(状态.定时);
    状态.定时 = setInterval(function () {
      if (document.hidden) return;    // 页面藏起来就不拉（省请求，也不打断）
      拉消息(false);
    }, 3000);
  }

  document.addEventListener("visibilitychange", function () {
    if (!document.hidden && 身份.登录了) 拉消息(false);
  });

  /* ---------------------------------------------------------- 初始渲染 */
  function 初始化() {
    画会话();
    画在线();
    画未打印();

    if (!身份.登录了) {
      状态.消息们 = 初始消息 || [];
      状态.消息们.forEach(function (条) { 状态.已知id[条["id"]] = 1; });
      画全部(false);
      画纸带(false);
      更新提示卡();
      if (记录文字) 记录文字.textContent = "只读 · 登录后可说话";
      if (主区标题) 主区标题.textContent = "大厅 · 只读";
      return;
    }

    状态.消息们 = 初始消息 || [];
    状态.消息们.forEach(function (条) { 状态.已知id[条["id"]] = 1; });
    if (状态.消息们.length) 状态.最后id = 状态.消息们[状态.消息们.length - 1]["id"];
    画全部(false);
    刷帧();
    滚到底();
    if (记录文字) 记录文字.textContent = "大厅 · 记录中";
    起轮询();
  }

  初始化();
})();
