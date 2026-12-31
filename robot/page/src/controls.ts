// Turns keys, thumbs on the pads and a game controller into one set of numbers from -1 to 1.
import type { Drive } from "./messages.ts";

export type Sticks = Pick<Drive, "forward" | "left" | "turn_left" | "look_up" | "look_left">;

export const LET_GO: Sticks = { forward: 0, left: 0, turn_left: 0, look_up: 0, look_left: 0 };

const KEYS: Record<string, Partial<Sticks>> = {
  KeyW: { forward: 1 }, ArrowUp: { forward: 1 },
  KeyS: { forward: -1 }, ArrowDown: { forward: -1 },
  KeyA: { turn_left: 1 }, ArrowLeft: { turn_left: 1 },
  KeyD: { turn_left: -1 }, ArrowRight: { turn_left: -1 },
  KeyQ: { left: 1 }, KeyE: { left: -1 },
  KeyI: { look_up: 1 }, KeyK: { look_up: -1 },
  KeyJ: { look_left: 1 }, KeyL: { look_left: -1 },
};

export const isDriveKey = (code: string) => code in KEYS;

export function fromKeys(held: Iterable<string>): Sticks {
  return add(...[...held].map((code) => KEYS[code] ?? {}));
}

/** Adds up what every control asks for, and never goes past the end of a stick. */
export function add(...all: Partial<Sticks>[]): Sticks {
  const sum = { ...LET_GO };
  for (const name of Object.keys(sum) as (keyof Sticks)[]) {
    const total = all.reduce((so_far, sticks) => so_far + (sticks[name] ?? 0), 0);
    sum[name] = Math.round(Math.max(-1, Math.min(1, total)) * 1000) / 1000 || 0;
  }
  return sum;
}

/** A stick pushed to x, y. Near the middle is nothing, and from there it grows smoothly. */
export function push(x: number, y: number, dead = 0.12): [number, number] {
  const far = Math.hypot(x, y);
  if (far <= dead) return [0, 0];
  const strength = (Math.min(far, 1) - dead) / (1 - dead);
  return [(x / far) * strength, (y / far) * strength];
}

export const walkPad = ([right, up]: [number, number]) => ({ forward: up, turn_left: -right });
export const lookPad = ([right, up]: [number, number]) => ({ look_up: up, look_left: -right });

// Where things are on an Xbox controller, which browsers call the standard layout.
const A = 0, B = 1, Y = 3, LB = 4, RB = 5, MENU = 9, RIGHT_STICK = 11;

export type Pressed = { go: boolean; stop: boolean; ahead: boolean; light: boolean; wander: boolean };

export function fromGamepad(pad: Pick<Gamepad, "axes" | "buttons">): Sticks & Pressed {
  const [x = 0, y = 0, look_x = 0, look_y = 0] = pad.axes;
  const down = (button: number) => pad.buttons[button]?.pressed ?? false;
  return {
    ...add(walkPad(push(x, -y)), lookPad(push(look_x, -look_y)), {
      left: Number(down(LB)) - Number(down(RB)),
    }),
    go: down(A),
    stop: down(B),
    ahead: down(RIGHT_STICK),
    light: down(Y),
    wander: down(MENU), // nobody hits that one by accident
  };
}

/** A round pad that works like a stick: put a thumb or the mouse down and push away from there. */
export class Pad {
  at: [number, number] = [0, 0];
  private readonly element: HTMLElement;
  private finger?: number;
  private from = [0, 0];

  constructor(element: HTMLElement) {
    this.element = element;
    element.addEventListener("pointerdown", (event) => {
      if (this.finger !== undefined || event.button > 0) return;
      this.finger = event.pointerId;
      this.from = [event.clientX, event.clientY];
      element.setPointerCapture(event.pointerId);
      const box = element.getBoundingClientRect();
      element.style.setProperty("--from-x", `${event.clientX - box.left}px`);
      element.style.setProperty("--from-y", `${event.clientY - box.top}px`);
      element.classList.add("held");
    });
    element.addEventListener("pointermove", (event) => {
      if (event.pointerId === this.finger) this.move(event.clientX, event.clientY);
    });
    for (const end of ["pointerup", "pointercancel", "lostpointercapture"] as const) {
      element.addEventListener(end, (event) => {
        if (event.pointerId === this.finger) this.letGo();
      });
    }
  }

  private move(x: number, y: number) {
    const reach = this.element.querySelector(".knob")!.clientWidth * 0.72;
    const right = (x - this.from[0]!) / reach;
    const up = (this.from[1]! - y) / reach;
    this.show(right, up);
    this.at = push(right, up);
  }

  /** Shows what the keys or a game controller are doing. */
  follow(right: number, up: number) {
    if (this.finger === undefined) this.show(right, up);
  }

  letGo() {
    this.finger = undefined;
    this.at = [0, 0];
    this.element.classList.remove("held");
    this.show(0, 0);
  }

  private show(right: number, up: number) {
    const far = Math.max(1, Math.hypot(right, up));
    this.element.style.setProperty("--x", `${right / far}`);
    this.element.style.setProperty("--y", `${-up / far}`);
  }
}
