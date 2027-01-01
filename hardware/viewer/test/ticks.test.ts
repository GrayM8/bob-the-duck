// The ticks with a made-up host: two devices, no connection, late answers and errors.

import assert from "node:assert/strict";
import { test } from "node:test";
import { Ticks } from "../src/ticks.ts";
import type { Answer, Host, Shelf } from "../src/ticks.ts";

/** A browser's own memory. */
function browser(ticked: string[] = []) {
  const kept = new Map([["bob-shopping", JSON.stringify(ticked)]]);
  return { getItem: (key: string) => kept.get(key) ?? null, setItem: (key: string, value: string) => void kept.set(key, value), ticked: () => (JSON.parse(kept.get("bob-shopping")!) as string[]).sort() };
}

/** Somebody's private shelf at the host, as `db` describes it: own writes are seen at once, and again once they are confirmed. */
class Cloud {
  rows = new Map<string, boolean>();
  writes: [string, boolean][] = [];
  paths = new Set<string>();
  atOnce = 0;
  most = 0;
  /** What every write or listener fails with. */
  error = "";
  deaf = "";
  /** The first answer waits for this. */
  ready: Promise<unknown> = Promise.resolve();
  /** An old copy that comes before it. */
  copy: Map<string, boolean> | null = null;
  private devices = new Set<{ next: (answer: Answer) => void; fail: (error: { code: string }) => void; pending: Map<string, boolean> }>();

  host(more: { id?: string | null; write?: boolean | null; db?: Promise<null> } = {}): Host {
    const user = { id: async () => (more.id === undefined ? "u_1" : more.id), can: async () => (more.write === undefined ? true : more.write) };
    const db = { collection: (path: string) => (this.paths.add(path), this.shelf()) };
    return { use: async (name: string) => (name === "user" ? user : more.db ? await more.db : db) } as unknown as Host;
  }
  /** What the listeners hear. */
  say(rows = this.rows, fromCache = false) {
    for (const { next, pending } of this.devices) {
      const all = new Map([...rows, ...pending]);
      next({ metadata: { fromCache }, docs: [...all].map(([id, bought]) => ({ id, data: () => ({ bought }), metadata: { hasPendingWrites: pending.has(id) } })) });
    }
  }
  hangUp(code: string) {
    const all = [...this.devices];
    this.devices.clear();
    for (const one of all) one.fail({ code });
  }
  private shelf(): Shelf {
    const device = { next: (_: Answer) => {}, fail: (_: { code: string }) => {}, pending: new Map<string, boolean>() };
    return {
      onSnapshot: (next, fail) => {
        Object.assign(device, { next, fail });
        if (this.deaf) queueMicrotask(() => fail({ code: this.deaf }));
        else {
          this.devices.add(device);
          void Promise.resolve().then(() => this.copy && this.say(this.copy, true)).then(() => this.ready).then(() => this.say());
        }
        return () => this.devices.delete(device);
      },
      doc: (id) => ({
        set: async ({ bought }) => {
          this.writes.push([id, bought]);
          this.most = Math.max(this.most, ++this.atOnce);
          device.pending.set(id, bought);
          this.say();
          await rest();
          device.pending.delete(id);
          this.atOnce--;
          if (!this.error) this.rows.set(id, bought);
          this.say();
          if (this.error) throw { code: this.error, message: "" };
        },
      }),
    };
  }
}
const rest = () => new Promise((done) => setImmediate(done));
const settle = async () => { for (let k = 0; k < 60; k++) await rest(); };
const on = (cloud: Cloud) => [...cloud.rows].filter(([, bought]) => bought).map(([id]) => id).sort();

test("without a host they stay in this browser", async () => {
  const box = browser(["servo"]);
  for (const host of [undefined, new Cloud().host({ db: Promise.resolve(null) }), new Cloud().host({ id: null })]) {
    const ticks = new Ticks(box, host);
    await settle();
    assert.equal(ticks.kept, "here");
    assert.ok(ticks.has("servo"), "one from before");
    ticks.set("board", true);
    assert.deepEqual(box.ticked(), ["board", "servo"]);
    ticks.set("board", false);
  }
  const shut = new Ticks({ getItem: () => { throw new Error("no"); }, setItem: () => { throw new Error("no"); } }, undefined);
  shut.set("servo", true);
  assert.ok(shut.has("servo"), "even in a browser that keeps nothing");
});

test("phone and computer show the same, at once", async () => {
  const cloud = new Cloud(), phone = new Ticks(browser(), cloud.host()), computer = new Ticks(browser(), cloud.host());
  await settle();
  let heard = 0;
  computer.onchange = () => heard++;
  phone.set("servo", true);
  await settle();
  assert.deepEqual([computer.has("servo"), heard, phone.kept, computer.kept], [true, 1, "everywhere", "everywhere"]);
  computer.set("servo", false);
  await settle();
  assert.equal(phone.has("servo"), false);
  assert.deepEqual([...cloud.paths], ["data/users/u_1/lists/bought"], "where nobody else can read it");
  assert.equal(cloud.writes.length, 2, "nothing is written twice");
});

test("ticks from before both get there, and none is lost", async () => {
  const cloud = new Cloud(), one = browser(["servo", "board"]), two = browser(["wire"]);
  const phone = new Ticks(one, cloud.host());
  await settle();
  const computer = new Ticks(two, cloud.host());
  await settle();
  for (const ids of [on(cloud), one.ticked(), two.ticked()]) assert.deepEqual(ids, ["board", "servo", "wire"]);
  assert.ok(phone.has("wire") && computer.has("board"));
  assert.equal(cloud.most, 1, "one at a time");
});

test("what was taken back elsewhere doesn't come back", async () => {
  const cloud = new Cloud(), box = browser();
  const phone = new Ticks(box, cloud.host());
  await settle();
  phone.set("servo", true);
  await settle();
  cloud.rows.set("servo", false); // on the computer, while the phone was away
  const later = new Ticks(box, cloud.host());
  assert.ok(later.has("servo"), "it shows what it knows at once");
  await settle();
  assert.deepEqual([later.has("servo"), box.ticked(), on(cloud)], [false, [], []]);
});

test("nothing is written before a real answer, and an old copy isn't one", async () => {
  const cloud = new Cloud();
  let answer = () => {};
  cloud.ready = new Promise<void>((done) => (answer = done));
  cloud.rows = new Map([["board", true], ["wire", true]]);
  cloud.copy = new Map([["servo", false]]);
  const box = browser(["servo"]), ticks = new Ticks(box, cloud.host());
  await settle();
  ticks.set("glue", true);
  await settle();
  assert.deepEqual([ticks.has("servo"), ticks.has("glue"), ticks.kept, cloud.writes], [true, true, "here", []]);
  answer();
  await settle();
  assert.deepEqual([on(cloud), box.ticked(), ticks.kept], [["board", "glue", "servo", "wire"], ["board", "glue", "servo", "wire"], "everywhere"]);
});

test("changes made without a connection get there the next time", async () => {
  const cloud = new Cloud(), box = browser();
  const ticks = new Ticks(box, cloud.host());
  await settle();
  ticks.set("servo", true);
  ticks.set("board", true);
  await settle();
  const away = new Ticks(box, undefined); // opened where there is no host
  away.set("servo", false);
  away.set("wire", true);
  cloud.rows.set("glue", true);
  const back = new Ticks(box, cloud.host());
  await settle();
  assert.deepEqual([on(cloud), box.ticked()], [["board", "glue", "wire"], ["board", "glue", "wire"]]);
  assert.equal(back.has("servo"), false);
});

test("an error takes no tick away, and it tries again", async (t) => {
  const cloud = new Cloud(), box = browser();
  cloud.rows.set("servo", false); // ticked and taken back some day
  const ticks = new Ticks(box, cloud.host());
  await settle();
  t.mock.timers.enable({ apis: ["setTimeout"] });
  cloud.error = "unavailable";
  ticks.set("servo", true);
  await settle();
  assert.deepEqual([ticks.has("servo"), box.ticked(), ticks.kept], [true, ["servo"], "later"]);
  assert.equal(cloud.writes.length, 1, "not over and over");
  ticks.set("board", true);
  cloud.say();
  await settle();
  assert.equal(cloud.writes.length, 1, "it waits");
  cloud.error = "";
  t.mock.timers.tick(3000);
  await settle();
  assert.deepEqual([on(cloud), ticks.kept], [["board", "servo"], "everywhere"]);
});

test("who may not write keeps them in the browser", async () => {
  const shut = new Cloud(), ticks = new Ticks(browser(["servo"]), shut.host({ write: false }));
  await settle();
  assert.deepEqual([ticks.kept, shut.writes], ["here", []]);
  const stranger = new Ticks(browser(), new Cloud().host({ write: null })), cloud = new Cloud(), owner = new Ticks(browser(), cloud.host({ write: null }));
  await settle();
  assert.deepEqual([stranger.kept, owner.kept], ["here", "here"], "no promise before it's known");
  owner.set("servo", true);
  await settle();
  const again = new Ticks(browser(), cloud.host({ write: null }));
  await settle();
  assert.deepEqual([owner.kept, again.kept], ["everywhere", "everywhere"]);
  for (const code of ["invalid_argument", "quota_exceeded"]) {
    const cloud = new Cloud();
    cloud.error = code;
    const box = browser(["servo"]), other = new Ticks(box, cloud.host({ write: null }));
    await settle();
    other.set("board", true);
    await settle();
    assert.deepEqual([other.kept, box.ticked(), cloud.writes.length], ["here", ["board", "servo"], 1], code);
  }
});

test("the connection may break and come back", async (t) => {
  const cloud = new Cloud(), ticks = new Ticks(browser(), cloud.host());
  await settle();
  t.mock.timers.enable({ apis: ["setTimeout"] });
  cloud.hangUp("unavailable");
  ticks.set("servo", true);
  cloud.rows.set("board", true);
  await settle();
  assert.deepEqual([ticks.kept, cloud.writes], ["here", []]);
  t.mock.timers.tick(3000);
  await settle();
  assert.deepEqual([ticks.kept, ticks.has("board"), on(cloud)], ["everywhere", true, ["board", "servo"]]);
  cloud.hangUp("revoked");
  t.mock.timers.tick(600_000);
  ticks.set("wire", true);
  await settle();
  assert.deepEqual([ticks.kept, ticks.has("wire"), cloud.rows.has("wire")], ["here", true, false]);
});

test("a write that hangs is told, and the last click counts", async (t) => {
  const cloud = new Cloud(), ticks = new Ticks(browser(), cloud.host());
  await settle();
  t.mock.timers.enable({ apis: ["setTimeout"] });
  ticks.set("servo", true); // on its way
  ticks.set("servo", false);
  ticks.set("servo", true);
  ticks.set("servo", false);
  t.mock.timers.tick(11_000);
  assert.equal(ticks.kept, "later");
  await settle();
  assert.deepEqual([on(cloud), ticks.has("servo"), ticks.kept, cloud.writes], [[], false, "everywhere", [["servo", true], ["servo", false]]]);
});

test("if the host loses everything, the ticks stay and go there again", async () => {
  const cloud = new Cloud(), box = browser(["servo", "board"]), ticks = new Ticks(box, cloud.host());
  await settle();
  cloud.rows.clear();
  cloud.say();
  await settle();
  assert.deepEqual([box.ticked(), on(cloud), ticks.kept], [["board", "servo"], ["board", "servo"], "everywhere"]);
});
