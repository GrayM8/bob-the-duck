// What robot.json holds. hardware/model/README.md describes it.

export type Vec = [number, number, number];
export type Truth = "maker file" | "maker drawing" | "measured" | "estimated" | "placeholder";
export const LAYERS = ["shell", "frame", "servo", "electronics", "wire", "screw"] as const;
export type Layer = (typeof LAYERS)[number];

export type Joint = {
  name: string;
  at: Vec;
  axis: Vec;
  min: number;
  max: number;
  /** Its angle when the robot stands. */
  stand?: number;
};
export type Body = { id: string; parent: string | null; joint: Joint | null };
export type Port = { name: string; at: Vec; out: Vec; plug: string; pins: string[] };

export type Part = {
  id: string;
  name: string;
  area: string;
  body: string;
  layer: Layer;
  kind: "printed" | "bought" | "wire" | "screw";
  purpose: string;
  material: string;
  /** Which versions it belongs to, from docs/versions.json: "Head v4.1, face v6". */
  version?: string;
  maker: string;
  grams: number;
  price: number | null;
  link: string;
  shape: { truth: Truth; link: string; tolerance: number | null; note: string };
  box: [Vec, Vec];
  pull: Vec;
  order: number;
  held_by: string[];
  decided: boolean;
  ports: Port[];
};

export type Wire = {
  id: string;
  name: string;
  from: string;
  to: string;
  /** Each point with the body it moves with. */
  path: [string, number, number, number][];
  /** Loose bits at one or two joints: points from number `first` on have other places at each of these angles.
   *  With two joints the second one's angles run faster. */
  loops?: { joints: string[]; first: number; angles: number[][]; points: [number, number, number][][] }[];
  /** Which way a flat cable's thin side faces, at some of the points. In between it twists evenly. */
  thin?: [number, number, number, number][];
  d: number;
  flat: [number, number] | null;
  color: string;
  carries: string;
  gauge: string;
  version?: string;
  length: number;
  price: number | null;
  link: string;
  /** False while its way is only an idea. */
  decided?: boolean;
};

export type Clash = {
  a: string;
  b: string;
  /** Below 0 they overlap. */
  gap: number;
  /** Where to look, with the joints turned as in `pose`. */
  at: Vec;
  ok: boolean;
  note: string;
  /** Joint angles in degrees. Without it, they clash at rest. */
  pose?: Record<string, number>;
};
/** Something only a real part can tell, and the pairs of parts that depend on it: both ids, the gap as drawn, a note. */
export type Question = { ask: string; why: string; pairs: [string, string, number, string][] };
export type Step = { title: string; text: string; tool: string; adds: string[] };

export type RobotFile = {
  units: "mm";
  /** Made-up data for trying out the viewer. */
  sample?: boolean;
  bodies: Body[];
  parts: Part[];
  wires: Wire[];
  clashes: Clash[];
  questions?: Question[];
  steps: Step[];
};

/** The kinds of moments that load the frame, in the order of the numbers in stress.json. */
export const KINDS = ["walk", "getup", "fall", "stall"] as const;
export type Kind = (typeof KINDS)[number];
/** How many times it holds what a kind of moment brings, how many times it should, and its weakest spot: where, and on which of the
 *  parts that were calculated in one piece. In falls `holds` counts
 *  for 99 of 100, and the hardest one has a number of its own. */
export type Strength = { holds: number; needs: number; at: Vec; on: string; hardest?: number; hardest_needs?: number };
/** One frame part as it was calculated. Its numbers are for boxes of space, `size` of them from number `first` on. */
export type StressMap = {
  first: Vec;
  size: Vec;
  version: string;
  when: string;
  commit: string;
  kinds: Record<Kind, Strength>;
  /** The kind that decides. */
  worst: Kind;
  /** Which recording of his falls, such as falls-2. */
  falls?: string;
  /** Why its numbers are out of date: the part has another shape now, or has to carry something else. */
  old: ("shape" | "loads")[];
};
/** What stress.json holds. hardware/model/stress_map.py writes it. */
export type StressFile = {
  /** How wide a box is, in mm. */
  box: number;
  /** A box holds 1 for nothing and 1 + fine where the plastic cracks. 0 is outside of the part. */
  fine: number;
  /** Why all of these numbers may be wrong, as a sentence, or nothing. */
  doubt: Text;
  maps: StressMap[];
  parts: Record<string, { map: number; mirrored: boolean }>;
  /** Frame parts without any numbers so far. */
  without: string[];
  /** All boxes, one byte each, zipped, in base64: x runs fastest, then y, z, the kind and the map. */
  data: string;
};

/** A shape nobody has checked against the real part or its drawing. */
export const isGuess = (part: Part) =>
  part.shape.truth === "estimated" || part.shape.truth === "placeholder";

// --- sheet.json: what to buy, how he goes together, and his wires. hardware/build-page/facts.py writes it.

/** Words that may hold [links](https://...) and **bold** ones. */
export type Text = string;
/** One line of the shopping list. */
export type Row = {
  id: string;
  group: string;
  name: string;
  why: string;
  note: string;
  /** What to know before buying it: "No price yet". */
  flag: string;
  optional: boolean;
  /** "14", "340 g" or "3.2 m". */
  many: string;
  /** Which packs: "1 pack of 50 and 2 single", or nothing. */
  buy: string;
  cost: number;
  each: number | null;
  /** Where the price comes from. */
  how: "page" | "search" | "ours" | "guess" | "list" | "";
  shop: string;
  shops: string[];
  /** What to look for on a page with many sizes. */
  code: string;
  link: string;
  /** The day of the price: "2026-12-30". */
  read: string | null;
  also: { shop: string; link: string; price: number } | null;
  /** What "Copy what's left" says for it. */
  copy: string;
  /** Ids in robot.json: what it pays for, the wires it's for, and what comes with it. */
  parts: string[];
  wires: string[];
  with: string[];
};
export type Shop = { name: string; spent: number; unknown: boolean; ships: number; words: string; guess: boolean; notes: string[] };
/** One step of building him. Left and right are told together. */
export type SheetStep = {
  id: string;
  title: string;
  /** The heading it stands under. */
  bench: string;
  start: Text;
  more: Text;
  tool: string;
  /** "On the bench", for a step that isn't done on the robot. */
  alone: string;
  versions: string;
  /** Names of the parts that come on. */
  parts: string[];
  adds: string[];
};
/** One cable: its number, where its ends go, and its id in robot.json. `cut`: how long to cut it in mm. A ready-made one stays whole
 *  and has a length of its own. */
export type Label = { number: number; cable: string; ends: [string, string]; cut: number | null; own: number | null; wire: string };
export type Sheet = {
  /** "Bob v0.2.0 with later changes". */
  state: string;
  notes: Text[];
  sums: { robot: number; tools: number; ships: number; shops: number; all: number; guessed: number; optional: number };
  /** What stands below two of the sums. */
  sums_notes: { ships: string; all: string };
  prices: Text;
  rows: Row[];
  /** What each group costs, in the order of the list. */
  groups: { name: string; cost: number }[];
  shops: Shop[];
  shops_note: Text;
  safety: { title: string; text: Text }[];
  checks: { note: Text; list: { name: string; how: string; goal: string; link: string }[] };
  wiring: { note: Text; alt: string; width: number; height: number; full: string };
  labels: { note: Text; missing: string; list: Label[] };
  steps: { note: Text; list: SheetStep[] };
  questions: { ask: string; why: string }[];
};
