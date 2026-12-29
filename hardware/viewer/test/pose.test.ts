import assert from "node:assert/strict";
import { test } from "node:test";
import { Vector3 } from "three";
import { inOrder, pose, standing } from "../src/pose.ts";
import type { Body } from "../src/format.ts";

const bodies: Body[] = [
  { id: "shin", parent: "thigh", joint: { name: "knee", at: [0, 0, -10], axis: [0, 1, 0], min: 0, max: 90, stand: 30 } },
  { id: "thigh", parent: "trunk", joint: { name: "hip", at: [0, 0, 0], axis: [0, 1, 0], min: -90, max: 90 } },
  { id: "trunk", parent: null, joint: null },
];

test("puts parents first", () => assert.deepEqual(inOrder(bodies).map((body) => body.id), ["trunk", "thigh", "shin"]));
test("says when a parent is missing", () => assert.throws(() => inOrder([bodies[0]!]), /shin/));
test("stands with bent knees", () => assert.deepEqual(standing(bodies), { knee: 30, hip: 0 }));

test("a joint carries everything below it", () => {
  const places = pose(inOrder(bodies), { hip: 90, knee: -90 }, new Map());
  const foot = new Vector3(0, 0, -20).applyMatrix4(places.get("shin")!);
  // The thigh swings back to level, and the bent knee points the shin down again.
  assert.deepEqual(foot.toArray().map(Math.round), [-10, 0, -10]);
});
