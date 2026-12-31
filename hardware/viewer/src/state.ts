// What the viewer shows, and undo. A state is never changed, only replaced.

import type { Layer, Vec } from "./format.ts";
import type { Angles } from "./pose.ts";

export type Cut = { on: boolean; at: number; flip: boolean }; // `at` in mm along its axis
export type Showing = "solid" | "ghost" | "hidden";

export type State = {
  angles: Angles;
  hidden: ReadonlySet<string>;
  ghosts: ReadonlySet<string>;
  layers: Readonly<Partial<Record<Layer, "ghost" | "hidden">>>;
  /** Show only these. The rest is a ghost or gone. With `most`, only those are solid, and the others of these are ghosts too. */
  focus: { ids: ReadonlySet<string>; rest: "ghost" | "hidden"; most?: ReadonlySet<string> } | null;
  /** Show only shapes that are guesses. */
  guesses: boolean;
  /** Parts pulled off by hand, in the frame of the body they sit on. */
  moved: Readonly<Record<string, Vec>>;
  /** How far each area is taken apart, 0 to 1, and how far the areas are from each other. */
  apart: Readonly<Record<string, number>>;
  spread: number;
  cuts: readonly [Cut, Cut, Cut];
};

export const start = (angles: Angles): State => ({
  angles,
  hidden: new Set(),
  ghosts: new Set(),
  layers: {},
  focus: null,
  guesses: false,
  moved: {},
  apart: {},
  spread: 0,
  cuts: [{ on: false, at: 0, flip: false }, { on: false, at: 0, flip: false }, { on: false, at: 0, flip: false }],
});

export const withId = (set: ReadonlySet<string>, id: string, on: boolean): ReadonlySet<string> => {
  const next = new Set(set);
  if (on) next.add(id);
  else next.delete(id);
  return next;
};

export class History {
  now: State;
  private past: State[] = [];
  private future: State[] = [];
  /** What the last change was. Changes of the same kind in a row, such as a slider's, undo as one. */
  private kind = "";

  private readonly changed: () => void;

  constructor(first: State, changed: () => void) {
    this.changed = changed;
    this.now = first;
  }
  set(change: Partial<State>, kind = "") {
    if (!kind || kind !== this.kind) {
      this.past.push(this.now);
      if (this.past.length > 200) this.past.shift();
    }
    this.kind = kind;
    this.future = [];
    this.now = { ...this.now, ...change };
    this.changed();
  }
  /** The next change starts a new undo step, even if it is of the same kind. */
  settle() {
    this.kind = "";
  }
  get canUndo() {
    return this.past.length > 0;
  }
  get canRedo() {
    return this.future.length > 0;
  }
  undo() {
    this.go(this.past, this.future);
  }
  redo() {
    this.go(this.future, this.past);
  }
  private go(from: State[], to: State[]) {
    const next = from.pop();
    if (!next) return;
    to.push(this.now);
    this.now = next;
    this.kind = "";
    this.changed();
  }
}
