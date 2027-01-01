// Opens the page with the real robot from hardware/model/_out, to see that the two still fit together.
// node test/real.mjs

import assert from "node:assert/strict";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { check, out, picture, slow, start } from "./chrome.mjs";

const { open, problems, close } = await start(fileURLToPath(new URL("../../model/_out", import.meta.url)), join(out, "real"));
const page = await open({ viewport: slow ? { width: 1000, height: 700 } : { width: 1440, height: 900 } });

await check("every part has a shape", async () => {
  const lost = await page.evaluate(() => bob.robot.file.parts.map((part) => part.id).filter((id) => !bob.robot.things.has(id)));
  assert.deepEqual(lost, []);
});
await check("everything that is named exists", async () => {
  const lost = await page.evaluate(() => {
    const { file, things } = bob.robot;
    const bodies = new Set(file.bodies.map((body) => body.id));
    const joints = new Set(file.bodies.flatMap((body) => (body.joint ? [body.joint.name] : [])));
    const ports = new Set(file.parts.flatMap((part) => part.ports.map((port) => `${part.id}.${port.name}`)));
    return {
      bodies: [...file.parts.map((part) => part.body), ...file.wires.flatMap((wire) => wire.path.map(([body]) => body))].filter((id) => !bodies.has(id)),
      holders: file.parts.flatMap((part) => part.held_by).filter((id) => !things.has(id)),
      ends: file.wires.flatMap((wire) => [wire.from, wire.to]).filter((end) => !ports.has(end)),
      clashes: file.clashes.flatMap((clash) => [clash.a, clash.b]).filter((id) => !things.has(id)),
      poses: file.clashes.flatMap((clash) => Object.keys(clash.pose ?? {})).filter((name) => !joints.has(name)),
      steps: bob.steps.flatMap((step) => step.adds).filter((id) => !things.has(id)),
    };
  });
  assert.deepEqual(lost, { bodies: [], holders: [], ends: [], clashes: [], poses: [], steps: [] });
});
await check("it comes apart and goes back together", async () => {
  await picture(page, "real");
  await page.evaluate(() => bob.history.set({ apart: Object.fromEntries(bob.robot.areas.map((area) => [area, 1])), spread: 1 }));
  await picture(page, "real-apart");
  await page.evaluate(() => bob.putBack());
  await picture(page, "real-back");
});
await check("shows how loaded the frame is", async () => {
  await page.getByRole("button", { name: "Stress" }).click();
  await page.waitForFunction(() => bob.stress);
  assert.deepEqual(await page.evaluate(() => [...bob.stress.parts.keys(), ...bob.stress.without].filter((id) => !bob.robot.things.has(id))), []);
  const old = await page.evaluate(() => [...bob.stress.parts].filter(([, { map }]) => map.old.length).map(([id]) => id)); // no mistake, but good to know
  console.log(`      maps of the strength that are out of date: ${old.join(", ") || "none"}`);
  await picture(page, "real-stress");
  await page.getByRole("button", { name: "The next weakest part" }).click();
  await picture(page, "real-stress-weakest");
});
await check("no errors, and nothing asked from other sites", () => assert.deepEqual(problems, []));
await close();
