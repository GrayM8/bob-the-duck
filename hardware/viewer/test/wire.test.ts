import assert from "node:assert/strict";
import { test } from "node:test";
import { Vector3 } from "three";
import type { Wire } from "../src/format.ts";
import { Tube, blend } from "../src/wire.ts";

const flat = (thin: Wire["thin"]) => ({
  id: "w", name: "", from: "a.a", to: "b.b", path: [["trunk", 0, 0, 0], ["trunk", 10, 0, 0], ["trunk", 20, 0, 0]], thin,
  d: 1.5, flat: [4.6, 1.5], color: "#ffffff", carries: "", gauge: "", length: 20, price: null, link: "",
}) as Wire;

/** How far the first or the last end of the cable reaches sideways and up. */
function end(wire: Wire, last: boolean) {
  const tube = new Tube(wire);
  tube.points.forEach((point, k) => point.set(k * 10, 0, 0));
  tube.thin.forEach(({ side }, k) => side.set(...(wire.thin![k]!.slice(1) as [number, number, number])));
  tube.update();
  const place = tube.geometry.getAttribute("position"), size = new Vector3();
  for (let k = 0; k < place.count; k++) {
    if (Math.abs(place.getX(k) - (last ? 20 : 0)) > 0.01) continue;
    size.y = Math.max(size.y, Math.abs(place.getY(k)));
    size.z = Math.max(size.z, Math.abs(place.getZ(k)));
  }
  return [size.y > 2, size.z > 2];
}

test("a flat cable lies flat until it is told otherwise", () => {
  assert.deepEqual(end(flat([]), true), [true, false]);
});

test("a flat cable twists to where its thin side should face", () => {
  const wire = flat([[0, 0, 0, 1], [2, 0, 1, 0]]);
  assert.deepEqual(end(wire, false), [true, false]);
  assert.deepEqual(end(wire, true), [false, true]);
});

test("a loop is a mix of the shapes nearest to its joints' angles", () => {
  assert.deepEqual(blend([[-10, 0, 10]], [5]), [{ shape: 1, share: 0.5 }, { shape: 2, share: 0.5 }]);
  assert.deepEqual(blend([[-10, 0, 10]], [99]), [{ shape: 2, share: 1 }]);
  assert.deepEqual(blend([[0, 10], [0, 10, 20]], [10, 15]), [{ shape: 4, share: 0.5 }, { shape: 5, share: 0.5 }]);
});
