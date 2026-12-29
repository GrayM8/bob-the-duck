// Builds the page into _out: plain files that any web server can serve, or that open from a folder.
// node build.mjs [folder with robot.json and robot.glb]

import { build } from "esbuild";
import { access, copyFile, mkdir, readFile, rm, writeFile } from "node:fs/promises";
import { promisify } from "node:util";
import { gzip } from "node:zlib";

const here = new URL("./", import.meta.url);
const out = new URL("_out/", here);
const data = process.argv[2] ? new URL(`file:///${process.argv[2].replace(/\\/g, "/").replace(/^\/|\/$/g, "")}/`) : new URL("../model/_out/", here);

await rm(out, { recursive: true, force: true });
await mkdir(out, { recursive: true });
await build({
  absWorkingDir: decodeURIComponent(here.pathname.replace(/^\/(\w:)/, "$1")),
  entryPoints: [{ in: "src/app.ts", out: "app" }, { in: "src/style.css", out: "app" }],
  bundle: true, minify: true, format: "iife", target: "es2022",
  loader: { ".woff2": "file" }, assetNames: "[name]",
  outdir: "_out",
});
for (const name of ["index.html", "icon.svg"]) await copyFile(new URL(`src/${name}`, here), new URL(name, out));

const names = ["robot.json", "robot.glb"];
try {
  await Promise.all(names.map((name) => access(new URL(name, data))));
} catch {
  console.error(`No robot.json and robot.glb in ${data.pathname}. Run hardware/model/export.py first, or name their folder: node build.mjs <folder>`);
  process.exit(1);
}
const packed = [];
for (const name of names) {
  const bytes = await readFile(new URL(name, data));
  await writeFile(new URL(name, out), bytes);
  packed.push((await promisify(gzip)(bytes, { level: 9 })).toString("base64"));
}
// A page opened from a folder can't fetch files, so this holds the same two again.
await writeFile(new URL("robot.js", out), `window.robotFiles = { json: "${packed[0]}", glb: "${packed[1]}" };\n`);
