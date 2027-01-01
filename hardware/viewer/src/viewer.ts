// Ties it together: what is picked, which tool is open, the pointer, and drawing.

import { Box3, Matrix4, Mesh, Vector3 } from "three";
import { Cuts } from "./cut.ts";
import type { Clash, Kind, Sheet, Step, Vec } from "./format.ts";
import { plain, to } from "./links.ts";
import type { Goal } from "./links.ts";
import type { Loaded } from "./load.ts";
import * as look from "./look.ts";
import { Robot } from "./robot.ts";
import type { PartView, Thing } from "./robot.ts";
import { Stage } from "./stage.ts";
import { History, start, withId } from "./state.ts";
import type { State } from "./state.ts";
import { chosen, loadStress } from "./stress.ts";
import type { Stress } from "./stress.ts";
import { Tags } from "./tags.ts";
import type { Line } from "./tags.ts";
import { bestView, gap, hit, overlap, past, tree } from "./touch.ts";
import type { Hit } from "./touch.ts";
import { clearest, corners, View } from "./view.ts";
import type { ViewName } from "./view.ts";
import { clash, mm, times } from "./words.ts";

export type Tool = "apart" | "cut" | "move" | "measure" | "clash" | "stress" | "steps";
/** What a link wants to show: these pieces. From the list also its words, how many of the pieces it pays for, and the way back. */
export type Lit = { ids: ReadonlySet<string>; line?: { title: string; text: string; count: number; back: string } };
type Measured = { points: { id: string; at: Vector3 }[]; parts: string[] };

const BEATS = Math.PI; // seconds
const CLICK = 6; // px a finger may slip and still click

export class Viewer {
  readonly robot: Robot;
  readonly stage: Stage;
  readonly view: View;
  readonly history: History;
  readonly canvas: HTMLCanvasElement;
  /** The list and the steps, if the page has them. */
  readonly sheet: Sheet | undefined;
  /** How he goes together. */
  readonly steps: Step[];
  picked = "";
  lit: Lit | null = null;
  tool: Tool | null = null;
  clash: Clash | null = null;
  measuring: "points" | "parts" = "points";
  measured: Measured = { points: [], parts: [] };
  /** What the last measurement says. */
  result = "";
  /** The Stress tool: its numbers once they are here, which moments count, what happens to all that isn't frame, and what went wrong. */
  stress: Stress | null = null;
  kind: Kind | "all" = "all";
  rest: "ghost" | "hidden" = "ghost";
  trouble = "";
  /** While a weakest spot fills the picture: from how far one sees it. All other parts are gone until the view goes back. */
  private close = 0;
  /** The build step on screen, from 1. */
  step = 1;
  playing = false;
  /** Tells the panels that something changed. */
  onchange = () => {};
  onpoint: (thing: Thing | null, x: number, y: number) => void = () => {};
  /** Pictures per second, for the tests. */
  readonly times: number[] = [];

  private readonly cuts: Cuts;
  private readonly tags = new Tags();
  private readonly glow = new Mesh(undefined, look.overlap);
  private readonly before = new Box3();
  private stale = true;
  private last = 0;
  private busy = false;
  private asked = false;
  private glowFor = "";
  private pointer: { x: number; y: number } | null = null;

  constructor(canvas: HTMLCanvasElement, loaded: Loaded, sheet?: Sheet) {
    this.canvas = canvas;
    this.sheet = sheet;
    this.steps = sheet?.steps.list.map(({ title, start, more, tool, adds }) => ({ title, text: `${start} ${more}`.trim(), tool, adds })) ?? loaded.file.steps;
    const small = matchMedia("(pointer: coarse)").matches && Math.min(screen.width, screen.height) < 820;
    this.stage = new Stage(canvas, small);
    this.robot = new Robot(loaded);
    this.view = new View(this.stage.camera);
    this.cuts = new Cuts(this.robot);
    this.glow.visible = false;
    this.glow.renderOrder = 9000;
    this.glow.frustumCulled = false;
    this.stage.scene.add(this.robot.group, this.cuts.group, this.glow);
    this.history = new History(start(this.robot.stand), () => this.refresh());
    const calm = matchMedia("(prefers-reduced-motion: reduce)");
    const setCalm = () => (this.view.calm = this.robot.calm = calm.matches);
    calm.addEventListener("change", setCalm);
    setCalm();
    this.robot.step(this.shown, 0, true);
    this.before.copy(this.robot.bounds);
    this.listen();
    // A phone may throw the picture away while the page is in the background
    canvas.addEventListener("webglcontextrestored", () => this.resize());
    new ResizeObserver(() => this.resize()).observe(canvas);
    this.resize();
    this.warmUp();
  }

  // --- What is shown

  /** The state, with what the open tool or a picked wire changes on top. */
  get shown(): State {
    const { now } = this.history;
    if (this.tool === "steps") {
      const laid = this.laidOut(this.step);
      return { ...start(now.angles), ...(laid && { focus: { ids: new Set([...laid.keys(), ...laid.values()]), rest: "hidden" }, apart: Object.fromEntries(this.robot.areas.map((area) => [area, 1])), spread: 1 }) };
    }
    if (this.clash) return { ...now, angles: { ...this.robot.rest, ...this.clash.pose }, cuts: start({}).cuts, focus: { ids: new Set([this.clash.a, this.clash.b]), rest: "ghost" }, guesses: false, moved: {}, apart: {}, spread: 0 };
    if (this.lit) return { ...start(now.angles), focus: { ids: this.lit.ids, rest: "ghost" } };
    if (this.tool === "stress") {
      const { stress } = this;
      const ids = stress && new Set(this.robot.parts.flatMap(({ id }) => (stress.has(id) ? [id] : [])));
      const piece = ids?.has(this.picked) && new Set(stress!.parts.has(this.picked) ? stress!.piece(this.picked) : [this.picked]);
      if (piece && this.close) return { ...now, hidden: withId(now.hidden, this.picked, false), layers: {}, focus: { ids: piece, rest: "hidden" }, guesses: false };
      // A picked part would be hidden behind the others, as long as he is in one piece
      const most = piece && now.spread < 0.5 ? piece : undefined;
      return { ...now, focus: now.focus ?? (ids && { ids, rest: this.rest, most }), guesses: false };
    }
    const wire = this.robot.things.get(this.picked);
    if (wire?.wire) {
      const ends = this.robot.endsOf(wire.id).flatMap((end) => (end ? [end.id] : []));
      return { ...now, focus: { ids: new Set([wire.id, ...ends]), rest: "ghost" }, guesses: false };
    }
    return now;
  }

  refresh() {
    // A picked wire stands out by itself, since the rest fades
    const alone = this.clash || this.robot.things.get(this.picked)?.wire;
    this.robot.stress = this.tool === "stress" ? this.stress : null;
    this.robot.seats = this.tool === "steps" ? this.laidOut(this.step) : null;
    look.light.ghosts.value = this.robot.stress || this.lit ? 0.5 : 1;
    look.light.kinds.value.set(...chosen(this.kind));
    // What a step adds stands out, and so does what the list wants to show
    const several = this.tool === "steps" ? this.steps[this.step - 1]?.adds : !this.picked ? this.lit?.ids : null;
    this.robot.picked = new Set(this.tool === "measure" ? this.measured.parts : several ?? (alone ? [] : [this.picked]));
    this.stale = true;
    this.wake();
    this.onchange();
  }

  pick(id: string) {
    if (this.picked === id) return;
    this.picked = id;
    this.clash = null;
    if (!id) this.goBack();
    this.close = 0;
    if (!this.lit?.line && !this.lit?.ids.has(id)) this.lit = null; // it was only about that part
    this.refresh();
  }

  // --- From the other tabs

  go({ kind, id }: Goal) {
    if (kind === "part") {
      const one = [...this.robot.things.keys()].find((thing) => plain(thing) === id);
      if (!one) return;
      this.open(null);
      this.lit = { ids: new Set([one]) };
      this.picked = "";
      this.pick(one);
      return this.zoomTo([one]);
    }
    if (kind === "step") {
      const step = this.sheet?.steps.list.findIndex((one) => one.id === id) ?? -1;
      if (step < 0) return;
      this.step = step + 1;
      return this.open("steps");
    }
    const row = this.sheet?.rows.find((one) => one.id === id);
    if (!row) return;
    const ids = [...new Set([...row.parts, ...row.wires, ...row.with])].filter((one) => this.robot.things.has(one));
    this.open(null);
    this.picked = "";
    const count = row.parts.filter((one) => this.robot.things.has(one)).length;
    this.lit = { ids: new Set(ids), line: { title: row.name, text: row.why, count, back: to.row(row.id) } };
    this.refresh();
    this.robot.preview(this.shown);
    const { around, up } = clearest(ids.map((one) => this.robot.cornersOf([one])));
    this.view.turnTo(around, up);
    this.zoomTo(ids);
  }
  /** Puts out what was lit, and shows all of him. */
  putOut() {
    if (!this.lit) return;
    this.lit = null;
    this.refresh();
    this.zoomTo(null);
  }
  /** Nobody looks at the moment. */
  rests() {
    if (!this.playing) return;
    this.playing = false;
    this.refresh();
  }

  open(tool: Tool | null) {
    this.tool = tool;
    this.lit = null;
    this.close = 0;
    this.clash = null;
    this.playing = false;
    this.measured = { points: [], parts: [] };
    this.result = "";
    this.robot.building = null;
    if (tool === "stress") {
      if (this.robot.things.get(this.picked)?.wire) this.picked = "";
      if (!this.stress) void this.getStress();
    }
    if (tool === "steps") {
      this.picked = "";
      this.goTo(this.step, true);
    }
    this.refresh();
    if (tool === "steps") this.frameStep();
  }

  // --- Stress

  private async getStress() {
    this.trouble = "";
    try {
      this.stress = await loadStress();
    } catch (error) {
      console.warn(error);
      this.trouble = "This copy of the page has no numbers for it.";
    }
    this.refresh();
  }
  setKind(kind: Kind | "all") {
    this.kind = kind;
    this.refresh();
  }
  setRest(rest: "ghost" | "hidden") {
    this.rest = rest;
    this.refresh();
  }
  /** The kind of moment to tell about for a part: the one that decides, if none is chosen. */
  kindOf(id: string): Kind {
    return this.kind === "all" ? this.stress!.parts.get(id)!.map.worst : this.kind;
  }
  /** Goes to the next weakest part, or back. */
  weakest(way: 1 | -1) {
    const ids = this.stress?.order(this.kind).filter((id) => this.robot.things.has(id)) ?? [];
    if (!ids.length) return;
    const from = ids.indexOf(this.picked);
    const id = ids[(from < 0 ? (way > 0 ? 0 : ids.length - 1) : from + way + ids.length) % ids.length]!;
    this.pick(id);
    this.close = Infinity;
    this.robot.preview(this.shown);
    const spot = this.robot.placeOn(id, this.stress!.spot(id, this.kindOf(id)).at);
    const { around, up } = bestView(this.robot.things.get(id) as PartView, spot, this.view.from.around, this.view.from.up);
    this.view.turnTo(around, up);
    this.view.frame(this.robot.cornersOf([id]), 1.4);
    this.close = this.view.from.far;
    this.refresh();
  }
  /** From a weakest spot back to all of him. */
  goBack() {
    if (this.close) this.zoomTo(null);
  }
  /** Zooming out brings back what `weakest` took away. */
  private backAway() {
    if (this.close && this.view.from.far > this.close * 1.6) {
      this.close = 0;
      this.refresh();
    }
  }

  // --- Parts

  hide(id: string) {
    const { now } = this.history;
    this.history.set({ hidden: withId(now.hidden, id, !now.hidden.has(id)) });
    if (this.picked === id && this.history.now.hidden.has(id)) this.pick("");
  }
  ghost(id: string) {
    this.history.set({ ghosts: withId(this.history.now.ghosts, id, !this.history.now.ghosts.has(id)) });
  }
  only(id: string) {
    const on = this.history.now.focus?.ids.has(id) && this.history.now.focus.ids.size === 1;
    this.close = 0;
    this.history.set({ focus: on ? null : { ids: new Set([id]), rest: "hidden" } });
    this.zoomTo(on ? null : [id]);
  }
  /** Everything back in place and in sight. */
  putBack() {
    const { now } = this.history;
    this.history.set({ ...start(now.angles), cuts: now.cuts });
    this.zoomTo(null);
  }
  /** As it was when the page opened. */
  reset() {
    this.clash = null;
    this.picked = "";
    this.history.set(start(this.robot.stand));
    this.look("start");
  }
  look(name: ViewName) {
    this.view.turn(name);
    this.zoomTo(null);
  }
  /** Fills the picture with these things, or with everything in sight. */
  zoomTo(ids: Iterable<string> | null) {
    // Measure where things will be, not where they are on the way there.
    const { robot } = this;
    if (!ids && this.close) {
      this.close = 0;
      this.refresh();
    }
    if (ids) this.view.frame(robot.cornersOf(ids), 1.9);
    else this.view.frame(this.settled());
    this.wake();
  }
  /** Fills the picture with one area as it will be once it is all apart. */
  zoomToArea(area: string) {
    const { robot } = this;
    if (!area) return this.zoomTo(null);
    robot.preview({ ...this.shown, apart: { ...this.shown.apart, [area]: 1 } });
    this.view.frame(robot.cornersOf(robot.parts.filter((part) => part.area === area).map(({ id }) => id)), 1.12);
    robot.preview(this.shown);
    this.stale = true;
    this.wake();
  }
  /** Where all visible parts end up once nothing moves any more. */
  private settled(): Vector3[] {
    if (this.tool === "steps") return this.robot.cornersOf();
    this.robot.preview(this.shown);
    this.stale = true;
    return this.robot.cornersOf(undefined, this.shown.cuts);
  }

  // --- Clashes

  showClash(clash: Clash | null) {
    this.clash = clash;
    this.picked = "";
    this.refresh();
    if (!clash) return this.zoomTo(null);
    const at = new Vector3(...clash.at);
    const size = Math.max(14, Math.min(60, Math.abs(clash.gap) * 6 + 24));
    this.view.frame(corners(new Box3().setFromCenterAndSize(at, new Vector3(size, size, size))), 1.5);
  }

  // --- Building it step by step

  /** The part that an insert sits in. */
  private hostOf(id: string): string | undefined {
    const part = (this.robot.things.get(id) as PartView | undefined)?.part;
    return part && /\binsert\b/i.test(part.name) ? part.held_by[0] : undefined;
  }
  /** For a step that only presses in inserts: each with the part that it goes into. Those lie spread out then. */
  private laidOut(step: number): Map<string, string> | null {
    const adds = this.steps[step - 1]?.adds ?? [];
    const seats = adds.map((id) => [id, this.hostOf(id)] as const);
    return adds.length && seats.every(([, host]) => host && !adds.includes(host)) ? new Map(seats as [string, string][]) : null;
  }
  goTo(step: number, now = false) {
    this.step = Math.min(this.steps.length, Math.max(1, step));
    const laid = this.laidOut(this.step);
    if (laid) {
      this.robot.building = null;
      this.refresh();
      this.robot.preview(this.shown);
      this.view.turn("start");
      return this.view.frame(this.robot.cornersOf(laid.values()), 1.1);
    }
    if (!this.robot.building) {
      const order = new Map<string, { step: number; from: number }>();
      this.steps.forEach(({ adds }, k) => {
        const things = adds.flatMap((id) => this.robot.things.get(id) ?? []).filter((thing) => !order.has(thing.id));
        things.sort((a, b) => late(a) - late(b));
        things.forEach(({ id }, n) => order.set(id, { step: k + 1, from: n / things.length }));
      });
      for (const { id } of this.robot.things.values()) if (!order.has(id)) order.set(id, { step: this.steps.length, from: 0 });
      // An insert comes with the part that it sits in
      for (const id of order.keys()) {
        const host = order.get(this.hostOf(id) ?? "");
        if (host) order.set(id, host);
      }
      this.robot.building = { clock: this.step - 1, order };
    }
    const { building } = this.robot;
    if (Math.abs(building.clock - this.step) > 1 || now) building.clock = this.step - 1;
    if (this.robot.calm) building.clock = this.step;
    this.refresh();
    this.turnToStep();
    this.frameStep();
  }
  /** Looks from where the new parts can be seen past those that are there already. */
  private turnToStep() {
    const building = this.robot.building!;
    const on = (step: number) => this.robot.parts.filter(({ id }) => building.order.get(id)?.step === step);
    const fresh = on(this.step);
    if (!fresh.length) return;
    const { clock } = building;
    building.clock = this.step;
    this.robot.preview(this.shown);
    building.clock = clock;
    this.stale = true;
    const built = this.robot.parts.filter(({ id }) => (building.order.get(id)?.step ?? Infinity) < this.step);
    const { around, up } = past(fresh, built, this.view.from.around, this.view.from.up);
    this.view.turnTo(around, up);
  }
  private frameStep() {
    const { building } = this.robot;
    if (!building) return;
    const so = [...building.order].filter(([, when]) => when.step <= this.step).map(([id]) => id);
    this.view.frame(this.robot.cornersOf(so), 1.25);
  }

  // --- Measuring

  private measure(found: Hit | null) {
    if (!found) return;
    const { measured, robot } = this;
    if (this.measuring === "points") {
      if (measured.points.length > 1) measured.points = [];
      const inverse = new Matrix4().copy(found.thing.mesh.matrix).invert();
      measured.points.push({ id: found.thing.id, at: found.at.clone().applyMatrix4(inverse) });
    } else if (found.thing.part) {
      if (measured.parts.length > 1 || measured.parts[0] === found.thing.id) measured.parts = [];
      measured.parts.push(found.thing.id);
    }
    const [a, b] = measured.parts.map((id) => robot.things.get(id) as PartView);
    this.result = "";
    if (a && b) {
      const between = gap(a, b);
      this.result = between ? mm(between.far) : "";
      this.gapLine = between && { from: between.from, to: between.to };
    } else this.gapLine = null;
    this.refresh();
  }
  private gapLine: Line | null = null;
  setMeasuring(what: "points" | "parts") {
    this.measuring = what;
    this.measured = { points: [], parts: [] };
    this.gapLine = null;
    this.result = "";
    this.refresh();
  }

  private label() {
    const { robot, tags } = this;
    const thing = robot.things.get(this.picked);
    if (this.tool === "measure") {
      const points = this.measured.points.map(({ id, at }) => at.clone().applyMatrix4(robot.things.get(id)!.mesh.matrix));
      const [a, b] = points;
      if (a && b) {
        this.result = mm(a.distanceTo(b));
        return tags.show([...points.map((at) => ({ at, text: "", kind: "dot" as const })), { at: a.clone().lerp(b, 0.5), text: this.result, kind: "far" }], [{ from: a, to: b }]);
      }
      if (a) return tags.show([{ at: a, text: "", kind: "dot" }]);
      if (this.gapLine) {
        const { from, to } = this.gapLine;
        return tags.show([{ at: from, text: "", kind: "dot" }, { at: to, text: "", kind: "dot" }, { at: from.clone().lerp(to, 0.5), text: this.result, kind: "far" }], [this.gapLine]);
      }
      return tags.show([]);
    }
    if (this.clash) {
      return tags.show([{ at: new Vector3(...this.clash.at), text: clash(this.clash), kind: "bad" }]);
    }
    if (robot.stress?.parts.has(this.picked)) {
      const kind = this.kindOf(this.picked);
      const { holds, hardest } = robot.stress.parts.get(this.picked)!.map.kinds[kind];
      const { on, at } = robot.stress.spot(this.picked, kind);
      return tags.show([{ at: robot.placeOn(on, at), text: `Holds ${times(hardest ?? holds)}`, kind: "spot" }]);
    }
    if (thing?.wire) {
      const [from, to] = robot.endsOf(thing.id);
      return tags.show([
        { at: thing.tube.points[0]!, text: from?.name ?? thing.wire.from, kind: "end" },
        { at: thing.tube.points.at(-1)!, text: to?.name ?? thing.wire.to, kind: "end" },
      ]);
    }
    // From where a picked part belongs to where it is now
    if (thing?.part && !this.tool?.match(/steps/)) {
      const { box, part } = thing;
      const from = box.getCenter(new Vector3()).applyMatrix4(robot.places.get(part.body)!);
      const to = box.getCenter(new Vector3()).applyMatrix4(thing.mesh.matrix);
      if (from.distanceTo(to) > 10) return tags.show([], [{ from, to, home: true }]);
    }
    tags.show([]);
  }

  // --- Drawing

  resize() {
    const { clientWidth: width, clientHeight: height } = this.canvas;
    if (!width || !height) return;
    this.view.width = width;
    this.view.height = height;
    this.stage.resize(width, height, devicePixelRatio);
    this.wake();
  }
  /** Something changed, so draw again until all is still. */
  wake() {
    this.stage.changed();
    this.busy = true;
    if (this.asked) return;
    this.asked = true;
    this.last = 0;
    requestAnimationFrame((now) => this.frame(now));
  }
  private frame(now: number) {
    this.asked = false;
    const real = this.last ? now - this.last : 16;
    const dt = Math.min(0.1, real / 1000);
    this.last = now;
    if (this.last && this.times.push(real) > 240) this.times.shift();
    let moves = false;
    if (this.busy) moves = this.advance(dt);
    // A new overlap beats twice, then rests
    const { time } = look.light;
    if (this.glow.visible && time.value < BEATS) {
      time.value = this.robot.calm ? BEATS : Math.min(BEATS, time.value + dt);
      moves = true;
    }
    this.stage.draw(moves || this.busy, real);
    this.tags.place(this.stage.camera, this.view.width, this.view.height);
    this.busy = moves;
    if (moves || !this.stage.done || this.pointer) {
      this.asked = true;
      requestAnimationFrame((next) => this.frame(next));
    }
  }
  private advance(dt: number): boolean {
    const { robot, view, stage } = this;
    let moves = false;
    const { building } = robot;
    if (building && building.clock !== this.step) {
      const way = Math.sign(this.step - building.clock);
      building.clock += (way * dt) / (way > 0 ? 2.2 : 0.7);
      if ((this.step - building.clock) * way <= 0) building.clock = this.step;
      moves = true;
      this.stale = true;
    } else if (this.tool === "steps" && this.playing) {
      this.pause += dt;
      moves = true;
      if (this.pause > 1.4) {
        this.pause = 0;
        if (this.step < this.steps.length) this.goTo(this.step + 1);
        else {
          this.playing = false;
          this.onchange();
        }
      }
    }
    if (this.stale) {
      const was = robot.spread;
      this.before.copy(robot.bounds);
      const going = robot.step(this.shown, dt);
      if (robot.spread !== was) view.follow(this.before, robot.bounds, robot.cornersOf(undefined, this.shown.cuts));
      this.cuts.update(this.shown);
      if (!going) this.glowNow();
      this.stale = going;
      moves ||= going;
      this.label();
    }
    stage.bounds.copy(robot.bounds);
    if (view.step(dt)) moves = true;
    if (this.pointer && !moves) this.lookUnder();
    return moves || this.stale; // something else may be under the pointer now
  }
  private pause = 0;

  /** The overlap of the clash on screen, worked out once everything is in place. */
  private glowNow() {
    const { clash } = this;
    const key = clash ? `${clash.a} ${clash.b} ${JSON.stringify(this.shown.angles)}` : "";
    if (key === this.glowFor) return;
    this.glowFor = key;
    this.glow.visible = false;
    if (!clash || clash.gap >= 0) return;
    const [a, b] = [clash.a, clash.b].map((id) => this.robot.things.get(id));
    if (!a?.part || !b?.part) return;
    const skin = overlap(a, b);
    if (!skin) return;
    this.glow.geometry.dispose();
    this.glow.geometry = skin;
    this.glow.visible = true;
    look.light.time.value = 0;
  }

  /** Prepares for picking while nothing else is going on. */
  private warmUp() {
    const left = [...this.robot.parts];
    const next = () => {
      const until = performance.now() + 8;
      while (left.length && performance.now() < until) tree(left.pop()!.mesh.geometry);
      if (left.length) setTimeout(next, 60);
    };
    setTimeout(next, 1500);
  }

  // --- Pointer

  private at(event: { clientX: number; clientY: number }): Hit | null {
    const { left, top, width, height } = this.canvas.getBoundingClientRect();
    const x = ((event.clientX - left) / width) * 2 - 1, y = 1 - ((event.clientY - top) / height) * 2;
    const { stress } = this.robot;
    return hit(this.robot, this.stage.camera, x, y) ?? (stress && hit(this.robot, this.stage.camera, x, y, (id) => stress.has(id)));
  }
  private lookUnder() {
    const { pointer } = this;
    this.pointer = null;
    if (!pointer) return;
    const found = this.at({ clientX: pointer.x, clientY: pointer.y });
    const id = found?.thing.id ?? "";
    if (id !== this.robot.pointed) {
      this.robot.pointed = id;
      this.stale = true;
      this.wake();
    }
    this.canvas.style.cursor = this.tool === "measure" ? "crosshair" : !found ? "" : id === this.picked && found.thing.part ? "move" : "pointer";
    this.onpoint(found?.thing ?? null, pointer.x, pointer.y);
  }
  private leave() {
    this.pointer = null;
    if (this.robot.pointed) {
      this.robot.pointed = "";
      this.stale = true;
      this.wake();
    }
    this.onpoint(null, 0, 0);
  }

  private listen() {
    const { canvas, view } = this;
    const down = new Map<number, { x: number; y: number }>();
    let from = { x: 0, y: 0 };
    let slipped = false;
    let pulling: { view: PartView; spot: Vector3; far: number; hand: Vector3; key: string } | null = null;
    let lastTap = -Infinity;

    canvas.addEventListener("pointerdown", (event) => {
      canvas.focus({ preventScroll: true });
      canvas.setPointerCapture(event.pointerId);
      down.set(event.pointerId, { x: event.clientX, y: event.clientY });
      this.leave();
      if (down.size > 1) {
        pulling = null;
        slipped = true;
        return;
      }
      from = { x: event.clientX, y: event.clientY };
      slipped = false;
      const thing = this.robot.things.get(this.picked);
      if (event.button === 0 && thing?.part && !this.tool?.match(/measure|clash|steps/)) {
        const found = this.at(event);
        if (found?.thing === thing) {
          pulling = { view: thing, spot: found.at, far: found.far, hand: thing.hand.clone(), key: `pull ${thing.id} ${event.timeStamp}` };
        }
      }
    });
    canvas.addEventListener("pointermove", (event) => {
      const was = down.get(event.pointerId);
      if (!was) {
        if (event.pointerType === "mouse") {
          this.pointer = { x: event.clientX, y: event.clientY };
          if (!this.asked) this.lookUnder();
        }
        return;
      }
      const dx = event.clientX - was.x, dy = event.clientY - was.y;
      if (!slipped && Math.hypot(event.clientX - from.x, event.clientY - from.y) < CLICK) return;
      slipped = true;
      if (down.size === 2) {
        const [a, b] = [...down.values()] as [typeof was, typeof was];
        const other = was === a ? b : a;
        const wide = Math.hypot(was.x - other.x, was.y - other.y);
        const now = Math.hypot(event.clientX - other.x, event.clientY - other.y);
        view.pan(dx / 2, dy / 2);
        const { left, top } = canvas.getBoundingClientRect();
        if (wide > 0 && now > 0) view.zoom(wide / now, (event.clientX + other.x) / 2 - left, (event.clientY + other.y) / 2 - top);
        this.backAway();
      } else if (pulling) this.pull(pulling, event.clientX - from.x, event.clientY - from.y);
      else if (event.buttons & 6 || event.shiftKey) view.pan(dx, dy);
      else view.orbit(dx, dy);
      down.set(event.pointerId, { x: event.clientX, y: event.clientY });
      this.wake();
    });
    const up = (event: PointerEvent) => {
      if (!down.delete(event.pointerId)) return;
      if (pulling && slipped) this.history.settle();
      pulling = null;
      if (slipped || event.type === "pointercancel" || event.button !== 0) return;
      const found = this.at(event);
      if (this.tool === "measure") return this.measure(found);
      if (this.tool === "steps") return;
      const twice = event.timeStamp - lastTap < 350;
      lastTap = event.timeStamp;
      if (twice && found && found.thing.id === this.picked) return this.zoomTo([found.thing.id]);
      this.pick(found?.thing.id ?? "");
    };
    canvas.addEventListener("pointerup", up);
    canvas.addEventListener("pointercancel", up);
    canvas.addEventListener("pointerleave", () => this.leave());
    canvas.addEventListener("contextmenu", (event) => event.preventDefault());
    canvas.addEventListener("wheel", (event) => {
      event.preventDefault();
      const { left, top } = canvas.getBoundingClientRect();
      const amount = event.deltaMode ? event.deltaY * 30 : event.deltaY;
      view.zoom(Math.exp(Math.max(-120, Math.min(120, amount)) * (event.ctrlKey ? 0.008 : 0.0018)), event.clientX - left, event.clientY - top);
      this.backAway();
      this.wake();
    }, { passive: false });
  }

  /** Moves a part along with the pointer, at the depth where it was taken hold of. */
  private pull({ view, far, hand, key }: { view: PartView; far: number; hand: Vector3; key: string }, x: number, y: number) {
    const { camera } = this.stage;
    const scale = (2 * far * Math.tan((camera.fov * Math.PI) / 360)) / this.view.height;
    const { elements } = camera.matrixWorld;
    const off = new Vector3(elements[0], elements[1], elements[2]).multiplyScalar(x * scale)
      .add(new Vector3(elements[4], elements[5], elements[6]).multiplyScalar(-y * scale));
    off.applyMatrix4(new Matrix4().extractRotation(view.mesh.matrix).invert()).add(hand);
    const moved = { ...this.history.now.moved };
    if (off.length() < 5) delete moved[view.id]; // clicks back into place
    else moved[view.id] = off.toArray() as Vec;
    view.hand.copy(moved[view.id] ? off : off.set(0, 0, 0));
    this.history.set({ moved }, key);
  }
}

/** When a thing goes in within its step: what comes off last goes in first, then wires, then screws. */
const late = (thing: Thing) => (thing.wire ? 5e5 : thing.layer === "screw" ? 1e6 : 0) - (thing.part?.order ?? 0);
