/* 「网站设置」页专用：首页封面聚焦点 + 前台侧栏编排。
 *
 * 为什么单独一个文件、不塞进 后台.js：
 *   后台.js 每一页都加载，而这两段只有设置页用得上。
 *   设置页在手机上也要能用（拖圈、点上下移），
 *   所以指针事件一律 pointerdown/move/up，鼠标和手指走同一条路。
 */
(function () {
  "use strict";

  // ---------------------------------------------------------------- 首页封面聚焦点
  // 两张预览图各有一个可拖的小圆点。圆点在图上的位置 = background-position 的百分比。
  // 左 0% = 取图片最左边对准屏幕中心，100% = 取最右边；上下同理。
  function 初始化焦点(框id, 读横id, 读纵id, 值横id, 值纵id) {
    var 框 = document.getElementById(框id);
    if (!框) return;

    var 圈 = 框.querySelector(".焦点圈");
    var 十字 = 框.querySelector(".焦点十字");
    var 读横 = document.getElementById(读横id);
    var 读纵 = document.getElementById(读纵id);
    var 值横 = document.getElementById(值横id);
    var 值纵 = document.getElementById(值纵id);
    if (!圈 || !值横 || !值纵) return;

    var 横 = 夹(parseFloat(值横.value));
    var 纵 = 夹(parseFloat(值纵.value));

    function 夹(数) {
      if (isNaN(数)) return 50;
      return Math.max(0, Math.min(100, Math.round(数)));
    }

    function 画() {
      // 用百分比定位，预览框怎么缩放都不用重算
      圈.style.left = 横 + "%";
      圈.style.top = 纵 + "%";
      if (十字) {
        // 十字线是用背景渐变画的，靠这两个自定义属性定位
        十字.style.setProperty("--x", 横 + "%");
        十字.style.setProperty("--y", 纵 + "%");
      }
      if (读横) 读横.textContent = 横;
      if (读纵) 读纵.textContent = 纵;
      值横.value = 横;
      值纵.value = 纵;
      // 让读屏和键盘用户也能听到变化
      圈.setAttribute("aria-valuenow", 横);
      圈.setAttribute("aria-valuetext", "左右 " + 横 + "%，上下 " + 纵 + "%");
    }

    function 按点(事) {
      var 边界 = 框.getBoundingClientRect();
      if (边界.width <= 0 || 边界.height <= 0) return;
      横 = 夹(((事.clientX - 边界.left) / 边界.width) * 100);
      纵 = 夹(((事.clientY - 边界.top) / 边界.height) * 100);
      画();
    }

    var 拖着 = false;

    框.addEventListener("pointerdown", function (事) {
      拖着 = true;
      // 记下指针身份，多点触控时不会被第二根手指顶掉
      try { 框.setPointerCapture(事.pointerId); } catch (e) { /* 老浏览器没有就算了 */ }
      按点(事);
      事.preventDefault();     // 手机上别让页面跟着滚
    });

    框.addEventListener("pointermove", function (事) {
      if (!拖着) return;
      按点(事);
      事.preventDefault();
    });

    function 停(事) {
      if (!拖着) return;
      拖着 = false;
      try { 框.releasePointerCapture(事.pointerId); } catch (e) { /* 同上 */ }
    }

    框.addEventListener("pointerup", 停);
    框.addEventListener("pointercancel", 停);

    // ---- 键盘：圆点做成可聚焦元素，方向键微调
    圈.setAttribute("tabindex", "0");
    圈.setAttribute("role", "slider");
    圈.setAttribute("aria-label", "封面聚焦点");
    圈.setAttribute("aria-valuemin", "0");
    圈.setAttribute("aria-valuemax", "100");
    圈.addEventListener("keydown", function (事) {
      var 步 = 事.shiftKey ? 5 : 1;
      if (事.key === "ArrowLeft") 横 = 夹(横 - 步);
      else if (事.key === "ArrowRight") 横 = 夹(横 + 步);
      else if (事.key === "ArrowUp") 纵 = 夹(纵 - 步);
      else if (事.key === "ArrowDown") 纵 = 夹(纵 + 步);
      else return;
      画();
      事.preventDefault();     // 别让方向键同时滚动页面
    });

    // 双击试点回到中间，比去找「恢复默认」快
    框.addEventListener("dblclick", function () {
      横 = 50; 纵 = 50; 画();
    });

    // 「恢复默认」按钮：回到这套参数出厂时的值
    //   横屏 50% / 26%、竖屏 47% / 50% —— 和 配置.py 的初始值一致。
    // 为什么按横竖分开存两套默认：两个框的裁切方向不同，最优位置本来就不一样，
    // 共用一个默认值会让其中一个明显偏。
    var 复位 = 框.parentNode.querySelector(".焦点复位");
    if (复位) {
      复位.addEventListener("click", function () {
        var 是横 = 框.classList.contains("焦点预览-横");
        if (是横) { 横 = 50; 纵 = 26; }
        else { 横 = 47; 纵 = 50; }
        画();
      });
    }

    画();
  }

  初始化焦点("预览横", "读横横", "读横纵", "值横横", "值横纵");
  初始化焦点("预览竖", "读竖横", "读竖纵", "值竖横", "值竖纵");

  // ---------------------------------------------------------------- 前台侧栏编排
  // 只改 DOM 顺序 + 名字。提交时靠 name="侧栏键" 的隐藏域按 DOM 顺序排，
  // 后端照这个顺序写 配置.py，不需要前端算索引。
  (function () {
    var 箱 = document.getElementById("侧栏编排");
    if (!箱) return;

    function 排们() {
      return Array.prototype.slice.call(箱.querySelectorAll(".编排行"));
    }

    function 换位(行, 方向) {
      var 全 = 排们();
      var 位 = 全.indexOf(行);
      if (位 < 0) return;
      var 新位 = 位 + 方向;
      if (新位 < 0 || 新位 >= 全.length) return;   // 到顶/到底就不动
      if (方向 < 0) 箱.insertBefore(行, 全[新位]);
      else 箱.insertBefore(全[新位], 行);
      // 移动完把焦点留在同一个按钮上，方便连着按
      var 钮 = 行.querySelector('[data-动="' + (方向 < 0 ? "上" : "下") + '"]');
      if (钮) 钮.focus();
      更新首尾();
    }

    // 第一个不能再往上、最后一个不能再往下 —— 视觉上把按不动的按钮压下去
    function 更新首尾() {
      var 全 = 排们();
      全.forEach(function (行, 序) {
        var 上 = 行.querySelector('[data-动="上"]');
        var 下 = 行.querySelector('[data-动="下"]');
        if (上) 上.disabled = 序 === 0;
        if (下) 下.disabled = 序 === 全.length - 1;
      });
    }

    箱.addEventListener("click", function (事) {
      var 钮 = 事.target.closest(".编排钮");
      if (!钮 || 钮.disabled) return;
      var 行 = 钮.closest(".编排行");
      if (!行) return;
      换位(行, 钮.dataset.动 === "上" ? -1 : 1);
    });

    更新首尾();
  })();
})();
