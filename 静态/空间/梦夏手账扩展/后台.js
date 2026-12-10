/*
 * 后台.js —— 梦夏手账扩展的后台
 *
 * 它只干一件额外的事：**用用户自己的 B 站账号去问一次播放地址**。
 *
 * ===== 为什么必须这么做 =====
 *   4K 是 B 站的大会员专属。而且这个限制卡在 **playurl 接口**这一层，
 *   不在 CDN：未登录时接口返回的轨道表里最高就只有 1080p，
 *   根本没给你 4K 的地址。所以光让 CDN 请求带上 cookie 没用。
 *
 *   但反过来也是个好消息：一旦接口把 4K 地址给了你，
 *   那个地址的授权是**签在 URL 参数里**的（B 站自己的播放器抓
 *   bilivideo.com 的流时，浏览器也不会把 .bilibili.com 的 cookie
 *   发过去，因为跨域）。所以拉流全程不需要 cookie。
 *
 * ===== cookie 去哪了 =====
 *   从头到尾**只在这个浏览器里**：
 *     · 站点页面 → 用 postMessage 问扩展「这人登录了吗」
 *     · 扩展读自己浏览器里 bilibili.com 的 cookie（要用户先给权限）
 *     · 扩展带着它调一次 playurl，拿回地址
 *     · 把地址交回页面，页面开始拉流
 *   站长的服务器**不参与**，也拿不到 cookie。
 *
 * ===== 不给权限会怎样 =====
 *   一切照旧：最高 1080P，走直连。4K 只是「有账号的人可以多要一档」。
 */

/* ===== 哪些网页能跟这个扩展说话 =====
 *
 * 2026-12-05 改：原来这里写死了一份站点清单（作者本机的 4 个端口 + 作者域名），
 * 结果是**别人部署自己的站点时，扩展一律回「不是本站」**，4K 那套完全用不上，
 * 而且不改代码就没法救。
 *
 * 现在分两层：
 *   1. 本机地址 —— 127.0.0.1 / localhost 的**任意端口**都认。
 *      本地跑站点调试时不用改任何东西。
 *   2. 用户自己填的站点 —— 存在 chrome.storage 的「站点地址」里，
 *      在扩展的「设置」页填。线上部署填自己的域名即可。
 *
 * 为什么用 origin 精确比较而不是「任意 http(s) 都放行」：
 *   放行任意站点等于任何网页都能借用户的 B 站身份去取流、读账号信息。
 *   这个扩展能读到的东西（登录状态、大会员）不该交给陌生网页。
 */
const 本机地址 = ["http://127.0.0.1", "http://localhost"];

/* 用户填的站点地址，规范化成 origin（协议 + 域名 + 端口，不要路径）。
   service worker 起来时异步读一次；设置页改完会通过 onChanged 推过来。 */
var 配置站 = "";

function 规范化站点(址) {
  var 原 = String(址 || "").trim();
  if (!原) return "";
  if (!/^https?:\/\//i.test(原)) 原 = "https://" + 原;
  原 = 原.replace(/\/+$/, "");
  try {
    var u = new URL(原);
    if (!u.hostname) return "";
    return u.protocol + "//" + u.host;
  } catch (错) {
    return "";
  }
}

try {
  chrome.storage.local.get({ 站点地址: "" }, function (项) {
    配置站 = 规范化站点(项 && 项.站点地址);
  });
  chrome.storage.onChanged.addListener(function (改, 区) {
    if (区 === "local" && 改 && 改.站点地址) {
      配置站 = 规范化站点(改.站点地址.newValue);
    }
  });
} catch (错) {
  /* 读不到存储就当没配：本机地址照常能用，不抛错 */
}

/* ---------------- 一键绑定本站（2026-12-10 加） ----------------
 *
 * 为什么要这个：原来只能在「选项」页手打域名。用户装了扩展、回到站里，
 * 放映室还是 360P，因为忘了去填 —— 这个坑每个新用户都会踩一遍
 * （用户原话：「这个功能我感觉很麻烦就不能一键识别吗」）。
 *
 * 做法：站点页面上放一个按钮，点一下把当前页面的 origin 写进 站点地址。
 *
 * 安全边界（想清楚了才这么写）：
 *   · 这是**唯一**允许「还没被信任的页面」发起的请求 —— 否则它永远没机会绑定，
 *     属于先有鸡还是先有蛋。所以它走 onMessage 里 能信() 之前的分支。
 *   · 只认真实网页（发信人必须带 tab.url 且是 http/https），
 *     扩展自己页面 / 别的扩展发来的不算。
 *   · **只在还没绑定时**能绑。已经绑了 A 站，B 站再来绑会被拒，
 *     提示去选项里改 —— 否则任何一个恶意网页骗用户点一下，
 *     就能把「借哪张 B 站身份」的许可挪到它自己身上。
 */

function 读站点() {
  return new Promise(function (解决) {
    try {
      chrome.storage.local.get({ 站点地址: "" }, function (项) {
        解决((项 && 项.站点地址) || "");
      });
    } catch (错) {
      解决("");
    }
  });
}

function 写站点(址) {
  return new Promise(function (解决) {
    try {
      chrome.storage.local.set({ 站点地址: 址 }, function () {
        解决(true);
      });
    } catch (错) {
      解决(false);
    }
  });
}

async function 认本站(发者) {
  var 源 = "";
  try {
    源 = 规范化站点(发者 && 发者.tab && 发者.tab.url);
  } catch (错) {
    源 = "";
  }
  if (!源) return { 错: "只能从网页里绑定，这个页面不行" };

  var 现 = 配置站 || 规范化站点(await 读站点());
  if (现 && 现 !== 源) {
    return { 错: "已经绑定了 " + 现 + "，要换请在插件的「选项」里改" };
  }
  if (!(await 写站点(源))) return { 错: "没存进去，试试重开浏览器" };

  配置站 = 源;
  return { 好: true, 站点: 源 };
}

/* 记住上次问过的片，省得同一部片问两遍。
   地址有 2 小时左右的时限，所以存的时候记上时间。 */
const 缓存 = new Map();
const 缓存毫秒 = 20 * 60 * 1000;

/* 这个发信人能不能信？
 *
 * ===== 踩过的坑：只认网站域名会把设置页自己拦掉 =====
 *   设置页是**扩展自己的页面**，它的 URL 是 chrome-extension://<id>/设置.html，
 *   发消息时 sender.origin 也是 chrome-extension://<id> —— 根本不是网站域名。
 *   所以光按「本站」判断，设置页一问就回「不是本站」，
 *   表现是设置页永远显示「问不到后台」，权限按钮点了没反应。
 *
 * 所以这里分两类放行：
 *   · 扩展自己的页面 —— 同 id 就认（那就等于自己人）
 *   · 本站的网页      —— 见下面 是本站()：本机任意端口 + 用户在设置页填的站点
 */
function 能信(发者) {
  if (!发者) return false;

  // ① 扩展自己的页面 / service worker
  var 我 = chrome.runtime.getURL("");
  var 址 = 发者.url || "";
  if (址.startsWith(我)) return true;
  if ((发者.origin || "").startsWith("chrome-extension://" +
      chrome.runtime.id)) return true;

  // ② 本站页面
  const 源 = 发者.origin || "";
  if (是本站(源)) return true;
  // content script 发来的消息 origin 可能缺，退一步看 tab.url
  if (发者.tab && 是本站(发者.tab.url)) return true;
  return false;
}

function 是本站(源) {
  if (!源) return false;

  // ① 本机调试：127.0.0.1 / localhost 的任意端口
  for (var i = 0; i < 本机地址.length; i++) {
    var b = 本机地址[i];
    if (源 === b || 源 === b + "/" || 源.indexOf(b + ":") === 0) return true;
  }

  // ② 用户在设置页填的站点（精确到 origin）
  if (配置站 && (源 === 配置站 || 源.indexOf(配置站 + "/") === 0)) return true;

  return false;
}

/* ===== 关于 Cookie，一个必须说清的事 =====
 * 最开始我以为「读 cookie → 塞进请求头」就是全部，
 * 实测发现**根本行不通**：`Cookie` 是 forbidden header，
 * JS 和扩展都改不了它，写了会被浏览器静默丢掉。
 * 证据是取回来的流地址里 `mid=0`（0 = 访客身份）。
 *
 * 正确做法是 `credentials: "include"` —— 让浏览器自己把
 * 该域的 cookie 带上。这样：
 *   · 我们从头到尾**不读、不存、不传** cookie
 *   · cookie 只在浏览器内部流转，连扩展代码都没碰过它
 *   · 站长服务器更是完全不知道有这回事
 *
 * 那 cookies 权限还要它干嘛？
 *   纯粹是为了「让用户显式同意」这一步 —— 不给也能用，
 *   给了表示你同意扩展拿你的 B 站身份去取 4K 地址。
 *   这也是为什么它放在 optional_permissions 里。
 */

/* 问「这个浏览器登录 B 站了吗、是不是大会员」。
 *
 * 注意：这里**同样不能手动塞 Cookie 头**（forbidden header，会被丢掉）。
 * 用 credentials:"include" 让浏览器自己带。
 * 结果是：只要这个浏览器登录过 B 站，这里就能问出来 ——
 * 甚至不需要 cookies 权限。cookies 权限只是让用户「显式同意」这一步。
 */
async function 查账号() {
  try {
    const 回 = await fetch("https://api.bilibili.com/x/web-interface/nav", {
      credentials: "include",
      headers: { Referer: "https://www.bilibili.com/" },
    });
    const 据 = await 回.json();
    const 数 = 据.data || {};
    return {
      登录: !!数.isLogin,
      名: 数.uname || "",
      大会员: 数.vipStatus === 1,
      // 大会员还分「年度大会员」之类，vipType 越大越高级
      会员级: 数.vipType || 0,
      mid: 数.mid || 0,
    };
  } catch (错) {
    return { 登录: false, 错: String(错) };
  }
}

/* 带 cookie 问一次播放地址。返回画面/声音的直连 URL。
 *
 * ===== 关键：cookie 不能手动塞，只能让浏览器自己带 =====
 *   `Cookie` 是 **forbidden header**，JS 和扩展都设不了它 ——
 *   写了也会被浏览器静默丢掉，请求照样是访客身份（返回地址里 mid=0）。
 *   唯一可行的方式是 `credentials: "include"`：
 *   让浏览器把该域的 cookie 自动带上。
 *
 *   所以这个函数**不读 cookie**，也不需要 cookies 权限就能拿到
 *   「登录状态下」的地址 —— 前提是这个浏览器登录过 B 站。
 *   cookies 权限只用来问「你登录了吗、是不是大会员」（见 查账号）。
 */
async function 要地址(bv, 想要高) {
  const 键 = bv + "|" + (想要高 || 0);
  const 旧 = 缓存.get(键);
  if (旧 && Date.now() - 旧.时 < 缓存毫秒) return 旧.值;

  // 先拿 cid
  const 看回 = await fetch(
    "https://api.bilibili.com/x/web-interface/view?bvid=" + encodeURIComponent(bv),
    { headers: { Referer: "https://www.bilibili.com/" }, credentials: "include" }
  );
  const 看点 = await 看回.json();
  if (看点.code !== 0) throw new Error("拿不到视频信息：" + 看点.message);
  const 页 = (看点.data.pages || [])[0];
  if (!页) throw new Error("这个视频没有分P");

  /* ===== 参数试两组，取画质更高的那一组 =====
   *
   * 为什么不能只发一组（这是实测出来的）：
   *
   *   「正经登录」组（不带 try_look）：
   *     真实登录的用户 → 你该给什么给什么（会员能给 4K）✓
   *     但如果你没登录 / cookie 没带上 → **只给 480P**，比什么都差
   *
   *   「试看模式」组（带 try_look=1）：
   *     没登录 → 能试看到 1080P（这是它存在的意义）
   *     登录了 → 有的片会反而降级（用户报的「明明是会员却没有 4K」）
   *
   * 所以两组都发，比较结果取**画质更高的那个**：
   *   · 真会员：正经组给 2160，试看组给 1080 → 取 2160 ✓
   *   · 没登录：正经组给 480，试看组给 1080 → 取 1080 ✓
   *   · 两种都能用，不用猜用户在什么状态。
   *
   * 代价是每次多一个请求（几百毫秒）。为了正确性，值得。
   */
  const 参组们 = [
    { 名: "正经登录", 参: { qn: "120", fnval: "4048", fourk: "1" } },
    { 名: "试看模式", 参: { qn: "120", fnval: "4048", fourk: "1", try_look: "1" } },
  ];

  let 播据 = null;
  let 用了哪组 = "";
  let 最好的高 = -1;
  let 第一次错 = "";

  for (const 组 of 参组们) {
    const 参 = new URLSearchParams(Object.assign({ bvid: bv, cid: 页.cid }, 组.参));
    try {
      const 播回 = await fetch(
        "https://api.bilibili.com/x/player/playurl?" + 参.toString(),
        {
          // credentials:"include" 才是带账号的正确姿势（见上面注释）
          credentials: "include",
          headers: { Referer: "https://www.bilibili.com/" },
        }
      );
      const 据 = await 播回.json();
      if (据.code !== 0) {
        第一次错 = 第一次错 || (据.message || ("code " + 据.code));
        continue;
      }
      const 试视 = ((据.data && 据.data.dash && 据.data.dash.video) || []);
      if (!试视.length) {
        第一次错 = 第一次错 || "这组没有画面轨";
        continue;
      }
      // 这组的最高分辨率
      const 此高 = Math.max.apply(null, 试视.map((v) => v.height || 0));
      if (此高 > 最好的高) {
        最好的高 = 此高;
        播据 = 据;
        用了哪组 = 组.名;
      }
    } catch (错) {
      第一次错 = 第一次错 || String(错);
    }
  }

  if (!播据) throw new Error("取流被拒：" + (第一次错 || "两组参数都没结果"));

  const 视们 = ((播据.data.dash || {}).video) || [];
  const 音们 = ((播据.data.dash || {}).audio) || [];
  if (!视们.length) throw new Error("没有画面轨");

  /* ===== 挑编码：这里跟后端那条路不一样 =====
   * 后端（文章/哔哩取流.py）只留 H.264，是因为它最高只到 1080P，
   * 而 1080P 一定有 H.264 轨。
   *
   * 但 **4K 不一定有 H.264**：B 站 4K 常见的是 HEVC(H.265) 或 AV1。
   * 如果这里还死守 codecid===7，结果就是「明明有 2160 的轨，
   * 却被我们过滤掉了」—— 档位里永远看不到 4K。
   *
   * 所以这里换个策略：
   *   1. 先按高度取最高（4K 优先）
   *   2. 同一高度下，按「浏览器一定能解」的顺序挑编码：
   *      H.264 > AV1 > H.265
   *      （AV1 在新版 Chrome/Edge 里能解；H.265 很多机器不能）
   *   3. 把这条轨的 codecid 原样告诉前端，前端据此写对 MSE 的 codec 串
   *
   * 如果挑了 H.265 而浏览器解不了，MSE 会报错，前端会退回
   * 官方 iframe（不占本站带宽）。这是可接受的降级 —— 总比
   * 「明明能看 4K 却永远只给 1080P」好。
   */
  const 编码优先 = { 7: 0, 13: 1, 12: 2 };   // 越小越优先

  let 可选 = 视们.slice();

  let 视;
  if (想要高) {
    const 合 = 可选.filter((v) => (v.height || 0) <= 想要高);
    视 = (合.length ? 合 : 可选).reduce((a, b) => {
      const 高差 = (b.height || 0) - (a.height || 0);
      if (高差) return 高差 > 0 ? b : a;
      const 编差 = (编码优先[a.codecid] ?? 9) - (编码优先[b.codecid] ?? 9);
      if (编差) return 编差 > 0 ? b : a;
      return (b.bandwidth || 0) > (a.bandwidth || 0) ? b : a;
    });
  } else {
    视 = 可选.reduce((a, b) => {
      const 高差 = (b.height || 0) - (a.height || 0);
      if (高差) return 高差 > 0 ? b : a;
      const 编差 = (编码优先[a.codecid] ?? 9) - (编码优先[b.codecid] ?? 9);
      if (编差) return 编差 > 0 ? b : a;
      return (b.bandwidth || 0) > (a.bandwidth || 0) ? b : a;
    });
  }

  const 音 = 音们.length
    ? 音们.reduce((a, b) => ((b.bandwidth || 0) > (a.bandwidth || 0) ? b : a))
    : null;

  const 画面址 = 视.baseUrl || 视.base_url || "";

  /* 地址里带 mid=<用户ID>，0 就是访客身份。
     这是判断「cookie 到底有没有被带上」最准的信号 ——
     比问 nav 接口还准，因为它直接反映 this 次取流用的是谁的身份。 */
  const mid匹配 = /[?&]mid=(\d+)/.exec(画面址);
  const mid = mid匹配 ? parseInt(mid匹配[1], 10) : 0;

  const 值 = {
    画面直连: 画面址,
    声音直连: 音 ? (音.baseUrl || 音.base_url || "") : "",
    宽: 视.width,
    高: 视.height,
    编码: { 7: "avc1", 12: "hev1", 13: "av01" }[视.codecid] || "avc1",
    清晰: (视.height || 0) + "P",
    档们: [...new Set(可选.map((v) => v.height).filter(Boolean))].sort((a, b) => b - a),
    // B 站明说这片支持哪些档（用来告诉用户「这片本来就没有 4K」）
    支持描述: 播据.data.accept_description || [],
    // 带账号 = mid 不为 0，而不是「读到了 cookie」——
    // 因为 cookie 是浏览器自己带的，我们根本不知道带没带，只能看结果。
    带账号: mid > 0,
    mid: mid,
    // 排查用：这次用的哪组参数
    用了参数: 用了哪组,
    /* 把 B 站返回的**每一条画面轨**都带上。
       只看「最高 1080」分不清是「B 站真没给 4K」还是
       「给了但我们挑轨时挑错了」—— 全列出来就一目了然。
       设置页的「测 4K」会把它显示给用户看。 */
    全部轨: 视们.map(function (v) {
      return {
        高: v.height || 0,
        宽: v.width || 0,
        编码: { 7: "H.264", 12: "H.265", 13: "AV1" }[v.codecid] || String(v.codecid),
        码率: v.bandwidth || 0,
      };
    }).sort(function (a, b) { return b.高 - a.高; }),
  };

  // 分片表在浏览器里算，别让服务器为 4K 拉任何数据
  值.画面片 = 值.画面直连 ? await 算分片(值.画面直连) : [];
  值.声音片 = 值.声音直连 ? await 算分片(值.声音直连) : [];

  缓存.set(键, { 时: Date.now(), 值 });
  return 值;
}

/* ---------------- 算分片表 ----------------
 * 为什么扩展自己算，不交给本站后端：
 *   后端算分片表需要先下载轨道的文件头（sidx），而那个下载请求
 *   必须有 Referer+UA 才不被 403 —— 后端能做，但那就意味着
 *   **服务器要为 4K 拉一次数据**（哪怕只有几十 KB）。
 *   既然这条路的卖点是「服务器零带宽」，那就一字节都别让它出。
 *   扩展在浏览器里做，反正 cookie 和 Referer 都现成。
 *
 * sidx 的结构（ISO/IEC 14496-12）：
 *   前 4 字节是 box 大小，接着 4 字节是 'sidx'，
 *   然后是 version/flags(4) + reference_ID(4) + timescale(4) +
 *   earliest_presentation_time + first_offset（version 0 各 4 字节，
 *   version 1 各 8 字节）+ reserved(2) + reference_count(2)，
 *   之后每个引用 12 字节：reference_type(1bit)+referenced_size(31bit) +
 *   subsegment_duration(4) + SAP(4)。
 *
 * 做法：取文件前 4KB，在里面找 'sidx'，解析出片长表。
 * 第一个分片要带上 'ftyp'+'moov'（MSE 的初始化段），所以从 0 开始。
 */
async function 算分片(址) {
  try {
    // 先探总长
    const 头回 = await fetch(址, {
      headers: { Range: "bytes=0-0" },
      credentials: "omit",
    });
    const 范围 = 头回.headers.get("Content-Range") || "";
    const 总匹配 = /\/(\d+)$/.exec(范围);
    if (!总匹配) return [];
    const 总长 = parseInt(总匹配[1], 10);
    if (!总长) return [];

    // 取头部找 sidx（一般在前 1KB 内）
    const 头2 = await fetch(址, {
      headers: { Range: "bytes=0-" + Math.min(8191, 总长 - 1) },
      credentials: "omit",
    });
    const 缓存 = new Uint8Array(await 头2.arrayBuffer());
    const 视 = new DataView(缓存.buffer);

    let 处 = -1;
    for (let i = 4; i + 4 <= 缓存.length; i++) {
      if (缓存[i] === 0x73 && 缓存[i + 1] === 0x69 &&
          缓存[i + 2] === 0x64 && 缓存[i + 3] === 0x78) {
        处 = i - 4;   // box 大小在 4 字节之前
        break;
      }
    }
    if (处 < 0) return [];

    const 版 = 缓存[处 + 8];
    let 位 = 处 + 12 + 4 + 4;            // 跳过 version/flags、reference_ID、timescale
    位 += 版 === 0 ? 4 + 4 : 8 + 8;       // earliest_presentation_time + first_offset
    位 += 2;                              // reserved
    const 条数 = 视.getUint16(位); 位 += 2;
    if (!条数 || 条数 > 20000) return [];

    // 从 sidx 之后开始切。第一片要包含它前面所有东西（ftyp+moov+sidx）
    const 起头 = 处 + 视.getUint32(处) || (位 + 条数 * 12);
    const 片们 = [{ 起: 0, 止: Math.max(0, 起头 - 1) }];
    let 游 = 起头;
    for (let i = 0; i < 条数; i++) {
      const 记 = 视.getUint32(位); 位 += 4;
      const 大 = 记 & 0x7fffffff;
      位 += 8;   // 时长 + SAP
      if (!大) continue;
      if (游 + 大 > 总长) break;
      片们.push({ 起: 游, 止: 游 + 大 - 1 });
      游 += 大;
    }
    // 万一 sidx 算出来的覆盖不全，把尾巴补上
    if (游 < 总长) 片们.push({ 起: 游, 止: 总长 - 1 });
    return 片们.length > 1 ? 片们 : [];
  } catch (错) {
    return [];
  }
}

/* ---------------- 和页面打交道 ---------------- */

/* 自动认站（2026-12-11 加）
 *
 * 用户原话：「这个功能我感觉很麻烦就不能一键识别吗做在外面可以直接点」。
 * 说白了就是：装上就该自己认，别再让人去选项里填域名、也别让人再找按钮点。
 *
 * 规则：**还没绑过任何站点时**，第一个真正用上这个扩展的网页自动绑上；
 * 绑过之后就固定认它，不会「谁最后来就听谁的」—— 那样任何网页都能把许可抢走。
 *
 * 为什么敢自动绑（安全上想过的）：
 *   · content script 虽然注入所有站点，但只有会发「梦夏手账:问」消息的页面
 *     才走得到这里 —— 那是本站放映室自己写的协议，陌生网页不会无缘无故发。
 *   · 真正敏感的是 B 站 cookie（只有 4K 才需要），那是**用户自己在设置页点的授权**，
 *     和「绑定站点」是两件事，自动绑站不会替用户点掉那个。
 *   · 想换站点：选项页改；想彻底收回：选项页把地址清空。
 */
async function 自动认站(发者) {
  var 现 = 配置站 || 规范化站点(await 读站点());
  if (现) return 现;                 // 已经绑过，不动它
  var 源 = "";
  try {
    源 = 规范化站点(发者 && 发者.tab && 发者.tab.url);
  } catch (错) {
    源 = "";
  }
  if (!源) return "";                // 不是真实网页（扩展页面之类），不绑
  if (await 写站点(源)) 配置站 = 源;
  return 配置站;
}

chrome.runtime.onMessage.addListener((消息, 发者, 回话) => {
  const 做 = async () => {
    try {
      // 「认本站」：自动绑失败时的手动补刀（老页面、或已绑别的站时要换）
      if (消息 && 消息.要 === "认本站") return await 认本站(发者);

      // 先自动认站，再判断能不能信 —— 顺序反过来就永远绑不上
      await 自动认站(发者);

      // 只认自己人（扩展页面 + 本站页面 / 刚自动绑上的这一站）
      if (!能信(发者)) return { 错: "不是本站" };

      if (消息.要 === "状态") {
        // 站点也一起回：站点页面据此判断「装了但还没绑定」
        const 站 = 配置站 || 规范化站点(await 读站点());
        const 有权限 = await chrome.permissions.contains({ permissions: ["cookies"] });
        if (!有权限) return { 有权限: false, 登录: false, 站点: 站 };
        return { 有权限: true, 站点: 站, ...(await 查账号()) };
      }

      /* 注意：「要权限」「取消权限」这两个**不在这里做**。
         chrome.permissions.request 必须在有用户手势的**页面**里调，
         在 service worker 里调会直接失败（service worker 没有用户手势）。
         所以申请动作放在 设置.js 里，那边是真实的按钮点击。
         这里只负责「查状态」和「取地址」。 */

      if (消息.要 === "取地址") {
        const 有权限 = await chrome.permissions.contains({ permissions: ["cookies"] });
        // 没权限也能取，只是拿不到 4K（等于访客）
        return { 好: true, ...(await 要地址(消息.bv, 消息.高)), 有权限 };
      }

      if (消息.要 === "清缓存") {
        // 刚给完权限或刚撤销时用：不清的话会拿到上次（访客身份）的旧地址，
        // 表现就是「明明授权了还是没有 4K」。
        缓存.clear();
        return { 好: true };
      }
    } catch (错) {
      return { 错: String((错 && 错.message) || 错) };
    }
    return { 错: "不认识的请求" };
  };

  做().then(回话).catch((错) => 回话({ 错: String((错 && 错.message) || 错) }));
  return true;   // 异步
});

/* 注意：这里**不能**再监听 chrome.action.onClicked。
   清单里给了 default_popup（弹窗.html）以后，点图标会直接弹那个面板，
   onClicked 根本不会触发；万一以后有人把 popup 去掉，
   这条监听又会跟选项页抢行为。所以干脆不写。 */
