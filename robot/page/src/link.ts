// The WebSocket to the robot. Connects again by itself, and knows how good the connection is.
import type { FromRobot, State, ToRobot } from "./messages.ts";

const LOST = 1000; // ms without news until the connection counts as lost
const DEAD = 4000; // ms without news until it hangs up and tries again
const TRY_AGAIN = 1000; // ms

export class Link {
  state?: State;
  simulated = false;
  view = 60; // degrees the camera sees from left to right
  outdated = false; // the robot speaks a newer or older version than this page
  delays: number[] = []; // ms there and back, newest last
  private readonly version: number;
  private readonly on: { open(): void; message(message: FromRobot): void };
  private socket?: WebSocket;
  private heard = -Infinity;
  private tried = 0;
  private pinged = 0;

  constructor(version: number, on: Link["on"]) {
    this.version = version;
    this.on = on;
    this.connect();
    setInterval(() => this.check(), 250);
  }

  get lost() {
    return performance.now() - this.heard > LOST;
  }

  /** The usual time there and back in ms, once it is known. */
  get delay(): number | undefined {
    return [...this.delays].sort((a, b) => a - b)[this.delays.length >> 1];
  }

  send(message: ToRobot) {
    if (this.socket?.readyState === WebSocket.OPEN) this.socket.send(JSON.stringify(message));
  }

  /** Whether what was sent before has left. If not, more would only pile up. */
  get clear() {
    return !this.socket?.bufferedAmount;
  }

  private connect() {
    const scheme = location.protocol === "https:" ? "wss" : "ws";
    const socket = (this.socket = new WebSocket(`${scheme}://${location.host}/robot`));
    this.tried = performance.now();
    socket.onopen = () => {
      this.send({ type: "hello", version: this.version });
      this.delays = [];
      this.on.open();
    };
    socket.onmessage = (event) => this.hear(JSON.parse(event.data) as FromRobot);
    socket.onclose = () => {
      if (socket === this.socket && !this.outdated) setTimeout(() => this.connect(), TRY_AGAIN);
    };
  }

  private hear(message: FromRobot) {
    if (message.type === "hello") {
      this.outdated = message.version !== this.version;
      this.simulated = message.simulated;
      this.view = message.view;
    } else if (message.type === "pong") {
      this.delays = [...this.delays.slice(-4), performance.now() - message.sent];
    } else if (message.type === "state") {
      this.heard = performance.now();
      this.state = message;
    }
    this.on.message(message);
  }

  private check() {
    const now = performance.now();
    const old = this.socket;
    if (!old || old.readyState > WebSocket.OPEN) return; // onclose takes care of it
    if (now - Math.max(this.heard, this.tried) > DEAD && !this.outdated) {
      // Closing waits for an answer that may never come, so don't wait for it.
      this.connect();
      old.close();
    } else if (now - this.pinged > 1000) {
      this.pinged = now;
      this.send({ type: "ping", sent: now });
    }
  }
}
