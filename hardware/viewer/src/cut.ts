// Fills the cut faces: every solid that a cutting plane goes through gets a flat face in its own color.

import { BufferGeometry, Color, Group, Mesh, PlaneGeometry, Quaternion, Sphere, SRGBColorSpace, Vector3, Vector4 } from "three";
import type { IUniform, ShaderMaterial } from "three";
import * as look from "./look.ts";
import type { Robot, Thing } from "./robot.ts";
import type { State } from "./state.ts";

const AXES = [new Vector3(1, 0, 0), new Vector3(0, 1, 0), new Vector3(0, 0, 1)] as const;

type Face = { thing: Thing; solid: number; axis: number; mask: Mesh; face: Mesh; around: Sphere; size: number };

export class Cuts {
  readonly group = new Group();
  private readonly faces = new Map<string, Face>();
  private readonly plane = new PlaneGeometry(2, 2);
  private readonly masks: ShaderMaterial[];
  private readonly own: IUniform<Vector4>[];

  private readonly robot: Robot;

  constructor(robot: Robot) {
    this.robot = robot;
    this.own = [0, 1, 2].map(() => ({ value: new Vector4() }));
    this.masks = this.own.map((cut) => look.cutMask(cut));
  }

  update({ cuts }: State) {
    cuts.forEach(({ on, at, flip }, k) => {
      const plane = look.light.cuts.value[k]!;
      if (!on) plane.set(0, 0, 0, 0);
      else plane.set(...(AXES[k]!.toArray() as [number, number, number]), at).multiplyScalar(flip ? -1 : 1);
      this.own[k]!.value.copy(plane);
    });
    for (const one of this.faces.values()) one.mask.visible = one.face.visible = false;
    if (!cuts.some((cut) => cut.on)) return;
    for (const thing of this.robot.things.values()) {
      if (!thing.mesh.visible || thing.showing !== "solid" || thing.shown < 0.99) continue;
      cuts.forEach(({ on, at, flip }, axis) => {
        if (!on) return;
        thing.solids.forEach((_, solid) => this.fill(thing, solid, axis, at, flip));
      });
    }
  }

  private fill(thing: Thing, solid: number, axis: number, at: number, flip: boolean) {
    const key = `${thing.id} ${solid} ${axis}`;
    let one = this.faces.get(key);
    if (one && !thing.wire) ball.copy(one.around);
    else if (one || thing.wire) ball.copy(thing.mesh.geometry.boundingSphere!);
    else sphere(thing.mesh.geometry, thing.solids[solid]!, ball);
    const own = ball.radius;
    const around = one?.around ?? ball.clone();
    ball.applyMatrix4(thing.mesh.matrix);
    const off = ball.center.getComponent(axis) - at;
    if (Math.abs(off) >= ball.radius) return;
    if (!one) {
      one = this.make(thing, solid, axis, around);
      this.faces.set(key, one);
    }
    const { mask, face } = one;
    mask.matrix.copy(thing.mesh.matrix);
    const size = Math.sqrt(own * own - off * off) + 0.5;
    const middle = ball.center.setComponent(axis, at);
    // A hair behind the plane, so the face is not cut away itself
    middle.addScaledVector(AXES[axis]!, flip ? 0.002 : -0.002);
    face.matrix.compose(middle, turn.setFromUnitVectors(AXES[2], AXES[axis]!), scale.setScalar(size));
    mask.visible = face.visible = true;
    mask.matrixWorldNeedsUpdate = face.matrixWorldNeedsUpdate = true;
  }

  private make(thing: Thing, solid: number, axis: number, around: Sphere): Face {
    const { start, count, color } = thing.solids[solid]!;
    const source = thing.mesh.geometry;
    const geometry = new BufferGeometry();
    // Share the numbers on the graphics card, and draw only this solid
    geometry.setAttribute("position", source.getAttribute("position"));
    geometry.setIndex(source.index);
    geometry.setDrawRange(start, count);
    const mask = new Mesh(geometry, this.masks[axis]);
    const face = new Mesh(this.plane, look.cutFace(axis, tint(color, thing)));
    // Big solids first, so a screw in plastic shows as a screw
    const order = 10 + Math.max(0, 4000 - Math.round(around.radius * 10)) * 2;
    mask.renderOrder = order + (this.faces.size % 1000) / 1000;
    face.renderOrder = mask.renderOrder + 0.0005;
    mask.frustumCulled = face.frustumCulled = false;
    mask.matrixAutoUpdate = face.matrixAutoUpdate = false;
    this.group.add(mask, face);
    return { thing, solid, axis, mask, face, around, size: 0 };
  }
}

const DARK = { shell: 0.3, frame: 0.42, servo: 0.22, electronics: 0.36, wire: 0.3, screw: 0.55 };

/** The cut face: the part's own color, but black parts get grays that tell them apart. */
function tint(color: Color, { id, layer }: Thing) {
  const { h, s, l } = color.getHSL({ h: 0, s: 0, l: 0 }, SRGBColorSpace);
  const own = ([...id].reduce((sum, letter) => (sum * 31 + letter.charCodeAt(0)) % 997, 7) / 997 - 0.5) * 0.09;
  return l < 0.22 ? new Color().setHSL(h || 0.57, Math.min(s, 0.1), DARK[layer] + own, SRGBColorSpace) : new Color().setHSL(h, s, l * 0.95 + own / 3, SRGBColorSpace);
}

function sphere(geometry: BufferGeometry, { start, count }: { start: number; count: number }, into: Sphere) {
  const index = geometry.index!, place = geometry.getAttribute("position");
  const points: Vector3[] = [];
  for (let k = start; k < start + count; k++) points.push(new Vector3().fromBufferAttribute(place, index.getX(k)));
  return into.setFromPoints(points);
}

const ball = new Sphere();
const turn = new Quaternion();
const scale = new Vector3();
