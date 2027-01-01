// The shopping list: what is in it, in which order, and what it adds up to. How it looks is in sheet.ts.

import type { Row } from "./format.ts";

export type By = "group" | "shop";
export type Group = { name: string; rows: Row[]; sum: number };

export const dollars = (sum: number) => sum.toLocaleString("en-US", { style: "currency", currency: "USD" });
export const about = (sum: number) => `$${Math.round(sum).toLocaleString("en-US")}`;
export const shopOf = (row: Row) => row.shop || (row.shops.length ? "Several shops" : "No shop yet");

const add = (rows: Row[]) => rows.reduce((sum, row) => sum + row.cost, 0);
/** What some rows cost. Optional ones only count where nothing else is. */
export const sumOf = (rows: Row[]) => add(rows.filter((row) => !row.optional)) || add(rows);

/** The rows under their headings: by purpose in the list's own order, by shop with the most expensive first. */
export function grouped(rows: Row[], by: By): Group[] {
  const found = new Map<string, Row[]>();
  for (const row of rows) {
    const name = by === "shop" ? shopOf(row) : row.group;
    found.set(name, [...(found.get(name) ?? []), row]);
  }
  const groups = [...found].map(([name, some]) => ({ name, rows: some, sum: sumOf(some) }));
  return by === "shop" ? groups.sort((a, b) => b.sum - a.sum) : groups;
}

/** What is still to buy, without what is optional. */
export function left(rows: Row[], bought: (id: string) => boolean) {
  const needed = rows.filter((row) => !row.optional), open = needed.filter((row) => !bought(row.id));
  return { open, of: needed.length, sum: add(open) };
}
/** The same as text to paste somewhere, one line each. */
export const asText = (rows: Row[]) => rows.map((row) => [row.copy, shopOf(row), row.link].filter(Boolean).join(" | ")).join("\n");

/** The rows that pay for a part or a wire, or those that it comes with. */
export function rowsFor(rows: Row[], id: string): Row[] {
  for (const what of ["parts", "with", "wires"] as const) {
    const found = rows.filter((row) => row[what].includes(id));
    if (found.length) return found;
  }
  return [];
}
