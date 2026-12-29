import assert from "node:assert/strict";
import { test } from "node:test";
import { clear, plan, progress, shift } from "../src/apart.ts";
import type { Box, Piece } from "../src/apart.ts";

const piece = (id: string, box: Box, pull: Piece["pull"], order: number, held_by: string[] = [], area = "body"): Piece => ({ id, area, box, pull, order, held_by });
const cover: Box = [[0, 0, 0], [20, 20, 20]];
const inside: Box = [[5, 5, 5], [15, 15, 15]];

test("moves a box until it is clear", () => {
  const far = clear(cover, [0, 0, 1], [inside], 5);
  assert.equal(far, 20);
  assert.ok(shift(cover, [0, 0, 1], far)[0][2] >= inside[1][2] + 5);
  assert.equal(clear(cover, [0, 0, 1], [[[40, 0, 0], [50, 9, 9]]], 5), 0);
});

test("covers clear what they hold, and what comes off last stays", () => {
  const { moves } = plan([piece("cover", cover, [0, 0, 1], 2), piece("board", inside, [0, 0, 1], 5)]);
  assert.equal(moves.get("board")!.far, 0);
  assert.ok(moves.get("cover")!.far >= 15);
  assert.ok(moves.get("cover")!.from < moves.get("board")!.from);
});

test("a screw comes out first and then rides along with its cover", () => {
  const { moves } = plan([piece("cover", cover, [0, 0, 1], 2, ["screw"]), piece("screw", [[9, 9, 15], [11, 11, 23]], [0, 0, 1], 1), piece("board", inside, [0, 0, 1], 5)]);
  const screw = moves.get("screw")!;
  assert.equal(screw.rides, "cover");
  assert.ok(screw.far > 8);
  assert.ok(screw.from < moves.get("cover")!.from);
});

test("areas move away from each other", () => {
  const { areas } = plan([
    piece("trunk", cover, [0, 0, 1], 1), piece("hood", [[0, 0, 22], [20, 20, 40]], [0, 0, 1], 1, [], "head"),
    piece("a", [[0, 22, 0], [20, 30, 20]], [0, 1, 0], 1, [], "left leg"), piece("b", [[0, -10, 0], [20, -2, 20]], [0, -1, 0], 1, [], "right leg"),
  ]);
  assert.deepEqual(areas.get("body"), [0, 0, 0]);
  assert.ok(areas.get("head")![2] > 0);
  assert.ok(areas.get("left leg")![1] > 0);
  assert.ok(areas.get("right leg")![1] < 0);
});

test("starts and ends softly", () => {
  const move = { far: 1, from: 0.25, to: 0.75, rides: null };
  assert.equal(progress(move, 0.1), 0);
  assert.equal(progress(move, 0.5), 0.5);
  assert.equal(progress(move, 1), 1);
});
