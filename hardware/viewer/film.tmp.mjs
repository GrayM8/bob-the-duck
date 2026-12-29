// Films the page as a person uses it, one finished picture per frame of a slowed-down clock.
import { chromium } from "playwright-core"; import { serve } from "./serve.mjs"; import { mkdirSync } from "node:fs";
const [out, site, limit] = process.argv.slice(2); mkdirSync(out, { recursive: true });
const server = await serve(0, site); const browser = await chromium.launch({ channel: "chrome", args: ["--use-angle=d3d11", "--enable-gpu"] });
const page = await (await browser.newContext({ viewport: { width: 1440, height: 900 }, colorScheme: "light" })).newPage(); page.on("pageerror", (e) => console.log("ERR", e.message));
await page.addInitScript(() => {
  let queue = [], time = 0, id = 0; window.realFrame = window.requestAnimationFrame.bind(window);
  window.requestAnimationFrame = (run) => { queue.push(run); return ++id; };
  window.advance = (ms) => { time += ms; const now = queue; queue = []; for (const run of now) run(time); };
  addEventListener("pointermove", (e) => { const c = document.getElementById("cursor"); if (c) c.style.translate = `${e.clientX}px ${e.clientY}px`; }, true);
});
await page.goto(`http://127.0.0.1:${server.address().port}/`);
await page.waitForFunction(() => { window.advance?.(16); return window.bob; }, null, { polling: 30 });
await page.evaluate(() => {
  const c = document.createElement("div"); c.id = "cursor"; c.innerHTML = '<svg width="26" height="26" viewBox="0 0 24 24" style="width:26px;height:26px;stroke:#fff;stroke-width:1.3;fill:#17181a"><path d="M4 2l14 11.5-6.6.8L15 21l-3 1.4-3.4-6.8L4 20z"/></svg>'; c.style.cssText = "position:fixed;top:0;left:0;z-index:99;pointer-events:none;translate:900px 520px"; document.body.append(c);
  bob.stage.samples = 40; for (let k = 0; k < 60; k++) advance(33);
});
let n = 0;
const shot = async () => { if (limit && n % limit) { n++; await page.evaluate(() => advance(1000 / 30)); return; }
  await page.evaluate(() => { advance(1000 / 30); for (let k = 0; k < 60 && !bob.stage.done; k++) bob.stage.draw(false, 16); bob.tags.place(bob.stage.camera, bob.view.width, bob.view.height); });
  await page.screenshot({ path: `${out}/${String(n++).padStart(4, "0")}.jpg`, type: "jpeg", quality: 95 }); };
const wait = async (s) => { for (let k = 0; k < s * 30; k++) await shot(); };
const ease = (t) => t * t * (3 - 2 * t); let at = { x: 900, y: 520 };
const go = async (x, y, s, also) => { const from = { ...at }; const frames = Math.max(1, Math.round(s * 30)); for (let k = 1; k <= frames; k++) { const t = ease(k / frames); await page.mouse.move(from.x + (x - from.x) * t, from.y + (y - from.y) * t); if (also) await page.evaluate(also, 1 / frames); await shot(); } at = { x, y }; };
const middle = async (l) => { const b = await l.boundingBox(); return [b.x + b.width / 2, b.y + b.height / 2]; };
const click = async (l, s = 0.6) => { await go(...(await middle(l)), s); await page.mouse.down(); await page.mouse.up(); await shot(); };
const button = (name) => page.getByRole("button", { name, exact: true });
await wait(0.8);
await go(1050, 420, 0.4); await page.mouse.down(); await go(1090, 420, 1.4); await page.mouse.up();
await click(button("Take apart"), 0.7); await wait(0.4);
const slider = await page.getByRole("slider", { name: "How far apart" }).boundingBox(); const y = slider.y + slider.height / 2;
await go(slider.x + 10, y, 0.5); await page.mouse.down(); await go(slider.x + slider.width - 2, y, 9); await page.mouse.up(); await wait(0.6);
await go(1060, 300, 0.4); await page.mouse.down(); await go(960, 330, 1.6); await go(1080, 300, 1.8); await page.mouse.up();
await go(slider.x + slider.width - 10, y, 0.5); await page.mouse.down(); await go(slider.x + 2, y, 3); await page.mouse.up(); await wait(0.3);
await click(button("Head"), 0.6); await wait(0.9);
await go(slider.x + 10, y, 0.5); await page.mouse.down(); await go(slider.x + slider.width - 2, y, 4.5); await page.mouse.up(); await wait(0.4);
const spot = await page.evaluate(() => { for (let y = 120; y < 640; y += 6) for (let x = 310; x < 1100; x += 6) if ([[0, 0], [8, 0], [-8, 0], [0, 5]].every(([a, b]) => bob.at({ clientX: x + a, clientY: y + b })?.thing.id === "head_hood")) return [x, y]; });
await go(...spot, 0.5); await page.mouse.down(); await page.mouse.up(); await wait(0.5);
await page.mouse.down(); await go(spot[0] + 190, spot[1] - 10, 1.6); await page.mouse.up(); await wait(0.5);
await page.mouse.move(700, 790); await click(button("Put it all back"), 0.7); await page.keyboard.press("Escape"); await wait(1.8);
console.log(n, "frames,", (n / 30).toFixed(1), "s"); await browser.close(); server.close();
