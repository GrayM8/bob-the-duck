import assert from "node:assert/strict";
import { test } from "node:test";
import { add, fromGamepad, fromKeys, LET_GO, lookPad, push, walkPad } from "../src/controls.ts";

test("letters and arrows do the same", () => {
  assert.deepEqual(fromKeys(["KeyW", "KeyA"]), fromKeys(["ArrowUp", "ArrowLeft"]));
  assert.deepEqual(fromKeys(["KeyW", "KeyA"]), { ...LET_GO, forward: 1, turn_left: 1 });
  assert.deepEqual(fromKeys(["KeyE", "KeyI", "KeyJ"]), { ...LET_GO, left: -1, look_up: 1, look_left: 1 });
  assert.deepEqual(fromKeys(["KeyX"]), LET_GO);
});

test("opposite keys cancel out, and two of the same don't go faster", () => {
  assert.deepEqual(fromKeys(["KeyW", "KeyS"]), LET_GO);
  assert.equal(fromKeys(["KeyW", "ArrowUp"]).forward, 1);
  assert.equal(add({ forward: -1 }, { forward: -0.5 }).forward, -1);
});

test("a stick does nothing near the middle, and never more than 1", () => {
  assert.deepEqual(push(0.1, 0.05), [0, 0]);
  assert.ok(push(0, 0.15)[1] > 0 && push(0, 0.15)[1] < 0.1);
  assert.deepEqual(push(0, 5), [0, 1]);
  assert.ok(Math.abs(Math.hypot(...push(3, -4)) - 1) < 1e-9);
});

test("pushing right turns right and looks right", () => {
  assert.ok(walkPad([1, 0]).turn_left < 0 && lookPad([1, 0]).look_left < 0);
});

test("an Xbox controller", () => {
  const buttons = (...down: number[]) =>
    Array.from({ length: 17 }, (_, i) => ({ pressed: down.includes(i), touched: false, value: 0 }));
  const idle = fromGamepad({ axes: [0.03, -0.05, 0, 0.02], buttons: buttons() });
  assert.deepEqual(idle, { ...LET_GO, go: false, stop: false, ahead: false, light: false, wander: false });
  const busy = fromGamepad({ axes: [0, -1, 1, 0], buttons: buttons(1, 3, 4) }); // up is minus
  assert.deepEqual(busy, { ...LET_GO, forward: 1, look_left: -1, left: 1, go: false, stop: true, ahead: false, light: true, wander: false });
});
