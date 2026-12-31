// What the page says, and when.
import type { State } from "./messages.ts";

export type Situation = {
  state?: State;
  lost: boolean;
  outdated: boolean;
  delay?: number; // ms
  picture?: number; // how long it has stood still, in ms
  missing?: number; // or how long there hasn't been any, in ms
  takenOver: boolean; // somebody else took over from this page
  held?: State["held_back"]; // what stopped it a moment ago
};

const SLOW = 400; // ms there and back; the robot drops commands not long after that
export const FROZEN = 700; // ms
const MISSING = 4000; // ms
const LOW_BATTERY = 15; // percent

/** The one thing the driver most needs to know right now. */
export function notice(now: Situation): string {
  const { state } = now;
  if (now.outdated) return "Bob has different software now. Reload this page.";
  if (!state) return "Looking for Bob …";
  if (now.lost && state.problem) return `No connection any more. The last he said: ${state.problem}`;
  if (now.lost) return "No connection. Bob stops by himself. Trying again …";
  if (state.problem && (state.stopped || state.doing === "fallen")) return state.problem;
  if (state.doing === "fallen" && state.stopped) return "He fell. Carry on to let him get up.";
  if (state.doing === "fallen") return "He fell. He gets up by himself in a moment.";
  if (state.doing === "sitting") return state.stopped ? "He is resting." : "He gets up from his rest. You can drive again after that.";
  if (state.doing === "getting up") return "He is getting up. You can drive again after that.";
  if (state.driver === "controller") return "The controller is driving.";
  if (state.stopped && state.driver === "you") return "Stopped. Press Carry on to drive again.";
  if (state.stopped) return "Stopped.";
  if (state.wandering.says) return state.wandering.says;
  if (state.wandering.on && state.driver !== "you") return "He is wandering by himself. Stop works from here and with the button on his back.";
  if (state.driver === "someone else") {
    return `Somebody else ${now.takenOver ? "took over" : "is driving"}. You are watching.`;
  }
  if (state.let_go_first) return "Let go of the controls first, then drive.";
  if (now.held === "edge") return "The floor ends there, so he stopped.";
  if (now.held === "unseen") return "He can't see the floor there, so he stopped.";
  if (now.held === "looking") return "He looks at the floor around him first.";
  if (now.held === "blocked") return "Something is in his way. Let go to try again, or go another way.";
  if (state.problem) return state.problem;
  if ((now.missing ?? 0) > MISSING) return "No picture yet. Trying again …";
  if ((now.picture ?? 0) > FROZEN) return "The picture is frozen.";
  if ((now.delay ?? 0) > SLOW) return "The connection is too slow to drive.";
  if (state.battery < LOW_BATTERY) return "The battery is almost empty.";
  if (state.warning) return state.warning;
  return "";
}

/** The big button that takes the place of the walk stick, or nothing while driving. */
export function mainButton(state?: State): "Drive" | "Take over" | "Carry on" | "" {
  if (!state || state.driver === "controller") return "";
  if (state.driver === "nobody") return "Drive";
  if (state.driver === "someone else") return "Take over";
  return state.stopped ? "Carry on" : "";
}

export function quality(lost: boolean, delay?: number): string {
  if (lost) return "None";
  if (delay === undefined) return "…";
  return `${delay < 100 ? "Good" : delay < 250 ? "Fair" : "Poor"}, ${Math.round(delay)} ms`;
}
