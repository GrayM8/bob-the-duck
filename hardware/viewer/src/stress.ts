// How much of its strength every spot of a frame part uses. Loaded when somebody opens the Stress tool, not before.

import { Data3DTexture, LinearFilter, Vector3 } from "three";
import { run } from "./dom.ts";
import { KINDS } from "./format.ts";
import type { Kind, StressFile, StressMap, Text, Vec } from "./format.ts";
import { unpack } from "./load.ts";

/** The colors from 0, nothing, to 1, where it cracks. Color-blind people can tell them apart too. */
export const SCALE = ["#2b3390", "#3f6fb7", "#74add1", "#b4dce6", "#f4efb4", "#fdc877", "#f58a4e", "#d8382b", "#8e0021"] as const;
/** The same in the dark look, where the blue has to stand out from the background. */
export const NIGHT_SCALE = ["#5866d4", "#5a8fd2", "#84bade", ...SCALE.slice(3)] as const;

export type Stressed = {
  map: StressMap;
  /** The other leg: the same part in the mirror. */
  mirrored: boolean;
  /** The shares in the space around the part, one color channel for each kind of moment, and where that space lies, in mm. */
  shares: Data3DTexture;
  low: Vector3;
  wide: Vector3;
};

declare global {
  interface Window {
    stressFile?: StressFile;
  }
}

/** How a part does in one kind of moment: 1 is just enough. */
export function score({ kinds }: StressMap, kind: Kind): number {
  const { holds, needs, hardest, hardest_needs } = kinds[kind];
  return Math.min(holds / needs, hardest && hardest_needs ? hardest / hardest_needs : Infinity);
}

export class Stress {
  readonly parts = new Map<string, Stressed>();
  readonly without: ReadonlySet<string>;
  /** Why all numbers may be wrong, or nothing. */
  readonly doubt: Text;

  constructor({ box, fine, doubt, maps, parts, without }: StressFile, bytes: Uint8Array) {
    this.without = new Set(without);
    this.doubt = doubt;
    let start = 0;
    const shares = maps.map(({ size }) => {
      const count = size[0] * size[1] * size[2];
      const mixed = new Uint8Array(count * 4);
      for (let kind = 0; kind < 4; kind++) {
        for (let k = 0; k < count; k++) mixed[k * 4 + kind] = Math.min(255, (Math.max(0, bytes[start + kind * count + k]! - 1) / fine) * 255);
      }
      start += count * 4;
      const texture = new Data3DTexture(mixed, ...size);
      texture.minFilter = texture.magFilter = LinearFilter;
      texture.needsUpdate = true;
      return texture;
    });
    for (const [id, { map, mirrored }] of Object.entries(parts)) {
      const one = maps[map]!;
      this.parts.set(id, { map: one, mirrored, shares: shares[map]!, low: new Vector3(...one.first).multiplyScalar(box), wide: new Vector3(...one.size).multiplyScalar(box) });
    }
  }

  /** All frame parts, also those without numbers. */
  has(id: string) {
    return this.parts.has(id) || this.without.has(id);
  }
  /** The parts that were calculated in one piece with this one, itself too. */
  piece(id: string): string[] {
    const { map, mirrored } = this.parts.get(id)!;
    return [...this.parts].filter(([, one]) => one.map === map && one.mirrored === mirrored).map(([other]) => other);
  }
  /** The weakest spot: on which part, and where on the robot at rest. */
  spot(id: string, kind: Kind): { on: string; at: Vec } {
    const { map, mirrored } = this.parts.get(id)!;
    const { on, at: [x, y, z] } = map.kinds[kind];
    return mirrored ? { on: id, at: [x, -y, z] } : { on, at: [x, y, z] };
  }
  /** The parts, weakest first. Of those in one piece only the one with the weakest spot, and of both legs only one. */
  order(kind: Kind | "all"): string[] {
    const by = (map: StressMap) => (kind === "all" ? map.worst : kind);
    const maps = new Set([...this.parts.values()].map(({ map }) => map));
    return [...maps].sort((a, b) => score(a, by(a)) - score(b, by(b))).map((map) => map.kinds[by(map)].on);
  }
}

export async function loadStress(): Promise<Stress> {
  await run("stress.js");
  const file = window.stressFile!;
  delete window.stressFile;
  return new Stress(file, new Uint8Array(await unpack(file.data).arrayBuffer()));
}

/** Which kinds count: all, or only one. */
export const chosen = (kind: Kind | "all") => KINDS.map((one) => Number(kind === "all" || kind === one)) as [number, number, number, number];
