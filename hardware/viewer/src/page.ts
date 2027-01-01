// The page around it all: the tabs, the links inside it, and when the 3D part gets loaded.

import { at, h, run } from "./dom.ts";
import type { Sheet } from "./format.ts";
import { read, TABS } from "./links.ts";
import type { Goal, Tab } from "./links.ts";
import * as sheet from "./sheet.ts";
import { Ticks } from "./ticks.ts";

/** What the 3D part, app.js, lets the page do. */
export type Model = { go(goal: Goal): void; sleep(): void; wake(): void };
declare global {
  interface Window {
    /** Set by sheet.js. */
    sheet?: Sheet;
    /** Set by app.js: here once Bob stands there. */
    started?: Promise<Model>;
  }
}

const KEEP = "bob-tab";
const NAMES: Record<Tab, string> = { "3d": "3D", shopping: "Shopping", build: "Build", wiring: "Wiring" };
const root = document.documentElement;
const facts = window.sheet;
/** How far down each tab was. */
const places = new Map<Tab, number>();
let now: Tab | null = null;
let model: Promise<Model> | null = null;

function kept(): Tab {
  try {
    const tab = localStorage.getItem(KEEP) as Tab;
    if (TABS.includes(tab)) return tab;
  } catch {
    // Then it starts with him
  }
  return "3d";
}

/** Gets the 3D part, the first time that somebody wants to see it. */
const getModel = () => (model ??= run("app.js").then(() => window.started!));

function open(tab: Tab) {
  if (now === tab) return;
  if (now) places.set(now, scrollY);
  if (now === "3d") void model?.then((one) => one.sleep()).catch(() => {});
  now = tab;
  root.dataset.tab = tab;
  for (const link of at("tabs").children) {
    if (link.getAttribute("href") === `#${tab}`) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  for (const one of TABS) if (one !== "3d") at(one).hidden = one !== tab;
  document.title = tab === "3d" ? "Bob, taken apart" : `Bob: ${NAMES[tab].toLowerCase()}`;
  try {
    localStorage.setItem(KEEP, tab);
  } catch {
    // It doesn't stay then
  }
  scrollTo(0, places.get(tab) ?? 0);
}

function go() {
  const way = read(location.hash) ?? { tab: kept() };
  open(way.tab);
  if (way.tab === "3d") {
    void getModel().then((one) => {
      if (now !== "3d") return;
      one.wake();
      if (way.goal) one.go(way.goal);
    }).catch(() => {}); // it says so itself
    return;
  }
  const place = way.place && document.getElementById(way.place);
  if (!place) return;
  place.closest("details")?.setAttribute("open", "");
  place.scrollIntoView({ block: "start" });
  if (/^(buy|step)-/.test(way.place!)) {
    place.classList.remove("here");
    void place.offsetWidth; // so that it lights up again
    place.classList.add("here");
  }
}

for (const tab of TABS) at("tabs").append(h("a", { href: `#${tab}` }, NAMES[tab]));
if (facts) {
  at("shopping").append(...sheet.shopping(facts, new Ticks()));
  at("build").append(...sheet.build(facts));
  at("wiring").append(...sheet.wiring(facts));
} else {
  for (const tab of TABS) if (tab !== "3d") at(tab).append(h("p", { class: "panel" }, "This copy of the page has no list."));
}
// Where there's room, and on paper, all of a step is there at once. Paper is narrow, but that doesn't count
const roomy = matchMedia("(min-width: 860px)"), folds = [...document.querySelectorAll<HTMLDetailsElement>(".sheet details")];
let before: boolean[] | null = null;
const unfold = () => {
  if (!before) for (const one of folds) one.open = roomy.matches;
};
roomy.addEventListener("change", unfold);
unfold();
addEventListener("beforeprint", () => {
  before ??= folds.map((one) => one.open);
  for (const one of folds) one.open = true;
});
addEventListener("afterprint", () => {
  folds.forEach((one, k) => (one.open = before?.[k] ?? one.open));
  before = null;
});
history.scrollRestoration = "manual";
addEventListener("hashchange", go);
go();
