// Serves the built page on this computer: node serve.mjs [port]

import { createReadStream } from "node:fs";
import { stat } from "node:fs/promises";
import { createServer } from "node:http";
import { extname, join, normalize, resolve, sep } from "node:path";
import { fileURLToPath } from "node:url";

const page = fileURLToPath(new URL("_out/", import.meta.url));
const TYPES = { ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css", ".json": "application/json", ".svg": "image/svg+xml", ".webp": "image/webp", ".woff2": "font/woff2", ".glb": "model/gltf-binary" };

export const serve = (port, folder = page) => new Promise((ready) => {
  const root = resolve(folder) + sep;
  const server = createServer(async (request, answer) => {
    const path = normalize(decodeURIComponent(new URL(request.url, "http://here").pathname)).replace(/[\\/]$/, "/index.html");
    const file = join(root, path);
    try {
      if (!file.startsWith(root)) throw new Error("outside");
      const { size } = await stat(file);
      answer.writeHead(200, { "content-type": TYPES[extname(file)] ?? "application/octet-stream", "content-length": size, "cache-control": "no-cache" });
      createReadStream(file).pipe(answer);
    } catch {
      answer.writeHead(404).end();
    }
  });
  server.listen(port, "127.0.0.1", () => ready(server));
});

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const port = Number(process.argv[2]) || 8020;
  await serve(port);
  console.log(`Bob is at http://localhost:${port}`);
}
