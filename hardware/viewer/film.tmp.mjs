// Films the page frame by frame: node film.tmp.mjs <outdir> <width> <height> <theme>
import { chromium } from "playwright-core";
import { serve } from "./serve.mjs";
import { mkdirSync } from "node:fs";
const [out, w, h, theme] = process.argv.slice(2);
mkdirSync(out, { recursive: true });
const server = await serve(0);
const browser = await chromium.launch({ channel: "chrome", args: ["--use-angle=d3d11", "--enable-gpu"] });
const page = await (await browser.newContext({ viewport: { width: +w, height: +h }, colorScheme: theme })).newPage();
await page.goto(`http://localhost:${server.address().port}/`);
await page.waitForFunction(() => window.bob?.stage.done);
await page.evaluate(() => {
  const s = bob.stage; s.samples = 40;
  bob.calmFilm = true; bob.robot.calm = true; bob.view.calm = true; // no gliding of its own: every frame is set here
});
let n = 0;
const ease = (t) => t * t * (3 - 2 * t);
const shot = async () => {
  await page.waitForFunction(() => bob.stage.done);
  await page.screenshot({ path: `${out}/${String(n++).padStart(4, "0")}.jpg`, type: "jpeg", quality: 95 });
};
const film = async (seconds, each) => {
  const frames = Math.round(seconds * 30);
  for (let k = 1; k <= frames; k++) { await page.evaluate(each[0], [ease(k / frames), k / frames, each[1]]); await shot(); }
};
const hold = async (seconds) => { for (let k = 0; k < seconds * 30; k++) await page.screenshot({ path: `${out}/${String(n++).padStart(4, "0")}.jpg`, type: "jpeg", quality: 95 }); };
const slide = ([t, , [from, to, a0, a1]]) => {
  const input = document.querySelector("#tray input[type=range]");
  input.value = from + (to - from) * t; input.oninput();
  bob.view.goal.around = a0 + (a1 - a0) * t; bob.view.frame(bob.robot.bounds); bob.wake();
};
await hold(1);
await film(2, [([t]) => { bob.view.goal.around = 38 - 20 * t; bob.view.frame(bob.robot.bounds); bob.wake(); }]);
await page.getByRole("button", { name: "Take apart" }).click();
await shot(); await hold(0.6);
await film(9, [slide, [0, 1, 18, 52]]);
await hold(1);
await film(3, [([t]) => { bob.view.goal.around = 52 + 50 * t; bob.view.goal.up = 14 + 8 * t; bob.view.frame(bob.robot.bounds); bob.wake(); }]);
await film(4, [slide, [1, 0, 102, 38]]);
await page.evaluate(() => { bob.view.goal.up = 14; bob.wake(); });
await page.getByRole("button", { name: "Head", exact: true }).click();
await page.evaluate(() => { window.g0 = null; });
await shot(); await hold(0.5);
await film(5, [([t]) => { const i = document.querySelector("#tray input[type=range]"); i.value = t; i.oninput(); bob.view.goal.around = 38 + 25 * t; bob.wake(); }]);
await page.evaluate(() => bob.pick("computer"));
await shot(); await hold(1.6);
await page.keyboard.press("Escape");
await page.getByRole("button", { name: "Put it all back" }).click();
await shot(); await hold(1);
console.log(n, "frames", n / 30, "s");
await browser.close(); server.close();
