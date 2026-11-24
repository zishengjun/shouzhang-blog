(() => {
  "use strict";

  const 提示 = document.getElementById("全站横屏提示");
  const 进入按钮 = document.getElementById("全站进入横屏");
  const 暂不按钮 = document.getElementById("全站暂不横屏");
  const 状态 = document.getElementById("全站横屏状态");
  if (!提示 || !进入按钮 || !暂不按钮 || !状态) return;

  // 只对触摸设备生效，桌面浏览器缩窄窗口不会被拦成横屏提示。
  const 是手机竖屏 = () => navigator.maxTouchPoints > 0 && matchMedia("(max-width: 760px) and (orientation: portrait)").matches;
  const 已经看过 = () => {
    try { return sessionStorage.getItem("全站横屏提示已看") === "1"; } catch (异常) { return false; }
  };
  const 关闭提示 = () => {
    提示.classList.remove("显示");
    try { sessionStorage.setItem("全站横屏提示已看", "1"); } catch (异常) {}
  };

  async function 进入横屏() {
    if (!是手机竖屏()) return;
    状态.textContent = "正在尝试进入横屏…";
    try {
      if (!document.fullscreenElement && document.documentElement.requestFullscreen) {
        await document.documentElement.requestFullscreen();
      }
      if (screen.orientation?.lock) await screen.orientation.lock("landscape");
      关闭提示();
    } catch (异常) {
      状态.textContent = "浏览器未授权自动旋转，请手动把手机横过来。";
    }
  }

  进入按钮.addEventListener("click", 进入横屏);
  暂不按钮.addEventListener("click", 关闭提示);
  if (是手机竖屏() && !已经看过()) 提示.classList.add("显示");
  addEventListener("orientationchange", () => {
    if (!是手机竖屏()) 提示.classList.remove("显示");
  });
})();
