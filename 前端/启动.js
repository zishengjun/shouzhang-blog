// 岛启动器：扫页面上的 [data-岛]，按需动态 import 对应的岛。
//
// 为什么要它（而不是每个页面各写一段挂载代码）：
//   1. 内容页一个字节都不用付 —— 页面上没有 [data-岛] 就什么都不下载；
//   2. 一个岛坏了只坏那一块，不会把页面拖垮（每个岛有自己的错误边界）；
//   3. 老的纯原生页面完全不用改，新页面想用岛就在模板里加一个 div。
//
// 模板那边怎么用：
//   <div data-岛="岛示例" data-数据="岛示例数据"></div>
//   {{ 数据|json_script:"岛示例数据" }}
//   <script type="module" src="{% 版本 '应用/启动.js' %}"></script>
//
// 约定：岛的名字 = 前端/应用/<名字>/入口.jsx，构建出来是 静态/应用/<名字>.js。
const 对应 = {
  岛示例: () => import("./应用/岛示例/入口.jsx"),
};

function 取数据(节点) {
  const 号 = 节点.getAttribute("data-数据");
  if (!号) return null;
  const 条 = document.getElementById(号);
  if (!条) {
    console.warn("[岛] 找不到数据块：" + 号);
    return null;
  }
  try {
    return JSON.parse(条.textContent);
  } catch (错) {
    console.warn("[岛] 数据块不是合法 JSON：" + 号, 错);
    return null;
  }
}

async function 挂(节点) {
  const 名 = 节点.getAttribute("data-岛");
  const 造 = 对应[名];
  if (!造) {
    console.warn("[岛] 没有这个岛：" + 名);
    return;
  }
  try {
    const 模块 = await 造();
    await 模块.挂载(节点, 取数据(节点));
  } catch (错) {
    console.error("[岛] 挂载失败：" + 名, 错);
    // 兜底：把服务端渲好的内容留着别动，只补一句提示（别让用户看到白块）
    节点.setAttribute("data-岛出错", "1");
  }
}

// 先挂进入视口附近的，别的等滚到再挂（长页面不必一上来就把所有岛都拉下来）
const 全 = Array.from(document.querySelectorAll("[data-岛]"));
if ("IntersectionObserver" in window) {
  const 观 = new IntersectionObserver((项们) => {
    项们.forEach((项) => {
      if (!项.isIntersecting) return;
      观.unobserve(项.target);
      挂(项.target);
    });
  }, { rootMargin: "300px" });
  全.forEach((节点) => 观.observe(节点));
} else {
  全.forEach(挂);
}
