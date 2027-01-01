// Small helpers to build the page.

type Child = Node | string | null | undefined | false;
type Props = Record<string, unknown>;

/** Makes an element. `onclick` and the like are set as they are, the rest become attributes. */
export function h<Tag extends keyof HTMLElementTagNameMap>(tag: Tag, props: Props = {}, ...children: Child[]): HTMLElementTagNameMap[Tag] {
  const element = document.createElement(tag);
  for (const [name, value] of Object.entries(props)) {
    if (value === undefined || value === null || value === false) continue;
    if (name.startsWith("on")) (element as unknown as Props)[name] = value;
    else element.setAttribute(name, value === true ? "" : String(value));
  }
  element.append(...children.filter((child): child is Node | string => !!child || child === ""));
  return element;
}

export const at = <Type extends HTMLElement>(id: string) => document.getElementById(id) as Type;

/** Runs a script that lies beside the page. */
export const run = (name: string) => new Promise<void>((done, fail) => {
  const script = document.createElement("script");
  script.src = name;
  script.onload = () => done();
  script.onerror = () => fail(new Error(`${name} is missing`));
  document.head.append(script);
});

const ICONS = {
  apart: "M4 7.5 12 4l8 3.5-8 3.5zM4 12.5l8 3.5 8-3.5M4 17l8 3.5L20 17",
  cut: "M4 8l8-4 8 4v8l-8 4-8-4zM12 2.5v19M12 4.2l0 15.6",
  move: "M5 20l5-9M10 11l8-5M3.5 20h3M10 13.2a2.2 2.2 0 1 0 0-4.4 2.2 2.2 0 0 0 0 4.4zM18.5 7.8a2 2 0 1 0 0-4 2 2 0 0 0 0 4z",
  measure: "M3 15.5 15.5 3 21 8.5 8.5 21zM7 11.5l2 2M10 8.5l3 3M13 5.5l2 2",
  clash: "M4 4h11v11H4zM9 9h11v11H9zM9 9h6v6H9z",
  stress: "M3 9.5c5 6 13 6 18 0M3 14.5c5 6 13 6 18 0M12 2.5v6M9.5 6.2 12 8.7l2.5-2.5",
  steps: "M4 20v-5h5.5v-5H15V5h5",
  parts: "M9 6h11M9 12h11M9 18h11M4.5 6h.01M4.5 12h.01M4.5 18h.01",
  undo: "M8 5 4 9l4 4M4 9h10a5.5 5.5 0 0 1 0 11h-3",
  redo: "M16 5l4 4-4 4M20 9H10a5.5 5.5 0 0 0 0 11h3",
  view: "M12 4 19 8v8l-7 4-7-4V8zM5 8l7 4 7-4M12 12v8",
  close: "M6 6l12 12M18 6 6 18",
  eye: "M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12zM12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6z",
  gone: "M3 10.5C5 14 8 16 12 16s7-2 9-5.5M12 16v3.5M6.8 14.6 5 17.5M17.2 14.6l1.8 2.9",
  search: "M10.5 17a6.5 6.5 0 1 0 0-13 6.5 6.5 0 0 0 0 13zM15.5 15.5 21 21",
  zoom: "M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5M12 14a2 2 0 1 0 0-4 2 2 0 0 0 0 4z",
  flip: "M4 8h15l-4-4M20 16H5l4 4",
  play: "M7 4.5v15L20 12z",
  pause: "M8 5v14M16 5v14",
  before: "M15 5l-7 7 7 7",
  next: "M9 5l7 7-7 7",
  help: "M9 9a3 3 0 1 1 4.5 2.6c-1 .6-1.5 1.2-1.5 2.4M12 17.8v.01",
} as const;
export type Icon = keyof typeof ICONS;

export function icon(name: Icon): SVGSVGElement {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
  path.setAttribute("d", ICONS[name]);
  svg.append(path);
  return svg;
}
