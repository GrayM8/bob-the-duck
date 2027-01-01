// The robot on screen: puts every part where the state says, and moves it there smoothly.

import { Box3, Color, Group, Matrix4, Mesh, Vector3 } from "three";
import { plan, progress } from "./apart.ts";
import type { Box, Plan } from "./apart.ts";
import { isGuess } from "./format.ts";
import type { Layer, Part, RobotFile, Vec, Wire } from "./format.ts";
import type { Loaded, Solid } from "./load.ts";
import * as look from "./look.ts";
import { inOrder, pose, standing } from "./pose.ts";
import type { Angles } from "./pose.ts";
import { CASTS, PICKED, POINTED, SEEN } from "./stage.ts";
import type { Cut, Showing, State } from "./state.ts";
import type { Stress } from "./stress.ts";
import { corners } from "./view.ts";
import { Tube, blend } from "./wire.ts";

type Common = {
  id: string;
  name: string;
  area: string;
  layer: Layer;
  mesh: Mesh;
  solids: Solid[];
  /** 0 is gone, 1 is there. Eases toward its goal. */
  shown: number;
  showing: Showing;
  /** Marks a guess: 1 for an estimate, 2 for a placeholder. */
  stripes: number;
  /** Lights up while it goes in during the build steps, 0 to 1. */
  arriving?: number;
};
export type PartView = Common & {
  part: Part;
  wire?: undefined;
  /** Its place in the robot at rest, in mm. */
  box: Box3;
  pull: Vector3;
  /** Off its place: along with the body it sits on, and as pulled off by hand. */
  off: Vector3;
  hand: Vector3;
};
export type WireView = Common & { wire: Wire; tube: Tube; part?: undefined };
export type Thing = PartView | WireView;

const ORDER = ["head", "antennas", "neck", "body", "left leg", "right leg"];
const flash = new Color("#ffb347");

/** How far along the build steps the picture is, and in which step each thing goes in. */
export type Building = { clock: number; order: Map<string, { step: number; from: number }> };

export class Robot {
  readonly file: RobotFile;
  readonly group = new Group();
  readonly things = new Map<string, Thing>();
  readonly parts: PartView[] = [];
  readonly wires: WireView[] = [];
  readonly areas: string[];
  readonly places = new Map<string, Matrix4>();
  /** Where the visible parts are now. */
  readonly bounds = new Box3();
  readonly stand: Angles;
  /** All joints at 0. */
  readonly rest: Angles;
  calm = false;
  building: Building | null = null;
  /** What sits in another part and goes wherever that goes, while inserts are pressed in. */
  seats: ReadonlyMap<string, string> | null = null;
  /** While the Stress tool is open: how loaded every spot of the frame is. */
  stress: Stress | null = null;

  private readonly bodies;
  private readonly angles: Angles;
  private readonly apart: Record<string, number> = {};
  /** How far the areas are from each other right now, 0 to 1. */
  spread = 0;
  private readonly plan: Plan;
  /** The part that one thing rides along with, and the ends of each wire. */
  private readonly ends = new Map<string, [PartView | undefined, PartView | undefined]>();
  picked: ReadonlySet<string> = new Set();
  pointed = "";

  constructor({ file, shapes }: Loaded) {
    this.file = file;
    this.bodies = inOrder(file.bodies);
    this.stand = standing(this.bodies);
    this.rest = Object.fromEntries(Object.keys(this.stand).map((name) => [name, 0]));
    this.angles = { ...this.stand };
    pose(this.bodies, this.stand, this.places);
    for (const part of file.parts) {
      const shape = shapes.get(part.id);
      if (!shape) {
        console.warn(`robot.glb has no shape for ${part.id}`);
        continue;
      }
      const view: PartView = {
        id: part.id, name: part.name, area: part.area, layer: part.layer, part,
        mesh: new Mesh(shape.geometry, look.solid), solids: shape.solids, shown: 1, showing: "solid",
        stripes: part.shape.truth === "placeholder" ? 2 : part.shape.truth === "estimated" ? 1 : 0,
        box: shape.geometry.boundingBox!, pull: new Vector3(...part.pull).normalize(), off: new Vector3(), hand: new Vector3(),
      };
      this.parts.push(view);
      this.add(view);
    }
    for (const wire of file.wires) {
      const tube = new Tube(wire);
      const ends = [wire.from, wire.to].map((end) => this.partOf(end)) as [PartView | undefined, PartView | undefined];
      this.ends.set(wire.id, ends);
      const view: WireView = {
        id: wire.id, name: wire.name, area: ends[0]?.area ?? "", layer: "wire", wire, tube,
        mesh: new Mesh(tube.geometry, look.solid), solids: [{ start: 0, count: Infinity, color: new Color(wire.color) }], shown: 1, showing: "solid", stripes: 0,
      };
      this.wires.push(view);
      this.add(view);
    }
    const rank = (area: string) => ORDER.indexOf(area) + 1 || 99;
    this.areas = [...new Set(this.parts.map((part) => part.area))].sort((a, b) => rank(a) - rank(b));
    this.plan = this.planApart();
  }

  private add(view: Thing) {
    const { mesh } = view;
    mesh.name = view.id;
    mesh.matrixAutoUpdate = false;
    mesh.onBeforeRender = (_1, _2, _3, _4, material) => {
      const shader = material as typeof look.solid;
      if (shader === look.mark) look.setOwn(shader, 0, view.shown, this.picked.has(view.id) ? RED : GREEN, 1);
      else if (shader === look.shade) look.setOwn(shader, 0, view.shown);
      else if (shader === look.stress) {
        const one = this.stress?.parts.get(view.id);
        look.setStress(shader, one, one?.map.old.length ? 1 : 0, view.shown);
      }
      else if (view.arriving) look.setOwn(shader, view.stripes, view.shown, flash, view.arriving * 0.35);
      else look.setOwn(shader, view.stripes, view.shown);
    };
    this.things.set(view.id, view);
    this.group.add(mesh);
  }

  /** The part a wire end such as "left_eye.power" belongs to. */
  partOf(end: string): PartView | undefined {
    const thing = this.things.get(end.slice(0, end.lastIndexOf(".")));
    return thing?.part && thing;
  }
  wiresOf(id: string): WireView[] {
    return this.wires.filter((wire) => this.ends.get(wire.id)!.some((end) => end?.id === id));
  }
  endsOf(id: string) {
    return this.ends.get(id)!;
  }

  private planApart(): Plan {
    const box = new Box3(), way = new Vector3();
    return plan(this.parts.map(({ part, box: rest, pull }) => {
      const place = this.places.get(part.body)!;
      box.copy(rest).applyMatrix4(place);
      way.copy(pull).transformDirection(place);
      return {
        id: part.id, area: part.area, order: part.order, held_by: part.held_by,
        box: [box.min.toArray(), box.max.toArray()] as Box, pull: way.toArray() as Vec,
      };
    }));
  }

  /** How `state` shows a thing. */
  showing(thing: Thing, state: State): Showing {
    const { id, layer } = thing;
    if (state.hidden.has(id) || state.layers[layer] === "hidden") return "hidden";
    if (state.focus && !state.focus.ids.has(id)) return state.focus.rest;
    if (state.guesses && !(thing.part && isGuess(thing.part))) return "ghost";
    if (state.focus) return state.focus.most?.has(id) === false ? "ghost" : "solid";
    return state.ghosts.has(id) || state.layers[layer] === "ghost" ? "ghost" : "solid";
  }

  /** Moves everything toward `state`. True while something still moves. */
  step(state: State, dt: number, now = false): boolean {
    const share = now || this.calm ? 1 : 1 - Math.exp(-dt * 10);
    let moves = false;
    const ease = (from: number, to: number, small: number) => {
      if (Math.abs(to - from) <= small) return to;
      moves = true;
      return from + (to - from) * share;
    };
    for (const name of Object.keys(this.angles)) this.angles[name] = ease(this.angles[name]!, state.angles[name] ?? 0, 0.02);
    for (const area of this.areas) this.apart[area] = ease(this.apart[area] ?? 0, state.apart[area] ?? 0, 0.0004);
    this.spread = ease(this.spread, state.spread, 0.0004);
    pose(this.bodies, this.angles, this.places);

    for (const view of this.parts) {
      const hand = state.moved[view.id];
      const small = 0.03;
      view.hand.set(ease(view.hand.x, hand?.[0] ?? 0, small), ease(view.hand.y, hand?.[1] ?? 0, small), ease(view.hand.z, hand?.[2] ?? 0, small));
      const move = this.plan.moves.get(view.id)!;
      view.off.copy(view.pull).multiplyScalar(move.far * progress(move, this.apart[view.area]!)).add(view.hand);
    }
    for (const view of this.things.values()) {
      const showing = this.showing(view, state);
      let goal = showing === "hidden" ? 0 : 1;
      view.arriving = 0;
      if (this.building) goal = Math.min(goal, this.arrive(view));
      view.shown = this.building ? goal : ease(view.shown, goal, 0.02);
      if (showing !== "hidden") view.showing = showing;
      const { mesh } = view;
      mesh.visible = view.shown > 0.01;
      mesh.material = view.showing === "ghost" ? look.ghost : this.stress?.has(view.id) ? look.stress : state.cuts.some((cut) => cut.on) ? look.solidCut : look.solid;
      mesh.renderOrder = view.showing === "ghost" ? 5000 : 0;
      mesh.layers.set(SEEN);
      if (view.showing === "solid" && view.layer !== "screw") mesh.layers.enable(CASTS); // a screw's own shadow is too small to miss
      if (this.picked.has(view.id)) mesh.layers.enable(PICKED);
      if (this.pointed === view.id) mesh.layers.enable(POINTED);
    }
    this.bounds.makeEmpty();
    for (const view of this.parts) {
      const { matrix } = view.mesh;
      const ride = this.plan.moves.get(view.id)!.rides;
      const carrier = ride ? (this.things.get(ride) as PartView) : undefined;
      const host = this.seats?.get(view.id);
      spot.copy(host ? (this.things.get(host) as PartView).off : view.off);
      if (carrier && !host) spot.add(carrier.off);
      matrix.copy(this.places.get(view.part.body)!).multiply(shift.makeTranslation(spot.x, spot.y, spot.z));
      this.areaShift(view.area, spot);
      matrix.elements[12] += spot.x;
      matrix.elements[13] += spot.y;
      matrix.elements[14] += spot.z;
      view.mesh.matrixWorldNeedsUpdate = true;
      if (view.mesh.visible || this.building) this.bounds.union(box.copy(view.box).applyMatrix4(matrix));
    }
    for (const view of this.wires) if (view.mesh.visible) this.route(view);
    return moves;
  }

  /** What comes off at this point of the slider, in a few words. */
  comingOff(area: string, time: number): string {
    if (time <= 0 || time >= 1) return "";
    const count = new Map<Layer, number>();
    for (const { id, area: of, layer } of this.parts) {
      const { from, to } = this.plan.moves.get(id)!;
      if ((!area || of === area) && time >= from && time < (from + to) / 2 + 0.001) count.set(layer, (count.get(layer) ?? 0) + 1);
    }
    const names = [...count].sort((a, b) => b[1] - a[1]).slice(0, 2).map(([layer]) => COMING[layer]);
    return names.length ? `${names.join(" and ").replace(/^./, (letter) => letter.toUpperCase())} coming off` : "";
  }


  /** Works out `bounds` and places for when `state` is reached, then goes back to where things were. */
  preview(state: State) {
    const angles = { ...this.angles }, apart = { ...this.apart }, spread = this.spread;
    const all = [...this.things.values()].map((view) => ({ view, shown: view.shown, hand: view.part ? view.hand.clone() : null }));
    this.step(state, 0, true);
    Object.assign(this.angles, angles);
    Object.assign(this.apart, apart);
    this.spread = spread;
    for (const { view, shown, hand } of all) {
      view.shown = shown;
      if (view.part) view.hand.copy(hand!);
    }
  }

  private areaShift(area: string, into: Vector3) {
    const t = Math.min(1, this.spread * 1.6);
    return into.set(...(this.plan.areas.get(area) ?? ([0, 0, 0] as Vec))).multiplyScalar(t * t * (3 - 2 * t));
  }

  /** While building: 0 before a thing goes in, 1 once it is there. Slides it in from where it comes off. */
  private arrive(view: Thing): number {
    const { clock, order } = this.building!;
    const when = order.get(view.id);
    if (!when) return 0;
    const t = Math.min(1, Math.max(0, (clock - (when.step - 1) - when.from * 0.55) / 0.45));
    if (view.part) view.off.addScaledVector(view.pull, 70 * (1 - t) ** 3);
    else view.tube.geometry.setDrawRange(0, Math.ceil((t * view.tube.geometry.index!.count) / 3) * 3);
    view.arriving = when.step > clock - 0.001 && when.step - 1 < clock ? Math.min(1, (1 - t) * 2) : 0;
    return Math.min(1, t * 5);
  }

  /** Bends a wire so that it follows the bodies and parts it is fixed to. */
  private route({ id, wire, tube, area }: WireView) {
    const [first, last] = this.ends.get(id)!;
    const end = tube.points.length - 1;
    tube.points.forEach((point, k) => {
      const [, x, y, z] = wire.path[k]!;
      point.set(x, y, z);
    });
    for (const { joints, first, angles, points } of wire.loops ?? []) {
      points[0]!.forEach((_, k) => tube.points[first + k]!.set(0, 0, 0));
      for (const { shape, share } of blend(angles, joints.map((joint) => this.angles[joint] ?? 0))) {
        points[shape]!.forEach((there, k) => tube.points[first + k]!.addScaledVector(way.set(...there), share));
      }
    }
    tube.points.forEach((point, k) => point.applyMatrix4(this.places.get(wire.path[k]![0])!));
    tube.thin.forEach(({ at, side }, k) => {
      const [, x, y, z] = wire.thin![k]!;
      side.set(x, y, z).transformDirection(this.places.get(wire.path[at]![0])!);
    });
    const pulled = (view: PartView | undefined, body: string, into: Vector3) => {
      if (!view) return this.areaShift(area, into);
      way.copy(view.off);
      const ride = this.plan.moves.get(view.id)!.rides;
      if (ride) way.add((this.things.get(ride) as PartView).off);
      way.applyMatrix4(turn.extractRotation(this.places.get(body)!));
      return this.areaShift(view.area, into).add(way);
    };
    pulled(first, wire.path[0]![0], spot);
    pulled(last, wire.path[end]![0], other);
    tube.points.forEach((point, k) => point.addScaledVector(spot, 1 - k / end).addScaledVector(other, k / end));
    if (!this.building) tube.geometry.setDrawRange(0, Infinity);
    tube.update();
  }

  /** The corners of these things' boxes, or of everything in sight, where they are now. Leaves out what is cut away. */
  cornersOf(ids?: Iterable<string>, cuts: readonly Cut[] = []): Vector3[] {
    const things = ids ? [...ids].flatMap((id) => this.things.get(id) ?? []) : this.parts.filter((part) => part.mesh.visible && part.layer !== "screw");
    const found: Vector3[] = [];
    for (const { mesh } of things) {
      const own = corners(mesh.geometry.boundingBox!).map((corner) => corner.applyMatrix4(mesh.matrix));
      const gone = cuts.some(({ on, at, flip }, k) => on && own.every((corner) => (flip ? corner.getComponent(k) < at : corner.getComponent(k) > at)));
      if (gone) continue;
      cuts.forEach(({ on, at, flip }, k) => {
        if (on) for (const corner of own) corner.setComponent(k, flip ? Math.max(at, corner.getComponent(k)) : Math.min(at, corner.getComponent(k)));
      });
      found.push(...own);
    }
    return found;
  }
  /** Where a point of the robot at rest is now, on this part. */
  placeOn(id: string, at: Vec, into = new Vector3()): Vector3 {
    return into.set(...at).applyMatrix4(this.things.get(id)!.mesh.matrix);
  }
}

const COMING: Record<Layer, string> = { shell: "covers", frame: "frame parts", servo: "servos", electronics: "electronics", wire: "wires", screw: "screws" };
const RED = new Color(1, 0, 0), GREEN = new Color(0, 1, 0);
const spot = new Vector3(), other = new Vector3(), way = new Vector3();
const shift = new Matrix4(), turn = new Matrix4();
const box = new Box3();
