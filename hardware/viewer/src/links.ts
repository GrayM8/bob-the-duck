// Where a link inside the page leads. The host only lets plain names through, so ids get hyphens there.

export const TABS = ["3d", "shopping", "build", "wiring"] as const;
export type Tab = (typeof TABS)[number];
/** Places inside a tab. */
const PLACES: Record<string, Tab> = { buy: "shopping", shops: "shopping", safety: "build", checks: "build", steps: "build", care: "build", open: "build", picture: "wiring", labels: "wiring" };

/** What the 3D tab should show. */
export type Goal = { kind: "part" | "row" | "step"; id: string };
export type Way = { tab: Tab; place?: string; goal?: Goal };

export const plain = (id: string) => id.replace(/_/g, "-");
export const to = {
  row: (id: string) => `#buy-${id}`,
  step: (id: string) => `#step-${id}`,
  part: (id: string) => `#part-${plain(id)}`,
  showRow: (id: string) => `#show-buy-${id}`,
  showStep: (id: string) => `#show-step-${id}`,
};

/** Reads what comes after the #. Nothing for a link that leads nowhere. */
export function read(hash: string): Way | null {
  const name = hash.replace(/^#/, "");
  if ((TABS as readonly string[]).includes(name)) return { tab: name as Tab };
  if (PLACES[name]) return { tab: PLACES[name], place: name };
  const [, kind, id] = /^(show-buy|show-step|buy|step|part)-(.+)$/.exec(name) ?? [];
  if (!kind || !id) return null;
  if (kind === "buy") return { tab: "shopping", place: name };
  if (kind === "step") return { tab: "build", place: name };
  return { tab: "3d", goal: { kind: kind === "part" ? "part" : kind === "show-buy" ? "row" : "step", id } };
}
