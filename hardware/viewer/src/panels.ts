// The panels around the picture: the part list, the card, and one tray per tool.

import { at, h, icon } from "./dom.ts";
import type { Icon } from "./dom.ts";
import { isGuess, KINDS, LAYERS } from "./format.ts";
import type { Clash, Kind, Layer, Part, Row } from "./format.ts";
import { to } from "./links.ts";
import type { PartView, Thing, WireView } from "./robot.ts";
import { dollars, rowsFor } from "./shopping.ts";
import { said } from "./sheet.ts";
import type { Cut } from "./state.ts";
import { NIGHT_SCALE, SCALE, score } from "./stress.ts";
import type { Lit, Tool, Viewer } from "./viewer.ts";
import * as words from "./words.ts";
import { many, mm, upper, weight } from "./words.ts";

const TOOLS: [Tool, string, Icon][] = [
  ["apart", "Take apart", "apart"],
  ["cut", "Cut open", "cut"],
  ["move", "Move", "move"],
  ["measure", "Measure", "measure"],
  ["clash", "Clashes", "clash"],
  ["stress", "Stress", "stress"],
  ["steps", "Steps", "steps"],
];

const button = (name: Icon, label: string, onclick: () => void, more: Record<string, unknown> = {}) =>
  h("button", { type: "button", "aria-label": label, title: label, onclick, ...more }, icon(name));
const press = (element: Element, on: boolean) => element.setAttribute("aria-pressed", String(on));

export class Panels {
  private readonly viewer: Viewer;
  private readonly list = at("list");
  private readonly card = at("card");
  private readonly tray = at("tray");
  private readonly rows = new Map<string, HTMLElement>();
  private readonly layerButtons = new Map<Layer, HTMLElement>();
  private readonly dock = new Map<Tool, HTMLElement>();
  private readonly undo: HTMLButtonElement;
  private readonly redo: HTMLButtonElement;
  private readonly back: HTMLButtonElement;
  private readonly guesses: HTMLButtonElement;
  private readonly guessesShort: HTMLButtonElement; // on a phone, where the list is closed
  private search!: HTMLInputElement;
  private trayFor = "";
  private cardFor = "";
  private update: (() => void) | null = null;
  private limb = "Head and neck";
  private area = "";
  private clashes = "";
  private wide = false; // the phone's card, opened up

  constructor(viewer: Viewer) {
    this.viewer = viewer;
    const { robot, history } = viewer;
    const { parts, sample } = robot.file;
    const guesses = parts.filter(isGuess).length;
    at("facts").textContent = `${many(parts.length, "part")}, ${weight(parts.reduce((sum, part) => sum + part.grams, 0))}`;
    const onlyGuesses = () => history.set({ guesses: !history.now.guesses });
    this.guessesShort = h("button", { type: "button", id: "guesses-short", onclick: onlyGuesses, "aria-pressed": "false" }, h("i", { class: "stripes" }), many(guesses, "guess", "guesses"));
    if (guesses) at("title").append(this.guessesShort);
    at("sample").hidden = !sample;

    this.undo = button("undo", "Undo", () => history.undo(), { disabled: true, "aria-keyshortcuts": "Control+Z" });
    this.redo = button("redo", "Redo", () => history.redo(), { disabled: true, class: "roomy", "aria-keyshortcuts": "Control+Shift+Z" });
    this.back = h("button", { type: "button", class: "word", onclick: () => viewer.putBack(), hidden: true }, "Put it all back");
    const views = h("div", { id: "views", popover: "auto" });
    for (const [name, label] of [["start", "Reset"], ["front", "Front"], ["left", "Left"], ["back", "Back"], ["right", "Right"], ["top", "Top"], ["below", "Below"]] as const) {
      views.append(h("button", { type: "button", class: "word", onclick: () => {
        if (name === "start") viewer.reset();
        else viewer.look(name);
        views.hidePopover();
      } }, label));
    }
    at("tools-top").append(
      this.back, this.undo, this.redo,
      button("view", "Look from", () => views.togglePopover(), { id: "views-button" }), views,
      button("help", "Keys and tips", () => this.help(), { class: "roomy" }),
      button("parts", "Part list", () => this.toggleList(), { id: "list-button" }),
    );

    this.guesses = h("button", { type: "button", id: "guesses", onclick: onlyGuesses, "aria-pressed": "false" },
      h("i", { class: "stripes" }), h("span", {}, h("b", {}, many(guesses, "shape is a guess", "shapes are guesses")), h("small", {}, "Striped until we have the real one")));
    this.guesses.hidden = !guesses;
    this.makeList();
    for (const [tool, label, name] of TOOLS) {
      const bad = tool === "clash" ? robot.file.clashes.filter((clash) => !clash.ok && clash.gap < 0).length : 0;
      const one = h("button", { type: "button", "aria-pressed": "false", onclick: () => viewer.open(viewer.tool === tool ? null : tool) },
        icon(name), h("span", {}, label), bad ? h("b", { class: "count" }, String(bad)) : null);
      this.dock.set(tool, one);
      at("dock").append(one);
    }
    const pointer = h("div", { id: "pointer", hidden: true });
    at("model").append(pointer);
    viewer.onpoint = (thing, x, y) => {
      pointer.hidden = !thing;
      if (!thing) return;
      pointer.textContent = thing.name;
      pointer.style.translate = `${Math.min(x + 14, innerWidth - 180)}px ${y + 18}px`;
    };
    viewer.onchange = () => this.refresh();
    addEventListener("keydown", (event) => this.key(event));
    // The big picture gets a frame when somebody tabs to it, not on every click
    addEventListener("keydown", () => document.body.classList.add("keyboard"), true);
    addEventListener("pointerdown", () => document.body.classList.remove("keyboard"), true);
    addEventListener("resize", () => this.fit());
    new ResizeObserver(() => this.fit()).observe(at("bottom"));
    for (const id of ["top", "bottom"]) at(id).hidden = false;
    this.list.hidden = this.narrow;
    this.refresh();
    this.fit();
  }

  private get narrow() {
    return innerWidth < 860;
  }

  /** The card tells about something that has to stay in sight. */
  private get tells() {
    return !!this.viewer.robot.stress || !!this.viewer.lit;
  }

  /** Tells the camera which part of the page is free. */
  fit() {
    const { narrow, viewer } = this;
    let bottom = innerHeight - at("bottom").getBoundingClientRect().top;
    document.body.style.setProperty("--bottom", `${bottom}px`);
    // On a phone the card would cover the spot that it tells about
    if (narrow && this.tells && !this.card.hidden) bottom += this.card.offsetHeight + 6;
    document.body.classList.toggle("busy", !!viewer.tool);
    viewer.view.inset(narrow
      ? { left: 0, right: 0, top: at("sample").hidden ? 146 : 190, bottom }
      : { left: this.list.hidden ? 0 : this.list.offsetWidth + 16, right: innerWidth > 1250 && viewer.tool !== "steps" ? 320 : 0, top: 62, bottom }, viewer.robot.cornersOf(undefined, viewer.shown.cuts));
    viewer.wake();
  }

  private toggleList(show: boolean = !!this.list.hidden) {
    this.list.hidden = !show;
    press(at("list-button"), !!show);
    if (show && this.narrow) this.viewer.pick("");
    this.fit();
  }

  // --- The part list

  private makeList() {
    const { viewer } = this;
    const { robot, history } = viewer;
    this.search = h("input", { type: "search", id: "search", placeholder: "Find a part or wire", "aria-label": "Find a part or wire", autocomplete: "off", oninput: () => this.find() });
    const layers = h("div", { class: "layers", role: "group", "aria-label": "Layers" });
    for (const layer of LAYERS) {
      const count = [...robot.things.values()].filter((thing) => thing.layer === layer).length;
      if (!count) continue;
      const one = h("button", { type: "button", onclick: () => {
        const now = history.now.layers[layer];
        const next = { ...history.now.layers };
        if (!now) next[layer] = "ghost";
        else if (now === "ghost") next[layer] = "hidden";
        else delete next[layer];
        history.set({ layers: next });
      } }, icon("eye"), h("span", {}, words.LAYER_NAMES[layer]), h("small", {}, String(count)));
      this.layerButtons.set(layer, one);
      layers.append(one);
    }
    const groups = h("div", { id: "groups" });
    const add = (title: string, things: Thing[]) => {
      const ids = things.map((thing) => thing.id);
      const group = h("details", { "data-area": title },
        h("summary", {}, h("span", {}, upper(title)), h("small", {}, String(things.length)),
          button("eye", `Hide or show: ${title}`, () => {
            const gone = ids.every((id) => history.now.hidden.has(id));
            const hidden = new Set(history.now.hidden);
            for (const id of ids) if (gone) hidden.delete(id); else hidden.add(id);
            history.set({ hidden });
          })),
        h("ul", {}, ...this.byName(things).map((some) => (some.length < 3 ? some.map((thing) => this.row(thing)) : [
          h("li", { class: "same" }, h("details", {}, h("summary", {}, h("span", {}, some[0]!.name), h("small", {}, String(some.length))), h("ul", {}, ...some.map((thing) => this.row(thing))))),
        ])).flat()));
      groups.append(group);
    };
    for (const area of robot.areas) {
      const things = robot.parts.filter((part) => part.area === area);
      things.sort((a, b) => Number(a.layer === "screw") - Number(b.layer === "screw") || a.name.localeCompare(b.name));
      add(area, things);
    }
    if (robot.wires.length) add("wires", robot.wires);
    this.list.append(
      h("label", { class: "find" }, icon("search"), this.search),
      this.guesses, layers, groups, h("p", { id: "nothing", hidden: true }, "Nothing by that name."),
    );
  }
  private byName(things: Thing[]): Thing[][] {
    const groups = new Map<string, Thing[]>();
    for (const thing of things) groups.set(thing.name, [...(groups.get(thing.name) ?? []), thing]);
    return [...groups.values()];
  }
  private row(thing: Thing) {
    const { viewer } = this;
    const color = `#${thing.solids[0]!.color.getHexString()}`;
    const row = h("li", { "data-id": thing.id },
      h("button", { type: "button", class: "name", onclick: () => {
        viewer.pick(thing.id);
        if (this.narrow) this.toggleList(false);
        viewer.zoomTo([thing.id]);
      } }, h("i", { class: thing.stripes ? "dot stripes" : "dot", style: `--color:${color}` }), h("span", {}, thing.name)),
      button("eye", `Hide or show ${thing.name}`, () => viewer.hide(thing.id)));
    this.rows.set(thing.id, row);
    return row;
  }
  private find() {
    const wanted = this.search.value.trim().toLowerCase().split(/\s+/).filter(Boolean);
    const { guesses } = this.viewer.history.now;
    let any = false;
    // Inner groups first, so that the outer ones know whether anything is left in them
    for (const group of [...this.list.querySelectorAll("details")].reverse()) {
      let some = false;
      for (const row of group.querySelectorAll<HTMLElement>("li[data-id]")) {
        const thing = this.viewer.robot.things.get(row.dataset.id!)!;
        const text = `${thing.name} ${thing.id.replace(/_/g, " ")} ${thing.area} ${thing.layer} ${thing.part ? `${thing.part.maker} ${thing.part.material}` : thing.wire.carries}`.toLowerCase();
        const fits = wanted.every((word) => text.includes(word)) && (!guesses || thing.stripes > 0);
        row.hidden = !fits;
        some ||= fits;
      }
      (group.closest<HTMLElement>(".same") ?? group).hidden = !some;
      if (wanted.length || guesses) group.open = some;
      any ||= some;
    }
    at("nothing").hidden = any;
  }

  // --- After every change

  private refresh() {
    const { viewer } = this;
    const { history, robot } = viewer;
    const { now } = history;
    this.undo.disabled = !history.canUndo;
    this.redo.disabled = !history.canRedo;
    const changed = now.hidden.size + now.ghosts.size + Object.keys(now.layers).length + Object.keys(now.moved).length > 0
      || !!now.focus || now.guesses || now.spread > 0 || Object.values(now.apart).some((one) => one > 0);
    this.back.hidden = !changed || viewer.tool === "steps";
    if (this.guesses.getAttribute("aria-pressed") !== String(now.guesses)) {
      press(this.guesses, now.guesses);
      press(this.guessesShort, now.guesses);
      this.find();
    }
    for (const [layer, one] of this.layerButtons) {
      const how = now.layers[layer] ?? "solid";
      one.dataset.how = how;
      const text = { solid: "shown", ghost: "see-through", hidden: "hidden" }[how];
      one.setAttribute("aria-label", `${words.LAYER_NAMES[layer]}: ${text}`);
      one.title = `${upper(text)}. Click to change.`;
    }
    for (const [id, row] of this.rows) {
      const showing = robot.showing(robot.things.get(id)!, now);
      if (row.dataset.how !== showing) row.dataset.how = showing;
      if (row.classList.contains("picked") !== (viewer.picked === id)) row.classList.toggle("picked");
    }
    for (const [tool, one] of this.dock) {
      press(one, viewer.tool === tool);
      one.classList.toggle("on", (tool === "cut" && now.cuts.some((cut) => cut.on)) || (tool === "apart" && Object.values(now.apart).some((far) => far > 0)));
    }
    document.body.classList.toggle("building", viewer.tool === "steps");
    this.refreshCard();
    this.refreshTray();
  }

  // --- The card

  private refreshCard() {
    const { viewer, card } = this;
    const thing = viewer.tool === "measure" || viewer.tool === "steps" ? undefined : viewer.robot.things.get(viewer.picked);
    const { now } = viewer.history;
    const key = thing ? `${thing.id} ${now.hidden.has(thing.id)} ${now.ghosts.has(thing.id)} ${now.focus?.ids.has(thing.id)} ${thing.id in now.moved} ${this.wide} ${viewer.robot.stress?.has(thing.id) && viewer.kind}` : "";
    if (key === this.cardFor) return;
    const same = key.split(" ")[0] === this.cardFor.split(" ")[0];
    const { scrollTop } = card;
    this.cardFor = key;
    card.hidden = !thing;
    if (!thing) return this.narrow && this.tells ? this.fit() : undefined;
    if (this.narrow) this.list.hidden = true;
    card.classList.toggle("wide", this.wide);
    card.replaceChildren(
      button("close", "Close", () => viewer.pick(""), { class: "close" }),
      ...(thing.part ? this.partCard(thing) : this.wireCard(thing)));
    if (this.narrow && this.tells) this.fit();
    if (same) card.scrollTop = scrollTop;
    if (!same && !this.narrow) {
      const row = this.rows.get(thing.id)!;
      for (let group = row.closest("details"); group; group = group.parentElement!.closest("details")) group.open = true;
      row.scrollIntoView({ block: "nearest" });
    }
  }

  private more() {
    return h("button", { type: "button", class: "more", onclick: () => {
      this.wide = !this.wide;
      this.refreshCard();
    } }, this.wide ? "Less" : "More about it");
  }

  private partCard(view: PartView): Node[] {
    const { viewer } = this;
    const { part } = view;
    const { now } = viewer.history;
    const guess = isGuess(part);
    const facts: [string, Node | string | null][] = [
      ["Version", part.version || null],
      ["Made", [words.KIND_NAMES[part.kind], part.material].filter(Boolean).join(", ")],
      ["Maker", part.maker || null],
      ["Weight", weight(part.grams)],
      ["Size", words.size(part)],
    ];
    const plugs = part.ports.map((port) => {
      const end = `${part.id}.${port.name}`;
      const wire = viewer.robot.wires.find((one) => one.wire.from === end || one.wire.to === end);
      const other = wire && viewer.robot.partOf(wire.wire.from === end ? wire.wire.to : wire.wire.from);
      return h("li", {}, h("b", {}, upper(port.name)),
        wire ? h("button", { type: "button", class: "link", onclick: () => viewer.pick(wire.id) }, other ? `to ${other.name}` : wire.name) : h("span", {}, "nothing plugged in"),
        port.plug ? h("small", {}, port.plug + (port.pins.length ? `: ${port.pins.join(", ")}` : "")) : null);
    });
    const bad = viewer.robot.file.clashes.filter((clash) => !clash.ok && (clash.a === part.id || clash.b === part.id));
    const holders = part.held_by.map((id) => viewer.robot.things.get(id)).filter((one) => !!one);
    return [
      h("h2", {}, part.name),
      h("p", { class: "where" }, upper(part.area)),
      part.purpose ? h("p", { class: "purpose" }, part.purpose) : null,
      ...this.strength(part.id),
      ...this.bought(part.id, part.kind),
      h("div", { class: "actions" },
        this.action("Hide", now.hidden.has(part.id), () => viewer.hide(part.id)),
        this.action("See through", now.ghosts.has(part.id), () => viewer.ghost(part.id)),
        this.action("Only this", !!now.focus?.ids.has(part.id), () => viewer.only(part.id)),
        this.action("Closer", null, () => viewer.zoomTo([part.id]))),
      this.more(),
      h("div", { class: "rest" },
        part.decided ? null : h("p", { class: "open" }, h("b", {}, "Not decided yet."), " Its place here is only an idea."),
        h("p", { class: guess ? "truth guess" : "truth" }, guess ? h("i", { class: "stripes" }) : null,
          h("span", {}, h("b", {}, words.truth(part)), part.shape.tolerance ? `. The outside could be off by ${mm(part.shape.tolerance)}.` : ".",
            part.shape.note ? ` ${part.shape.note}` : "",
            part.shape.link ? h("a", { href: part.shape.link, target: "_blank", rel: "noopener" }, "Where it comes from") : null)),
        h("dl", {}, ...facts.flatMap(([name, value]) => (value ? [h("dt", {}, name), h("dd", {}, value)] : []))),
        ...bad.slice(0, 6).map((clash) => h("button", { type: "button", class: "bad", onclick: () => {
          this.clashes = `${words.CLASHES[words.clashKind(clash)]} ${viewer.robot.file.clashes.filter((one) => !one.ok && words.clashKind(one) === words.clashKind(clash)).length}`;
          viewer.open("clash");
          viewer.showClash(clash);
        } }, h("b", {}, words.clash(clash)), this.nameOf(clash.a === part.id ? clash.b : clash.a))),
        plugs.length ? h("h3", {}, "Plugs into") : null,
        plugs.length ? h("ul", { class: "plugs" }, ...plugs) : null,
        holders.length ? h("h3", {}, "Held by") : null,
        holders.length ? h("ul", { class: "plugs" }, ...this.byName(holders).map((some) =>
          h("li", {}, h("button", { type: "button", class: "link", onclick: () => viewer.pick(some[0]!.id) }, some.length > 1 ? `${some.length} × ${some[0]!.name}` : some[0]!.name)))) : null),
    ].filter((node) => node !== null);
  }

  /** How strong a frame part is, while the Stress tool is open. */
  private strength(id: string): Node[] {
    const { stress } = this.viewer.robot;
    if (!stress?.has(id)) return [];
    const one = stress.parts.get(id);
    if (!one) return [h("p", { class: "strength" }, "There is no map of this part yet. That doesn't mean it's strong enough.")];
    const { map } = one;
    const now = this.viewer.kindOf(id);
    const old = words.outOfDate(map);
    const others = stress.piece(id).filter((other) => other !== id), { on } = stress.spot(id, now);
    return [h("div", { class: "strength" },
      old ? h("p", { class: "old" }, h("i", { class: "stripes" }), h("span", {}, h("b", {}, "Old numbers. "), old)) : null,
      h("p", {}, words.strength(now, map.kinds[now]), others.length ? ` Calculated in one piece with the ${others.map((other) => this.nameOf(other).toLowerCase()).join(" and the ")}${on === id ? "" : ", where the weakest spot is"}.` : null),
      stress.doubt ? h("p", { class: "doubt" }, ...said(stress.doubt)) : null,
      h("div", { class: "rest" }, h("table", {},
        h("tr", {}, h("th", {}, "When"), h("th", {}, "Holds"), h("th", {}, "Needs")),
        ...KINDS.map((kind) => {
          const { holds, needs, hardest, hardest_needs } = map.kinds[kind];
          const last = hardest && hardest_needs && hardest / hardest_needs < holds / needs;
          const row = h("tr", {}, h("td", {}, words.KINDS[kind].name + (kind === map.worst ? ", decides" : "")),
            h("td", {}, words.times(last ? hardest : holds), score(map, kind) < 1 ? h("b", { class: "short" }, " too weak") : null), h("td", {}, (last ? hardest_needs : needs).toFixed(1)));
          row.classList.toggle("now", kind === now);
          return row;
        })),
      h("small", {}, `1.00 means that it cracks, by our careful numbers. Calculated on ${words.day(map.when)} for ${map.version}${map.commit && `, main at ${map.commit}`}${map.falls ? `, with every fall of ${map.falls}` : ""}.`)))];
  }

  /** What the list and the steps say about a part or a wire, with a way there. */
  private bought(id: string, kind: Part["kind"]): Node[] {
    const { sheet, steps } = this.viewer;
    if (!sheet) return [];
    const rows = rowsFor(sheet.rows, id), step = steps.findIndex((one) => one.adds.includes(id));
    const list = (row: Row) => h("a", { href: to.row(row.id) }, "On the list");
    const line = (row: Row, ...ways: Node[]) => {
      const pays = row.parts.includes(id) && kind !== "printed" && kind !== "wire";
      const words = kind === "printed" ? "Printed from" : kind === "wire" ? "Made with" : "Comes with";
      const cost = row.each ? `, ${dollars(row.each)} each` : row.cost ? `, ${dollars(row.cost)}${row.many === "1" ? "" : " in all"}` : "";
      return h("div", {}, pays ? h("p", {}, h("b", {}, `${row.many} needed${cost}`)) : null, h("p", {}, pays ? row.name : `${words}: ${row.name}`),
        h("p", { class: "ways" }, list(row), pays && row.link ? h("a", { href: row.link, target: "_blank", rel: "noopener" }, row.shop ? `At ${row.shop}` : "Its own list") : null, ...ways));
    };
    const ways = step < 0 ? [] : [h("a", { href: to.step(sheet.steps.list[step]!.id), title: steps[step]!.title }, `Step ${step + 1}`)];
    return [h("div", { class: "bought" }, ...rows.map((row, k) => line(row, ...(k === rows.length - 1 ? ways : []))), rows.length ? null : h("p", { class: "ways" }, ...ways))];
  }

  private wireCard(view: WireView): Node[] {
    const { viewer } = this;
    const { wire } = view;
    const ends = viewer.robot.endsOf(wire.id);
    const end = (which: 0 | 1, spec: string) => {
      const part = ends[which];
      const port = spec.slice(spec.lastIndexOf(".") + 1);
      return h("li", {}, h("b", {}, which ? "To" : "From"),
        part ? h("button", { type: "button", class: "link", onclick: () => viewer.pick(part.id) }, part.name) : h("span", {}, spec),
        h("small", {}, `at ${port}${this.plugOf(part?.part, port)}`));
    };
    const label = viewer.sheet?.labels.list.find((one) => one.wire === wire.id);
    const facts: [string, string][] = [["Label", label ? String(label.number) : ""], ["Version", wire.version ?? ""], ["Carries", wire.carries], [label?.cut ? "Cut it" : "Length", mm(label?.cut ?? label?.own ?? wire.length)], ["Size", words.wireKind(wire)]];
    return [
      h("h2", {}, h("i", { class: "wire-color", style: `--color:${wire.color}` }), wire.name),
      wire.decided === false ? h("p", { class: "open" }, h("b", {}, "Not decided yet."), " Where it runs is only an idea.") : null,
      h("ul", { class: "plugs" }, end(0, wire.from), end(1, wire.to)),
      h("dl", {}, ...facts.filter(([, value]) => value).flatMap(([name, value]) => [h("dt", {}, name), h("dd", {}, value)])),
      h("div", { class: "actions" },
        this.action("Hide", viewer.history.now.hidden.has(wire.id), () => viewer.hide(wire.id)),
        this.action("See all of it", null, () => viewer.zoomTo([wire.id]))),
      ...this.bought(wire.id, "wire"),
    ].filter((node) => node !== null);
  }
  private plugOf(part: Part | undefined, name: string) {
    const plug = part?.ports.find((port) => port.name === name)?.plug;
    return plug ? `, ${plug}` : "";
  }
  private action(text: string, on: boolean | null, onclick: () => void) {
    return h("button", { type: "button", onclick, "aria-pressed": on === null ? undefined : String(on) }, text);
  }
  private nameOf(id: string) {
    return this.viewer.robot.things.get(id)?.name ?? id;
  }

  // --- The trays

  private refreshTray() {
    const { viewer, tray } = this;
    const key = `${viewer.tool} ${viewer.measuring} ${this.limb} ${this.area} ${this.clashes} ${viewer.tool === "stress" && `${!!viewer.stress} ${viewer.trouble}`} ${viewer.lit?.line?.back}`;
    if (key !== this.trayFor) {
      this.trayFor = key;
      tray.hidden = !viewer.tool && !viewer.lit?.line;
      this.update = null;
      const make = { apart: () => this.apartTray(), cut: () => this.cutTray(), move: () => this.moveTray(), measure: () => this.measureTray(), clash: () => this.clashTray(), stress: () => this.stressTray(), steps: () => this.stepsTray() };
      tray.className = viewer.tool ?? "lit";
      tray.replaceChildren(...(viewer.tool ? make[viewer.tool]() : viewer.lit ? this.litTray(viewer.lit) : []));
      if (viewer.tool) tray.setAttribute("aria-label", TOOLS.find(([tool]) => tool === viewer.tool)![1]);
      this.fit();
    }
    this.update?.();
  }

  /** What a line of the list lights up, and the way back. */
  private litTray({ ids, line }: Lit): Node[] {
    if (!line) return [];
    const { title, text, count, back } = line, more = ids.size - count;
    const lit = count ? `${many(count, "piece")} in him${more ? `, and ${many(more, "small part")} that come${more === 1 ? "s" : ""} along` : ""}` : `${many(more, "piece")} in him`;
    return [
      h("h2", {}, title), h("p", { class: "now" }, text),
      h("div", { class: "split" }, h("p", { class: "now" }, lit),
        h("div", { class: "chips" }, h("a", { href: back }, "Back to the list"), h("button", { type: "button", onclick: () => this.viewer.putOut() }, "All of him"))),
    ];
  }

  private slider(label: string, min: number, max: number, step: number, oninput: (value: number) => void) {
    const input = h("input", { type: "range", min, max, step, "aria-label": label });
    const draw = () => input.style.setProperty("--at", `${((Number(input.value) - min) / (max - min)) * 100}%`);
    input.oninput = () => {
      draw();
      oninput(Number(input.value));
    };
    input.onchange = () => this.viewer.history.settle();
    const set = (value: number) => {
      if (document.activeElement !== input || Math.abs(Number(input.value) - value) > step) input.value = String(value);
      draw();
    };
    return { input, set };
  }

  private chips(names: [string, string][], now: () => string, choose: (id: string) => void) {
    const all = names.map(([id, text]) => {
      const chip = h("button", { type: "button", onclick: () => choose(id) }, text);
      return { id, chip };
    });
    const draw = () => all.forEach(({ id, chip }) => press(chip, now() === id));
    draw();
    return { row: h("div", { class: "chips", role: "group" }, ...all.map(({ chip }) => chip)), draw };
  }

  private apartTray(): Node[] {
    const { viewer } = this;
    const { robot, history } = viewer;
    const areas: [string, string][] = [["", "Whole robot"], ...robot.areas.map((area): [string, string] => [area, upper(area)])];
    const chips = this.chips(areas, () => this.area, (id) => {
      this.area = id;
      this.refreshTray();
      viewer.zoomToArea(id);
    });
    const value = () => (this.area ? (history.now.apart[this.area] ?? 0) : history.now.spread);
    const { row, set } = this.apartSlider((far) => {
      if (this.area) history.set({ apart: { ...history.now.apart, [this.area]: far } }, `apart ${this.area}`);
      else this.allApart(far);
    });
    const text = h("p", { class: "now", "aria-live": "polite" });
    this.update = () => {
      set(value());
      text.textContent = robot.comingOff(this.area, value()) || (value() > 0 ? "All apart" : "Slide to take it apart. Or click a part, then drag it off.");
    };
    return [chips.row, row, text];
  }
  private apartSlider(oninput: (far: number) => void) {
    const { input, set } = this.slider("How far apart", 0, 1, 0.002, oninput);
    return { row: h("div", { class: "one-slider" }, h("span", {}, "Whole"), input, h("span", {}, "Apart")), set };
  }
  private allApart(far: number) {
    const { history, robot } = this.viewer;
    history.set({ apart: Object.fromEntries(robot.areas.map((area) => [area, far])), spread: far }, "apart");
  }

  private cutTray(): Node[] {
    const { viewer } = this;
    const { history, robot } = viewer;
    const box = robot.bounds.clone();
    const names = ["Front to back", "Left to right", "Top to bottom"];
    const change = (k: number, to: Partial<Cut>, kind = "") => {
      const cuts = history.now.cuts.map((cut, n) => (n === k ? { ...cut, ...to } : cut)) as unknown as [Cut, Cut, Cut];
      history.set({ cuts }, kind);
    };
    const rows = names.map((name, k) => {
      const low = Math.floor(box.min.getComponent(k)) - 2, high = Math.ceil(box.max.getComponent(k)) + 2;
      const { input, set } = this.slider(name, low, high, 0.5, (place) => change(k, { at: place, on: true }, `cut ${k}`));
      const toggle = h("button", { type: "button", class: "switch", onclick: () => change(k, { on: !history.now.cuts[k]!.on }) }, name);
      const flip = button("flip", `Cut away the other side: ${name}`, () => change(k, { flip: !history.now.cuts[k]!.flip, on: true }));
      return { row: h("div", { class: "cut-row" }, toggle, input, flip), draw: () => {
        const { on, at: place, flip: other } = history.now.cuts[k]!;
        press(toggle, on);
        press(flip, other);
        input.classList.toggle("off", !on);
        set(place);
      } };
    });
    this.update = () => rows.forEach((row) => row.draw());
    // Something to look at straight away
    if (!history.now.cuts.some((cut) => cut.on)) queueMicrotask(() => change(1, { on: true, at: Math.round(box.getCenter(box.min.clone()).y) }));
    return rows.map(({ row }) => row);
  }

  private moveTray(): Node[] {
    const { viewer } = this;
    const { history, robot } = viewer;
    const joints = robot.file.bodies.flatMap(({ joint }) => (joint ? [joint] : []));
    const limbs: [string, (name: string) => boolean][] = [
      ["Head and neck", (name) => /^(neck|head)/.test(name)], ["Left leg", (name) => /^left_(?!antenna)/.test(name)],
      ["Right leg", (name) => /^right_(?!antenna)/.test(name)], ["Antennas", (name) => /antenna/.test(name)],
    ];
    const chips = this.chips(limbs.map(([name]) => [name, name]), () => this.limb, (id) => {
      this.limb = id;
      this.refreshTray();
    });
    const inside = limbs.find(([name]) => name === this.limb)![1];
    const rows = joints.filter(({ name }) => inside(name)).map(({ name, min, max }) => {
      const label = words.joint(name).replace(/^(Left|Right|Head|Neck)( leg)?[ ,]*(?=\S)/, (all) => (/^(Head|Neck)/.test(all) ? all : "")) || words.joint(name);
      const { input, set } = this.slider(words.joint(name), min, max, 0.5, (angle) => history.set({ angles: { ...history.now.angles, [name]: angle } }, `joint ${name}`));
      const number = h("output", {});
      return { row: h("label", { class: "joint" }, h("span", {}, /antenna/.test(name) ? words.joint(name) : upper(label)), input, number), draw: () => {
        const angle = history.now.angles[name] ?? 0;
        set(angle);
        number.textContent = `${Math.round(angle)}°`;
      } };
    });
    this.update = () => rows.forEach((row) => row.draw());
    const stands = Object.values(robot.stand).some((angle) => angle);
    return [h("div", { class: "split" }, chips.row, h("div", { class: "chips" },
      h("button", { type: "button", onclick: () => history.set({ angles: robot.stand }) }, stands ? "Stand" : "Back to rest"),
      stands ? h("button", { type: "button", onclick: () => history.set({ angles: Object.fromEntries(joints.map(({ name }) => [name, 0])) }) }, "Legs straight") : null)),
    h("div", { class: "joints" }, ...rows.map(({ row }) => row))];
  }

  private measureTray(): Node[] {
    const { viewer } = this;
    const chips = this.chips([["points", "Between two points"], ["parts", "Gap between two parts"]], () => viewer.measuring, (id) => viewer.setMeasuring(id as "points" | "parts"));
    const text = h("p", { class: "now", "aria-live": "polite" });
    this.update = () => {
      const { measured, measuring } = viewer;
      const [a, b] = measured.parts;
      if (measuring === "points") {
        const have = measured.points.length;
        text.textContent = have === 2 ? "Click again to start over." : have ? "Now click the second point." : "Click a point on the robot.";
      } else if (a && b) {
        const both = `${this.nameOf(a)} and ${this.nameOf(b).toLowerCase()}`;
        text.replaceChildren(h("b", {}, viewer.result ? `${viewer.result} apart: ` : "They touch or overlap: "), `${both}.`);
      }
      else text.textContent = a ? `${this.nameOf(a)} and …? Click the second part.` : "Click a part.";
    };
    return [chips.row, text];
  }

  private clashTray(): Node[] {
    const { viewer } = this;
    const { clashes } = viewer.robot.file;
    if (!clashes.length) return [h("p", { class: "now" }, "The model lists no clashes. That can also mean nobody has checked yet.")];
    const bad = clashes.filter((clash) => !clash.ok).sort((a, b) => a.gap - b.gap);
    const fine = clashes.filter((clash) => clash.ok);
    const kinds: [string, Clash[]][] = [];
    for (const [kind, name] of Object.entries(words.CLASHES)) {
      const some = bad.filter((clash) => words.clashKind(clash) === kind);
      if (some.length) kinds.push([`${name} ${some.length}`, some]);
    }
    if (fine.length) kinds.push([`Meant to be ${fine.length}`, fine]);
    const { questions = [] } = viewer.robot.file;
    if (questions.length) kinds.push([`Questions ${questions.length}`, []]);
    const now = kinds.find(([name]) => name === this.clashes) ?? kinds[0]!;
    const chips = this.chips(kinds.map(([name]) => [name, name]), () => now[0], (name) => {
      this.clashes = name;
      viewer.showClash(null);
      this.refreshTray();
    });
    if (now[0].startsWith("Questions")) {
      return [chips.row, h("p", { class: "now" }, "What only a real part can tell."), h("ul", { class: "clashes" }, ...questions.map(({ ask, why, pairs }) =>
        h("li", { class: "question" }, h("b", {}, ask), h("p", {}, why), ...pairs.map(([a, b, , note]) =>
          h("button", { type: "button", class: "link", onclick: () => {
            viewer.pick(a);
            viewer.zoomTo([a, b]);
          } }, note || `${this.nameOf(a)} and ${this.nameOf(b).toLowerCase()}`)))))];
    }
    const rows = new Map<Clash, HTMLElement>();
    const list = h("ul", { class: "clashes" }, ...now[1].map((clash) => {
      const note = clash.note || words.poseText(clash.pose);
      const one = h("button", { type: "button", onclick: () => viewer.showClash(viewer.clash === clash ? null : clash) },
        h("b", {}, words.clash(clash)), h("span", {}, `${this.nameOf(clash.a)} and ${this.nameOf(clash.b).toLowerCase()}`), note ? h("small", {}, note) : null);
      one.classList.toggle("deep", clash.gap < 0 && !clash.ok);
      rows.set(clash, one);
      return h("li", {}, one);
    }));
    this.nextClash = (way) => {
      const at = viewer.clash ? now[1].indexOf(viewer.clash) : way > 0 ? -1 : 0;
      viewer.showClash(now[1][(at + way + now[1].length) % now[1].length]!);
    };
    let shown: Clash | null = null;
    this.update = () => {
      rows.forEach((one, clash) => press(one, viewer.clash === clash));
      if (viewer.clash && viewer.clash !== shown) rows.get(viewer.clash)?.scrollIntoView({ block: "nearest" });
      shown = viewer.clash;
    };
    return [
      h("div", { class: "split" }, chips.row, h("div", { class: "pair" },
        button("before", "Clash before", () => this.nextClash(-1)), button("next", "Next clash", () => this.nextClash(1)))),
      list,
    ];
  }
  private nextClash = (_way: 1 | -1) => {};

  private stressTray(): Node[] {
    const { viewer } = this;
    if (!viewer.stress) return [h("p", { class: "now" }, viewer.trouble || "Getting the numbers …")];
    const kinds = this.chips([["all", "The worst of each spot"], ...KINDS.map((kind): [string, string] => [kind, words.KINDS[kind].name])], () => viewer.kind, (kind) => viewer.setKind(kind as Kind | "all"));
    const rest = h("button", { type: "button", class: "switch", onclick: () => viewer.setRest(viewer.rest === "ghost" ? "hidden" : "ghost") }, "Hide the rest");
    const { row, set } = this.apartSlider((far) => {
      viewer.goBack();
      this.allApart(far);
    });
    const old = [...viewer.stress.parts.values()].filter(({ map }) => map.old.length).length, none = viewer.stress.without.size;
    const text = h("p", { class: "now about", "aria-live": "polite" });
    this.update = () => {
      kinds.draw();
      press(rest, viewer.rest === "hidden");
      set(viewer.history.now.spread);
      text.textContent = viewer.kind === "all" ? words.ANY_KIND : words.KINDS[viewer.kind].about;
    };
    return [
      kinds.row,
      h("div", { class: "scale" }, h("i", { style: `background: linear-gradient(90deg, ${SCALE.map((color, k) => `light-dark(${color}, ${NIGHT_SCALE[k]})`).join(", ")})` }),
        h("span", {}, "Hardly loaded"), h("span", {}, "Half its strength"), h("span", {}, "It cracks")),
      text,
      old || none ? h("p", { class: "now" }, old ? h("i", { class: "stripes" }) : null, old ? `${many(old, "striped part has", "striped parts have")} old numbers. ` : null, none ? `${many(none, "gray part has", "gray parts have")} no map yet.` : null) : null,
      viewer.stress.doubt ? h("p", { class: "now" }, ...said(viewer.stress.doubt)) : null,
      row,
      h("div", { class: "split" }, rest, h("div", { class: "pair" },
        h("span", {}, "Weakest"), button("before", "The part before", () => viewer.weakest(-1)), button("next", "The next weakest part", () => viewer.weakest(1)))),
    ].filter((node) => node !== null);
  }

  private stepsTray(): Node[] {
    const { viewer } = this;
    const { steps } = viewer;
    if (!steps.length) return [h("p", { class: "now" }, "No build steps yet.")];
    const all = h("a", { class: "all-steps" }, "All steps");
    const number = h("p", { class: "where" }), title = h("h2", {}), text = h("p", {}), tool = h("p", { class: "tool" });
    const play = h("button", { type: "button", onclick: () => {
      viewer.playing = !viewer.playing;
      if (viewer.playing && viewer.step === steps.length) viewer.goTo(1, true);
      viewer.refresh();
    } });
    const before = button("before", "Step before", () => viewer.goTo(viewer.step - 1));
    const next = button("next", "Next step", () => viewer.goTo(viewer.step + 1));
    const bars = steps.map((step, k) => h("button", { type: "button", "aria-label": `Step ${k + 1}: ${step.title}`, title: step.title, onclick: () => viewer.goTo(k + 1) }));
    this.update = () => {
      const step = steps[viewer.step - 1]!;
      number.replaceChildren(`Step ${viewer.step} of ${steps.length}`, ...(viewer.sheet ? [" · ", all] : []));
      all.href = to.step(viewer.sheet?.steps.list[viewer.step - 1]?.id ?? "");
      title.textContent = step.title;
      text.replaceChildren(...said(step.text));
      tool.textContent = step.tool ? `Tool: ${step.tool}` : "";
      play.replaceChildren(icon(viewer.playing ? "pause" : "play"));
      play.setAttribute("aria-label", viewer.playing ? "Pause" : "Play all steps");
      before.disabled = viewer.step === 1;
      next.disabled = viewer.step === steps.length;
      bars.forEach((bar, k) => {
        bar.classList.toggle("done", k < viewer.step);
        if (k === viewer.step - 1) bar.setAttribute("aria-current", "step");
        else bar.removeAttribute("aria-current");
      });
    };
    return [
      h("div", { class: "bars" }, ...bars),
      h("div", { class: "step" }, before, h("div", { class: "title" }, number, title), play, next, h("div", { class: "text", "aria-live": "polite" }, text, tool)),
    ];
  }

  // --- Keys

  private help() {
    const box = at<HTMLDialogElement>("help");
    const rows: [string, string][] = [
      ["Drag", "Turn it. With the right button or Shift: move it."],
      ["Wheel or pinch", "Closer or farther"],
      ["Click", "Pick a part. Twice: go closer."],
      ["Drag the picked part", "Pull it off"],
      ["Arrows, + and −", "Turn and zoom"],
      ["[ and ]", "Part or clash before, and the next one. In Stress: from the weakest part on"],
      ["H, G, O", "Hide, see through, only this one"],
      ["F", "Closer to the picked part, or all of it"],
      ["1 to 6", "Front, left, back, right, top, below"],
      ["A, C, M, D, X, S, B", "Take apart, cut, move, measure, clashes, stress, building steps"],
      ["Ctrl+Z, Ctrl+Shift+Z", "Undo, redo"],
      ["P", "Put it all back"],
      ["/", "Find a part"],
      ["Esc", "Close or let go"],
    ];
    box.replaceChildren(
      h("form", { method: "dialog" }, h("button", { "aria-label": "Close", class: "close" }, icon("close"))),
      h("h2", {}, "Mouse, touch and keys"),
      h("dl", {}, ...rows.flatMap(([keys, what]) => [h("dt", {}, keys), h("dd", {}, what)])));
    box.showModal();
  }

  private key(event: KeyboardEvent) {
    const { viewer } = this;
    const { history, view } = viewer;
    const target = event.target as HTMLElement;
    const typing = target.matches("input[type=search]");
    const sliding = target.matches("input[type=range]");
    if (at<HTMLDialogElement>("help").open || document.documentElement.dataset.tab !== "3d") return;
    if (event.key === "Escape") {
      if (typing) {
        this.search.value = "";
        this.find();
        this.search.blur();
      } else if (viewer.clash) viewer.showClash(null);
      else if (viewer.picked) viewer.pick("");
      else if (viewer.tool) viewer.open(null);
      else if (viewer.lit) viewer.putOut();
      else if (this.narrow && !this.list.hidden) this.toggleList(false);
      return;
    }
    if (typing) return;
    const key = event.key.toLowerCase();
    if (event.ctrlKey || event.metaKey) {
      if (key === "z" && event.shiftKey) history.redo();
      else if (key === "z") history.undo();
      else if (key === "y") history.redo();
      else return;
      return event.preventDefault();
    }
    if (event.altKey) return;
    const tools: Record<string, Tool> = { a: "apart", c: "cut", m: "move", d: "measure", x: "clash", s: "stress", b: "steps" };
    const { picked } = viewer;
    const isPart = !!viewer.robot.things.get(picked)?.part;
    if (tools[key]) viewer.open(viewer.tool === tools[key] ? null : tools[key]!);
    else if (key >= "1" && key <= "6") viewer.look((["front", "left", "back", "right", "top", "below"] as const)[Number(key) - 1]!);
    else if (key === "h" && picked) viewer.hide(picked);
    else if (key === "g" && isPart) viewer.ghost(picked);
    else if (key === "o" && isPart) viewer.only(picked);
    else if (key === "f") viewer.zoomTo(picked ? [picked] : null);
    else if (key === "p") viewer.putBack();
    else if (key === "r") viewer.reset();
    else if (key === "/") {
      this.toggleList(true);
      this.search.focus();
    } else if (key === "?") this.help();
    else if ((key === "[" || key === "]") && viewer.tool === "clash") this.nextClash(key === "]" ? 1 : -1);
    else if ((key === "[" || key === "]") && viewer.tool === "stress") viewer.weakest(key === "]" ? 1 : -1);
    else if (key === "[" || key === "]") this.neighbor(key === "]" ? 1 : -1);
    else if (key === "+" || key === "=") view.zoom(0.85);
    else if (key === "-") view.zoom(1.18);
    else if (!sliding && key.startsWith("arrow")) {
      if (viewer.tool === "steps" && (key === "arrowleft" || key === "arrowright") && target !== viewer.canvas) viewer.goTo(viewer.step + (key === "arrowright" ? 1 : -1));
      else view.orbit(key === "arrowleft" ? 40 : key === "arrowright" ? -40 : 0, key === "arrowup" ? 30 : key === "arrowdown" ? -30 : 0);
    } else return;
    event.preventDefault();
    viewer.wake();
  }
  private neighbor(way: 1 | -1) {
    const ids = [...this.rows].filter(([, row]) => !row.hidden).map(([id]) => id);
    const { picked } = this.viewer;
    const from = ids.indexOf(picked);
    const next = ids[(from < 0 ? (way > 0 ? 0 : ids.length - 1) : from + way + ids.length) % ids.length];
    if (next) this.viewer.pick(next);
  }
}
