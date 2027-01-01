// What is bought already. The ticks stay in this browser.

const KEEP = "bob-shopping";

export class Ticks {
  private readonly bought = new Set<string>();
  /** Called after every change. */
  onchange = () => {};

  constructor() {
    try {
      for (const id of JSON.parse(localStorage.getItem(KEEP) ?? "[]") as string[]) this.bought.add(id);
    } catch {
      // Then they last until the page is closed
    }
  }
  has(id: string) {
    return this.bought.has(id);
  }
  set(id: string, on: boolean) {
    if (on) this.bought.add(id);
    else this.bought.delete(id);
    try {
      localStorage.setItem(KEEP, JSON.stringify([...this.bought]));
    } catch {
      // See above
    }
    this.onchange();
  }
}
