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

/** A shape nobody has checked against the real part or its drawing. */
export const isGuess = (part: Part) =>
  part.shape.truth === "estimated" || part.shape.truth === "placeholder";
