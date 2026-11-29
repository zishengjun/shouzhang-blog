// 构建脚本：把 前端/应用/*/入口.jsx 打成一个一个的岛，产物直接进 静态/应用/。
//
// 为什么用 esbuild：装一个包就够，几十毫秒出结果，不需要再套一层框架。
// 为什么要 splitting：多个岛共用同一份 react 运行时，第二个岛只加它自己那几 KB。
//
// 产物约定：
//   静态/应用/启动.js        ← 扫描页面上的 [data-岛] 去动态 import 对应的岛
//   静态/应用/<岛名>.js      ← 每个岛一个入口
//   静态/应用/共享-*.js      ← react 运行时（自动拆出来的）
//
// 跑法（在 前端/ 目录）：
//   node 构建.mjs            构建一次
//   node 构建.mjs --watch    改了就自动重建（开发时用，线上不要开）
import * as esbuild from "esbuild";
import { readdirSync, existsSync } from "node:fs";
import { join, dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const 这里 = dirname(fileURLToPath(import.meta.url));
const 源目录 = join(这里, "应用");
const 产物目录 = resolve(这里, "..", "静态", "应用");
const 看门 = process.argv.includes("--watch");

// 入口列表：应用目录下每个子目录的 入口.jsx 都是一个岛；外加那个启动器
const 入口们 = { 启动: join(这里, "启动.js") };
for (const 名 of readdirSync(源目录, { withFileTypes: true })) {
  if (!名.isDirectory()) continue;
  const 入 = join(源目录, 名.name, "入口.jsx");
  if (existsSync(入)) 入口们[名.name] = 入;
}
console.log("要打的岛：", Object.keys(入口们).join("、"));

const 配置 = {
  entryPoints: 入口们,
  outdir: 产物目录,
  bundle: true,
  format: "esm",
  splitting: true,
  minify: true,             // 线上用的产物，压过再放
  sourcemap: false,         // 线上不放 map（要看源码就看 前端/ 里那份）
  target: ["chrome100", "firefox100", "safari15"],
  jsx: "automatic",         // 不用每处 import React
  loader: { ".jsx": "jsx" },
  logLevel: "info",
  define: { "process.env.NODE_ENV": '"production"' },  // 去掉 React 的开发期检查
};

if (看门) {
  const 上下文 = await esbuild.context(配置);
  await 上下文.watch();
  console.log("看着呢：改 前端/应用/ 下的文件会自动重建（线上不要开着它）");
} else {
  await esbuild.build(配置);
  console.log("构建完成 ->", 产物目录);
}
