// What is under the pointer, how far apart two parts are, and where they overlap.

import { BufferAttribute, BufferGeometry, DoubleSide, Matrix4, Ray, Raycaster, Vector3 } from "three";
import type { Camera, Vector4 } from "three";
import { MeshBVH } from "three-mesh-bvh";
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

/** The first solid thing on the way from the camera through a spot on the screen (-1 to 1). */
export function hit(robot: Robot, camera: Camera, x: number, y: number, ghosts = false): Hit | null {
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
    if (!thing.mesh.visible || thing.shown < 0.5 || (thing.showing === "ghost" && !ghosts)) continue;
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

/** The shortest line between two parts as they are now, or null where they overlap. */
export function gap(one: PartView, two: PartView): { from: Vector3; to: Vector3; far: number } | null {
  const between = new Matrix4().copy(one.mesh.matrix).invert().multiply(two.mesh.matrix);
  const first = tree(one.mesh.geometry);
  tree(two.mesh.geometry);
  (two.mesh.geometry as { boundsTree?: MeshBVH }).boundsTree = tree(two.mesh.geometry);
  if (first.intersectsGeometry(two.mesh.geometry, between)) return null;
  const from = { point: new Vector3(), distance: 0, faceIndex: 0 }, to = { point: new Vector3(), distance: 0, faceIndex: 0 };
  first.closestPointToGeometry(two.mesh.geometry, between, from, to);
  from.point.applyMatrix4(one.mesh.matrix);
  to.point.applyMatrix4(one.mesh.matrix);
  return { from: from.point, to: to.point, far: from.point.distanceTo(to.point) };
}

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
