import assert from "node:assert/strict";
import { test } from "node:test";
import { BoxGeometry, Matrix4 } from "three";
import { shortest } from "../src/touch.ts";

const box = (low: number[], high: number[]) => {
  const [x, y, z] = [0, 1, 2].map((k) => high[k]! - low[k]!) as [number, number, number];
  return new BoxGeometry(x, y, z).translate(low[0]! + x / 2, low[1]! + y / 2, low[2]! + z / 2);
};

test("the gap between two flat faces is right, also when neither has a corner over the other", () => {
  const turned = new Matrix4().makeRotationY(-0.44);
  const line = shortest(box([5, 41, 0], [45, 45, 90]), box([-18, 76, -60], [18, 80, 44]), turned)!;
  assert.ok(Math.abs(line.from.distanceTo(line.to) - 31) < 1e-6);
  assert.ok(Math.abs(line.from.y - 45) < 1e-6);
  const crossed = shortest(box([-50, -2, 0], [50, 2, 4]), box([-2, -50, 9], [2, 50, 12]), new Matrix4())!;
  assert.ok(Math.abs(crossed.from.distanceTo(crossed.to) - 5) < 1e-6);
});

test("says when two shapes overlap", () => {
  assert.equal(shortest(box([0, 0, 0], [10, 10, 10]), box([9, 9, 9], [20, 20, 20]), new Matrix4()), null);
});
