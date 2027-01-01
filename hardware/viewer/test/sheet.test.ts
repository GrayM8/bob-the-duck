import assert from "node:assert/strict";
import { test } from "node:test";
import type { Row } from "../src/format.ts";
import { read, to } from "../src/links.ts";
import { grouped, left, rowsFor, sumOf } from "../src/shopping.ts";

const row = (id: string, cost: number, more: Partial<Row> = {}) => ({ id, cost, group: "G", shop: "S", shops: [], optional: false, parts: [], with: [], wires: [], ...more }) as unknown as Row;

test("optional things only count where nothing else is", () => {
  assert.equal(sumOf([row("a", 3), row("b", 4, { optional: true })]), 3);
  assert.equal(sumOf([row("b", 4, { optional: true })]), 4);
});

test("by purpose keeps the list's order, by shop starts with the most expensive", () => {
  const rows = [row("a", 3), row("b", 9, { group: "H", shop: "T" }), row("c", 1, { group: "H" }), row("d", 5, { shop: "", shops: ["S", "T"] })];
  assert.deepEqual(grouped(rows, "group").map(({ name, sum }) => [name, sum]), [["G", 8], ["H", 10]]);
  assert.deepEqual(grouped(rows, "shop").map(({ name }) => name), ["T", "Several shops", "S"]);
  assert.deepEqual(left(rows, (id) => id === "a").sum, 15);
});

test("finds what pays for a part", () => {
  const rows = [row("pi", 1, { parts: ["computer"] }), row("cooler", 1, { parts: ["computer"] }), row("servo", 1, { parts: ["knee"], with: ["horn"], wires: ["computer"] })];
  assert.deepEqual(rowsFor(rows, "computer").map(({ id }) => id), ["pi", "cooler"]);
  assert.deepEqual(rowsFor(rows, "horn").map(({ id }) => id), ["servo"]);
  assert.deepEqual(rowsFor(rows, "nothing"), []);
});

test("links inside the page lead where they say, with plain letters and hyphens", () => {
  assert.deepEqual(read(to.row("a-b")), { tab: "shopping", place: "buy-a-b" });
  assert.deepEqual(read(to.showStep("feet")), { tab: "3d", goal: { kind: "step", id: "feet" } });
  assert.deepEqual(read(to.part("left_knee_servo")), { tab: "3d", goal: { kind: "part", id: "left-knee-servo" } });
  assert.deepEqual(read("#labels"), { tab: "wiring", place: "labels" });
  assert.equal(read("#nowhere"), null);
  for (const link of [to.row("a"), to.showRow("a"), to.part("a_b"), to.step("x")]) assert.match(link, /^#[a-z0-9-]+$/);
});
