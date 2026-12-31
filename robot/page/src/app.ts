import { version } from "../../../shared/messages.json";
import { Camera } from "./camera.ts";
import { add, fromGamepad, fromKeys, isDriveKey, lookPad, Pad, walkPad } from "./controls.ts";
import type { Pressed, Sticks } from "./controls.ts";
import { Link } from "./link.ts";
import type { State } from "./messages.ts";
import { FROZEN, mainButton, notice, quality } from "./words.ts";

const SEND_EVERY = 33; // ms
const REMEMBER = 3000; // ms to say what stopped it, so there is time to press the button

const at = <Type extends HTMLElement>(id: string) => document.getElementById(id) as Type;
const say = (id: string, text: string) => {
  const element = at(id);
  if (element.textContent !== text) element.textContent = text;
};

let drives = false; // this page was asked to drive, and nobody has taken over since
let takenOver = false;
let driver: State["driver"] = "nobody";
let held: { why: State["held_back"]; at: number } = { why: "", at: -Infinity };
let number = 0;
const keys = new Set<string>();
const walk = new Pad(at("walk"));
const look = new Pad(at("look"));
let pressed: Pressed = { go: false, stop: false, ahead: false, light: false, wander: false };

const link = new Link(version, {
  open() {
    number = 0;
    if (document.hidden) return;
    if (drives) take(false);
    camera.start();
  },
  message(message) {
    if (message.type === "video") camera.answer(message.sdp);
    else if (message.type === "state") follow(message);
  },
});
const camera = new Camera(at<HTMLVideoElement>("video"), (message) => link.send(message));

// --- What the driver does

function stop() {
  link.send({ type: "stop" });
  letGo();
}

function letGo() {
  keys.clear();
  walk.letGo();
  look.letGo();
}

function go() {
  const button = mainButton(link.state);
  if (!button) return walkOn();
  if (button === "Carry on") {
    link.send({ type: "carry_on" });
    steer();
  } else {
    take(button === "Take over");
    navigator.wakeLock?.request("screen").catch(() => {}); // or the phone locks while driving
  }
  camera.play();
  at("walk").focus();
}

/** Past what it takes for an edge. */
function walkOn() {
  if (!at("walk-on").hidden) link.send({ type: "walk_on" });
  held.why = "";
}

/** Tells it whether it stands on something it can fall off. */
function onTable() {
  if (link.state?.driver === "you") link.send({ type: "on_table", on: !link.state.on_table });
}

function light() {
  if (link.state?.driver === "you") link.send({ type: "light", on: !link.state.light });
}

/** Lets him walk around by himself, or ends that. */
function wander() {
  const { state } = link;
  if (state?.driver !== "you" || state.stopped) return;
  link.send({ type: "wander", on: !state.wandering.on, minutes: Number(at<HTMLSelectElement>("minutes").value) });
}

function take(take_over: boolean) {
  drives = true;
  link.send({ type: "take_control", take_over });
  steer(); // at once, so the robot sees that nothing is being pushed yet
}

const lookAhead = () => link.send({ type: "look_ahead" });

function readGamepad(): Partial<Sticks> {
  // Some browsers keep reading the controller while another window is in front, and some
  // only let a page read it over HTTPS.
  const pad = document.hasFocus() && navigator.getGamepads?.().find((one) => one?.connected);
  if (!pad) return {};
  const { go: goes, stop: stops, ahead, light: lights, wander: wanders, ...sticks } = fromGamepad(pad);
  const before = pressed;
  pressed = { go: goes, stop: stops, ahead, light: lights, wander: wanders };
  if (stops && !before.stop) stop();
  if (ahead && !before.ahead) lookAhead();
  if (lights && !before.light) light();
  if (wanders && !before.wander) wander();
  if (goes && !before.go && mainButton(link.state) !== "Take over") go();
  return sticks;
}

/** Tells the robot where the controls are right now. */
function steer() {
  const gamepad = readGamepad();
  if (!link.state || document.hidden) return;
  const { forward, left, turn_left, look_up, look_left } = add(
    fromKeys(keys), walkPad(walk.at), lookPad(look.at), gamepad,
  );
  walk.follow(-turn_left, forward);
  look.follow(-look_left, look_up);
  link.send({
    type: "drive", number: number++, seen: link.state.time,
    forward, left, turn_left, look_up, look_left,
  });
}

setInterval(() => {
  if (link.state?.driver === "you" && link.clear) steer();
  else readGamepad();
}, SEND_EVERY);

addEventListener("keydown", (event) => {
  if (event.code === "Space") {
    event.preventDefault(); // or it would press whichever button was used last
    if (!event.repeat) stop();
  } else if (event.ctrlKey || event.metaKey || event.altKey) {
    keys.clear(); // the browser may keep the release of a key to itself now
  } else if (isDriveKey(event.code)) {
    event.preventDefault();
    keys.add(event.code);
  } else if (event.code === "KeyO") {
    lookAhead();
  } else if (event.code === "KeyT" && !event.repeat) {
    onTable();
  } else if (event.code === "KeyF" && !event.repeat) {
    light();
  } else if (event.code === "KeyR" && !event.repeat) {
    wander();
  } else if (event.code === "Enter" && !(event.target instanceof HTMLButtonElement)) {
    go();
  }
}, true);
addEventListener("keyup", (event) => {
  if (event.code === "Space") event.preventDefault();
  keys.delete(event.code);
}, true);

at("stop").addEventListener("pointerdown", stop); // don't wait for the finger to lift
at("stop").addEventListener("click", stop);
at("main").addEventListener("click", go);
at("walk-on").addEventListener("click", walkOn);
at("on-table").addEventListener("click", onTable);
at("light").addEventListener("click", light);
at("wander").addEventListener("click", wander);
at("minutes").addEventListener("change", () => at("walk").focus()); // so that the keys drive again
at("facing").addEventListener("click", lookAhead);
addEventListener("contextmenu", (event) => {
  if ((event as PointerEvent).pointerType !== "mouse") event.preventDefault(); // a resting thumb
});

// The robot stops by itself when it hears nothing. This only makes it a little quicker.
addEventListener("blur", letGo);
addEventListener("pagehide", () => link.send({ type: "let_go" }));
document.addEventListener("visibilitychange", () => {
  letGo();
  if (document.hidden) {
    link.send({ type: "let_go" });
    link.send({ type: "stop_watching" });
    camera.stop();
  } else {
    if (drives) take(false);
    camera.start();
  }
});

// --- What the page shows

const upright = matchMedia("(max-aspect-ratio: 1/1)");
const placeSwitches = () => document.querySelector(upright.matches ? "main" : ".view")!.append(at("switches"));
upright.addEventListener("change", placeSwitches);
placeSwitches();

function follow(state: State) {
  if (state.driver === "you") {
    drives = true;
    takenOver = false;
  } else if (state.driver === "someone else" && driver === "you") {
    drives = false;
    takenOver = true;
  }
  driver = state.driver;
  if (state.held_back) held = { why: state.held_back, at: performance.now() };
  show();
}

function show() {
  const { state, lost, outdated, delay } = link;
  const { age: picture, missing } = camera;
  camera.check();

  const wandering = !lost && !!state?.wandering.on;
  const why = !wandering && performance.now() - held.at < REMEMBER ? held.why : "";
  const text = notice({ state, lost, outdated, delay, picture, missing, takenOver, held: why });
  say("notice", text);
  const stuck = why === "edge" || why === "unseen";
  at("walk-on").hidden = !stuck || lost || state?.driver !== "you" || state.stopped;
  document.body.classList.toggle("lost", lost);
  document.body.classList.toggle("frozen", picture === undefined || picture > FROZEN);
  say("signal", quality(lost, delay));
  if (!state) return;

  const button = lost ? "" : mainButton(state);
  say("main", button);
  at("main").hidden = !button;
  document.body.classList.toggle("driving", state.driver === "you" && !state.stopped);
  document.body.classList.toggle("stopped", state.stopped);

  const down = state.doing === "fallen" || state.doing === "getting up";
  say("doing", lost ? "Offline" : state.doing[0]!.toUpperCase() + state.doing.slice(1));
  say("speed", lost || down ? "" : `${state.speed.toFixed(2)} m/s`);
  say("battery", `${Math.round(state.battery)} %`);
  say("tilt", `${Math.round(state.tilt)}°`);
  say("heat", `${Math.round(state.hottest.celsius)} °C`);
  at("heat").title = state.hottest.joint;
  mark("battery", state.battery < 15);
  mark("tilt", state.tilt > 45);
  mark("heat", state.hottest.celsius > 65);
  mark("signal", lost || (delay ?? 0) > 250);

  const watching = state.watching > 1 ? `, ${state.watching} watching` : "";
  say("lamp", lost ? "Camera may be on" : state.camera ? `Camera on${watching}` : "Camera off");
  at("lamp").classList.toggle("on", state.camera && !lost);
  at("simulated").hidden = !link.simulated;
  for (const [id, on] of [["on-table", state.on_table], ["light", state.light]] as const) {
    const button = at<HTMLButtonElement>(id);
    button.ariaPressed = `${on}`;
    button.disabled = lost || state.driver !== "you";
    button.hidden = button.disabled && !on; // others only see what is on
  }
  at("wandering").hidden = !wandering && (lost || state.driver !== "you" || state.stopped);
  at("minutes").hidden = wandering;
  at<HTMLButtonElement>("wander").disabled = lost || state.driver !== "you";
  at("wander").ariaPressed = `${wandering}`;
  say("wander", wandering ? `Wandering, ${state.wandering.minutes_left} min` : "Wander");
  say("battery-name", link.simulated ? "Simulated battery" : "Battery");
  say("heat-name", link.simulated ? "Simulated heat" : "Hottest servo");
  faces(state.look_left, wandering ? 0 : state.look_up); // then he always looks down a little
}

const mark = (id: string, on: boolean) => at(id).classList.toggle("watch-out", on);

/** Shows which way the head is turned, and where in the picture the robot would walk. */
function faces(left: number, up: number) {
  const turned = Math.abs(left) > 4 || Math.abs(up) > 4;
  const facing = at("facing");
  facing.classList.toggle("turned", turned);
  facing.style.setProperty("--turn", `${-left}deg`);
  const side = `${Math.round(Math.abs(left))} degrees ${left > 0 ? "left" : "right"}`;
  const label = turned ? `Look ahead. The head is turned ${side}.` : "The head looks ahead";
  if (facing.ariaLabel !== label) facing.ariaLabel = label;

  const radians = Math.PI / 180;
  const place = Math.tan(left * radians) / Math.tan((link.view / 2) * radians);
  const ahead = at("ahead");
  ahead.hidden = Math.abs(left) <= 4;
  ahead.className = place > 0.94 ? "right" : place < -0.94 ? "left" : "";
  ahead.style.left = `${50 + 50 * Math.max(-0.94, Math.min(0.94, place))}%`;
}

setInterval(show, 250);
