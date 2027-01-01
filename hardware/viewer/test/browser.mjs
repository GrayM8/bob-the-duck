// Opens the page in Chrome with a small made-up robot and tries every tool as a person would:
// with the mouse, with a finger and with the keyboard. Saves pictures in test/_out.
// node test/browser.mjs            CHROME=<path> picks another browser

import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { readdirSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { check, out, picture, slow, start, still } from "./chrome.mjs";

const folder = join(out, "page");
execFileSync(process.execPath, [fileURLToPath(new URL("sample.ts", import.meta.url)), join(out, "robot")], { stdio: "inherit" });
const { open, problems, close } = await start(join(out, "robot"), folder);

/** A spot on the screen where a part or wire can be seen. */
async function spot(page, id) {
  await still(page);
  const found = await page.evaluate((id) => {
    for (const step of [16, 5]) {
      for (let y = 60; y < innerHeight - 60; y += step) {
        for (let x = 4; x < innerWidth; x += step) {
          if (document.elementFromPoint(x, y) !== bob.canvas || bob.at({ clientX: x, clientY: y })?.thing.id !== id) continue;
          // Well inside it, not on its edge
          if ([[3, 0], [-3, 0], [0, 3], [0, -3]].every(([a, b]) => bob.at({ clientX: x + a, clientY: y + b })?.thing.id === id)) return { x, y };
        }
      }
    }
  }, id);
  assert.ok(found, `${id} can't be seen`);
  return found;
}
const get = (page, what) => page.evaluate(what);
const text = (page, where) => page.locator(where).innerText();
const page = await open({ viewport: slow ? { width: 1100, height: 760 } : { width: 1360, height: 860 }, colorScheme: "light" });

await check("says that the data is made up", async () => {
  assert.match(await text(page, "#sample"), /Sample data/);
  await picture(page, "desktop");
});
await check("hover names a part, click shows its card, Esc closes it", async () => {
  const { x, y } = await spot(page, "chest");
  await page.mouse.move(x, y);
  await page.waitForFunction(() => document.getElementById("pointer").textContent === "Chest");
  await page.mouse.click(x, y);
  assert.match(await text(page, "#card"), /Chest[^]*3D-printed, PLA[^]*Held by[^]*2 × M3 x 8 screw/);
  await page.keyboard.press("Escape");
  assert.ok(await page.locator("#card").isHidden());
});
await check("the picked part can be dragged off, and undo brings it back", async () => {
  await page.waitForTimeout(400); // or it is a double click
  const { x, y } = await spot(page, "chest");
  await page.mouse.click(x, y);
  await page.mouse.move(x, y);
  await page.mouse.down();
  await page.mouse.move(x - 60, y + 40, { steps: 6 });
  await page.mouse.move(x - 140, y + 90, { steps: 6 });
  await page.mouse.up();
  await still(page);
  assert.ok(await get(page, () => bob.history.now.moved.chest));
  assert.equal((await get(page, () => bob.at({ clientX: 0, clientY: 0 }))) ?? null, null);
  await page.keyboard.press("Control+z");
  assert.equal(await get(page, () => Object.keys(bob.history.now.moved).length), 0);
});
await check("dragging next to it turns the robot, the wheel zooms", async () => {
  const before = await get(page, () => ({ ...bob.view.goal }));
  await page.mouse.move(420, 600);
  await page.mouse.down();
  await page.mouse.move(520, 620, { steps: 4 });
  await page.mouse.up();
  await page.mouse.wheel(0, -300);
  await page.waitForFunction((far) => bob.view.goal.far < far, before.far);
  assert.notEqual((await get(page, () => bob.view.goal)).around, before.around);
  await page.keyboard.press("r");
});
await check("hide, see through, only this, put back", async () => {
  await page.keyboard.press("Escape");
  const { x, y } = await spot(page, "hood");
  await page.mouse.click(x, y);
  await page.getByRole("button", { name: "Hide", exact: true }).click();
  await still(page);
  assert.equal(await get(page, () => bob.robot.things.get("hood").mesh.visible), false);
  const inside = await spot(page, "camera");
  await page.mouse.click(inside.x, inside.y);
  await page.keyboard.press("o");
  await still(page);
  assert.equal(await get(page, () => bob.robot.parts.filter((part) => part.mesh.visible).length), 1);
  await page.getByRole("button", { name: "Put it all back" }).click();
  await page.keyboard.press("g");
  await still(page);
  assert.equal(await get(page, () => bob.robot.things.get("camera").showing), "ghost");
  await page.keyboard.press("p");
  await still(page);
  assert.equal(await get(page, () => bob.robot.parts.every((part) => part.mesh.visible && part.showing === "solid")), true);
  await page.keyboard.press("Escape");
});
await check("layers and guesses", async () => {
  await page.getByRole("button", { name: "Shell: shown" }).click();
  await page.getByRole("button", { name: "Shell: see-through" }).click();
  await still(page);
  assert.equal(await get(page, () => bob.robot.things.get("chest").mesh.visible), false);
  await page.keyboard.press("p");
  assert.match(await text(page, "#guesses"), /3 shapes are guesses/);
  await page.locator("#guesses").click();
  await still(page);
  assert.deepEqual(await get(page, () => bob.robot.parts.filter((part) => part.showing === "solid").map((part) => part.id)), ["battery", "camera", "eye"]);
  await picture(page, "guesses");
  await page.locator("#guesses").click();
});
await check("search finds parts and wires", async () => {
  await page.keyboard.press("/");
  await page.keyboard.type("batt");
  assert.deepEqual(await page.locator("#list li:visible .name").allInnerTexts(), ["Battery", "Battery to computer"]);
  await page.locator("#list li:visible .name").first().click();
  assert.match(await text(page, "#card"), /Estimate|estimate/i);
  assert.match(await text(page, "#card"), /2 needed, \$50\.00 each[^]*Plugs into[^]*to Computer/);
  await page.keyboard.press("/");
  await page.keyboard.press("Escape");
  await page.keyboard.press("Escape");
});
await check("the slider takes it apart in layers", async () => {
  await page.getByRole("button", { name: "Take apart" }).click();
  const slider = page.getByRole("slider", { name: "How far apart" });
  const { x, y, width, height } = await slider.boundingBox();
  await page.mouse.move(x + 8, y + height / 2);
  await page.mouse.down();
  await page.mouse.move(x + width * 0.3, y + height / 2, { steps: 8 });
  await still(page);
  await page.mouse.move(x + width - 1, y + height / 2, { steps: 12 });
  await page.mouse.up();
  await still(page);
  const off = await get(page, () => Object.fromEntries(bob.robot.parts.map((part) => [part.id, Math.round(bob.robot.cornersOf([part.id])[0].distanceTo(part.box.min))])));
  assert.ok(off.chest > 20 && off.hood > 60 && off.left_thigh_cover > 20, JSON.stringify(off));
  assert.ok(off.deck < 2);
  await picture(page, "apart");
  await page.keyboard.press("p");
  await page.getByRole("button", { name: "Head", exact: true }).click();
  await slider.focus();
  await page.keyboard.press("End");
  await still(page);
  assert.deepEqual(await get(page, () => bob.history.now.apart), { head: 1 });
  await page.keyboard.press("Control+z");
  await page.keyboard.press("a");
});
await check("cuts it open, and the cut faces can be picked", async () => {
  await page.keyboard.press("c");
  await page.keyboard.press("2");
  await still(page);
  assert.ok(await get(page, () => [...bob.cuts.faces.values()].filter((one) => one.face.visible).length > 5));
  await spot(page, "battery");
  await picture(page, "cut");
  await page.getByRole("button", { name: "Left to right", exact: true }).click();
  await page.keyboard.press("c");
  await page.keyboard.press("1");
});
await check("joints move, and wires follow", async () => {
  await page.keyboard.press("m");
  await page.getByRole("slider", { name: "Head, up and down" }).focus();
  await page.keyboard.press("End");
  await still(page);
  const gone = await get(page, () => {
    const wire = bob.robot.wires.find((one) => one.id === "camera_cable");
    return bob.robot.placeOn("camera", bob.robot.things.get("camera").part.ports[0].at).distanceTo(wire.tube.points[0]);
  });
  assert.ok(gone < 0.01, `the cable's end is ${gone} mm off`);
  assert.equal(await get(page, () => bob.history.now.angles.head_pitch), 40);
  await picture(page, "move");
  await page.getByRole("button", { name: "Stand", exact: true }).click();
  await page.keyboard.press("m");
});
await check("a wire shows both ends", async () => {
  await get(page, () => bob.pick("camera_cable"));
  await still(page);
  assert.deepEqual(await page.locator(".tag").allInnerTexts(), ["Camera", "Computer"]);
  assert.match(await text(page, "#card"), /pictures[^]*230 mm/);
  await picture(page, "wire");
  await page.keyboard.press("Escape");
});
await check("measures points and gaps", async () => {
  await page.keyboard.press("r");
  await page.keyboard.press("d");
  const a = await spot(page, "chest"), b = await spot(page, "left_thigh_cover");
  await page.mouse.click(a.x, a.y);
  await page.mouse.click(b.x, b.y);
  await still(page);
  assert.match(await text(page, ".tag.far"), /\d mm/);
  await page.getByRole("button", { name: "Gap between two parts" }).click();
  await page.mouse.click(a.x, a.y);
  await page.mouse.click(b.x, b.y);
  await still(page);
  assert.match(await text(page, "#tray"), /31 mm apart: Chest and thigh cover/);
  await picture(page, "measure");
  await page.keyboard.press("d");
});
await check("shows where two parts overlap", async () => {
  await page.keyboard.press("x");
  await page.getByRole("button", { name: "Next clash" }).click();
  await page.waitForFunction(() => bob.glow.visible);
  const wide = await get(page, () => {
    const { geometry } = bob.glow;
    geometry.computeBoundingBox();
    return geometry.boundingBox.max.x - geometry.boundingBox.min.x;
  });
  assert.ok(wide > 2.5 && wide < 3.5, `the overlap is ${wide} mm wide`);
  await page.waitForTimeout(600);
  await page.screenshot({ path: join(out, "clash.png") });
  await page.keyboard.press("Escape");
  await page.keyboard.press("x");
});
await check("shows how loaded the frame is, taken apart as well", async () => {
  /** The color of a spot of a part on the screen, once all is still. */
  const colorAt = (id, at) => page.evaluate(async ([id, at]) => {
    const spot = bob.robot.placeOn(id, at).project(bob.stage.camera);
    const canvas = document.createElement("canvas");
    canvas.width = innerWidth;
    canvas.height = innerHeight;
    bob.stage.draw(false, 16); // the picture can only be read right after it was drawn
    const pen = canvas.getContext("2d");
    pen.drawImage(bob.canvas, 0, 0, innerWidth, innerHeight);
    const [r, g, b] = pen.getImageData(((spot.x + 1) / 2) * innerWidth, ((1 - spot.y) / 2) * innerHeight, 1, 1).data;
    return { r, g, b };
  }, [id, at]);
  await page.keyboard.press("s");
  await page.waitForFunction(() => bob.stress);
  await page.getByRole("button", { name: "Hide the rest" }).click();
  await page.keyboard.press("3"); // from the back, where nothing is in the way
  await still(page);
  assert.deepEqual(await get(page, () => bob.robot.parts.filter((part) => part.mesh.visible).map((part) => part.id).sort()), ["deck", "left_shin", "neck_link", "right_shin"]);
  assert.match(await text(page, "#tray"), /2 striped parts have old numbers\. 1 gray part has no map yet\.\s*Made up: every number of it/);
  await page.waitForFunction(() => bob.stage.done, null, { timeout: 120000 });
  const [top, bottom] = [await colorAt("neck_link", [-8, 0, 126]), await colorAt("neck_link", [-8, 0, 103])];
  assert.ok(top.r > top.b + 60 && bottom.b > bottom.r + 60, JSON.stringify({ top, bottom }));
  await page.getByRole("button", { name: "Walking" }).click();
  await page.waitForFunction(() => bob.stage.done, null, { timeout: 120000 });
  const walking = await colorAt("neck_link", [-8, 0, 126]);
  assert.ok(walking.b > walking.r + 40, `a quarter of its strength is blue, not ${JSON.stringify(walking)}`);
  await page.getByRole("button", { name: "The worst of each spot" }).click();
  await page.getByRole("button", { name: "The next weakest part" }).click();
  assert.match(await text(page, "#card"), /Neck link[^]*99 of 100 falls[^]*Falling, decides[^]*1.00 times too weak/);
  assert.match(await text(page, ".tag"), /Holds 1.00 times/);
  assert.match(await text(page, "#card"), /Made up: every number of it/, "whoever looks at one part is warned as well");
  const visible = async () => {
    await still(page);
    return get(page, () => bob.robot.parts.filter((part) => part.mesh.visible).length);
  };
  assert.equal(await visible(), 1, "nothing distracts from the weakest spot");
  await page.mouse.move(700, 300);
  for (let k = 0; k < 8; k++) await page.mouse.wheel(0, 120);
  assert.equal(await visible(), 4, "zooming out brings the others back");
  await page.keyboard.press("]");
  assert.match(await text(page, "#card"), /Shin[^]*Old numbers. He pulls/);
  assert.equal(await visible(), 1);
  await page.keyboard.press("Escape");
  assert.equal(await visible(), 4, "so does putting the part down");
  await page.getByRole("slider", { name: "How far apart" }).focus();
  await page.keyboard.press("End");
  await still(page);
  await picture(page, "stress");
  await page.keyboard.press("p");
  await page.getByRole("button", { name: "Hide the rest" }).click();
  await page.keyboard.press("c");
  await page.keyboard.press("s");
  await still(page);
  await picture(page, "stress-cut");
  await page.keyboard.press("r");
  await page.keyboard.press("s");
});
await check("steps build it up", async () => {
  const visible = () => get(page, () => bob.robot.parts.filter((part) => part.mesh.visible).map((part) => part.id).sort());
  const next = async () => {
    await page.getByRole("button", { name: "Next step" }).click();
    await still(page);
  };
  await page.keyboard.press("b");
  await still(page);
  assert.deepEqual(await visible(), ["deck", "deck_insert"], "the insert and the part that it goes into");
  await next();
  assert.deepEqual(await visible(), ["battery", "computer", "deck", "deck_insert", "neck_servo"]);
  await next();
  assert.match(await text(page, "#tray"), /Add the legs/);
  await picture(page, "steps");
  await page.keyboard.press("b");
  await still(page);
  assert.ok(await get(page, () => bob.robot.parts.every((part) => part.mesh.visible)));
});
await check("the dark look, and a theme set by the page around it", async () => {
  await page.emulateMedia({ colorScheme: "dark" });
  await page.waitForFunction(() => bob.stage.accent.b < 0.1);
  await picture(page, "dark");
  await get(page, () => (document.documentElement.dataset.theme = "light"));
  await page.waitForFunction(() => getComputedStyle(document.body).backgroundColor === "rgb(195, 203, 205)");
});
if (!slow) {
  await check("moves smoothly", async () => {
    await page.mouse.move(420, 600);
    await page.mouse.down();
    for (let k = 0; k < 90; k++) await page.mouse.move(420 + k * 3, 600, { steps: 1 });
    await page.mouse.up();
    const times = await get(page, () => bob.times.slice(-80).sort((a, b) => a - b));
    console.log(`      a picture every ${times[40].toFixed(1)} ms, at worst ${times.at(-3).toFixed(1)} ms`);
    assert.ok(times[40] < 34);
  });
}

// --- The other tabs

/** What the 3D tab lights up, sorted. */
const lit = (page) => get(page, () => [...(bob.shown.focus?.ids ?? [])].sort());
await check("the list, the steps and the wiring are there without the 3D part", async () => {
  const list = await open({ viewport: { width: 1200, height: 800 } }, "#shopping");
  assert.match(await text(list, "#shopping"), /Bob v0.0.0[^]*In all[^]*\$216[^]*5 of 5 still to buy, \$202.00[^]*Hip servo[^]*one pack of 2[^]*\$30.00[^]*Shop A[^]*or Shop C, \$17.00/);
  await list.getByRole("link", { name: "Build", exact: true }).click();
  assert.match(await text(list, "#build"), /Only this charger[^]*One check[^]*4 steps|4 steps[^]*Only this charger[^]*One check/);
  await list.getByRole("link", { name: "label the cables" }).click();
  await list.waitForFunction(() => document.documentElement.dataset.tab === "wiring");
  assert.match(await text(list, "#labels"), /Camera cable[^]*Cut it 230 mm long[^]*Computer, camera/);
  assert.equal(await get(list, () => window.bob ?? null), null, "nobody asked for him");
  await list.evaluate(() => (location.hash = ""));
  await list.reload();
  assert.equal(await get(list, () => document.documentElement.dataset.tab), "wiring", "the last tab is open again");
  await list.close();
});
await check("ticks stay, bought ones hide, and it sorts by shop", async () => {
  const list = await open({ viewport: { width: 1200, height: 800 }, permissions: ["clipboard-read", "clipboard-write"] }, "#shopping");
  const shown = () => list.locator(".list li:visible label").allInnerTexts();
  const places = (row) => get(list, `["input", ".what", ".many", ".cost", ".from"].map((one) => document.querySelector("#buy-${row} " + one).getBoundingClientRect()).map(({ left, right }) => [left, right])`);
  for (const row of ["hip-servo", "iron"]) {
    const columns = await places(row);
    assert.ok(columns.every(([start], k) => !k || start >= columns[k - 1][1]) && columns[1][1] - columns[1][0] > 300, `the columns stand side by side, with room for the name: ${JSON.stringify(columns)}`);
  }
  await list.getByLabel("Bought: Battery").check();
  await list.reload();
  assert.ok(await list.getByLabel("Bought: Battery").isChecked());
  assert.match(await text(list, ".left"), /^4 of 5 still to buy, \$102.00/);
  await list.getByRole("button", { name: "Hide bought" }).click();
  assert.ok(!(await shown()).includes("Battery"));
  await list.getByRole("button", { name: "By shop" }).click();
  assert.match(await text(list, ".list"), /^Shop A\s*\$102.00/);
  await list.getByRole("button", { name: "Hide bought" }).click();
  assert.equal((await shown()).length, 6);
  await list.getByRole("button", { name: "Copy what's left" }).click();
  await list.getByText("Copied 4 lines").waitFor();
  assert.match(await get(list, () => navigator.clipboard.readText()), /^2 x Hip servo \| Shop A \| https:/);
  await list.emulateMedia({ media: "print" });
  assert.ok(await list.locator("#bar").isHidden() && await list.getByText("Hip servo", { exact: true }).isVisible(), "paper has the list and no buttons");
  await list.close();
});
await check("a line of the list shows its parts in him, and the card leads back", async () => {
  const both = await open({ viewport: slow ? { width: 1000, height: 700 } : { width: 1200, height: 800 } }, "#shopping");
  await both.locator("#buy-hip-servo").getByRole("link", { name: /Show in 3D/ }).click();
  await both.waitForFunction(() => window.bob?.lit);
  await still(both);
  assert.deepEqual(await lit(both), ["chest_screw_1", "left_hip_servo", "right_hip_servo"]);
  assert.match(await text(both, "#tray"), /Hip servo[^]*2 pieces in him, and 1 small part that comes along/);
  await picture(both, "lit");
  await both.evaluate(() => bob.pick("left_hip_servo"));
  assert.match(await text(both, "#card"), /2 needed, \$30.00 in all[^]*Hip servo[^]*On the list[^]*At Shop A[^]*Step 3/);
  await both.locator("#card").getByRole("link", { name: "Step 3" }).click();
  await both.locator("#step-add-the-legs").waitFor();
  await both.locator("#step-add-the-legs").getByRole("link", { name: /Show in 3D/ }).click();
  await both.waitForFunction(() => bob.tool === "steps" && bob.step === 3);
  assert.match(await text(both, "#tray"), /Step 3 of 4 · All steps[^]*Add the legs/);
  await both.getByRole("link", { name: "All steps" }).click();
  await both.goBack();
  await both.waitForFunction(() => document.documentElement.dataset.tab === "3d");
  await both.evaluate(() => (location.hash = "#part-camera-cable"));
  await both.waitForFunction(() => bob.picked === "camera_cable");
  assert.match(await text(both, "#card"), /Label\s*1[^]*Cut it\s*230 mm/);
  await both.close();
});

const phone = await open({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
await check("on a phone: a tap picks, a finger turns, two fingers zoom", async () => {
  const { x, y } = await spot(phone, "chest");
  await phone.touchscreen.tap(x, y);
  await phone.locator("#card").waitFor();
  assert.match(await text(phone, "#card"), /Chest/);
  await picture(phone, "phone");
  const touch = await phone.context().newCDPSession(phone);
  const fingers = (type, ...points) => touch.send("Input.dispatchTouchEvent", { type, touchPoints: points.map(([x, y], id) => ({ x, y, id })) });
  const before = await get(phone, () => ({ ...bob.view.goal }));
  await fingers("touchStart", [40, 230]); // below the tabs and the line about the sample
  await fingers("touchMove", [80, 230]);
  await fingers("touchMove", [140, 240]);
  await fingers("touchEnd");
  const turned = await get(phone, () => ({ ...bob.view.goal }));
  assert.notEqual(turned.around, before.around);
  await fingers("touchStart", [150, 300], [250, 300]);
  await fingers("touchMove", [120, 300], [280, 300]);
  await fingers("touchMove", [80, 300], [320, 300]);
  await fingers("touchEnd");
  const nearer = await get(phone, () => bob.view.goal.far);
  assert.ok(nearer < turned.far * 0.6, `${nearer} of ${turned.far}`);
});
await check("on a phone: nothing sticks out, and buttons are big enough", async () => {
  for (const tool of ["Take apart", "Cut open", "Move", "Measure", "Clashes", "Stress", "Steps"]) {
    await phone.getByRole("button", { name: tool }).tap();
    const small = await get(phone, () => [...document.querySelectorAll("button, input, summary")].filter((one) => one.checkVisibility({ visibilityProperty: true })).flatMap((one) => {
      const { width, height, left, right } = one.getBoundingClientRect();
      const scrolls = one.closest(".chips, .bars");
      return height < 36 && !one.matches(".link, .bars button") || (!scrolls && (left < 0 || right > innerWidth)) ? [`${one.textContent || one.ariaLabel} ${Math.round(width)}x${Math.round(height)}`] : [];
    }));
    assert.deepEqual(small, [], tool);
    assert.ok(await get(phone, () => document.documentElement.scrollWidth <= innerWidth));
    await phone.screenshot({ path: join(out, `phone-${tool.toLowerCase().replace(" ", "-")}.png`) });
  }
});
await check("on a low screen the Stress panel leaves him most of it", async () => {
  const low = await open({ viewport: { width: 1280, height: 717 } });
  await low.getByRole("button", { name: "Stress" }).click();
  await low.waitForFunction(() => bob.stress);
  const { tray, bottom } = await get(low, () => ({ tray: document.querySelector("#tray").offsetHeight, bottom: innerHeight - document.querySelector("#tray").getBoundingClientRect().top }));
  assert.ok(tray < 215 && bottom < 717 * 0.4, `the panel is ${tray} high and everything below him ${Math.round(bottom)}`);
  await low.close();
});
await check("shows him without robot.glb, and where nothing can be fetched", async () => {
  assert.deepEqual(readdirSync(folder).filter((file) => /\.glb$|^robot\.json$/.test(file)), [], "both are in robot.js");
  const context = (await open({ viewport: { width: 900, height: 700 } }, "#wiring")).context(), page = await context.newPage(), asked = [];
  await context.route(/./, (route) => {
    const { pathname } = new URL(route.request().url()), kind = route.request().resourceType();
    if (/robot/.test(pathname)) asked.push(`${kind} ${pathname}`);
    return kind === "fetch" || pathname.endsWith(".glb") ? route.abort() : route.continue();
  });
  const before = problems.length;
  await page.goto(new URL("#3d", context.pages()[0].url()).href);
  await page.waitForFunction(() => window.bob?.robot.parts.length > 20);
  assert.deepEqual(asked, ["fetch /robot.js", "script /robot.js"]);
  problems.splice(before); // that the browser tells about the refused one is fine
  await context.close();
});
await check("opens from a folder, without a web server", async () => {
  const local = await open({ viewport: { width: 900, height: 700 }, reducedMotion: "reduce" }, pathToFileURL(join(folder, "index.html")).href);
  assert.equal(await get(local, () => bob.robot.parts.length > 20), true);
  assert.equal(await get(local, () => bob.view.calm), true);
  await local.getByRole("button", { name: "Stress" }).click();
  await local.waitForFunction(() => bob.stress);
  await local.getByRole("link", { name: "Shopping" }).click();
  assert.match(await text(local, "#shopping"), /Hip servo/);
});
await check("no errors, and nothing asked from other sites", () => assert.deepEqual(problems, []));

await close();
