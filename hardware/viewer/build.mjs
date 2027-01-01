// Builds the page into _out: plain files that any web server can serve, or that open from a folder.
// node build.mjs                      asks the 3D model for everything first (hardware/model/export.py)
// node build.mjs <folder> [<to>]      with the files that are in a folder already, and writes the page to another one

import { build } from "esbuild";
import { execFileSync } from "node:child_process";
import { access, copyFile, mkdir, readFile, rm, writeFile } from "node:fs/promises";
import { resolve, sep } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { promisify } from "node:util";
import { gzip } from "node:zlib";

const here = new URL("./", import.meta.url);
const folder = (given, usual) => given ? pathToFileURL(resolve(given) + sep) : new URL(usual, here);
const data = folder(process.argv[2], "../model/_out/");
const out = folder(process.argv[3], "_out/");

if (!process.argv[2]) execFileSync("uv", ["run", "--locked", "export.py"], { cwd: fileURLToPath(new URL("../model/", here)), stdio: "inherit" });
await rm(out, { recursive: true, force: true });
await mkdir(out, { recursive: true });
await build({
  absWorkingDir: fileURLToPath(here),
  entryPoints: ["src/page.ts", "src/app.ts", "src/style.css"],
  bundle: true, minify: true, format: "iife", target: "es2022",
  loader: { ".woff2": "file" }, assetNames: "[name]",
  outdir: fileURLToPath(out),
});
for (const name of ["index.html", "icon.svg"]) await copyFile(new URL(`src/${name}`, here), new URL(name, out));
const licenses = ["three", "three-mesh-bvh", "@fontsource/b612"].map(async (name) => `${name}\n\n${await readFile(new URL(`node_modules/${name}/LICENSE`, here), "utf8")}`);
await writeFile(new URL("licenses.txt", out), (await Promise.all(licenses)).join("\n\n"));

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
// How loaded every spot of the frame is. Only fetched when somebody opens the Stress tool, and always as a script.
const stress = await readFile(new URL("stress.json", data), "utf8").catch(() => null);
if (stress) await writeFile(new URL("stress.js", out), `window.stressFile = ${stress};\n`);
else console.warn("There is no stress.json, so the Stress tool will be empty. export.py writes it.");
// The list, the steps and the wiring. They are there at once, before anything in 3D.
const sheet = await readFile(new URL("sheet.json", data), "utf8").catch(() => null);
if (sheet) await writeFile(new URL("sheet.js", out), `window.sheet = ${sheet};\n`);
else console.warn("There is no sheet.json, so there will only be the 3D tab. export.py writes it.");
await copyFile(new URL("wiring.webp", data), new URL("wiring.webp", out)).catch(() => console.warn("There is no wiring.webp, the picture of the wiring."));
// A page opened from a folder can't fetch files, so this holds the same two again.
await writeFile(new URL("robot.js", out), `window.robotFiles = { json: "${packed[0]}", glb: "${packed[1]}" };\n`);
