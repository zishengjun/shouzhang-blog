// 示例岛：「站点小票」——证明整条链路能跑通的样板，不是给用户看的功能。
//
// 它同时用到了以后每个岛都会用到的几样东西：
//   · 服务端用 json_script 塞过来的数据（挂载时当 props 传进来，不是自己再拉一次）
//   · 站里那份设计标尺（基础.css 的 --纸 / --字 / --线 / --角 …），不自己造颜色
//   · 一个真实的接口调用（带 CSRF，出错要能说清楚）
//   · 中文命名：组件、props、state 全中文，只有 React 自己的 API 保留英文
import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";

function 取csrf() {
  const 配 = document.cookie.split("; ").find((行) => 行.startsWith("csrftoken="));
  return 配 ? 配.split("=")[1] : "";
}

function 站点小票({ 初始 }) {
  const [在线, 设在线] = useState(初始.在线人数 || 0);
  const [今日, 设今日] = useState(初始.今日条数 || 0);
  const [全部, 设全部] = useState(初始.全部条数 || 0);
  const [现在, 设现在] = useState(new Date());
  const [忙, 设忙] = useState(false);
  const [提示, 设提示] = useState("");

  useEffect(() => {
    const 钟 = setInterval(() => 设现在(new Date()), 1000);
    return () => clearInterval(钟);
  }, []);

  async function 刷新() {
    设忙(true);
    设提示("");
    try {
      const 回 = await fetch(初始.接口址, {
        headers: { "X-CSRFToken": 取csrf() },
        credentials: "same-origin",
      });
      const 文 = await 回.text();
      if (!回.ok) throw new Error("接口回了 " + 回.status);
      const 包 = JSON.parse(文);
      设今日(包.今日条数 ?? 今日);
      设全部(包.全部条数 ?? 全部);
      设提示("刚对了下表：" + (包.消息们 || []).length + " 条消息在手边");
    } catch (错) {
      设提示("没拿到：" + 错.message);
    } finally {
      设忙(false);
    }
  }

  // 样式一律从基础.css 的变量里取 —— 换主题、调纸色都只改一处
  const 样式 = {
    卡: {
      background: "var(--纸)",
      color: "var(--字)",
      border: "1px solid var(--线)",
      borderRadius: "var(--圆小)",
      boxShadow: "var(--阴影)",
      padding: "18px 20px",
      maxWidth: "420px",
      fontSize: "14px",
      lineHeight: 1.9,
    },
    题: { fontSize: "17px", fontWeight: 650, marginBottom: "6px" },
    行: { display: "flex", justifyContent: "space-between", borderTop: "1px dashed var(--线深)", padding: "4px 0" },
    钮: {
      marginTop: "10px",
      padding: "6px 14px",
      borderRadius: "var(--角-常, 6px)",
      border: "1px solid var(--主色)",
      background: "var(--主色淡)",
      color: "var(--主色深)",
      cursor: 忙 ? "default" : "pointer",
      fontFamily: "inherit",
      opacity: 忙 ? 0.6 : 1,
    },
  };

  return (
    <div style={样式.卡}>
      <div style={样式.题}>站点小票 · 这是第一个 React 岛</div>
      <div style={{ color: "var(--字浅)", fontSize: "12.5px", marginBottom: "8px" }}>
        内容页一个字节都不加载它，只有放了这个岛的地方才会下载。
      </div>
      <div style={样式.行}><span>此刻在线</span><b>{在线} 人</b></div>
      <div style={样式.行}><span>今天说的话</span><b>{今日} 条</b></div>
      <div style={样式.行}><span>一共留着</span><b>{全部} 条</b></div>
      <div style={样式.行}>
        <span>这台机器的钟</span>
        <b>{现在.toLocaleTimeString("zh-CN", { hour12: false })}</b>
      </div>
      <button style={样式.钮} onClick={刷新} disabled={忙}>
        {忙 ? "问着呢…" : "跟后端对一次数"}
      </button>
      {提示 ? <div style={{ marginTop: "8px", color: "var(--字浅)" }}>{提示}</div> : null}
    </div>
  );
}

// 启动器只会调这个：给它一个容器节点和服务端塞过来的数据
export function 挂载(节点, 数据) {
  const 根 = createRoot(节点);
  根.render(<站点小票 初始={数据 || {}} />);
  return 根;
}
