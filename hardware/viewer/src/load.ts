// Gets robot.json and robot.glb, and turns every part into one mesh.

import { BufferAttribute, BufferGeometry, Color, Matrix3, Mesh, SRGBColorSpace, Vector3 } from "three";
import type { MeshStandardMaterial, Object3D } from "three";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import type { RobotFile } from "./format.ts";

/** One solid of a part, such as a board or a chip: a run of its triangles in one color. */
export type Solid = { start: number; count: number; color: Color };
export type Shape = { geometry: BufferGeometry; solids: Solid[]; triangles: number };
export type Loaded = { file: RobotFile; shapes: Map<string, Shape>; bytes: number };

declare global {
  interface Window {
    /** Set by robot.js, which stands in for both files when the page is opened from a folder. */
    robotFiles?: { json: string; glb: string };
  }
}

export async function load(progress: (share: number) => void): Promise<Loaded> {
  const [text, model] = location.protocol === "file:" ? await fromScript() : await fromServer(progress).catch(fromScript);
  const file = JSON.parse(text) as RobotFile;
  const gltf = await new GLTFLoader().parseAsync(model, "");
  const shapes = new Map<string, Shape>();
  gltf.scene.updateMatrixWorld(true);
  // The loader tidies up names, so look the real ones up in the file.
  const names = (gltf.parser.json as { nodes: { name?: string }[] }).nodes.map((node) => node.name ?? "");
  const wanted = new Set(file.parts.map((part) => part.id));
  gltf.scene.traverse((node) => {
    const index = gltf.parser.associations.get(node)?.nodes;
    const name = index === undefined ? "" : names[index]!;
    if (wanted.has(name) && !shapes.has(name)) shapes.set(name, bake(node));
  });
  return { file, shapes, bytes: text.length + model.byteLength };
}

async function fromServer(progress: (share: number) => void): Promise<[string, ArrayBuffer]> {
  const get = async (name: string) => {
    const answer = await fetch(name);
    if (!answer.ok) throw new Error(`${name} is missing`);
    return answer;
  };
  const [json, glb] = await Promise.all([get("robot.json"), get("robot.glb")]);
  const size = Number(glb.headers.get("content-length")) || 0;
  const reader = glb.body!.getReader();
  const chunks: Uint8Array[] = [];
  let have = 0;
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    chunks.push(value);
    have += value.length;
    if (size) progress(Math.min(1, have / size));
  }
  const all = new Uint8Array(have);
  let at = 0;
  for (const chunk of chunks) {
    all.set(chunk, at);
    at += chunk.length;
  }
  return [await json.text(), all.buffer];
}

/** Runs a script that lies beside the page. */
export const run = (name: string) => new Promise<void>((done, fail) => {
  const script = document.createElement("script");
  script.src = name;
  script.onload = () => done();
  script.onerror = () => fail(new Error(`${name} is missing`));
  document.head.append(script);
});
/** Zipped bytes that came as text. */
export const unpack = (packed: string) => {
  const bytes = Uint8Array.from(atob(packed), (letter) => letter.charCodeAt(0));
  return new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip")));
};

/** A page opened straight from a folder can't fetch files, but it can run a script. Some servers also refuse .glb files. */
async function fromScript(): Promise<[string, ArrayBuffer]> {
  await run("robot.js");
  const { json, glb } = window.robotFiles!;
  delete window.robotFiles;
  return [await unpack(json).text(), await unpack(glb).arrayBuffer()];
}

const spot = new Vector3();
const paint = new Color();

/** Joins everything below a node into one mesh in the robot's frame, with its colors on the corners. */
function bake(node: Object3D): Shape {
  const meshes: Mesh[] = [];
  node.traverse((one) => {
    if ((one as Mesh).isMesh) meshes.push(one as Mesh);
  });
  const corners = meshes.reduce((sum, mesh) => sum + mesh.geometry.getAttribute("position").count, 0);
  const place = new Float32Array(corners * 3);
  const normal = new Int16Array(corners * 4);
  const color = new Uint8Array(corners * 4);
  const finish = new Uint8Array(corners * 4);
  const index: number[] = [];
  const solids: Solid[] = [];
  const normals = new Matrix3();
  let first = 0;
  for (const mesh of meshes) {
    const { geometry } = mesh;
    if (!geometry.getAttribute("normal")) geometry.computeVertexNormals();
    const from = geometry.getAttribute("position"), out = geometry.getAttribute("normal");
    const { color: base, roughness, metalness, emissive } = mesh.material as MeshStandardMaterial;
    const glows = emissive.r + emissive.g + emissive.b > 0.05;
    paint.copy(glows ? emissive : base);
    const { r, g, b } = paint.getRGB({ r: 0, g: 0, b: 0 }, SRGBColorSpace);
    normals.getNormalMatrix(mesh.matrixWorld);
    for (let k = 0; k < from.count; k++) {
      const at = first + k;
      spot.fromBufferAttribute(from, k).applyMatrix4(mesh.matrixWorld).toArray(place, at * 3);
      spot.fromBufferAttribute(out, k).applyMatrix3(normals).normalize();
      normal.set([spot.x * 32767, spot.y * 32767, spot.z * 32767], at * 4);
      color.set([r * 255, g * 255, b * 255, glows ? 255 : 0].map(Math.round), at * 4);
      finish.set([roughness * 255, metalness * 255].map(Math.round), at * 4);
    }
    const order = geometry.index;
    const count = order ? order.count : from.count;
    solids.push({ start: index.length, count, color: paint.clone() });
    const flip = mesh.matrixWorld.determinant() < 0;
    for (let k = 0; k < count; k += 3) {
      const [a, c, e] = [0, 1, 2].map((n) => first + (order ? order.getX(k + n) : k + n)) as [number, number, number];
      if (flip) index.push(a, e, c);
      else index.push(a, c, e);
    }
    first += from.count;
  }
  const geometry = new BufferGeometry();
  geometry.setAttribute("position", new BufferAttribute(place, 3));
  geometry.setAttribute("normal", new BufferAttribute(normal, 4, true));
  geometry.setAttribute("paint", new BufferAttribute(color, 4, true));
  geometry.setAttribute("finish", new BufferAttribute(finish, 4, true));
  geometry.setIndex(corners > 65535 ? new BufferAttribute(new Uint32Array(index), 1) : new BufferAttribute(new Uint16Array(index), 1));
  geometry.computeBoundingBox();
  geometry.computeBoundingSphere();
  return { geometry, solids, triangles: index.length / 3 };
}
