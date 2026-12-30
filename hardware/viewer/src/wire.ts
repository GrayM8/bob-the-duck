// A wire as a round or flat tube through its path points.

import { BufferAttribute, BufferGeometry, Color, Vector3 } from "three";
import type { Wire } from "./format.ts";

const PER_SPAN = 9;

/** Which of a loop's shapes to mix for these angles of its joints, and how much of each. The last joint's angles run fastest. */
export function blend(known: number[][], now: number[]): { shape: number; share: number }[] {
  let mix = [{ shape: 0, share: 1 }];
  known.forEach((angles, joint) => {
    const angle = Math.min(angles.at(-1)!, Math.max(angles[0]!, now[joint]!));
    const next = Math.max(1, angles.findIndex((one) => one >= angle));
    const part = (angle - angles[next - 1]!) / (angles[next]! - angles[next - 1]!);
    mix = mix.flatMap(({ shape, share }) => [
      { shape: shape * angles.length + next - 1, share: share * (1 - part) },
      { shape: shape * angles.length + next, share: share * part },
    ]);
  });
  return mix.filter(({ share }) => share > 0);
}

/** Takes the way up along the wire without twisting it. */
function carry(up: Vector3, along: Vector3, first: boolean) {
  if (first) up.set(0, 0, 1).addScaledVector(along, -along.z);
  if (first && up.lengthSq() < 0.05) up.set(1, 0, 0).addScaledVector(along, -along.x);
  up.addScaledVector(along, -up.dot(along)).normalize();
}

export class Tube {
  readonly geometry = new BufferGeometry();
  readonly points: Vector3[];
  /** Where it is known which way a flat cable's thin side faces: the number of the point, and that way. */
  readonly thin: { at: number; side: Vector3 }[];
  private readonly rings: number;
  private readonly sides: number;
  private readonly ring: { x: number; y: number; nx: number; ny: number }[];
  private readonly place: BufferAttribute;
  private readonly normal: BufferAttribute;
  private readonly slopes: Vector3[];

  constructor(wire: Wire) {
    this.points = wire.path.map(() => new Vector3());
    this.thin = (wire.thin ?? []).map(([at]) => ({ at, side: new Vector3() }));
    this.slopes = wire.path.map(() => new Vector3());
    this.rings = (wire.path.length - 1) * PER_SPAN + 1;
    const [wide, thick] = wire.flat ?? [wire.d, wire.d];
    this.sides = wire.flat ? 16 : 10;
    // A flat cable is a rectangle with round corners
    const power = wire.flat ? 0.25 : 1;
    const bend = (v: number, p: number) => Math.sign(v) * Math.abs(v) ** p;
    this.ring = Array.from({ length: this.sides }, (_, k) => {
      const turn = ((k + 0.5) / this.sides) * Math.PI * 2;
      const [c, s] = [Math.cos(turn), Math.sin(turn)];
      const [nx, ny] = [bend(c, 2 - power) / wide, bend(s, 2 - power) / thick];
      const long = Math.hypot(nx, ny);
      return { x: (bend(c, power) * wide) / 2, y: (bend(s, power) * thick) / 2, nx: nx / long, ny: ny / long };
    });
    const { rings, sides } = this;
    const corners = rings * sides + 2 * sides;
    this.place = new BufferAttribute(new Float32Array(corners * 3), 3);
    this.normal = new BufferAttribute(new Float32Array(corners * 3), 3);
    const color = new Color(wire.color).convertLinearToSRGB();
    const paint = new Uint8Array(corners * 4), finish = new Uint8Array(corners * 4);
    for (let k = 0; k < corners; k++) {
      paint.set([color.r * 255, color.g * 255, color.b * 255, 0], k * 4);
      finish.set([120, 0], k * 4);
    }
    const index: number[] = [];
    const cap = (first: number, flip: boolean) => {
      for (let k = 1; k < sides - 1; k++) index.push(first, first + (flip ? k + 1 : k), first + (flip ? k : k + 1));
    };
    cap(rings * sides, true);
    for (let i = 0; i < rings - 1; i++) {
      for (let k = 0; k < sides; k++) {
        const a = i * sides + k, b = i * sides + ((k + 1) % sides);
        index.push(a, b, a + sides, b, b + sides, a + sides);
      }
    }
    cap(rings * sides + sides, false);
    this.geometry.setAttribute("position", this.place);
    this.geometry.setAttribute("normal", this.normal);
    this.geometry.setAttribute("paint", new BufferAttribute(paint, 4, true));
    this.geometry.setAttribute("finish", new BufferAttribute(finish, 4, true));
    this.geometry.setIndex(index);
  }

  /** A point on the wire: 0 is its start and 1 its end. */
  spot(share: number, into: Vector3, along?: Vector3): Vector3 {
    const { points, slopes } = this;
    const t = Math.min(0.99999, Math.max(0, share)) * (points.length - 1);
    const i = Math.floor(t), s = t - i;
    const a = points[i]!, b = points[i + 1]!, m = slopes[i]!, n = slopes[i + 1]!;
    const s2 = s * s, s3 = s2 * s;
    into.set(0, 0, 0)
      .addScaledVector(a, 2 * s3 - 3 * s2 + 1).addScaledVector(m, s3 - 2 * s2 + s)
      .addScaledVector(b, 3 * s2 - 2 * s3).addScaledVector(n, s3 - s2);
    along?.set(0, 0, 0)
      .addScaledVector(a, 6 * s2 - 6 * s).addScaledVector(m, 3 * s2 - 4 * s + 1)
      .addScaledVector(b, 6 * s - 6 * s2).addScaledVector(n, 3 * s2 - 2 * s).normalize();
    return into;
  }

  /** How far the cable is twisted at each ring, in radians, so that its thin side faces the way `thin` says. */
  private twists(): number[] {
    const { thin, rings } = this;
    const at = new Vector3(), last = new Vector3(), along = new Vector3(), up = new Vector3(), across = new Vector3();
    const far: number[] = [], known: { far: number; angle: number }[] = [];
    let next = 0;
    for (let i = 0; i < rings; i++) {
      this.spot(i / (rings - 1), at, along);
      far.push(i ? far[i - 1]! + at.distanceTo(last) : 0);
      last.copy(at);
      carry(up, along, i === 0);
      across.crossVectors(up, along);
      for (; next < thin.length && thin[next]!.at * PER_SPAN <= i; next++) {
        const { side } = thin[next]!, angle = Math.atan2(side.dot(across), side.dot(up));
        const before = known.at(-1)?.angle ?? 0; // both faces are the same, so half a turn doesn't count
        known.push({ far: far[i]!, angle: angle + Math.PI * Math.round((before - angle) / Math.PI) });
      }
    }
    let k = 0;
    return far.map((here) => {
      while (k < known.length - 1 && known[k + 1]!.far < here) k++;
      const a = known[k]!, b = known[k + 1] ?? a;
      const share = b.far > a.far ? Math.min(1, Math.max(0, (here - a.far) / (b.far - a.far))) : 0;
      return a.angle + share * (b.angle - a.angle);
    });
  }

  /** Call after moving `points` and turning `thin`. */
  update() {
    const { points, slopes, rings, sides, ring, place, normal } = this;
    points.forEach((point, i) => {
      const before = points[i - 1] ?? point, after = points[i + 1] ?? point;
      const slope = slopes[i]!.subVectors(after, before);
      const near = Math.min(before === point ? Infinity : before.distanceTo(point), after === point ? Infinity : after.distanceTo(point));
      const long = slope.length();
      if (long > 0) slope.multiplyScalar(Math.min(near, long / 2) / long);
    });
    const at = new Vector3(), along = new Vector3(), straight = new Vector3(), up = new Vector3(), across = new Vector3();
    const twists = this.thin.length ? this.twists() : null;
    const put = (k: number, x: number, y: number, nx: number, ny: number) => {
      place.setXYZ(k, at.x + across.x * x + up.x * y, at.y + across.y * x + up.y * y, at.z + across.z * x + up.z * y);
      normal.setXYZ(k, across.x * nx + up.x * ny, across.y * nx + up.y * ny, across.z * nx + up.z * ny);
    };
    for (let i = 0; i < rings; i++) {
      this.spot(i / (rings - 1), at, along);
      carry(straight, along, i === 0);
      up.copy(straight);
      if (twists) up.applyAxisAngle(along, -twists[i]!);
      across.crossVectors(up, along);
      ring.forEach(({ x, y, nx, ny }, k) => put(i * sides + k, x, y, nx, ny));
      if (i === 0 || i === rings - 1) {
        const first = rings * sides + (i ? sides : 0), way = i ? 1 : -1;
        ring.forEach(({ x, y }, k) => {
          put(first + k, x, y, 0, 0);
          normal.setXYZ(first + k, along.x * way, along.y * way, along.z * way);
        });
      }
    }
    place.needsUpdate = normal.needsUpdate = true;
    this.geometry.computeBoundingSphere();
    this.geometry.computeBoundingBox();
  }
}
