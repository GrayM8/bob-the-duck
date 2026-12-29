// Where every moving body is for a set of joint angles.

import { Matrix4, Vector3 } from "three";
import type { Body } from "./format.ts";

export type Angles = Record<string, number>; // degrees, by joint name

const there = new Matrix4();
const turn = new Matrix4();
const back = new Matrix4();
const axis = new Vector3();

/** Bodies with every parent before its children. */
export function inOrder(bodies: Body[]): Body[] {
  const known = new Set<string | null>([null]);
  const sorted: Body[] = [];
  let left = bodies;
  while (left.length) {
    const ready = left.filter((body) => known.has(body.parent));
    if (!ready.length) throw new Error(`No way to reach ${left.map((body) => body.id).join(", ")}`);
    for (const body of ready) known.add(body.id);
    sorted.push(...ready);
    left = left.filter((body) => !known.has(body.id));
  }
  return sorted;
}

/** Moves each body from its place at rest. `bodies` must be in order. */
export function pose(bodies: Body[], angles: Angles, into: Map<string, Matrix4>) {
  for (const { id, parent, joint } of bodies) {
    const matrix = into.get(id) ?? new Matrix4();
    into.set(id, matrix);
    if (parent === null) matrix.identity();
    else matrix.copy(into.get(parent)!);
    if (!joint) continue;
    const [x, y, z] = joint.at;
    axis.set(...joint.axis).normalize();
    matrix
      .multiply(there.makeTranslation(x, y, z))
      .multiply(turn.makeRotationAxis(axis, ((angles[joint.name] ?? 0) * Math.PI) / 180))
      .multiply(back.makeTranslation(-x, -y, -z));
  }
  return into;
}

export const standing = (bodies: Body[]): Angles =>
  Object.fromEntries(bodies.flatMap(({ joint }) => (joint ? [[joint.name, joint.stand ?? 0]] : [])));
