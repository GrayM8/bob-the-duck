// The camera: walks around a point on the robot.

import { Vector3 } from "three";
import type { Box3, PerspectiveCamera } from "three";

/** Degrees around the robot from straight ahead toward its left, and up. */
export const VIEWS = {
  start: [38, 14], front: [0, 4], left: [90, 4], back: [180, 4], right: [-90, 4], top: [0, 89.5], below: [0, -89.5],
} as const;
export type ViewName = keyof typeof VIEWS;
export type Insets = { left: number; right: number; top: number; bottom: number };

const RAD = Math.PI / 180;
/** The eight corners of a box. */
export const corners = ({ min, max }: Box3, into: Vector3[] = []) => {
  for (let k = 0; k < 8; k++) into.push(new Vector3(k & 1 ? max.x : min.x, k & 2 ? max.y : min.y, k & 4 ? max.z : min.z));
  return into;
};

/** From where most of several things can be seen beside each other: degrees around and up. things: the corners of each. */
export function clearest(things: Vector3[][]): { around: number; up: number } {
  const CELLS = 48;
  const all = things.flat(), cells = new Uint8Array(CELLS * CELLS);
  let best = { around: 38, up: 14, worth: -1 };
  for (const up of [14, 40, -20]) {
    for (let turn = 0; turn < 360; turn += 30) {
      const around = 38 + turn, [a, b] = [around * RAD, up * RAD];
      const side = new Vector3(-Math.sin(a), Math.cos(a), 0), high = new Vector3(-Math.cos(a) * Math.sin(b), -Math.sin(a) * Math.sin(b), Math.cos(b));
      const xs = all.map((point) => point.dot(side)), ys = all.map((point) => point.dot(high));
      const [left, low] = [Math.min(...xs), Math.min(...ys)];
      const size = Math.max(Math.max(...xs) - left, Math.max(...ys) - low, 1) / CELLS;
      cells.fill(0);
      let from = 0, seen = 0;
      for (const { length } of things) {
        const x = xs.slice(from, from + length).map((one) => Math.floor((one - left) / size)), y = ys.slice(from, from + length).map((one) => Math.floor((one - low) / size));
        from += length;
        for (let k = Math.min(...x); k <= Math.min(CELLS - 1, Math.max(...x)); k++) for (let n = Math.min(...y); n <= Math.min(CELLS - 1, Math.max(...y)); n++) cells[k * CELLS + n] = 1;
      }
      for (const cell of cells) seen += cell;
      // The area they cover, and a little for the usual view from the front
      const worth = seen * size * size * (1 + 0.15 * Math.cos(turn * RAD)) * (up === 14 ? 1.1 : up > 0 ? 1.05 : 1);
      if (worth > best.worth) best = { around, up, worth };
    }
  }
  return best;
}

type Spot = { at: Vector3; around: number; up: number; far: number };

export class View {
  private goal: Spot = { at: new Vector3(), around: 38, up: 14, far: 1000 };
  private now: Spot = { at: new Vector3(), around: 38, up: 14, far: 1000 };
  /** Room that panels take from the picture, in pixels. */
  private insets: Insets = { left: 0, right: 0, top: 0, bottom: 0 };
  private shown: Insets = { left: 0, right: 0, top: 0, bottom: 0 };
  width = 1;
  height = 1;
  calm = false; // no gliding
  private jump = true;
  /** The whole robot fills the picture, and nobody has zoomed or moved since. */
  private whole = false;

  readonly camera: PerspectiveCamera;

  constructor(camera: PerspectiveCamera) {
    this.camera = camera;
  }

  orbit(x: number, y: number) {
    this.goal.around -= x * 0.35;
    this.goal.up = Math.min(89.5, Math.max(-89.5, this.goal.up + y * 0.35));
  }
  pan(x: number, y: number) {
    this.whole = false;
    const scale = this.scale();
    const { elements } = this.camera.matrixWorld;
    const side = new Vector3(elements[0], elements[1], elements[2]), up = new Vector3(elements[4], elements[5], elements[6]);
    this.goal.at.addScaledVector(side, -x * scale).addScaledVector(up, y * scale);
  }
  /** Closer when `by` is below 1, toward the pixel at (x, y). */
  zoom(by: number, x = this.width / 2, y = this.height / 2) {
    const far = Math.min(8000, Math.max(30, this.goal.far * by));
    const real = far / this.goal.far;
    const { left, right, top, bottom } = this.insets;
    const dx = x - (left + this.width - right) / 2, dy = y - (top + this.height - bottom) / 2;
    this.pan(-dx * (1 - real), -dy * (1 - real));
    this.goal.far = far;
    this.whole = false;
  }
  /** How many mm one pixel is, at the point the camera looks at. */
  scale() {
    return (2 * this.goal.far * Math.tan((this.camera.fov / 2) * RAD)) / this.height;
  }
  /** Follows a robot that grows or shrinks as it comes apart. */
  follow(from: Box3, to: Box3, points: Vector3[]) {
    if (from.isEmpty() || to.isEmpty()) return;
    const by = this.fit(corners(to)).far / this.fit(corners(from)).far;
    const before = from.getCenter(new Vector3()), after = to.getCenter(new Vector3());
    for (const spot of [this.goal, this.now]) {
      spot.far = Math.min(8000, Math.max(30, spot.far * by));
      spot.at.sub(before).multiplyScalar(by).add(after);
    }
    if (this.whole) this.frame(points);
  }
  turn(name: ViewName) {
    this.turnTo(...(VIEWS[name] as unknown as [number, number]));
  }
  /** Where one looks from: degrees around and up, and how far away. */
  get from() {
    return { around: this.goal.around, up: this.goal.up, far: this.goal.far };
  }
  turnTo(around: number, up: number) {
    // The short way around
    this.goal.around = this.now.around + ((((around - this.now.around) % 360) + 540) % 360) - 180;
    this.goal.up = up;
  }
  /** Moves so that these points fill the free part of the picture. */
  frame(points: Vector3[], room = 1.05) {
    if (!points.length) return;
    this.whole = room < 1.1;
    const { at, far } = this.fit(points, room);
    this.goal.at.copy(at);
    this.goal.far = Math.min(8000, Math.max(30, far));
  }
  /** Where to look, and from how far, to see all of these points. */
  private fit(points: Vector3[], room = 1.05): { at: Vector3; far: number } {
    const around = this.goal.around * RAD, up = this.goal.up * RAD;
    const back = new Vector3(Math.cos(around) * Math.cos(up), Math.sin(around) * Math.cos(up), Math.sin(up));
    const side = new Vector3(-Math.sin(around), Math.cos(around), 0);
    const high = new Vector3().crossVectors(back, side);
    const { left, right, top, bottom } = this.insets;
    const tall = Math.tan((this.camera.fov / 2) * RAD);
    const freeX = (tall * Math.max(80, this.width - left - right)) / this.height / room;
    const freeY = (tall * Math.max(80, this.height - top - bottom)) / this.height / room;
    const spots = points.map((point) => ({ x: point.dot(side), y: point.dot(high), near: point.dot(back) }));
    const middle = (values: number[]) => (Math.min(...values) + Math.max(...values)) / 2;
    let x = middle(spots.map((spot) => spot.x)), y = middle(spots.map((spot) => spot.y));
    const near = middle(spots.map((spot) => spot.near));
    let far = 0;
    for (let k = 0; k < 4; k++) {
      far = Math.max(...spots.map((spot) => spot.near - near + Math.max(Math.abs(spot.x - x) / freeX, Math.abs(spot.y - y) / freeY)));
      // What is closer looks bigger, so the middle of the picture is not quite the middle of the points
      x += middle(spots.map((spot) => (spot.x - x) / (far + near - spot.near))) * far;
      y += middle(spots.map((spot) => (spot.y - y) / (far + near - spot.near))) * far;
    }
    const at = new Vector3().addScaledVector(side, x).addScaledVector(high, y).addScaledVector(back, near);
    return { at, far };
  }
  inset(insets: Insets, points: Vector3[]) {
    this.insets = insets;
    if (this.whole) this.frame(points);
  }
  /** No gliding for the next step. */
  cutTo() {
    this.jump = true;
  }
  /** Moves the camera along. True while it still moves. */
  step(dt: number): boolean {
    const share = this.jump || this.calm ? 1 : 1 - Math.exp(-dt * 11);
    this.jump = false;
    const { now, goal, shown, insets } = this;
    let moves = false;
    const ease = (a: number, b: number, small: number) => {
      if (Math.abs(b - a) < small) return b;
      moves = true;
      return a + (b - a) * share;
    };
    const small = goal.far * 0.00015;
    now.around = ease(now.around, goal.around, 0.02);
    now.up = ease(now.up, goal.up, 0.02);
    now.far = ease(now.far, goal.far, small);
    now.at.set(ease(now.at.x, goal.at.x, small), ease(now.at.y, goal.at.y, small), ease(now.at.z, goal.at.z, small));
    for (const k of ["left", "right", "top", "bottom"] as const) shown[k] = ease(shown[k], insets[k], 0.4);
    this.place();
    return moves;
  }
  private place() {
    const { camera, now, shown } = this;
    const around = now.around * RAD, up = now.up * RAD;
    camera.position.set(Math.cos(around) * Math.cos(up), Math.sin(around) * Math.cos(up), Math.sin(up)).multiplyScalar(now.far).add(now.at);
    camera.near = Math.max(1, now.far * 0.03);
    camera.far = now.far * 12 + 6000;
    camera.aspect = this.width / this.height;
    // Shift the picture so that what the camera looks at sits in the middle of the free part
    const x = (shown.left - shown.right) / 2, y = (shown.top - shown.bottom) / 2;
    camera.setViewOffset(this.width, this.height, -x, -y, this.width, this.height);
    camera.lookAt(now.at);
    camera.updateMatrixWorld();
  }
}
