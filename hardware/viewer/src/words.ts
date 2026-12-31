// The words and numbers on the page.

import type { Clash, Kind, Part, Strength, StressMap, Wire } from "./format.ts";

export const LAYER_NAMES = {
  shell: "Shell", frame: "Frame", servo: "Servos", electronics: "Electronics", wire: "Wires", screw: "Screws",
} as const;

export const KIND_NAMES = { printed: "3D-printed", bought: "Bought", wire: "Wire", screw: "Screw" } as const;

export const upper = (text: string) => text.charAt(0).toUpperCase() + text.slice(1);

export const many = (count: number, one: string, more = `${one}s`) => `${count.toLocaleString("en-US")} ${count === 1 ? one : more}`;

export function weight(grams: number): string {
  if (grams >= 1000) return `${(grams / 1000).toFixed(2)} kg`;
  return `${grams >= 10 ? Math.round(grams) : Number(grams.toFixed(1))} g`;
}

export const mm = (value: number) => `${Math.abs(value) >= 20 ? Math.round(value) : Number(value.toFixed(1))} mm`;

export const price = (dollars: number) => `$${dollars.toFixed(2)}`;

export function size({ box: [low, high] }: Pick<Part, "box">): string {
  const [x, y, z] = [0, 1, 2].map((k) => high[k]! - low[k]!).map((v) => (v >= 20 ? Math.round(v) : Number(v.toFixed(1))));
  return `${x} × ${y} × ${z} mm`;
}

/** How true a part's shape is, in one short line. */
export function truth({ kind, shape }: Pick<Part, "kind" | "shape">): string {
  switch (shape.truth) {
    case "maker file":
      return kind === "printed" ? "Exact: this is our own design" : "Exact: from the maker's 3D file";
    case "maker drawing":
      return "From the maker's drawing";
    case "measured":
      return "Measured on the real part";
    case "estimated":
      return "An estimate";
    case "placeholder":
      return "A stand-in, not the real shape";
  }
}

export function joint(name: string): string {
  const words = name.replace(/_/g, " ");
  const plain: Record<string, string> = {
    "hip yaw": "hip, turn", "hip roll": "hip, sideways", "hip pitch": "hip, forward and back",
    "neck pitch": "Neck, forward and back", "head pitch": "Head, up and down", "head yaw": "Head, left and right", "head roll": "Head, tilt",
  };
  const [, side, rest] = /^(left|right) (.*)$/.exec(words) ?? [null, "", words];
  const text = plain[rest!] ?? rest!;
  return upper(side ? `${side} ${text}` : text);
}

export const CLASHES = { overlap: "Overlap", way: "In the way", close: "Too close" } as const;
/** A clash is two parts in the same place, a part in the room something else needs, or a tight gap. */
export const clashKind = ({ gap, note }: Pick<Clash, "gap" | "note">): keyof typeof CLASHES =>
  /^In the (room|way)/.test(note) ? "way" : gap < 0 ? "overlap" : "close";

/** What is wrong between two parts. */
export function clash({ gap, ok, note = "" }: Pick<Clash, "gap" | "ok"> & { note?: string }): string {
  if (ok) return gap < 0 ? `${mm(-gap)} overlap, as meant` : gap < 0.05 ? "Touch, as meant" : `${mm(gap)} apart, as meant`;
  if (Math.abs(gap) < 0.05) return "Touch";
  if (gap > 0) return `Only ${mm(gap)} apart`;
  return clashKind({ gap, note }) === "way" ? `${mm(-gap)} in the way` : `${mm(-gap)} overlap`;
}

/** The kinds of moments that load the frame: on a button, and in a sentence. */
export const KINDS: Record<Kind, { name: string; when: string; about: string }> = {
  walk: { name: "Walking", when: "he walks", about: "Walking, turning, looking around, and every shove that he survives." },
  getup: { name: "Getting up", when: "he gets up", about: "Getting up after a fall." },
  fall: { name: "Falling", when: "he falls", about: "Falling over, pushed or by himself, and when the power goes." },
  stall: { name: "Blocked servo", when: "a servo is blocked", about: "A servo pushes its hardest while something holds it." },
};
export const ANY_KIND = "The hardest moment of each spot: walking, getting up, falling or a blocked servo.";

export const times = (value: number) => (value >= 100 ? "far more" : `${value >= 10 ? Math.round(value) : value.toFixed(2)} times`);

/** How strong a part is in one kind of moment, in a sentence. */
export function strength(kind: Kind, { holds, needs, hardest, hardest_needs }: Strength): string {
  const { when } = KINDS[kind];
  if (holds >= 100) return `Hardly anything reaches it when ${when}.`;
  const short = holds < needs || (hardest && hardest_needs && hardest < hardest_needs) ? "Too weak. " : "";
  if (!hardest || !hardest_needs) return `${short}It holds ${times(holds)} what comes when ${when}, and needs ${times(needs)}.`;
  return `${short}It holds ${times(holds)} what comes in 99 of 100 falls, and needs ${times(needs)}. In the hardest one it holds ${times(hardest)}, and needs ${times(hardest_needs)}.`;
}

/** Why the numbers of a part are out of date, or nothing. */
export function outOfDate({ old, version }: Pick<StressMap, "old" | "version">): string {
  if (!old.length) return "";
  const why = [old.includes("shape") && `the part has changed since ${version}`, old.includes("loads") && "he pulls and pushes on it differently by now"].filter(Boolean);
  return `${upper(why.join(", and "))}.`;
}

export const day = (when: string) => new Date(`${when}T12:00:00`).toLocaleDateString("en-US", { month: "long", day: "numeric", year: "numeric" });

/** The pose in which they clash, such as "Left knee at 30°". */
export const poseText = (pose: Record<string, number> = {}) =>
  Object.entries(pose).map(([name, angle]) => `${joint(name)}: ${Math.round(angle)}°`).join("; ");

export const wireKind = ({ flat, d, gauge }: Pick<Wire, "flat" | "d" | "gauge">) =>
  [gauge, flat ? `${mm(flat[0])} wide, flat` : `${mm(d)} thick`].filter(Boolean).join(", ");
