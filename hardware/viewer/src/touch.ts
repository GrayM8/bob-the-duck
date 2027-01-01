// What is under the pointer, how far apart two parts are, and where they overlap.

import { Box3, BufferAttribute, BufferGeometry, DoubleSide, Matrix4, Ray, Raycaster, Vector3 } from "three";
import type { Camera, Vector4 } from "three";
import { ExtendedTriangle, MeshBVH } from "three-mesh-bvh";
import * as look from "./look.ts";
import type { PartView, Robot, Thing } from "./robot.ts";

const trees = new WeakMap<BufferGeometry, MeshBVH>();
/** A search tree over a part's triangles, made the first time it is needed. */
export function tree(geometry: BufferGeometry): MeshBVH {
  let found = trees.get(geometry);
  if (!found) trees.set(geometry, (found = new MeshBVH(geometry, { indirect: true })));
  return found;
}

export type Hit = { thing: Thing; at: Vector3; far: number };

const caster = new Raycaster();
const local = new Ray();
const back = new Matrix4();
const at = new Vector3();

const cutAway = (point: Vector3, cuts: Vector4[]) =>
  cuts.some((cut) => (cut.x || cut.y || cut.z) && cut.x * point.x + cut.y * point.y + cut.z * point.z > cut.w + 0.001);

/** The first solid thing on the way from the camera through a spot on the screen (-1 to 1). ghosts: which see-through things count too. */
export function hit(robot: Robot, camera: Camera, x: number, y: number, ghosts: (id: string) => boolean = () => false): Hit | null {
  caster.setFromCamera(at.set(x, y, 0) as never, camera);
  const { ray } = caster;
  const cuts = look.light.cuts.value;
  let best: Hit | null = null;
  const consider = (thing: Thing, point: Vector3, backside: boolean) => {
    let spot = point;
    if (cutAway(point, cuts)) return;
    if (backside) {
      // The inside of a part shows through the cut, so what you see is its cut face.
      let far = 0;
      for (const cut of cuts) {
        if (!cut.x && !cut.y && !cut.z) continue;
        const along = cut.x * ray.direction.x + cut.y * ray.direction.y + cut.z * ray.direction.z;
        if (along >= 0) continue;
        far = Math.max(far, (cut.w - (cut.x * ray.origin.x + cut.y * ray.origin.y + cut.z * ray.origin.z)) / along);
      }
      if (far > 0) spot = ray.at(far, new Vector3());
    }
    const far = spot.distanceTo(ray.origin);
    if (!best || far < best.far) best = { thing, at: spot.clone(), far };
  };
  for (const thing of robot.things.values()) {
    if (!thing.mesh.visible || thing.shown < 0.5 || (thing.showing === "ghost" && !ghosts(thing.id))) continue;
    const { mesh } = thing;
    back.copy(mesh.matrixWorld).invert();
    local.copy(ray).applyMatrix4(back);
    if (!local.intersectsBox(mesh.geometry.boundingBox!)) continue;
    if (thing.wire) {
      for (const { point, face } of caster.intersectObject(mesh)) consider(thing, point, face!.normal.dot(ray.direction) > 0);
      // Thin wires are hard to hit, so a near miss counts
      if ((best as Hit | null)?.thing !== thing) near(thing, ray, consider);
      continue;
    }
    const found = tree(mesh.geometry).raycast(local, DoubleSide).sort((a, b) => a.distance - b.distance);
    const first = found.find(({ point }) => !cutAway(point.applyMatrix4(mesh.matrixWorld), cuts));
    if (first) consider(thing, first.point, first.face!.normal.dot(local.direction) > 0);
  }
  return best;
}

const a = new Vector3(), b = new Vector3(), c = new Vector3();
function near(thing: Thing & { tube: { points: Vector3[]; spot(share: number, into: Vector3): Vector3 } }, ray: Ray, consider: (thing: Thing, point: Vector3, backside: boolean) => void) {
  const steps = thing.tube.points.length * 4;
  thing.tube.spot(0, a);
  for (let k = 1; k <= steps; k++) {
    thing.tube.spot(k / steps, b);
    const miss = Math.sqrt(ray.distanceSqToSegment(a, b, undefined, c));
    if (miss < 1.4) return consider(thing, c, false);
    a.copy(b);
  }
}

/** From where a spot on a part can be seen best: degrees around and up, as near to where one looks from now as there is room. */
export function bestView({ mesh }: PartView, spot: Vector3, around: number, up: number): { around: number; up: number } {
  const shape = tree(mesh.geometry), way = new Vector3(), free: [number, number][] = [];
  back.copy(mesh.matrixWorld).invert();
  // The spot may lie a little inside the part
  const skin = shape.closestPointToPoint(spot.clone().applyMatrix4(back))!.point;
  const open = (turn: number, lift: number) => {
    const flat = Math.cos(lift * RAD);
    way.set(Math.cos(turn * RAD) * flat, Math.sin(turn * RAD) * flat, Math.sin(lift * RAD));
    local.direction.copy(way.transformDirection(back));
    local.origin.copy(skin).addScaledVector(way, 0.5);
    return !shape.raycastFirst(local, DoubleSide);
  };
  for (let lift = -60; lift <= 80; lift += 20) for (let turn = -180; turn < 180; turn += 20) if (open(around + turn, lift)) free.push([around + turn, lift]);
  const apart = ([a, b]: [number, number], [c, d]: [number, number]) =>
    Math.acos(Math.min(1, Math.sin(b * RAD) * Math.sin(d * RAD) + Math.cos(b * RAD) * Math.cos(d * RAD) * Math.cos((a - c) * RAD))) / RAD;
  // Much room all around counts most: from the edge of what is free, one looks along the surface
  const room = ([turn, lift]: [number, number]) => free.reduce((sum, other) => sum + (apart([turn, lift], other) < 60 ? Math.cos(other[1] * RAD) : 0), 0);
  const worth = (one: [number, number]) => room(one) * 6 - apart(one, [around, up]);
  const [best] = free.map((one) => ({ one, worth: worth(one) })).sort((a, b) => b.worth - a.worth);
  return best ? { around: best.one[0], up: best.one[1] } : { around, up };
}
const RAD = Math.PI / 180;

/** From where most of some parts can be seen past the others: degrees around and up. If several are about as
 *  good, it's the one that is nearer to now and to the front. */
export function past(parts: PartView[], others: PartView[], around: number, up: number): { around: number; up: number } {
  const SPOTS = 40; // in all, spread over the parts
  const few = parts.filter((_, k) => k % Math.ceil(parts.length / SPOTS) === 0), each = Math.max(1, Math.floor(SPOTS / few.length));
  const spots = few.flatMap(({ mesh }) => {
    const points = mesh.geometry.getAttribute("position");
    return Array.from({ length: each }, (_, k) => new Vector3().fromBufferAttribute(points, Math.floor(((k + 0.5) / each) * points.count)).applyMatrix4(mesh.matrix));
  });
  const walls = [...parts, ...others].map(({ mesh }) => ({ mesh, box: mesh.geometry.boundingBox!.clone().applyMatrix4(mesh.matrix), back: new Matrix4().copy(mesh.matrix).invert() }));
  const ray = new Ray(), from = new Vector3(Math.cos(around * RAD) * Math.cos(up * RAD), Math.sin(around * RAD) * Math.cos(up * RAD), Math.sin(up * RAD));
  const free = (spot: Vector3, way: Vector3) => {
    ray.direction.copy(way);
    ray.origin.copy(spot).addScaledVector(way, 0.4);
    return !walls.some(({ mesh, box, back }) => ray.intersectsBox(box) && tree(mesh.geometry).raycastFirst(local.copy(ray).applyMatrix4(back), DoubleSide));
  };
  let best = { around, up, worth: -1 };
  const ways: [number, number][] = [[around, up]];
  for (const lift of [14, 40, 65, -20, -50]) for (let turn = 8; turn < 360; turn += 30) ways.push([turn, lift]);
  for (const [turn, lift] of ways) {
    const way = new Vector3(Math.cos(turn * RAD) * Math.cos(lift * RAD), Math.sin(turn * RAD) * Math.cos(lift * RAD), Math.sin(lift * RAD));
    const seen = spots.filter((spot) => free(spot, way)).length / spots.length;
    // Rather as one looks now, rather from the front, and rather not from below
    const worth = seen + 0.06 * way.dot(from) + 0.1 * Math.cos((turn - 38) * RAD) - (lift < -40 ? 0.2 : lift < 0 ? 0.12 : 0);
    if (worth > best.worth + 0.02) best = { around: turn, up: lift, worth };
  }
  return best;
}

/** The shortest line between two parts as they are now, or null where they overlap. */
export function gap(one: PartView, two: PartView): { from: Vector3; to: Vector3; far: number } | null {
  const between = new Matrix4().copy(one.mesh.matrix).invert().multiply(two.mesh.matrix);
  const line = shortest(one.mesh.geometry, two.mesh.geometry, between);
  if (!line) return null;
  line.from.applyMatrix4(one.mesh.matrix);
  line.to.applyMatrix4(one.mesh.matrix);
  return { ...line, far: line.from.distanceTo(line.to) };
}

/** The shortest line between two shapes, in the frame of the first. `between` brings the second into it. */
export function shortest(first: BufferGeometry, second: BufferGeometry, between: Matrix4): { from: Vector3; to: Vector3 } | null {
  const shape = tree(first);
  if (shape.intersectsGeometry(second, between)) return null;
  // The library's own closestPointToGeometry skips triangles it shouldn't and can come out several
  // mm too long. It is a good first guess, so that most triangles below are ruled out at once.
  const a = { point: new Vector3(), distance: 0, faceIndex: 0 }, b = { point: new Vector3(), distance: 0, faceIndex: 0 };
  shape.closestPointToGeometry(second, between, a, b);
  const from = a.point, to = b.point;
  let best = from.distanceTo(to);
  const index = second.index!, place = second.getAttribute("position");
  const triangle = new ExtendedTriangle(), around = new Box3();
  const p = new Vector3(), q = new Vector3();
  for (let k = 0; k < index.count; k += 3) {
    for (const [n, corner] of [triangle.a, triangle.b, triangle.c].entries()) corner.fromBufferAttribute(place, index.getX(k + n)).applyMatrix4(between);
    triangle.needsUpdate = true;
    around.setFromPoints([triangle.a, triangle.b, triangle.c]);
    shape.shapecast({
      boundsTraverseOrder: (box) => apart(box, around),
      intersectsBounds: (_box, _leaf, far) => far! < best,
      intersectsTriangle: (other) => {
        const far = other.distanceToTriangle(triangle, p, q);
        if (far < best) {
          best = far;
          from.copy(p);
          to.copy(q);
        }
        return false;
      },
    });
  }
  return { from, to };
}

const apart = (a: Box3, b: Box3) =>
  Math.hypot(...(["x", "y", "z"] as const).map((k) => Math.max(0, a.min[k] - b.max[k], b.min[k] - a.max[k])));

const FINE = 0.8, MOST = 24000;

/** The skin of each part that lies inside the other one, in the robot's frame as it is now. */
export function overlap(one: PartView, two: PartView): BufferGeometry | null {
  const place: number[] = [], normals: number[] = [];
  for (const [skin, solid] of [[one, two], [two, one]] as const) {
    const into = new Matrix4().copy(solid.mesh.matrix).invert();
    const box = solid.mesh.geometry.boundingBox!;
    const toSolid = new Matrix4().multiplyMatrices(into, skin.mesh.matrix);
    const inside = insideOf(tree(solid.mesh.geometry));
    const index = skin.mesh.geometry.index!, from = skin.mesh.geometry.getAttribute("position");
    const todo: [Vector3, Vector3, Vector3][] = [];
    for (let k = 0; k < index.count; k += 3) {
      const [p, q, r] = [0, 1, 2].map((n) => new Vector3().fromBufferAttribute(from, index.getX(k + n)).applyMatrix4(toSolid)) as [Vector3, Vector3, Vector3];
      if (touches(box, p, q, r)) todo.push([p, q, r]);
    }
    let made = 0;
    while (todo.length && made < MOST) {
      const [p, q, r] = todo.pop()!;
      if (!touches(box, p, q, r)) continue;
      const sides = [p.distanceTo(q), q.distanceTo(r), r.distanceTo(p)] as const;
      const long = Math.max(...sides);
      if (long > FINE && todo.length < MOST) {
        // Halve the longest side
        const [x, y, z] = long === sides[0] ? [p, q, r] : long === sides[1] ? [q, r, p] : [r, p, q];
        const middle = new Vector3().addVectors(x, y).multiplyScalar(0.5);
        todo.push([x, middle, z], [middle, y, z]);
        continue;
      }
      made++;
      const middle = new Vector3().add(p).add(q).add(r).divideScalar(3);
      if (!inside(middle)) continue;
      const normal = new Vector3().crossVectors(q.clone().sub(p), r.clone().sub(p)).normalize().transformDirection(solid.mesh.matrix);
      for (const point of [p, q, r]) {
        place.push(...point.clone().applyMatrix4(solid.mesh.matrix).toArray());
        normals.push(...normal.toArray());
      }
    }
  }
  if (!place.length) return null;
  const geometry = new BufferGeometry();
  geometry.setAttribute("position", new BufferAttribute(new Float32Array(place), 3));
  geometry.setAttribute("normal", new BufferAttribute(new Float32Array(normals), 3));
  geometry.computeBoundingSphere();
  return geometry;
}

const touches = ({ min, max }: { min: Vector3; max: Vector3 }, p: Vector3, q: Vector3, r: Vector3) =>
  (["x", "y", "z"] as const).every((k) => Math.max(p[k], q[k], r[k]) > min[k] && Math.min(p[k], q[k], r[k]) < max[k]);

/** Tells whether a point is inside a closed shape: a line out of it goes through its skin an odd number of times. */
function insideOf(shape: MeshBVH) {
  const lines = [new Vector3(0.36, 0.48, 0.8), new Vector3(-0.62, 0.35, 0.7), new Vector3(0.2, -0.85, 0.49)].map((way) => new Ray(new Vector3(), way.normalize()));
  return (point: Vector3) => {
    let votes = 0;
    for (const line of lines) {
      line.origin.copy(point);
      votes += shape.raycast(line, DoubleSide).length % 2;
    }
    return votes >= 2;
  };
}
