// Builds the page with a robot, serves it and opens it in Chrome.

import { execFileSync } from "node:child_process";
import { rmSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright-core";
import { serve } from "../serve.mjs";

const here = fileURLToPath(new URL("./", import.meta.url));
export const out = join(here, "_out");
export const slow = !!process.env.CI; // no graphics card there

export async function start(robot, folder) {
  rmSync(folder, { recursive: true, force: true });
  execFileSync(process.execPath, [join(here, "../build.mjs"), robot, folder], { stdio: "inherit" });
  const server = await serve(0, folder);
  const address = `http://127.0.0.1:${server.address().port}/`;
  const browser = await chromium.launch({
    ...(process.env.CHROME ? { executablePath: process.env.CHROME } : { channel: "chrome" }),
    args: slow ? ["--use-angle=swiftshader", "--enable-unsafe-swiftshader"] : ["--enable-gpu", ...(process.platform === "win32" ? ["--use-angle=d3d11"] : [])],
  });
  const problems = [];
  /** where: a place on the page such as "#build", or another address. Only the 3D tab waits for the robot. */
  async function open(options, where = "#3d") {
    // Without a graphics card every picture takes long, so nothing glides there
    const context = await browser.newContext(slow ? { reducedMotion: "reduce", ...options, deviceScaleFactor: 1 } : options);
    const page = await context.newPage();
    page.setDefaultTimeout(slow ? 60000 : 10000);
    page.on("pageerror", (error) => problems.push(error.message));
    page.on("console", (message) => {
      if (message.type() === "error" || (/WebGL|THREE/.test(message.text()) && !/GPU stall/.test(message.text()))) problems.push(message.text());
    });
    page.on("request", (request) => {
      if (!/^(http:\/\/127\.0\.0\.1|file:|data:|blob:)/.test(request.url())) problems.push(`asked for ${request.url()}`);
    });
    await page.goto(where.startsWith("#") ? address + where : where);
    if (/^#(shopping|build|wiring|buy|step|labels)/.test(where)) return page;
    await page.waitForFunction(() => window.bob);
    if (slow) await page.evaluate(() => (bob.stage.samples = 6));
    await still(page);
    return page;
  }

  return { open, problems, close: async () => {
    await browser.close();
    server.close();
  } };
}

/** Waits until nothing moves any more. */
export const still = (page) => page.waitForFunction(() => !bob.busy && !bob.stale);
/** Waits for the finished picture and saves it. */
export async function picture(page, name) {
  await page.waitForFunction(() => bob.stage.done, null, { timeout: 120000 });
  await page.screenshot({ path: join(out, `${name}.png`) });
}
export async function check(name, run) {
  const start = Date.now();
  try {
    await run();
    console.log(`ok    ${name} (${Date.now() - start} ms)`);
  } catch (error) {
    console.log(`WRONG ${name}\n${error.stack}`);
    process.exitCode = 1;
  }
}
