// What is bought already. The ticks are always kept in this browser. Where the page's host can keep data, they are kept there
// too, for each person alone, so that somebody's phone and computer show the same. Nobody else can read them there, not even
// the page's owner. For that, the published page has to declare `db` and `user`.

const KEEP = "bob-shopping", SENT = "bob-shopping-sent";

/** As much of the host as the ticks need. */
type Doc = { id: string; data(): Record<string, unknown> | undefined; metadata: { hasPendingWrites: boolean } };
export type Answer = { docs: Doc[]; metadata: { fromCache: boolean } };
export type Shelf = {
  doc(id: string): { set(data: { bought: boolean }): Promise<void> };
  onSnapshot(next: (answer: Answer) => void, error: (error: { code: string }) => void): () => void;
};
type Db = { collection(path: string): Shelf };
type User = { id(): Promise<string | null>; can(what: string): Promise<boolean | null> };
export type Host = { use(name: "db"): Promise<Db | null>; use(name: "user"): Promise<User | null> };
declare global {
  var claude: Host | undefined;
}

type Box = Pick<Storage, "getItem" | "setItem">;
/** In this browser only, on all devices, or on the others as soon as they can be reached again. */
export type Kept = "here" | "everywhere" | "later";

/** After these it makes no sense to try again. */
const FINAL = ["invalid_argument", "quota_exceeded", "revoked", "not_granted", "capability_disabled", "capability_removed", "transform_error"];
const SLOW = 10_000, MINUTE = 60_000;

/** This browser's own memory. Some don't let a page have it. */
function own(): Box | null {
  try {
    return localStorage;
  } catch {
    return null;
  }
}
function load(box: Box | null, key: string): Set<string> {
  try {
    const ids: unknown = JSON.parse(box?.getItem(key) ?? "[]");
    return new Set(Array.isArray(ids) ? ids.filter((id) => typeof id === "string" && /^[\w-]{1,200}$/.test(id)) : []);
  } catch {
    return new Set(); // they last until the page is closed then
  }
}
const put = (ids: Set<string>, id: string, on: boolean) => void (on ? ids.add(id) : ids.delete(id));

export class Ticks {
  /** Called after every change, also one from another device. */
  onchange = () => {};
  private readonly box: Box | null;
  private readonly bought: Set<string>;
  /** What the host has, as far as we know. Where it differs from `bought`, something was changed here and has yet to get there. */
  private readonly sent: Set<string>;
  private shelf: Shelf | null = null;
  private stop: (() => void) | null = null;
  /** Only after a real answer do we know what is there. Until then nothing gets written. */
  private answered = false;
  /** Whether this person may write there. Visitors of a public page can't, and then the page mustn't promise it. */
  private may = false;
  /** The row that is on its way right now. One at a time. */
  private sending = "";
  private failed = 0;
  private again: ReturnType<typeof setTimeout> | undefined;
  private told = "";

  constructor(box = own(), host = globalThis.claude) {
    this.box = box;
    this.bought = load(box, KEEP);
    this.sent = load(box, SENT);
    this.told = this.state();
    void this.connect(host).catch(() => {}); // then they stay in this browser
  }

  has(id: string) {
    return this.bought.has(id);
  }
  set(id: string, on: boolean) {
    put(this.bought, id, on);
    this.tell();
    void this.send();
  }
  get kept(): Kept {
    return !this.answered || !this.may ? "here" : this.failed ? "later" : "everywhere";
  }

  private async connect(host: Host | undefined) {
    const [db, user] = await Promise.all([host?.use("db"), host?.use("user")]);
    const id = await user?.id(), may = await user?.can("data.write");
    if (!db || !id || may === false) return;
    this.may = may === true; // null: nobody knows until something got there
    this.shelf = db.collection(`data/users/${id}/lists/bought`);
    this.listen();
  }

  private listen() {
    let over = false;
    const stop = this.shelf!.onSnapshot((answer) => {
      if (!answer.metadata.fromCache) this.hear(answer); // an old copy says nothing about what is there now
    }, (error) => {
      over = true;
      this.stop = null;
      this.answered = false;
      this.fail(error);
    });
    if (!over) this.stop = stop;
  }

  /** What the host has now. What was changed here and isn't there yet counts more. */
  private hear({ docs }: Answer) {
    const there = new Map(docs.map((doc) => [doc.id, doc]));
    for (const id of new Set([...there.keys(), ...this.bought, ...this.sent])) {
      const doc = there.get(id), on = doc?.data()?.bought === true;
      if (id === this.sending || doc?.metadata.hasPendingWrites) continue;
      const changedHere = this.bought.has(id) !== this.sent.has(id);
      put(this.sent, id, on);
      // Only a row that is there can take a tick away. One that is missing was never sent, or got lost
      if (doc && !changedHere) put(this.bought, id, on);
    }
    this.answered = true;
    this.may ||= docs.some((doc) => !doc.metadata.hasPendingWrites);
    if (!this.next()) this.failed = 0;
    this.tell();
    void this.send();
  }

  /** A row that the host doesn't have as it is here. */
  private next() {
    return [...this.bought, ...this.sent].find((id) => this.bought.has(id) !== this.sent.has(id));
  }

  private async send() {
    const id = this.next();
    if (!id || !this.answered || this.sending || this.again) return;
    const on = this.bought.has(id);
    this.sending = id;
    const slow = setTimeout(() => {
      this.failed ||= 1;
      this.tell();
    }, SLOW);
    try {
      await this.shelf!.doc(id).set({ bought: on });
      put(this.sent, id, on);
      this.failed = 0;
    } catch (error) {
      this.fail(error as { code?: string });
    } finally {
      clearTimeout(slow);
      this.sending = "";
    }
    this.tell();
    void this.send();
  }

  /** No tick goes away because of an error. It gets there later, or stays in this browser. */
  private fail(error: { code?: string } | null) {
    clearTimeout(this.again);
    this.again = undefined;
    if (FINAL.includes(error?.code ?? "")) {
      this.stop?.();
      this.stop = null;
      this.shelf = null;
      this.answered = false;
    } else if (this.shelf) {
      this.failed++;
      this.again = setTimeout(() => {
        this.again = undefined;
        if (this.stop) void this.send();
        else this.listen();
      }, Math.min(1000 * 2 ** this.failed, MINUTE) * (0.75 + Math.random() / 2));
    }
    this.tell();
  }

  private state() {
    return [this.kept, ...this.bought].join();
  }
  private tell() {
    try {
      this.box?.setItem(KEEP, JSON.stringify([...this.bought]));
      this.box?.setItem(SENT, JSON.stringify([...this.sent]));
    } catch {
      // They last until the page is closed then
    }
    const state = this.state();
    if (state === this.told) return;
    this.told = state;
    this.onchange();
  }
}
