// How the robot comes apart: how far each part moves along its pull direction, and when.

import type { Vec } from "./format.ts";

export type Box = [Vec, Vec];
export type Piece = {
  id: string;
  area: string;
  box: Box;
  pull: Vec;
  order: number;
  held_by: string[];
};
export type Move = {
  /** How far it goes along its pull direction, in mm. */
  far: number;
  /** When it moves, from 0 to 1. */
  from: number;
  to: number;
  /** The part it holds. It rides along when that one moves. */
  rides: string | null;
};
export type Plan = { moves: Map<string, Move>; areas: Map<string, Vec> };

const GAP = 5;
const AREA_GAP = 16;

export const union = (a: Box, b: Box): Box => [
  [Math.min(a[0][0], b[0][0]), Math.min(a[0][1], b[0][1]), Math.min(a[0][2], b[0][2])],
  [Math.max(a[1][0], b[1][0]), Math.max(a[1][1], b[1][1]), Math.max(a[1][2], b[1][2])],
];
export const shift = ([low, high]: Box, by: Vec, far = 1): Box => [
  [low[0] + by[0] * far, low[1] + by[1] * far, low[2] + by[2] * far],
  [high[0] + by[0] * far, high[1] + by[1] * far, high[2] + by[2] * far],
];
const meet = (a: Box, b: Box, gap: number) =>
  [0, 1, 2].every((k) => a[0][k]! < b[1][k]! + gap && b[0][k]! < a[1][k]! + gap);

const unit = (v: Vec): Vec => {
  const long = Math.hypot(...v) || 1;
  return [v[0] / long, v[1] / long, v[2] / long];
};

/** How far `box` must go along `way` until it clears every box in `others`. */
export function clear(box: Box, way: Vec, others: Box[], gap = GAP): number {
  let far = 0;
  for (let tries = 0; tries < 200; tries++) {
    const now = shift(box, way, far);
    const hit = others.find((other) => meet(now, other, gap - 0.01));
    if (!hit) return far;
    let least = Infinity;
    for (const k of [0, 1, 2]) {
      const along = way[k]!;
      if (Math.abs(along) < 0.05) continue;
      const need = along > 0 ? hit[1][k]! + gap - now[0][k]! : now[1][k]! + gap - hit[0][k]!;
      least = Math.min(least, need / Math.abs(along));
    }
    far += least;
  }
  return far;
}

/** The size of the box along a direction. */
const depth = ([low, high]: Box, way: Vec) =>
  [0, 1, 2].reduce((sum, k) => sum + (high[k]! - low[k]!) * Math.abs(way[k]!), 0);

export function plan(pieces: Piece[]): Plan {
  const moves = new Map<string, Move>();
  const byId = new Map(pieces.map((piece) => [piece.id, piece]));
  // Whatever holds one part and nothing holds itself, such as a screw, rides along with it.
  const rides = new Map<string, string>();
  for (const piece of pieces) {
    for (const holder of piece.held_by) {
      const one = byId.get(holder);
      if (one && !one.held_by.length && one.order < piece.order && !rides.has(holder)) rides.set(holder, piece.id);
    }
  }
  const boxes = new Map<string, Box>(); // each area, taken apart
  const areas = new Map<string, Piece[]>();
  for (const piece of pieces) areas.set(piece.area, [...(areas.get(piece.area) ?? []), piece]);

  for (const [area, all] of areas) {
    const slots = [...new Set(all.map((piece) => piece.order))].sort((a, b) => a - b);
    const when = (piece: Piece) => {
      const slot = slots.indexOf(piece.order);
      return { from: slot / (slots.length + 1), to: (slot + 2) / (slots.length + 1) };
    };
    const holders = new Map<string, Piece[]>();
    for (const piece of all) {
      const on = rides.get(piece.id);
      if (!on) continue;
      const way = unit(piece.pull);
      const far = depth(piece.box, way) + GAP + 5;
      moves.set(piece.id, { far, ...when(piece), rides: on });
      holders.set(on, [...(holders.get(on) ?? []), piece]);
    }
    // The last one off stays put. The others make room for it, from the inside out.
    const placed: Box[] = [];
    let whole: Box | null = null;
    for (const piece of all.filter((one) => !rides.has(one.id)).sort((a, b) => b.order - a.order)) {
      const way = unit(piece.pull);
      let box = piece.box;
      for (const holder of holders.get(piece.id) ?? []) {
        box = union(box, shift(holder.box, unit(holder.pull), moves.get(holder.id)!.far));
      }
      const last = piece.order === slots.at(-1);
      let far = clear(piece.box, way, placed);
      if (!last) far = Math.max(far, 12);
      moves.set(piece.id, { far, ...when(piece), rides: null });
      placed.push(shift(piece.box, way, far));
      box = shift(box, way, far);
      whole = whole ? union(whole, box) : box;
    }
    if (whole) boxes.set(area, whole);
  }
  return { moves, areas: spread(areas, boxes) };
}

/** Moves the areas away from each other: legs out to their sides, the neck and head up. */
function spread(areas: Map<string, Piece[]>, boxes: Map<string, Box>): Map<string, Vec> {
  const middle = (area: string): Vec => {
    const box = areas.get(area)!.map((piece) => piece.box).reduce(union);
    return [0, 1, 2].map((k) => (box[0][k]! + box[1][k]!) / 2) as Vec;
  };
  const offsets = new Map<string, Vec>();
  // Antennas stay with the head, or they would need a whole level of their own.
  const names = [...boxes.keys()].filter((area) => area !== "antennas" || !boxes.has("head")).map((area) => ({ area, at: middle(area) }));
  const heart = names.find(({ area }) => area === "body") ?? names[0];
  if (!heart) return offsets;
  offsets.set(heart.area, [0, 0, 0]);
  const placed: Box[] = [boxes.get(heart.area)!];
  const rest = names
    .filter((one) => one !== heart)
    .map(({ area, at }) => {
      const side = /\bleft\b/.test(area) ? 1 : /\bright\b/.test(area) ? -1 : 0;
      const way: Vec = side ? [0, side, 0] : [0, 0, at[2] >= heart.at[2] ? 1 : -1];
      return { area, way, near: Math.hypot(at[0] - heart.at[0], at[1] - heart.at[1], at[2] - heart.at[2]) };
    })
    .sort((a, b) => Math.abs(a.way[1]) - Math.abs(b.way[1]) || a.near - b.near);
  for (const { area, way } of rest) {
    const far = clear(boxes.get(area)!, way, placed, AREA_GAP);
    offsets.set(area, [way[0] * far, way[1] * far, way[2] * far]);
    placed.push(shift(boxes.get(area)!, way, far));
  }
  if (boxes.has("antennas") && offsets.has("head")) offsets.set("antennas", offsets.get("head")!);
  return offsets;
}

/** How far along its way a part is, with a soft start and stop. */
export function progress(move: Move, time: number): number {
  const t = Math.min(1, Math.max(0, (time - move.from) / (move.to - move.from)));
  return t * t * (3 - 2 * t);
}
