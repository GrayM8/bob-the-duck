// Writes a small made-up robot, so the viewer can be tested without the real model.
// node test/sample.ts <folder>

import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { gzipSync } from "node:zlib";
import type { Joint, Layer, Part, Port, RobotFile, Row, Sheet, Strength, StressFile, StressMap, Truth, Vec } from "../src/format.ts";

type Solid = { points: number[]; normals: number[]; faces: number[]; color: string; metal?: boolean; glows?: boolean };

function box(low: Vec, high: Vec, color: string, more: Partial<Solid> = {}): Solid {
  const points: number[] = [], normals: number[] = [], faces: number[] = [];
  for (const axis of [0, 1, 2]) {
    for (const side of [0, 1]) {
      const first = points.length / 3;
      const [u, v] = [(axis + 1) % 3, (axis + 2) % 3];
      for (const [a, b] of [[0, 0], [1, 0], [1, 1], [0, 1]] as const) {
        const point: Vec = [0, 0, 0], normal: Vec = [0, 0, 0];
        point[axis] = (side ? high : low)[axis]!;
        point[u] = (a ? high : low)[u]!;
        point[v] = (b ? high : low)[v]!;
        normal[axis] = side ? 1 : -1;
        points.push(...point);
        normals.push(...normal);
      }
      faces.push(...(side ? [0, 1, 2, 0, 2, 3] : [0, 2, 1, 0, 3, 2]).map((k) => first + k));
    }
  }
  return { points, normals, faces, color, ...more };
}

/** A round bar along z. */
function rod([x, y, z]: Vec, r: number, long: number, color: string, more: Partial<Solid> = {}): Solid {
  const points: number[] = [], normals: number[] = [], faces: number[] = [];
  const sides = 24;
  for (let k = 0; k < sides; k++) {
    const [c, s] = [Math.cos((k / sides) * 2 * Math.PI), Math.sin((k / sides) * 2 * Math.PI)];
    for (const [end, normal] of [[0, [c, s, 0]], [1, [c, s, 0]], [0, [0, 0, -1]], [1, [0, 0, 1]]] as const) {
      points.push(x + c * r, y + s * r, z + end * long);
      normals.push(...normal);
    }
    const [a, b] = [k * 4, ((k + 1) % sides) * 4];
    faces.push(a, b, b + 1, a, b + 1, a + 1);
    if (k > 0 && k < sides - 1) faces.push(2, b + 2, a + 2, 3, a + 3, b + 3);
  }
  return { points, normals, faces, color, ...more };
}

const parts: { part: Part; solids: Solid[] }[] = [];
function add(id: string, name: string, body: string, area: string, layer: Layer, pull: Vec, order: number, solids: Solid[], more: Partial<Part> & { truth?: Truth } = {}) {
  const all = solids.flatMap((solid) => solid.points);
  const side = (pick: (...values: number[]) => number) => [0, 1, 2].map((k) => pick(...all.filter((_, n) => n % 3 === k))) as Vec;
  const { truth = "maker file", ...rest } = more;
  const part: Part = {
    id, name, area, body, layer, pull, order, kind: layer === "shell" || layer === "frame" ? "printed" : layer === "screw" ? "screw" : "bought",
    purpose: `Made up: ${name.toLowerCase()}.`, material: "", maker: "", grams: 20, price: null, link: "",
    shape: { truth, link: "", tolerance: truth === "maker file" ? null : 1, note: "" },
    box: [side(Math.min), side(Math.max)], held_by: [], decided: true, ports: [], ...rest,
  };
  parts.push({ part, solids });
}
const port = (name: string, at: Vec, out: Vec): Port => ({ name, at, out, plug: "JST-PH 2-pin", pins: ["+", "−"] });
const joint = (name: string, at: Vec, axis: Vec, min: number, max: number, stand = 0): Joint => ({ name, at, axis, min, max, stand });

const WHITE = "#e6e5e0", BLACK = "#17181a", GREEN = "#1f5a34";

// The body: two covers around a frame, with a battery and a computer inside
add("chest", "Chest", "trunk", "body", "shell", [1, 0, 0], 2, [box([45, -45, 0], [49, 45, 90], WHITE), box([5, 41, 0], [45, 45, 90], WHITE), box([5, -45, 0], [45, -41, 90], WHITE)],
  { held_by: ["chest_screw_1", "chest_screw_2"], material: "PLA" });
add("back", "Back", "trunk", "body", "shell", [-1, 0, 0], 2, [box([-49, -45, 0], [-45, 45, 90], WHITE), box([-45, 41, 0], [5, 45, 90], WHITE), box([-45, -45, 0], [5, -41, 90], WHITE)]);
for (const [n, y] of [[1, 20], [2, -20]] as const) {
  add(`chest_screw_${n}`, "M3 x 8 screw", "trunk", "body", "screw", [1, 0, 0], 1, [box([43, y - 1.5, 43.5], [49.5, y + 1.5, 46.5], "#8d9096", { metal: true }), box([49.5, y - 3, 42], [51.5, y + 3, 48], "#8d9096", { metal: true })], { grams: 0.5, truth: "maker drawing" });
}
add("deck", "Deck", "trunk", "body", "frame", [0, 0, -1], 9, [box([-40, -40, 2], [44, 40, 6], BLACK)]);
add("deck_insert", "M3 heat-set insert", "trunk", "body", "screw", [0, 0, -1], 9, [box([20, 30, 4], [24, 34, 8], "#c9a14a", { metal: true })], { grams: 0.5, held_by: ["deck"] });
add("battery", "Battery", "trunk", "body", "electronics", [-1, 0, 0], 4, [box([-38, -20, 8], [30, 20, 32], "#2f63c9")], { grams: 155, price: 34.5, ports: [port("power", [-38, 0, 20], [-1, 0, 0])], truth: "estimated", link: "https://example.com/battery" });
add("computer", "Computer", "trunk", "body", "electronics", [0, 0, 1], 3, [box([-30, -25, 50], [35, 25, 52], GREEN), box([-8, -8, 52], [8, 8, 55], BLACK), box([25, -6, 52], [37, 6, 57], "#b9bdc4", { metal: true })],
  { price: 60, ports: [port("power", [-30, 0, 51], [-1, 0, 0]), port("camera", [35, 0, 53], [1, 0, 0])], truth: "maker drawing", decided: false });
// The head, on a neck that nods
add("neck_servo", "Neck servo", "trunk", "neck", "servo", [0, 0, 1], 5, [box([-10, -22, 84], [15, 22, 100], BLACK)]);
add("neck_link", "Neck link", "head", "neck", "frame", [0, 0, 1], 4, [box([-8, -4, 101], [12, 4, 128], BLACK)]);
add("hood", "Head hood", "head", "head", "shell", [0, 0, 1], 1, [box([-50, -50, 180], [60, 50, 184], WHITE), box([-50, 46, 136], [60, 50, 180], WHITE), box([-50, -50, 136], [60, -46, 180], WHITE)]);
add("floor", "Head floor", "head", "head", "shell", [0, 0, -1], 4, [box([-50, -50, 130], [60, 50, 134], BLACK)]);
add("tilt_servo", "Tilt servo", "head", "head", "servo", [0, 0, 1], 3, [box([0, -12, 136], [40, 12, 160], BLACK)], { truth: "maker drawing" });
add("camera", "Camera", "head", "head", "electronics", [1, 0, 0], 2, [box([37, -14, 142], [48, 14, 170], "#5a2b83"), box([48, -5, 151], [56, 5, 161], BLACK)], { price: 25, ports: [port("data", [40, 0, 170], [0, 0, 1])], truth: "placeholder" });
add("eye", "Eye", "head", "head", "electronics", [1, 0, 0], 2, [box([50, 20, 148], [58, 40, 168], "#7fd4ff", { glows: true })], { truth: "placeholder" });
add("antenna", "Left antenna", "left_antenna", "antennas", "shell", [0, 0, 1], 1, [rod([-40, 40, 185], 1.5, 90, BLACK)]);
// Two legs
const bodies: RobotFile["bodies"] = [
  { id: "trunk", parent: null, joint: null },
  { id: "left_antenna", parent: "head", joint: joint("left_antenna", [-40, 40, 185], [0, -1, 0], -45, 45) },
  { id: "head", parent: "trunk", joint: joint("head_pitch", [2, 0, 102], [0, 1, 0], -30, 40, 5) },
];
for (const [side, s] of [["left", 1], ["right", -1]] as const) {
  const y = 60 * s;
  bodies.push({ id: `${side}_thigh`, parent: "trunk", joint: joint(`${side}_hip_pitch`, [0, y, 20], [0, 1, 0], -70, 70, -25) }, { id: `${side}_shin`, parent: `${side}_thigh`, joint: joint(`${side}_knee`, [0, y, -50], [0, 1, 0], 0, 90, 50) },
    { id: `${side}_foot`, parent: `${side}_shin`, joint: joint(`${side}_ankle`, [0, y, -120], [0, 1, 0], -50, 50, -25) });
  const wide = (low: Vec, high: Vec, color: string) => box([low[0], y + low[1], low[2]], [high[0], y + high[1], high[2]], color);
  add(`${side}_hip_servo`, `${side === "left" ? "Left" : "Right"} hip servo`, `${side}_thigh`, `${side} leg`, "servo", [0, s, 0], 4, [wide([-12, -11, 8], [12, 11, 40], BLACK)]);
  add(`${side}_thigh_plate`, "Thigh plate", `${side}_thigh`, `${side} leg`, "frame", [0, s, 0], 3, [wide([-9, 12, -58], [9, 15, 38], BLACK)]);
  add(`${side}_thigh_cover`, "Thigh cover", `${side}_thigh`, `${side} leg`, "shell", [0, s, 0], 1, [wide([-18, 16, -60], [18, 20, 44], WHITE)]);
  add(`${side}_shin`, "Shin", `${side}_shin`, `${side} leg`, "frame", [0, s, 0], 2, [wide([-8, -9, -118], [8, 9, -46], BLACK)]);
  add(`${side}_foot`, "Foot", `${side}_foot`, `${side} leg`, "shell", [0, 0, -1], 1, [wide([-30, -16, -138], [48, 16, -121], WHITE)]);
}

const file: RobotFile = {
  units: "mm", sample: true, bodies, parts: parts.map(({ part }) => part),
  wires: [
    { id: "battery_wire", name: "Battery to computer", from: "battery.power", to: "computer.power", path: [["trunk", -38, 0, 20], ["trunk", -42, 0, 34], ["trunk", -30, 0, 51]], d: 2.4, flat: null, color: "#d92027", carries: "11.1 V", gauge: "18 AWG", length: 45, price: null, link: "" },
    { id: "camera_cable", name: "Camera cable", from: "camera.data", to: "computer.camera", path: [["head", 40, 0, 170], ["head", 25, 0, 174], ["head", -20, 0, 150], ["trunk", -20, 0, 84], ["trunk", 38, 30, 70], ["trunk", 35, 0, 53]], d: 1, flat: [11, 0.4], color: "#c9ccd3", carries: "pictures", gauge: "", length: 230, price: 4, link: "" },
  ],
  clashes: [
    { a: "camera", b: "tilt_servo", gap: -3, at: [38.5, 0, 151], ok: false, note: "Made up: the camera sits 3 mm into the servo." },
    { a: "battery", b: "deck", gap: 2, at: [0, 0, 7], ok: false, note: "" },
    { a: "chest", b: "back", gap: 0, at: [5, 43, 45], ok: true, note: "" },
  ],
  steps: [
    { title: "Press in the insert", text: "With a soldering iron.", tool: "soldering iron", adds: ["deck_insert"] },
    { title: "Fill the body", text: "Battery first, then the computer.", tool: "", adds: ["deck", "battery", "computer", "battery_wire", "neck_servo"] },
    { title: "Add the legs", text: "One on each side.", tool: "2 mm hex key", adds: parts.map(({ part }) => part.id).filter((id) => /^(left|right)_/.test(id)) },
    { title: "Close it up", text: "Head and covers.", tool: "2 mm hex key", adds: ["neck_link", "floor", "tilt_servo", "camera", "eye", "camera_cable", "hood", "antenna", "chest", "back", "chest_screw_1", "chest_screw_2"] },
  ],
};

// --- sheet.json: a short list, the same three steps, and a cable

const row = (id: string, name: string, group: string, more: Partial<Row>): Row => ({
  id, name, group, why: `Made up: ${name.toLowerCase()}.`, note: "", flag: "", optional: false, many: "1", buy: "", cost: 0, each: null, how: "page", shop: "Shop A", shops: [], code: "",
  link: `https://example.com/${id}`, read: "2026-12-30", also: null, copy: `1 x ${name}`, parts: [], wires: [], with: [], ...more,
});
const named = (...ids: string[]) => ids.map((id) => parts.find(({ part }) => part.id === id)!.part.name);
const sheet: Sheet = {
  state: "Bob v0.0.0", notes: ["Made up, every number of it. **Mind this:** [the rules](https://example.com/rules)."],
  sums: { robot: 190, tools: 12, ships: 14, shops: 2, all: 216, guessed: 12, optional: 5 }, sums_notes: { ships: "Mostly a guess", all: "Without tax." }, prices: "Prices in US dollars.",
  rows: [
    row("hip-servo", "Hip servo", "Servos", { many: "2", buy: "one pack of 2", cost: 30, parts: ["left_hip_servo", "right_hip_servo"], with: ["chest_screw_1"], copy: "2 x Hip servo", also: { shop: "Shop C", link: "https://example.com/other", price: 17 } }),
    row("battery", "Battery", "Electronics", { cost: 100, each: 50, many: "2", shop: "Shop B", parts: ["battery"], note: "Only this one.", flag: "You may have this" }),
    row("computer", "Computer", "Electronics", { cost: 60, each: 60, parts: ["computer"] }),
    row("camera-cable", "Camera cable", "Wires", { flag: "No price yet", shop: "", how: "", read: null, link: "", wires: ["camera_cable"] }),
    row("iron", "Soldering iron", "Tools", { cost: 12, how: "guess", read: null }),
    row("spare", "Spare servo", "Spares", { cost: 5, optional: true }),
  ],
  groups: [{ name: "Servos", cost: 30 }, { name: "Electronics", cost: 160 }, { name: "Wires", cost: 0 }, { name: "Tools", cost: 12 }, { name: "Spares", cost: 5 }],
  shops: [{ name: "Shop B", spent: 100, unknown: false, ships: 7, words: "$7.00", guess: true, notes: [] }, { name: "Shop A", spent: 102, unknown: false, ships: 7, words: "$7.00", guess: false, notes: ["Order here last."] }],
  shops_note: "Few on purpose.",
  safety: [{ title: "Only this charger", text: "Made up. [Read more](https://example.com/battery)." }],
  checks: { note: "One is enough.", list: [{ name: "Does it fit?", how: "Try it.", goal: "it fits", link: "https://example.com/fit" }] },
  wiring: { note: "Made up.", alt: "Two boxes and a wire", width: 320, height: 200, full: "https://example.com/wiring" },
  labels: { note: "Before a cable goes in.", missing: "", list: [{ number: 1, cable: "Camera cable", ends: ["Computer, camera", "Camera, data"], cut: 230, own: null, wire: "camera_cable" }] },
  steps: { note: "First [label the cables](#labels).", list: file.steps.map(({ title, text, tool, adds }, k) => ({
    id: title.toLowerCase().replaceAll(" ", "-"), title, bench: k > 1 ? "All together" : "The body, on the bench", start: text, more: k ? "" : "Mind the plugs.", tool, alone: "", versions: "Sample v1",
    parts: [...new Set(named(...adds.filter((id) => !/wire|cable/.test(id))))], adds,
  })) },
  questions: [{ ask: "Is it heavy?", why: "Nobody knows." }],
};

// --- stress.json: two frame parts, each more loaded toward one end. The other shin is the mirror image, and the deck has no numbers

const BOX = 2;
const loaded: number[] = [];
/** How loaded a part is: `share` for a spot from 0 to 1 along z, in each kind of moment. */
function stressed(id: string, share: (z: number) => [number, number, number, number], kinds: [Strength, Strength, Strength, Strength], more: Partial<StressMap> = {}): StressMap {
  const [low, high] = parts.find(({ part }) => part.id === id)!.part.box;
  const first = low.map((side) => Math.floor(side / BOX) - 2) as Vec;
  const size = high.map((side, k) => Math.ceil(side / BOX) + 2 - first[k]!) as Vec;
  for (const kind of [0, 1, 2, 3]) {
    for (let z = 0; z < size[2]; z++) {
      const at = Math.min(1, Math.max(0, ((z + 0.5 + first[2]) * BOX - low[2]) / (high[2] - low[2])));
      loaded.push(...Array(size[0] * size[1]).fill(1 + Math.round(share(at)[kind]! * 100)));
    }
  }
  const [walk, getup, fall, stall] = kinds;
  return { first, size, version: "sample v1", when: "2026-12-31", commit: "0000000", kinds: { walk, getup, fall, stall }, worst: "fall", falls: "falls-0", old: [], ...more };
}
const maps = [
  stressed("neck_link", (z) => [z / 4, z / 2, z, 0], [{ holds: 4, needs: 2, at: [2, 0, 128], on: "neck_link" }, { holds: 2.1, needs: 2, at: [2, 0, 128], on: "neck_link" }, { holds: 1.4, needs: 1.5, at: [2, 4, 128], on: "neck_link", hardest: 1, hardest_needs: 1.2 }, { holds: 1000, needs: 1.5, at: [2, 0, 128], on: "neck_link" }]),
  stressed("left_shin", (z) => [1 - z, 0.2, (1 - z) / 2, 0.1], [{ holds: 2.2, needs: 1.3, at: [8, 60, -118], on: "left_shin" }, { holds: 5, needs: 2, at: [8, 60, -118], on: "left_shin" }, { holds: 2, needs: 1.5, at: [8, 69, -118], on: "left_shin" }, { holds: 10, needs: 1.5, at: [8, 60, -118], on: "left_shin" }], { old: ["loads"] }),
];
const stress: StressFile = {
  box: BOX, fine: 100, doubt: "**Made up:** every number of it.", maps, without: ["deck"], data: gzipSync(Uint8Array.from(loaded)).toString("base64"),
  parts: { neck_link: { map: 0, mirrored: false }, left_shin: { map: 1, mirrored: false }, right_shin: { map: 1, mirrored: true } },
};

// --- robot.glb: one node per part, one piece per solid

const chunks: Buffer[] = [];
let size = 0;
const bufferViews: object[] = [], accessors: object[] = [], materials: object[] = [];
function put(data: Float32Array | Uint16Array, target: number, more: object) {
  const bytes = Buffer.from(data.buffer);
  bufferViews.push({ buffer: 0, byteOffset: size, byteLength: bytes.length, target });
  const padded = Buffer.concat([bytes, Buffer.alloc((4 - (bytes.length % 4)) % 4)]);
  chunks.push(padded);
  size += padded.length;
  return accessors.push({ bufferView: bufferViews.length - 1, ...more }) - 1;
}
const linear = (color: string) => [1, 3, 5].map((k) => {
  const c = parseInt(color.slice(k, k + 2), 16) / 255;
  return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
});
const meshes = parts.map(({ part, solids }) => ({
  name: part.id,
  primitives: solids.map(({ points, normals, faces, color, metal, glows }) => {
    const count = points.length / 3;
    const ends = (pick: (...values: number[]) => number) => [0, 1, 2].map((k) => pick(...points.filter((_, n) => n % 3 === k)));
    materials.push({ pbrMetallicRoughness: { baseColorFactor: [...linear(color), 1], metallicFactor: metal ? 0.9 : 0, roughnessFactor: 0.5 }, ...(glows && { emissiveFactor: linear(color) }) });
    return {
      attributes: { POSITION: put(new Float32Array(points), 34962, { componentType: 5126, count, type: "VEC3", min: ends(Math.min), max: ends(Math.max) }), NORMAL: put(new Float32Array(normals), 34962, { componentType: 5126, count, type: "VEC3" }) },
      indices: put(new Uint16Array(faces), 34963, { componentType: 5123, count: faces.length, type: "SCALAR" }),
      material: materials.length - 1,
    };
  }),
}));
const text = JSON.stringify({ asset: { version: "2.0" }, scene: 0, scenes: [{ nodes: parts.map((_, k) => k) }], nodes: parts.map(({ part }, mesh) => ({ name: part.id, mesh })), meshes, materials, accessors, bufferViews, buffers: [{ byteLength: size }] });
const json = Buffer.from(text.padEnd(Math.ceil(text.length / 4) * 4));
const head = (...numbers: number[]) => Buffer.from(new Uint32Array(numbers).buffer);
const glb = Buffer.concat([head(0x46546c67, 2, 28 + json.length + size), head(json.length, 0x4e4f534a), json, head(size, 0x004e4942), ...chunks]);

const folder = process.argv[2];
if (folder) {
  mkdirSync(folder, { recursive: true });
  writeFileSync(join(folder, "robot.json"), JSON.stringify(file));
  writeFileSync(join(folder, "robot.glb"), glb);
  writeFileSync(join(folder, "stress.json"), JSON.stringify(stress));
  writeFileSync(join(folder, "sheet.json"), JSON.stringify(sheet));
  writeFileSync(join(folder, "wiring.webp"), Buffer.from("UklGRhYAAABXRUJQVlA4TAoAAAAvAAAAAEX/I/of", "base64"));
}
export { file };
