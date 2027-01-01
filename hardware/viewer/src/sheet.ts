// Draws the tabs beside the 3D one: shopping, building and wiring. Everything on them comes from sheet.json.

import { h, icon } from "./dom.ts";
import type { Icon } from "./dom.ts";
import type { Label, Row, Sheet, SheetStep, Text } from "./format.ts";
import { to } from "./links.ts";
import { about, asText, dollars, grouped, left } from "./shopping.ts";
import type { By } from "./shopping.ts";
import type { Kept, Ticks } from "./ticks.ts";
import { upper } from "./words.ts";

/** Words with their links and bold parts. */
export function said(text: Text): (Node | string)[] {
  return text.split(/(\[[^\]]+\]\([^)]+\)|\*\*[^*]+\*\*)/).filter(Boolean).map((piece) => {
    const [, words, link] = /^\[([^\]]+)\]\(([^)]+)\)$/.exec(piece) ?? [];
    if (words && link) return away(link, words);
    return piece.startsWith("**") ? h("b", {}, piece.slice(2, -2)) : piece;
  });
}
/** A link, to another site or inside the page. */
const away = (link: string, words: string, more: Record<string, unknown> = {}) =>
  h("a", { href: link, ...(link.startsWith("#") ? {} : { target: "_blank", rel: "noopener" }), ...more }, words);
const show = (href: string, label: string) => h("a", { class: "show", href, "aria-label": `Show in 3D: ${label}` }, icon("view"), "Show in 3D");
const panel = (id: string, title: string, ...inside: (Node | string | null)[]) =>
  h("section", { id, class: "panel", "aria-labelledby": `${id}-title` }, h("h2", { id: `${id}-title` }, title), ...inside);
const note = (text: Text) => (text ? h("p", { class: "note" }, ...said(text)) : null);
const pressed = (name: Icon | null, words: string, on: boolean, onclick: (button: HTMLButtonElement) => void) => {
  const button = h("button", { type: "button", "aria-pressed": String(on), onclick: () => onclick(button) }, name && icon(name), words);
  return button;
};
const day = (date: string) => new Date(`${date}T12:00:00`).toLocaleDateString("en-US", { month: "short", day: "numeric" });

/** Ways to jump around in a long tab. */
const jumps = (names: [string, string][]) => h("nav", { class: "jumps", "aria-label": "On this page" }, ...names.map(([place, words]) => h("a", { href: `#${place}` }, words)));

// --- Shopping

const FROM = { page: "read", search: "from a web search,", ours: "our note of" } as const;

const KEPT: Record<Kept, string> = {
  here: "Ticks are kept in this browser.",
  everywhere: "Ticks are kept for you, on all your devices.",
  later: "Ticks are kept in this browser, and on your other devices once there's a connection again.",
};

/** Where to get it, and how we know the price. */
function source(row: Row): Node[] {
  const small = (...inside: (Node | string)[]) => h("small", {}, ...inside);
  const found: Node[] = [];
  if (row.how === "list") found.push(row.link ? away(row.link, "Its own list", { class: "shop" }) : h("b", {}, "Its own list"));
  else if (row.how === "guess") found.push(row.link ? away(row.link, row.shop || "Look here", { class: "shop" }) : h("b", {}, row.shop || "No shop yet"), h("span", { class: "mark guess" }, "guess"));
  else if (row.read && row.how) found.push(row.link ? away(row.link, row.shop, { class: "shop" }) : h("b", {}, row.shop), ...(row.code ? [h("span", {}, row.code)] : []), small(`${FROM[row.how]} ${day(row.read)}`));
  if (row.also) found.push(small("or ", away(row.also.link, row.also.shop), `, ${dollars(row.also.price)}`));
  return found;
}

function line(row: Row, ticks: Ticks): HTMLElement {
  const box = h("input", { type: "checkbox", id: `tick-${row.id}`, "aria-label": `Bought: ${row.name}`, onchange: () => ticks.set(row.id, box.checked) });
  const tags = [row.flag, row.optional && "optional"].filter((tag) => !!tag) as string[];
  return h("li", { id: to.row(row.id).slice(1), "data-row": row.id },
    box,
    h("div", { class: "what" },
      h("label", { for: `tick-${row.id}` }, row.name), ...tags.map((tag) => h("span", { class: "mark" }, tag)),
      h("p", {}, ...said(row.why)), note(row.note)),
    h("div", { class: "many" }, h("b", {}, row.many), row.buy ? h("small", {}, `buy ${row.buy}`) : null),
    h("div", { class: "cost" }, row.cost ? h("b", {}, dollars(row.cost)) : row.flag === "No price yet" ? "no price yet" : "", row.each ? h("small", {}, `${dollars(row.each)} each`) : null),
    h("div", { class: "from" }, ...source(row)),
    row.parts.length + row.wires.length + row.with.length ? show(to.showRow(row.id), row.name) : null);
}

export function shopping(sheet: Sheet, ticks: Ticks): Node[] {
  const { sums, rows } = sheet;
  const lines = new Map(rows.map((row) => [row.id, line(row, ticks)]));
  let by: By = "group", hide = false;
  const list = h("div", { class: "list" }), open = h("p", { class: "left", "aria-live": "polite" }), copied = h("span", { role: "status" });
  const kept = h("p", { class: "note kept" });
  const order = () => {
    list.replaceChildren(...grouped(rows, by).map(({ name, rows: some, sum }) =>
      h("section", {}, h("h3", {}, name, h("span", {}, sum ? dollars(sum) : "")), h("ul", {}, ...some.map((row) => lines.get(row.id)!)))));
    draw();
  };
  const draw = () => {
    for (const row of rows) {
      const one = lines.get(row.id)!, done = ticks.has(row.id);
      one.querySelector("input")!.checked = done;
      one.classList.toggle("done", done);
      one.hidden = hide && done;
    }
    for (const group of list.children) (group as HTMLElement).hidden = ![...group.querySelectorAll("li")].some((one) => !one.hidden);
    const now = left(rows, (id) => ticks.has(id));
    open.replaceChildren(...(now.open.length ? [h("b", {}, String(now.open.length)), ` of ${now.of} still to buy, `, h("b", {}, dollars(now.sum)), " without shipping"] : ["All bought."]));
    kept.textContent = KEPT[ticks.kept];
  };
  ticks.onchange = draw;
  const ways = ([["group", "By purpose"], ["shop", "By shop"]] as const).map(([way, words]) => ({ way, button: pressed(null, words, way === by, () => {
    by = way;
    for (const one of ways) one.button.setAttribute("aria-pressed", String(one.way === by));
    order();
  }) }));
  const bar = h("div", { class: "bar" },
    ...ways.map(({ button }) => button),
    pressed("gone", "Hide bought", hide, (button) => {
      hide = !hide;
      button.setAttribute("aria-pressed", String(hide));
      draw();
    }),
    h("button", { type: "button", onclick: async () => {
      const { open: some } = left(rows, (id) => ticks.has(id));
      try {
        await navigator.clipboard.writeText(asText(some));
        copied.textContent = `Copied ${some.length} lines.`;
      } catch {
        copied.textContent = "Copying isn't allowed here. Select the list by hand.";
      }
      setTimeout(() => (copied.textContent = ""), 4000);
    } }, "Copy what's left"), copied);
  order();
  const sum = (name: string, value: number, more = "", big = false) => h("div", { class: big ? "all" : undefined }, h("dt", {}, name), h("dd", {}, about(value)), more ? h("dd", { class: "note" }, more) : null);
  return [
    h("header", { class: "panel top" },
      h("div", {}, h("h1", {}, "What to buy"), h("p", { class: "state" }, sheet.state), ...sheet.notes.map(note)),
      h("dl", {},
        sum("Everything for one robot", sums.robot), sum("Tools", sums.tools),
        sum(`Shipping from ${sums.shops} shops`, sums.ships, sheet.sums_notes.ships),
        sum("In all", sums.all, sheet.sums_notes.all, true))),
    jumps([["buy", "The list"], ["shops", "The shops"]]),
    panel("buy", "The list", note(sheet.prices), bar, kept, open, list),
    panel("shops", "The shops", note(sheet.shops_note),
      h("table", {}, h("thead", {}, h("tr", {}, h("th", {}, "Shop"), h("th", {}, "You spend"), h("th", {}, "Shipping"))),
        h("tbody", {}, ...sheet.shops.map((shop) => h("tr", {},
          h("td", {}, h("b", {}, shop.name), shop.notes.length ? h("small", {}, shop.notes.join(" ")) : null),
          h("td", {}, shop.spent ? dollars(shop.spent) : shop.unknown ? "no price yet" : "see board"),
          h("td", {}, shop.words, shop.guess ? h("span", { class: "mark guess" }, "guess") : null)))))),
  ];
}

// --- Building

const NUMBERS = ["No", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight"];

function step(one: SheetStep, number: number): HTMLElement {
  const facts = [one.alone, one.tool && `Tool: ${one.tool}`, one.versions].filter(Boolean).join(" · ");
  return h("li", { id: to.step(one.id).slice(1) },
    h("span", { class: "number" }, String(number)),
    h("div", {},
      h("h4", {}, one.title), h("p", {}, ...said(one.start)), facts ? h("p", { class: "note" }, facts) : null,
      one.more || one.parts.length ? h("details", {}, h("summary", {}, one.more ? "How exactly" : "Which parts"),
        one.more ? h("p", {}, ...said(one.more)) : null, one.parts.length ? h("p", { class: "note" }, `Parts: ${one.parts.join(", ")}`) : null) : null,
      one.adds.length ? show(to.showStep(one.id), one.title) : null));
}

export function build(sheet: Sheet): Node[] {
  const { safety, checks, steps, care, questions } = sheet;
  const benches: { name: string; list: HTMLElement[] }[] = [];
  steps.list.forEach((one, k) => {
    if (benches.at(-1)?.name !== one.bench) benches.push({ name: one.bench, list: [] });
    benches.at(-1)!.list.push(step(one, k + 1));
  });
  const all = `${NUMBERS[checks.list.length] ?? checks.list.length} check${checks.list.length === 1 ? "" : "s"}`;
  return [
    jumps([["safety", "Battery first"], ["checks", all], ["steps", `${steps.list.length} steps`], ["care", "Now and then"], ...(questions.length ? [["open", "Not known yet"] as [string, string]] : [])]),
    panel("safety", "The battery, before it comes near him", h("div", { class: "cards" }, ...safety.map(({ title, text }) => h("div", { class: "danger" }, h("h3", {}, title), h("p", {}, ...said(text)))))),
    panel("checks", all, note(checks.note), h("ol", { class: "order" }, ...checks.list.map((one, k) => h("li", {}, h("span", { class: "number" }, String(k + 1)),
      h("div", {}, h("h4", {}, one.name), h("p", {}, ...said(one.how)), h("p", { class: "note" }, "It passes when ", ...said(one.goal), ". ", away(one.link, "How to do it"))))))),
    panel("steps", "How he goes together", note(steps.note), ...benches.flatMap(({ name, list }) => [h("h3", {}, name), h("ol", { class: "order" }, ...list)])),
    panel("care", "What to look at now and then", note(care.note), h("ul", { class: "plain" }, ...care.list.map((one) => h("li", {}, h("b", {}, one.name), ` ${one.when}. `, ...said(one.how))))),
    questions.length ? panel("open", "Not known yet", h("ul", { class: "plain" }, ...questions.map(({ ask, why }) => h("li", {}, h("b", {}, ask), ` ${why}`)))) : null,
  ].filter((node) => node !== null);
}

// --- Wiring

const lengthOf = ({ cut, own }: Label) => (cut ? `Cut it ${cut} mm long` : own ? `Ready-made, ${own} mm` : "Ready-made");
const label = (one: Label) => h("tr", {},
  h("td", { class: "number" }, String(one.number)), h("td", {}, one.wire ? h("a", { href: to.part(one.wire) }, one.cable) : one.cable, h("small", {}, lengthOf(one))),
  h("td", {}, one.ends[0]), h("td", {}, one.ends[1]));

export function wiring(sheet: Sheet): Node[] {
  const { wiring: picture, labels } = sheet;
  const image = h("img", { src: "wiring.webp", width: picture.width, height: picture.height, alt: picture.alt, loading: "lazy" });
  const frame = h("div", { class: "picture", tabindex: "0", role: "group", "aria-label": upper(picture.alt) }, image);
  return [
    jumps([["picture", "The picture"], ["labels", "The labels"]]),
    panel("picture", "The wiring", note(picture.note), frame, h("p", { class: "note" }, away(picture.full, "The picture in full size"))),
    panel("labels", "Label both ends of every cable", note(labels.note),
      h("table", { class: "labels" }, h("thead", {}, h("tr", {}, h("th", {}, ""), h("th", {}, "Cable"), h("th", {}, "One end"), h("th", {}, "Other end"))), h("tbody", {}, ...labels.list.map(label))),
      labels.missing ? note(labels.missing) : null),
  ];
}
