// Lines and labels drawn over the picture, stuck to points on the robot.

import { Vector3 } from "three";
import type { Camera } from "three";
import { at, h } from "./dom.ts";

export type Tag = { at: Vector3; text: string; kind?: "bad" | "end" | "far" | "dot" | "spot" };
export type Line = { from: Vector3; to: Vector3; home?: boolean };

const point = new Vector3();

export class Tags {
  private readonly box = at("tags");
  private readonly svg = document.getElementById("lines") as unknown as SVGSVGElement;
  private tags: { tag: Tag; element: HTMLElement }[] = [];
  private lines: { line: Line; element: SVGLineElement }[] = [];

  show(tags: Tag[], lines: Line[] = []) {
    this.tags = tags.map((tag) => ({ tag, element: h("span", { class: `tag ${tag.kind ?? ""}` }, tag.text) }));
    this.box.replaceChildren(...this.tags.map(({ element }) => element));
    this.lines = lines.map((line) => ({ line, element: document.createElementNS("http://www.w3.org/2000/svg", "line") }));
    for (const { line, element } of this.lines) if (line.home) element.classList.add("home");
    this.svg.replaceChildren(...this.lines.map(({ element }) => element));
  }
  /** Puts them where their points are on the screen now. */
  place(camera: Camera, width: number, height: number) {
    const spot = (from: Vector3) => {
      point.copy(from).project(camera);
      return { x: ((point.x + 1) / 2) * width, y: ((1 - point.y) / 2) * height, seen: point.z < 1 };
    };
    const spots = this.tags.map(({ tag }) => spot(tag.at));
    this.tags.forEach(({ tag, element }, k) => {
      const { x, y, seen } = spots[k]!;
      element.style.translate = `${x.toFixed(1)}px ${y.toFixed(1)}px`;
      element.hidden = !seen;
      // The two ends of a short wire: put one name to the left, so that both can be read
      const other = spots[1 - k];
      const close = tag.kind === "end" && !!other && Math.abs(other.y - y) < 28 && Math.abs(other.x - x) < 220;
      const over = tag.kind === "spot" && x + element.offsetWidth + 24 > width;
      element.classList.toggle("turned", over || (close && (x < other.x || (x === other.x && k === 0))));
    });
    for (const { line, element } of this.lines) {
      const a = spot(line.from), b = spot(line.to);
      element.setAttribute("x1", a.x.toFixed(1));
      element.setAttribute("y1", a.y.toFixed(1));
      element.setAttribute("x2", b.x.toFixed(1));
      element.setAttribute("y2", b.y.toFixed(1));
    }
  }
}
