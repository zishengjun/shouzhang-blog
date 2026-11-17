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

const 允许的站 = [
  "http://127.0.0.1:8094",
  "http://127.0.0.1:8090",
  "http://localhost:8094",
  "http://localhost:8090",
  "https://zishumengxia.xyz",
];

/* 记住上次问过的片，省得同一部片问两遍。
   地址有 2 小时左右的时限，所以存的时候记上时间。 */
const 缓存 = new Map();
const 缓存毫秒 = 20 * 60 * 1000;

function 是本站(源) {
  if (!源) return false;
  return 允许的站.some((s) => 源 === s || 源.startsWith(s + "/"));
}

/* 读 cookie 拼成请求头。
   只取 bilibili.com 域下的，别的域一概不碰。 */
async function 拼饼干() {
  try {
    const 们 = await chrome.cookies.getAll({ domain: "bilibili.com" });
    const 要的 = ["SESSDATA", "bili_jct", "DedeUserID", "DedeUserID__ckMd5", "sid"];
    const 有 = 们.filter((c) => 要的.includes(c.name));
    if (!有.length) return "";
    return 有.map((c) => c.name + "=" + c.value).join("; ");
  } catch (错) {
    return "";
  }
}

async function 查账号() {
  const 饼 = await 拼饼干();
  if (!饼) return { 登录: false };
  try {
    const 回 = await fetch("https://api.bilibili.com/x/web-interface/nav", {
      headers: { Cookie: 饼, Referer: "https://www.bilibili.com/" },
      credentials: "omit",
    });
    const 据 = await 回.json();
    const 数 = 据.data || {};
    return {
      登录: !!数.isLogin,
      名: 数.uname || "",
      大会员: 数.vipStatus === 1,
      // 大会员还分「年度大会员」之类，vipType 越大越高级
      会员级: 数.vipType || 0,
    };
  } catch (错) {
    return { 登录: false, 错: String(错) };
  }
}

/* 带 cookie 问一次播放地址。返回画面/声音的直连 URL。 */
async function 要地址(bv, 想要高) {
  const 键 = bv + "|" + (想要高 || 0);
  const 旧 = 缓存.get(键);
  if (旧 && Date.now() - 旧.时 < 缓存毫秒) return 旧.值;

  // 先拿 cid
  const 看回 = await fetch(
    "https://api.bilibili.com/x/web-interface/view?bvid=" + encodeURIComponent(bv),
    { headers: { Referer: "https://www.bilibili.com/" }, credentials: "omit" }
  );
  const 看点 = await 看回.json();
  if (看点.code !== 0) throw new Error("拿不到视频信息：" + 看点.message);
  const 页 = (看点.data.pages || [])[0];
  if (!页) throw new Error("这个视频没有分P");

  const 饼 = await 拼饼干();
  // fnval=4048 = DASH + HDR + 4K + 杜比 + 8K + AV1 全都要
  const 参 = new URLSearchParams({
    bvid: bv,
    cid: 页.cid,
    qn: "120",
    fnval: "4048",
    fourk: "1",
    try_look: "1",
  });
  const 头 = { Referer: "https://www.bilibili.com/" };
  if (饼) 头.Cookie = 饼;

  const 播回 = await fetch(
    "https://api.bilibili.com/x/player/playurl?" + 参.toString(),
    { headers: 头, credentials: "omit" }
  );
  const 播据 = await 播回.json();
  if (播据.code !== 0) throw new Error("取流被拒：" + 播据.message);

  const 视们 = ((播据.data.dash || {}).video) || [];
  const 音们 = ((播据.data.dash || {}).audio) || [];
  if (!视们.length) throw new Error("没有画面轨");

  // 只留 H.264：别的编码很多浏览器 MSE 解不了（站里记过这个坑）
  let 可选 = 视们.filter((v) => v.codecid === 7);
  if (!可选.length) 可选 = 视们;

  let 视;
  if (想要高) {
    const 合 = 可选.filter((v) => (v.height || 0) <= 想要高);
    视 = (合.length ? 合 : 可选).reduce((a, b) =>
      (b.height || 0) > (a.height || 0) ||
      ((b.height || 0) === (a.height || 0) && (b.bandwidth || 0) > (a.bandwidth || 0))
        ? b : a);
  } else {
    视 = 可选.reduce((a, b) =>
      (b.height || 0) > (a.height || 0) ||
      ((b.height || 0) === (a.height || 0) && (b.bandwidth || 0) > (a.bandwidth || 0))
        ? b : a);
  }

  const 音 = 音们.length
    ? 音们.reduce((a, b) => ((b.bandwidth || 0) > (a.bandwidth || 0) ? b : a))
    : null;

  const 值 = {
    画面直连: 视.baseUrl || 视.base_url || "",
    声音直连: 音 ? (音.baseUrl || 音.base_url || "") : "",
    宽: 视.width,
    高: 视.height,
    编码: { 7: "avc1", 12: "hev1", 13: "av01" }[视.codecid] || "avc1",
    清晰: (视.height || 0) + "P",
    档们: [...new Set(可选.map((v) => v.height).filter(Boolean))].sort((a, b) => b - a),
    // B 站明说这片支持哪些档（用来告诉用户「这片本来就没有 4K」）
    支持描述: 播据.data.accept_description || [],
    带账号: !!饼,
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

chrome.runtime.onMessage.addListener((消息, 发者, 回话) => {
  // 只认本站页面发来的，别的网页一概不理
  const 源 = 发者 && 发者.origin;
  if (!是本站(源) && !(发者 && 发者.tab && 发者.tab.url && 是本站(发者.tab.url))) {
    回话({ 错: "不是本站" });
    return false;
  }

  const 做 = async () => {
    try {
      if (消息.要 === "状态") {
        const 有权限 = await chrome.permissions.contains({ permissions: ["cookies"] });
        if (!有权限) return { 有权限: false, 登录: false };
        return { 有权限: true, ...(await 查账号()) };
      }

      if (消息.要 === "要权限") {
        // 必须在用户点击的调用栈里，所以这里由页面点击 → postMessage → 这里
        const 给 = await chrome.permissions.request({ permissions: ["cookies"] });
        if (!给) return { 有权限: false };
        return { 有权限: true, ...(await 查账号()) };
      }

      if (消息.要 === "取消权限") {
        await chrome.permissions.remove({ permissions: ["cookies"] });
        缓存.clear();
        return { 有权限: false };
      }

      if (消息.要 === "取地址") {
        const 有权限 = await chrome.permissions.contains({ permissions: ["cookies"] });
        // 没权限也能取，只是拿不到 4K（等于访客）
        return { 好: true, ...(await 要地址(消息.bv, 消息.高)), 有权限 };
      }
    } catch (错) {
      return { 错: String((错 && 错.message) || 错) };
    }
    return { 错: "不认识的请求" };
  };

  做().then(回话);
  return true;   // 异步
});

/* 点扩展图标 → 打开设置页 */
chrome.action.onClicked.addListener(() => {
  chrome.runtime.openOptionsPage();
});
