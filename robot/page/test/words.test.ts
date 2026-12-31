import assert from "node:assert/strict";
import { test } from "node:test";
import type { State } from "../src/messages.ts";
import { mainButton, notice, quality } from "../src/words.ts";

const state: State = {
  type: "state", time: 1, doing: "standing", driver: "you", stopped: false, let_go_first: false,
  held_back: "", on_table: false, light: false, wandering: { on: false, minutes_left: 0, says: "" }, speed: 0, tilt: 0, look_up: 0, look_left: 0, battery: 80,
  hottest: { joint: "left knee", celsius: 30 }, camera: true, watching: 1, problem: "",
  warning: "",
};
const fine = { state, lost: false, outdated: false, delay: 20, picture: 30, takenOver: false };

test("says nothing when all is well", () => assert.equal(notice(fine), ""));

test("says what matters most", () => {
  const bad = { ...state, doing: "fallen", stopped: true, let_go_first: true, battery: 5 } as const;
  assert.match(notice({ ...fine, state: bad, lost: true }), /No connection/);
  assert.match(notice({ ...fine, state: { ...state, problem: "The battery is empty." }, lost: true }), /No connection.*The battery is empty\./);
  assert.match(notice({ ...fine, state: bad }), /Carry on to let him get up/);
  assert.match(notice({ ...fine, state: { ...bad, stopped: false } }), /gets up by himself/);
  assert.match(notice({ ...fine, state: { ...state, let_go_first: true } }), /Let go/);
  const missing = { ...bad, problem: "No answer from left knee. Check the left knee plug." };
  assert.match(notice({ ...fine, state: missing }), /left knee plug/);
  const resting = { ...state, doing: "sitting", stopped: true, problem: "The battery is almost empty, so he sat down." } as const;
  assert.match(notice({ ...fine, state: resting }), /so he sat down/);
  assert.match(notice({ ...fine, state: { ...resting, stopped: false, problem: "" } }), /gets up from his rest/);
  const walking = { ...state, problem: "No answer from the head turn servo." };
  assert.match(notice({ ...fine, state: walking }), /head turn/);
  assert.match(notice({ ...fine, state: walking, held: "edge" }), /floor ends/);
  assert.match(notice({ ...fine, state, held: "blocked" }), /in his way/);
  assert.match(notice({ ...fine, held: "edge" }), /floor ends/);
  assert.match(notice({ ...fine, held: "unseen" }), /can't see the floor/);
  assert.match(notice({ ...fine, picture: 2000 }), /frozen/);
  assert.match(notice({ ...fine, picture: undefined, missing: 9000 }), /No picture yet/);
  assert.match(notice({ ...fine, delay: 900 }), /too slow/);
  assert.match(notice({ ...fine, outdated: true }), /Reload/);
  const worn = { ...state, warning: "Low voltage at left ankle." };
  assert.match(notice({ ...fine, state: worn }), /left ankle/);
  assert.match(notice({ ...fine, state: { ...worn, battery: 5 } }), /battery/);
  assert.match(notice({ ...fine, state: { ...worn, problem: "No answer from the head turn servo." } }), /head turn/);
});

test("what to know while he wanders", () => {
  const wandering = { on: true, minutes_left: 9, says: "" };
  assert.equal(notice({ ...fine, state: { ...state, wandering } }), "");
  assert.match(notice({ ...fine, state: { ...state, driver: "nobody", wandering } }), /by himself.*button on his back/);
  const says = "He wandered for as long as you said.";
  assert.equal(notice({ ...fine, state: { ...state, wandering: { on: false, minutes_left: 0, says } } }), says);
  assert.match(notice({ ...fine, state: { ...state, stopped: true, wandering: { ...wandering, says } } }), /Stopped/);
});

test("Bob is a he", () => {
  const situations = [
    { ...fine, outdated: true }, { ...fine, state: undefined }, { ...fine, lost: true },
    ...(["sitting", "fallen", "getting up"] as const).flatMap((doing) => [true, false].map((stopped) => ({
      ...fine, state: { ...state, doing, stopped },
    }))),
    ...(["edge", "unseen", "looking", "blocked"] as const).map((held) => ({ ...fine, held })),
  ];
  for (const now of situations) {
    assert.match(notice(now), /\w/);
    assert.doesNotMatch(notice(now), /\b(it|its|itself|robot)\b/i);
  }
});

test("tells who drives", () => {
  const theirs = { ...state, driver: "someone else" } as const;
  assert.match(notice({ ...fine, state: theirs }), /Somebody else is driving/);
  assert.match(notice({ ...fine, state: theirs, takenOver: true }), /Somebody else took over/);
  assert.equal(notice({ ...fine, state: { ...state, driver: "nobody" }, takenOver: true }), "");
});

test("the big button", () => {
  assert.equal(mainButton(undefined), "");
  assert.equal(mainButton(state), "");
  assert.equal(mainButton({ ...state, stopped: true }), "Carry on");
  assert.equal(mainButton({ ...state, driver: "nobody", stopped: true }), "Drive");
  assert.equal(mainButton({ ...state, driver: "someone else" }), "Take over");
});

test("how good the connection is", () => {
  assert.equal(quality(false, 24.4), "Good, 24 ms");
  assert.equal(quality(false, 180), "Fair, 180 ms");
  assert.equal(quality(false, 300), "Poor, 300 ms");
  assert.equal(quality(true, 24), "None");
});
