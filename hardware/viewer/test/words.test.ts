import assert from "node:assert/strict";
import { test } from "node:test";
import { History, start, withId } from "../src/state.ts";
import * as words from "../src/words.ts";

test("numbers read well", () => {
  assert.equal(words.weight(2470.4), "2.47 kg");
  assert.equal(words.weight(0.55), "0.6 g");
  assert.equal(words.mm(3.44), "3.4 mm");
  assert.equal(words.size({ box: [[0, 0, 0], [30.4, 2.25, 10]] }), "30 × 2.3 × 10 mm");
});

test("never calls a guess exact", () => {
  const say = (truth: "estimated" | "placeholder" | "maker file", kind: "bought" | "printed" = "bought") => words.truth({ kind, shape: { truth, link: "", tolerance: null, note: "" } });
  assert.match(say("estimated"), /estimate/);
  assert.match(say("placeholder"), /not the real shape/);
  assert.match(say("maker file"), /maker/);
  assert.match(say("maker file", "printed"), /our own design/);
});

test("joints have plain names", () => {
  assert.equal(words.joint("left_hip_roll"), "Left hip, sideways");
  assert.equal(words.joint("head_yaw"), "Head, left and right");
  assert.equal(words.joint("right_antenna"), "Right antenna");
});

test("clashes say how bad they are", () => {
  assert.equal(words.clash({ gap: -3.4, ok: false }), "3.4 mm overlap");
  assert.equal(words.clash({ gap: 0.4, ok: false }), "Only 0.4 mm apart");
  assert.equal(words.clash({ gap: 0, ok: true }), "Touch, as meant");
  assert.equal(words.clash({ gap: 0.4, ok: true }), "0.4 mm apart, as meant");
  assert.equal(words.clash({ gap: 0.02, ok: false }), "Touch");
});

test("undo goes back one change, and a slider's whole drag counts as one", () => {
  const history = new History(start({}), () => {});
  history.set({ hidden: withId(history.now.hidden, "a", true) });
  history.set({ spread: 0.1 }, "apart");
  history.set({ spread: 0.7 }, "apart");
  history.undo();
  assert.equal(history.now.spread, 0);
  assert.ok(history.now.hidden.has("a"));
  history.undo();
  assert.equal(history.now.hidden.size, 0);
  history.redo();
  history.redo();
  assert.equal(history.now.spread, 0.7);
});

test("says how strong a part is", () => {
  assert.equal(words.strength("getup", { holds: 3.27, needs: 2, at: [0, 0, 0], on: "" }), "It holds 3.27 times what comes when he gets up, and needs 2.00 times.");
  assert.match(words.strength("fall", { holds: 1.68, needs: 1.5, hardest: 1.26, hardest_needs: 1.2, at: [0, 0, 0], on: "" }), /1\.68 times what comes in 99 of 100 falls.*hardest one it holds 1\.26 times/);
  assert.match(words.strength("fall", { holds: 1.6, needs: 1.5, hardest: 0.8, hardest_needs: 1.2, at: [0, 0, 0], on: "" }), /^Too weak\. .*0\.80 times/, "also when only the hardest fall is too much");
  assert.match(words.strength("walk", { holds: 1.996, needs: 2, at: [0, 0, 0], on: "" }), /^Too weak\./, "even if it looks like enough when rounded");
  assert.match(words.strength("stall", { holds: 1000, needs: 1.5, at: [0, 0, 0], on: "" }), /Hardly anything/);
});

test("never passes off old numbers as today's", () => {
  assert.equal(words.outOfDate({ old: [], version: "back cage v1.8" }), "");
  assert.equal(words.outOfDate({ old: ["shape", "loads"], version: "back cage v1.8" }), "The part has changed since back cage v1.8, and he pulls and pushes on it differently by now.");
});

test("tells apart what is wrong in a clash", () => {
  assert.equal(words.clashKind({ gap: -4.9, note: "In the room kept for: plug a." }), "way");
  assert.equal(words.clash({ gap: -4.9, ok: false, note: "In the room kept for: plug a." }), "4.9 mm in the way");
  assert.equal(words.clashKind({ gap: -4, note: "In the way of the screwdriver." }), "way");
  assert.equal(words.clashKind({ gap: -1, note: "" }), "overlap");
  assert.equal(words.clashKind({ gap: 0.4, note: "" }), "close");
  assert.equal(words.poseText({ left_knee: 30.4 }), "Left knee: 30°");
});
