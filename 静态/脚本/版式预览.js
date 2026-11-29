/* ============================================================
   版式预览：把一套版式的坐标画成一张小示意图。

   为什么单独一个文件：
     编辑器、照片墙上传条、照片墙每组的「一键铺开」——三处都要用。
     抄三遍，以后加一套版式就得记着改三处，一定会漏。

   画什么（用户问「能不能给个预览图呢」）：
     一张 5:3 的小纸（和跨页同比例），中间一道书脊线，
     照片位画成实心块、模板带来的便签胶带画成浅色块。
     不用读文字也能看出这套是「四格」还是「大图带三条」。
   ============================================================ */
(function () {
  "use strict";

  function 数(v) {
    v = Number(v);
    return isFinite(v) ? v : 0;
  }

  window.画版式预览 = function (式, 宽) {
    宽 = Math.max(56, Math.round(宽 || 132));
    var 高 = Math.round(宽 * 0.6);
    var 槽们 = (式 && 式.槽) || [];
    var 饰们 = (式 && 式.装饰) || [];
    var 边 = 1;

    var 件 = [];

    /* 一层方块：百分比坐标 -> 这块小图里的像素 */
    function 块(项, 填充) {
      var x = 数(项.x) / 100 * 宽;
      var y = 数(项.y) / 100 * 高;
      var w = Math.max(1.6, 数(项.宽) / 100 * 宽);
      var h = Math.max(1.6, 数(项.高) / 100 * 高);
      return '<rect x="' + x.toFixed(1) + '" y="' + y.toFixed(1) +
             '" width="' + w.toFixed(1) + '" height="' + h.toFixed(1) +
             '" rx=".8" fill="' + 填充 + '"/>';
    }

    /* 纸面 */
    件.push('<rect x="' + 边 + '" y="' + 边 + '" width="' + (宽 - 边 * 2) +
            '" height="' + (高 - 边 * 2) + '" rx="3" fill="#F7F3E8"/>');

    /* 装饰分两层：层级 < 10 的垫在照片下面（底纸那种），其余压在上面 */
    var 底下 = 饰们.filter(function (饰) { return 数(饰.层级) < 10; });
    var 上面 = 饰们.filter(function (饰) { return 数(饰.层级) >= 10; });
    底下.forEach(function (饰) { 件.push(块(饰, "#E6DCC6")); });

    /* 照片位 */
    槽们.forEach(function (槽) { 件.push(块(槽, "#B6A98F")); });

    /* 上面那层装饰：最多画 40 个，再多就糊成一团了 */
    上面.slice(0, 40).forEach(function (饰) { 件.push(块(饰, "#D8CBAD")); });

    /* 书脊 */
    var 缝 = (宽 * 0.48).toFixed(1);
    件.push('<line x1="' + 缝 + '" y1="' + 边 + '" x2="' + 缝 +
            '" y2="' + (高 - 边) + '" stroke="#BCA888" stroke-width="1"/>');

    return '<svg class="版式图" viewBox="0 0 ' + 宽 + ' ' + 高 +
           '" width="' + 宽 + '" height="' + 高 + '" aria-hidden="true">' +
           '<rect x="0" y="0" width="' + 宽 + '" height="' + 高 +
           '" rx="4" fill="#EDE4D2" stroke="rgba(120,104,78,.4)"/>' +
           件.join("") + '</svg>';
  };

  /* 给一个 <select> 配一个预览框：选哪个画哪个 */
  window.挂版式预览 = function (选择框, 容器, 版式们, 宽) {
    if (!选择框 || !容器 || !版式们) return;

    function 刷() {
      /* 空 value 是「先不摆，之后自己拖」那一项 —— 它不是一个版式，
         不能因为 Number("") === 0 就画成第一套（踩过，下拉明明写着「先不摆」却画了图）。 */
      var 值 = 选择框.value;
      var 式 = (值 === "" || 值 === null || 值 === undefined)
        ? null : 版式们[Number(值)];
      容器.innerHTML = 式 ? window.画版式预览(式, 宽) : "";
      if (式 && 式.名) 容器.title = 式.名 + (式.说明 ? "：" + 式.说明 : "");
    }

    选择框.addEventListener("change", 刷);
    刷();
  };
})();
