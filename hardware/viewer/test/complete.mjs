// Does the page tell everything that is in sheet.json? Opens the tabs beside the 3D one with the real list, on a phone and
// on a desktop, and looks for every row, step, shop, label, check, warning and link, where somebody can see it.
// node test/complete.mjs [folder with robot.json and sheet.json]
//
// It never loads the 3D part: the list has to be there without it, in a shop with bad reception as well.

import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright-core";
import { serve } from "../serve.mjs";

const here = fileURLToPath(new URL("./", import.meta.url));
const data = resolve(process.argv[2] ?? join(here, "../../model/_out"));
const built = join(here, "_out/complete");
const sheet = JSON.parse(readFileSync(join(data, "sheet.json"), "utf8"));
const SCREENS = { phone: { width: 375, height: 812 }, desktop: { width: 1280, height: 900 } };
const TAB = { buy: "shopping", shops: "shopping", safety: "build", checks: "build", steps: "build", care: "build", open: "build", picture: "wiring", labels: "wiring" };

// ---------------------------------------------------------------- what the page has to say
// One entry for each thing that belongs together: where it is, its texts, the values that stand for themselves, and its links.
// `values` have to be a piece of text of their own, for "14" is easy to find in some other number.

const dollars = (sum) => sum.toLocaleString("en-US", { style: "currency", currency: "USD" });
const about = (sum) => `$${Math.round(sum).toLocaleString("en-US")}`;
const day = (date) => new Date(`${date}T12:00:00`).toLocaleDateString("en-US", { month: "short", day: "numeric" });
const LINK = /\[([^\]]+)\]\(([^)]+)\)/g;
const plain = (text) => text.replace(LINK, "$1").replace(/\*\*(.+?)\*\*/g, "$1");
const linksOf = (text) => [...text.matchAll(LINK)].map(([, , url]) => url);
/** Texts that may hold links. */
const rich = (...texts) => ({ texts: texts.filter(Boolean).map(plain), links: texts.flatMap(linksOf) });

const FROM = { page: "read", search: "from a web search", ours: "our note of", guess: "guess", list: "Its own list" };
function row(one) {
  const texts = [one.name, plain(one.why), plain(one.note), one.flag, one.optional && "optional", one.buy && `buy ${one.buy}`, one.each && `${dollars(one.each)} each`, one.code, FROM[one.how], one.read && one.how !== "list" && day(one.read), one.how !== "list" && one.shop];
  if (one.also) texts.push(one.also.shop, dollars(one.also.price));
  return { at: `buy-${one.id}`, tab: "shopping", name: one.name, texts: texts.filter(Boolean), values: [one.many, one.cost ? dollars(one.cost) : one.flag === "No price yet" && "no price yet"].filter(Boolean), links: [one.link, one.also?.link, ...linksOf(one.why), ...linksOf(one.note)].filter(Boolean) };
}
const step = (one, k) => ({
  at: `step-${one.id}`, tab: "build", name: one.title, values: [String(k + 1)], links: [...linksOf(one.start), ...linksOf(one.more)],
  texts: [one.title, plain(one.start), plain(one.more), one.tool && `Tool: ${one.tool}`, one.alone, one.versions, one.parts.join(", ")].filter(Boolean),
});
const shop = (one) => ({
  in: "shops", name: one.name, links: [], texts: [one.name, one.notes.join(" "), one.guess && "guess"].filter(Boolean),
  values: [one.spent ? dollars(one.spent) : one.unknown ? "no price yet" : "see board", one.words],
});
const all = [
  ...sheet.rows.map(row),
  ...sheet.steps.list.map(step),
  ...sheet.shops.map(shop),
  ...sheet.safety.map((one) => ({ in: "safety", name: one.title, values: [], texts: [one.title, plain(one.text)], links: linksOf(one.text) })),
  ...sheet.checks.list.map((one, k) => ({ in: "checks", name: one.name, values: [String(k + 1)], texts: [one.name, plain(one.how), plain(one.goal)], links: [one.link, ...linksOf(one.how), ...linksOf(one.goal)] })),
  ...sheet.labels.list.map((one) => ({ in: "labels", name: one.cable, values: [String(one.number), ...one.ends], texts: [one.cable, `${one.cut ?? one.own} mm`], links: [] })),
  ...sheet.care.list.map((one) => ({ in: "care", name: one.name, values: [], texts: [one.name, one.when, plain(one.how)], links: linksOf(one.how) })),
  ...sheet.questions.map((one) => ({ in: "open", name: one.ask, values: [], texts: [one.ask, one.why], links: [] })),
  ...[["buy", sheet.prices], ["shops", sheet.shops_note], ["checks", sheet.checks.note], ["picture", sheet.wiring.note], ["labels", sheet.labels.note], ["labels", sheet.labels.missing], ["steps", sheet.steps.note], ["care", sheet.care.note]]
    .filter(([, text]) => text).map(([place, text]) => ({ in: place, name: `the note of ${place}`, values: [], ...rich(text) })),
  { in: "picture", name: "the full-size wiring picture", values: [], texts: [], links: [sheet.wiring.full] },
  { in: "shopping", name: "the top", values: [sheet.state], ...rich(...sheet.notes) },
  ...[["robot"], ["tools"], ["ships", `${sheet.sums.shops} shops`, sheet.sums_notes.ships], ["all", sheet.sums_notes.all]]
    .map(([name, ...texts]) => ({ in: "shopping", name: `the sum ${name}`, values: [about(sheet.sums[name])], texts, links: [] })),
];

// ---------------------------------------------------------------- looking for it, inside the page

/** What of each entry can't be seen together in one place. */
function missing(entries) {
  const tidy = (text) => text.replace(/\s+/g, " ").trim().toLowerCase(); // some headings are written in capitals
  const seen = (element) => element.checkVisibility({ opacityProperty: true, visibilityProperty: true }) && element.getClientRects().length > 0;
  function facts(element) {
    const words = [], pieces = new Set(), walker = document.createTreeWalker(element, NodeFilter.SHOW_TEXT);
    for (let node = walker.nextNode(); node; node = walker.nextNode()) {
      if (!node.data.trim() || !seen(node.parentElement)) continue;
      words.push(node.data);
      pieces.add(tidy(node.data));
      pieces.add(tidy(node.parentElement.textContent)); // "$8" and ".40" may be two pieces
    }
    const links = new Set([...element.querySelectorAll("a[href]")].filter(seen).map((link) => link.getAttribute("href")));
    // Once as it stands there, and once without any gaps, because a word may be split up by a link or bold letters
    return { text: tidy(words.join(" ")), tight: words.join("").replace(/\s+/g, "").toLowerCase(), pieces, links };
  }
  const lacks = (have, { texts, values, links }) => [
    ...texts.filter((text) => !have.text.includes(tidy(text)) && !have.tight.includes(text.replace(/\s+/g, "").toLowerCase())),
    ...values.filter((value) => !have.pieces.has(tidy(value))).map((value) => `${value}, by itself`),
    ...links.filter((link) => !have.links.has(link)),
  ];
  const known = new Map(); // every element is read once
  const read = (element) => known.get(element) ?? known.set(element, facts(element)).get(element);

  const found = [];
  for (const entry of entries) {
    const place = document.getElementById(entry.at ?? entry.in);
    if (!place) {
      found.push(`${entry.name}: there is no #${entry.at ?? entry.in}`);
      continue;
    }
    let best = lacks(read(place), entry);
    if (!best.length && entry.in && entry.in !== "shopping") {
      // All of it has to stand together: one row of a table, one item or one card. A panel as a whole proves nothing
      let close = place;
      for (let next = place; next; ) {
        close = next;
        next = [...close.children].find((child) => !lacks(read(child), entry).length);
      }
      const alone = entry.texts.length + entry.values.length < 2;
      if (!alone && ["TBODY", "TABLE", "UL", "OL", "SECTION", "MAIN"].includes(close.tagName)) best = ["all of this in one place"];
    }
    if (best.length) found.push(`${entry.name}: ${best.join(" | ")}`);
  }
  return found;
}

// ---------------------------------------------------------------- the browser

execFileSync(process.execPath, [join(here, "../build.mjs"), data, built], { stdio: "inherit" });
const server = await serve(0, built), address = `http://127.0.0.1:${server.address().port}/`;
const browser = await chromium.launch({ ...(process.env.CHROME ? { executablePath: process.env.CHROME } : { channel: "chrome" }), args: ["--disable-gpu"] });
const problems = [];

async function visit(screen, hash, prepare = async () => {}) {
  const context = await browser.newContext({ viewport: SCREENS[screen], reducedMotion: "reduce", permissions: ["clipboard-read", "clipboard-write"] });
  await prepare(context);
  const page = await context.newPage();
  page.setDefaultTimeout(15000);
  page.on("pageerror", (error) => problems.push(error.message));
  page.on("console", (message) => message.type() === "error" && problems.push(message.text()));
  page.on("request", (request) => {
    const url = request.url();
    if (!url.startsWith(address) && !/^(data|blob):/.test(url)) problems.push(`asked for ${url}`);
  });
  await page.route(/\/(app|robot|stress)\.js|\.glb|robot\.json/, (route) => {
    problems.push(`the tabs don't need ${route.request().url().slice(address.length)}`);
    return route.abort();
  });
  await page.goto(address + hash);
  return page;
}
const go = (page, hash) => page.evaluate((to) => { location.hash = to; }, hash);
const tab = (page) => page.evaluate(() => document.documentElement.dataset.tab);
const unfold = (page) => page.evaluate(() => document.querySelectorAll(".sheet details").forEach((one) => { one.open = true; }));
/** The rows that can be seen. */
const visible = (page) => page.evaluate((ids) => ids.filter((id) => document.getElementById(`buy-${id}`)?.checkVisibility()), sheet.rows.map((one) => one.id));

async function check(name, run) {
  const start = Date.now();
  try {
    await run();
    assert.deepEqual(problems.splice(0), [], "the page had problems");
    console.log(`ok    ${name} (${Date.now() - start} ms)`);
  } catch (error) {
    problems.length = 0;
    console.log(`WRONG ${name}\n${error.message}`);
    process.exitCode = 1;
  }
}

// ---------------------------------------------------------------- the checks

for (const screen of Object.keys(SCREENS)) {
  await check(`${screen}: everything of sheet.json is there (${all.length} things)`, async () => {
    const lost = [];
    for (const name of ["shopping", "build", "wiring"]) {
      const page = await visit(screen, `#${name}`);
      assert.equal(await tab(page), name);
      await unfold(page);
      lost.push(...(await page.evaluate(missing, all.filter((one) => (one.tab ?? TAB[one.in] ?? one.in) === name))));
      await page.screenshot({ path: join(here, `_out/complete-${name}-${screen}.png`), fullPage: true });
      const wide = await page.evaluate(() => {
        const edge = document.documentElement.clientWidth, inside = (e) => e && (/(auto|scroll)/.test(getComputedStyle(e).overflowX) || inside(e.parentElement));
        return [...document.querySelectorAll(".sheet *")].filter((e) => e.checkVisibility() && e.getBoundingClientRect().right > edge + 1 && !inside(e.parentElement)).slice(0, 5).map((e) => `${e.tagName} ${e.textContent.slice(0, 40)}`);
      });
      lost.push(...wide.map((one) => `sticks out on the right in ${name}: ${one}`));
      await page.context().close();
    }
    assert.deepEqual(lost, []);
  });
}

await check("the picture of the wiring is there, with words for those who can't see it", async () => {
  const page = await visit("desktop", "#wiring");
  const image = await page.waitForFunction(() => {
    const one = document.querySelector("#picture img");
    return one?.complete && one.naturalWidth ? { wide: one.naturalWidth, high: one.naturalHeight, alt: one.alt } : null;
  });
  const { width: wide, height: high, alt } = sheet.wiring;
  assert.deepEqual(await image.jsonValue(), { wide, high, alt });
  await page.context().close();
});

const needed = sheet.rows.filter((one) => !one.optional);
const shopOf = (one) => one.shop || (one.shops.length ? "Several shops" : "No shop yet");
const cents = (rows) => rows.reduce((sum, one) => sum + Math.round(one.cost * 100), 0);
/** What is optional only counts where nothing else is. */
const cost = (rows) => (cents(rows.filter((one) => !one.optional)) || cents(rows)) / 100;
/** The headings of the list with their sums and rows, as they can be seen. */
const groups = (page) => page.evaluate(() => [...document.querySelectorAll("#buy h3")].filter((one) => one.checkVisibility()).map((one) => [
  one.textContent, [...one.parentElement.querySelectorAll("[id^=buy-]")].filter((row) => row.checkVisibility()).map((row) => row.id.slice(4)),
]));
const still = (rows) => `${rows.length} of ${needed.length} still to buy, ${dollars(cents(rows) / 100)} without shipping`;

await check("the list is in order, by purpose and by shop, and adds up", async () => {
  const page = await visit("desktop", "#shopping");
  const purpose = sheet.groups.map(({ name, cost: sum }) => {
    const rows = sheet.rows.filter((one) => one.group === name);
    assert.equal(sum, cost(rows), `the sum of ${name} in sheet.json`);
    return [name + (sum ? dollars(sum) : ""), rows.map((one) => one.id)];
  });
  assert.deepEqual(await groups(page), purpose);
  await page.getByRole("button", { name: "By shop" }).click();
  const byShop = await groups(page), shops = new Map();
  for (const one of sheet.rows) shops.set(shopOf(one), [...(shops.get(shopOf(one)) ?? []), one]);
  assert.deepEqual(new Map(byShop), new Map([...shops].map(([name, rows]) => [name + (cost(rows) ? dollars(cost(rows)) : ""), rows.map((one) => one.id)])));
  const sums = byShop.map(([name]) => [...shops].find(([shop]) => name.startsWith(shop + "$") || name === shop)).map(([, rows]) => cost(rows));
  assert.deepEqual(sums, [...sums].sort((a, b) => b - a), "the dearest shop comes first");
  await page.getByRole("button", { name: "By purpose" }).click();
  assert.deepEqual(await groups(page), purpose);
  await page.context().close();
});

await check("the building steps are in order, each at its bench", async () => {
  const page = await visit("desktop", "#build");
  const seen = await page.evaluate(() => {
    const found = [];
    let bench = "";
    for (const one of document.querySelectorAll("#steps h3, #steps [id^=step-]")) one.tagName === "H3" ? (bench = one.textContent) : found.push([bench, one.id.slice(5)]);
    return found;
  });
  assert.deepEqual(seen, sheet.steps.list.map((one) => [one.bench, one.id]));
  await page.context().close();
});

await check("ticks stay, bought rows hide, and the rest can be copied", async () => {
  const page = await visit("phone", "#shopping");
  const [first, second] = needed, spare = sheet.rows.find((one) => one.optional), words = async () => (await page.locator("#buy .left").innerText()).replace(/\s+/g, " ").trim();
  const box = (one) => page.locator(`#buy-${one.id} input[type=checkbox]`);
  assert.equal(await words(), still(needed));
  await box(first).check();
  await box(second).check();
  await box(spare).check();
  const left = needed.filter((one) => one !== first && one !== second);
  assert.equal(await words(), still(left), "something optional doesn't count");
  await page.reload();
  assert.deepEqual([await box(first).isChecked(), await box(spare).isChecked(), await words()], [true, true, still(left)], "after a reload");
  assert.deepEqual(new Set(await page.evaluate(() => JSON.parse(localStorage.getItem("bob-shopping")))), new Set([first.id, second.id, spare.id]), "the old page's ticks fit");
  await page.getByRole("button", { name: "Hide bought" }).click();
  assert.deepEqual(await visible(page), sheet.rows.filter((one) => ![first, second, spare].includes(one)).map((one) => one.id));
  await page.getByRole("button", { name: "Hide bought" }).click();
  await page.getByRole("button", { name: "Copy what's left" }).click();
  await page.getByText(`Copied ${left.length} lines.`).waitFor();
  const copied = (await page.evaluate(() => navigator.clipboard.readText())).replace(/\r/g, "");
  assert.equal(copied, left.map((one) => [one.copy, shopOf(one), one.link].filter(Boolean).join(" | ")).join("\n"));
  for (const one of [first, second, spare]) await box(one).uncheck();
  assert.equal(await words(), still(needed));
  await page.context().close();
});

await check("a tick on the phone is there on the computer, if the host keeps it", async () => {
  const rows = new Map(), one = needed[0], other = needed[1], box = (page, row) => page.locator(`#buy-${row.id} input[type=checkbox]`);
  const host = async (context) => {
    await context.exposeFunction("keep", (path, bought) => void rows.set(path, bought));
    await context.exposeFunction("kept", () => [...rows]);
    await context.addInitScript(() => {
      const shelf = (path) => ({
        doc: (id) => ({ set: ({ bought }) => keep(`${path}/${id}`, bought) }),
        onSnapshot: (next) => {
          void kept().then((all) => next({ metadata: { fromCache: false }, docs: all.map(([id, bought]) => ({ id: id.split("/").pop(), data: () => ({ bought }), metadata: { hasPendingWrites: false } })) }));
          return () => {};
        },
      });
      window.claude = { use: async (name) => (name === "user" ? { id: async () => "u_1", can: async () => true } : { collection: shelf }) };
    });
  };
  const alone = await visit("phone", "#shopping");
  await alone.getByText("Ticks are kept in this browser.", { exact: true }).waitFor();
  await alone.context().close();
  const phone = await visit("phone", "#shopping", host);
  await phone.getByText("Ticks are kept for you, on all your devices.").waitFor();
  await box(phone, one).check();
  await box(phone, other).check();
  await box(phone, other).uncheck();
  const wanted = [[`data/users/u_1/lists/bought/${one.id}`, true], [`data/users/u_1/lists/bought/${other.id}`, false]];
  for (let k = 0; k < 50 && JSON.stringify([...rows]) !== JSON.stringify(wanted); k++) await phone.waitForTimeout(50);
  assert.deepEqual([...rows], wanted);
  await phone.context().close();
  const computer = await visit("desktop", "#shopping", host);
  await computer.getByText("Ticks are kept for you, on all your devices.").waitFor();
  assert.deepEqual([await box(computer, one).isChecked(), await box(computer, other).isChecked()], [true, false]);
  assert.equal((await computer.locator("#buy .left").innerText()).replace(/\s+/g, " ").trim(), still(needed.slice(1)));
  await computer.context().close();
});

await check("somebody who only visits can tick as well, without an error, and the page doesn't promise more", async () => {
  const one = needed[0], tick = (page) => page.locator(`#buy-${one.id} input[type=checkbox]`);
  const visitors = {
    "isn't signed in": { id: null, can: null },
    "may not write": { id: "u_2", can: false },
    "gets no answer about it, and then a no": { id: "u_2", can: null },
    "has a host without a memory": { nothing: true },
    "has a host that breaks": { breaks: true },
  };
  for (const [who, kind] of Object.entries(visitors)) {
    const before = problems.length;
    const page = await visit("phone", "#shopping", (context) => context.addInitScript((kind) => {
      const shelf = {
        doc: () => ({ set: async () => { throw Object.assign(new Error("no"), { code: "permission_denied" }); } }),
        onSnapshot: (next) => {
          setTimeout(() => next({ metadata: { fromCache: false }, docs: [] }));
          return () => {};
        },
      };
      const user = { id: async () => kind.id, can: async () => kind.can };
      window.claude = { use: async (name) => {
        if (kind.breaks) throw new Error("broken");
        return kind.nothing ? null : name === "user" ? user : { collection: () => shelf };
      } };
    }, kind));
    await tick(page).check();
    await page.waitForTimeout(300);
    assert.ok(await page.getByText("Ticks are kept in this browser.", { exact: true }).isVisible(), who);
    await page.reload();
    assert.ok(await tick(page).isChecked(), `${who}: the tick is still there after a reload`);
    await page.waitForTimeout(200);
    assert.deepEqual(problems.slice(before), [], who);
    await page.context().close();
  }
});

await check("on paper every step is unfolded, and afterward it's as before", async () => {
  const page = await visit("phone", "#build"); // where there's less room the steps are folded
  await page.locator(".sheet summary").first().click();
  await page.emulateMedia({ media: "print" });
  await page.evaluate(() => dispatchEvent(new Event("beforeprint")));
  assert.deepEqual(await page.evaluate(missing, all.filter((one) => one.at?.startsWith("step-"))), []);
  await page.evaluate(() => dispatchEvent(new Event("afterprint")));
  assert.equal(await page.locator(".sheet details[open]").count(), 1);
  await page.context().close();
  const list = await visit("desktop", "#shopping");
  await list.emulateMedia({ media: "print" });
  assert.deepEqual(await list.evaluate(missing, all.filter((one) => one.at?.startsWith("buy-"))), []);
  await list.context().close();
});

await check("links into the page lead somewhere, the old sheet's too", async () => {
  const page = await visit("phone", "#shopping");
  const at = (hash) => page.evaluate((id) => {
    const place = document.getElementById(id);
    return [document.documentElement.dataset.tab, !!place?.checkVisibility() && place.getBoundingClientRect().top < innerHeight && place.getBoundingClientRect().bottom > 0];
  }, hash.slice(1));
  const places = { "#buy": "shopping", "#shops": "shopping", "#safety": "build", "#checks": "build", "#build": "build", "#care": "build", "#open": "build", "#wiring": "wiring", "#labels": "wiring" };
  for (const [hash, name] of [...Object.entries(places), [`#buy-${sheet.rows.at(-1).id}`, "shopping"], [`#step-${sheet.steps.list.at(-1).id}`, "build"]]) {
    for (const next of [name === "shopping" ? "#build" : "#shopping", hash]) { // always from another tab
      await go(page, next);
      await page.waitForFunction((want) => location.hash === want && document.documentElement.dataset.tab, next);
    }
    assert.deepEqual(await at(hash), [name, true], hash);
  }
  // Show in 3D: each link names a row, a step, a part or a wire that exists
  const robot = JSON.parse(readFileSync(join(data, "robot.json"), "utf8"));
  const pieces = new Set([...robot.parts, ...robot.wires].map((one) => one.id.replace(/_/g, "-")));
  const rows = new Set(sheet.rows.map((one) => one.id)), steps = new Set(sheet.steps.list.map((one) => one.id));
  const lost = [];
  for (const href of await page.evaluate(() => [...new Set([...document.querySelectorAll(".sheet a[href^='#']")].map((one) => one.getAttribute("href").slice(1)))])) {
    const [, kind, id] = /^(show-buy|show-step|part)-(.+)$/.exec(href) ?? [];
    const there = kind ? { "show-buy": rows, "show-step": steps, part: pieces }[kind].has(id) : await page.evaluate((one) => ["3d", "shopping", "build", "wiring"].includes(one) || !!document.getElementById(one), href);
    if (!there) lost.push(href);
  }
  assert.deepEqual(lost, []);
  const shown = await page.evaluate(() => [...document.querySelectorAll(".sheet a[href^='#show-buy-']")].map((one) => one.getAttribute("href").slice(10)));
  assert.deepEqual(new Set(shown), new Set(sheet.rows.filter((one) => one.parts.length + one.wires.length + one.with.length).map((one) => one.id)), "rows that can be shown in 3D");
  await page.context().close();
});

await browser.close();
server.close();
