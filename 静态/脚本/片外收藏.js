/* 片外收藏与放映室分开：只切换收藏视图和分类，不读写播放器清单。 */
(function () {
  "use strict";

  var 入口 = document.querySelector("[data-片外入口]");
  var 片外区 = document.getElementById("片外收藏区");
  var 放映区 = document.querySelector(".帐双栏");
  if (!入口 || !片外区 || !放映区) return;

  var 普通签们 = Array.prototype.slice.call(document.querySelectorAll(".帐索引 [data-片单]"));
  var 片外分类签们 = Array.prototype.slice.call(片外区.querySelectorAll("[data-片外分类]"));
  var 片外卡们 = Array.prototype.slice.call(片外区.querySelectorAll("[data-片外项]"));

  function 显示站内片单(当前签) {
    片外区.hidden = true;
    放映区.hidden = false;
    普通签们.forEach(function (签) { 签.classList.toggle("当前", 签 === 当前签); });
    入口.classList.remove("当前");
  }

  普通签们.forEach(function (签) {
    签.addEventListener("click", function () { 显示站内片单(签); });
  });

  入口.addEventListener("click", function () {
    普通签们.forEach(function (签) { 签.classList.remove("当前"); });
    入口.classList.add("当前");
    片外区.hidden = false;
    放映区.hidden = true;
  });

  片外分类签们.forEach(function (签) {
    签.addEventListener("click", function () {
      var 分类编号 = 签.dataset.片外分类;
      片外分类签们.forEach(function (另一签) {
        另一签.classList.toggle("当前", 另一签 === 签);
      });
      片外卡们.forEach(function (卡) {
        卡.hidden = !!分类编号 && 卡.dataset.片外分类值 !== 分类编号;
      });
    });
  });
})();
