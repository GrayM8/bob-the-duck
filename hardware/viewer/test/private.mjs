// The page is public. Is anything in its files that is nobody's business? Mail addresses, names, paths of a computer, private
// links, places. node test/private.mjs [folder with the finished page]
//
// The names to look for aren't written here, because this file is public as well. They come from git and from this computer.

import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { readdirSync, readFileSync } from "node:fs";
import { hostname } from "node:os";
import { join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { gunzipSync } from "node:zlib";

const here = fileURLToPath(new URL("./", import.meta.url));
const page = resolve(process.argv[2] ?? join(here, "../_out"));

const LOOKS_PRIVATE = {
  "a mail address": /\b[\w.+-]+@[\w-]+(\.[\w-]+)*\.[a-z]{2,}\b/gi,
  "a path of a computer": /\b[a-z]:(\\+|\/)(users|documents|temp)\b|\/(home|users|root|mnt|tmp)\/\w+/gi,
  "a private link": /\b(docs|drive|sheets|mail|calendar)\.google\.com|\bclaude\.ai\/|\bfile:\/\/|\b[\w-]+\.ts\.net\b|\b(192\.168|100\.(6[4-9]|[7-9]\d|1[01]\d|12[0-7])|10\.\d+)\.\d+\.\d+\b/gi,
  "an address of a house": /\b[A-Z]{2},? \d{5}(-\d{4})?\b|\b\d{2,5} [A-Z]\w+ (Street|St|Avenue|Ave|Road|Rd|Drive|Lane|Ln|Blvd)\b/g,
  "a phone number": /(\+1[ .-]?)?\(\d{3}\) ?\d{3}-\d{4}\b|\b\d{3}-\d{3}-\d{4}\b/g,
};

/** Names of whoever works on him, from their mail address. Short ones are left out: many are also plain words. */
function names() {
  const ask = (...words) => {
    try {
      return execFileSync("git", words, { cwd: here, encoding: "utf8" });
    } catch {
      return "";
    }
  };
  const mails = [ask("config", "user.email"), ask("log", "-50", "--format=%ae")].join("\n").split(/\s+/).filter(Boolean);
  const words = mails.filter((mail) => !/noreply/.test(mail)).flatMap((mail) => mail.split("@")[0].split(/[^a-z]+/i));
  return [...new Set([...words, hostname()].map((word) => word.toLowerCase()).filter((word) => word.length > 5 && word !== "runner"))];
}

/** What can be read in a file. Of the 3D model that's robot.json and the list of what is in robot.glb, of a picture what is noted beside it. */
function readable(file) {
  const bytes = readFileSync(join(page, file));
  if (file.endsWith(".webp")) {
    for (const note of ["EXIF", "XMP "]) assert.ok(!bytes.includes(note), `${file} has notes of the program that made it`);
    return "";
  }
  if (file.endsWith(".woff2")) return "";
  const text = bytes.toString("utf8");
  if (file !== "robot.js") return text;
  const [json, glb] = Object.values(JSON.parse(text.slice(text.indexOf("{"), text.lastIndexOf("}") + 1))).map((packed) => gunzipSync(Buffer.from(packed, "base64")));
  return json.toString("utf8") + glb.subarray(20, 20 + glb.readUInt32LE(12)).toString("utf8");
}

const found = [], looked = readdirSync(page), who = names();
for (const file of looked) {
  const text = readable(file), around = (at) => text.slice(Math.max(0, at - 40), at + 60).replace(/\s+/g, " ");
  for (const [what, pattern] of Object.entries(LOOKS_PRIVATE)) {
    if (file === "licenses.txt" && what === "a mail address") continue; // those are in the licenses, and have to stay
    for (const { index } of text.matchAll(pattern)) found.push(`${file}: ${what}: ...${around(index)}...`);
  }
  for (const name of who) {
    const at = text.toLowerCase().search(new RegExp(`\\b${name}\\b`));
    if (at >= 0 && file !== "licenses.txt") found.push(`${file}: a name: ...${around(at)}...`);
  }
}
assert.ok(["index.html", "page.js", "sheet.js", "app.js", "robot.js"].every((file) => looked.includes(file)), `${page} is not the finished page`);
assert.deepEqual(found, []);
console.log(`ok    nothing private in ${looked.length} files (looked for ${Object.keys(LOOKS_PRIVATE).join(", ")} and ${who.length} names)`);
