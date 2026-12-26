// Package tracked runtime inputs only. A local checkout can contain whole
// worktrees, private settings and generated files under the same directories.
import { execFileSync } from "node:child_process";
import { copyFile, mkdir, rm } from "node:fs/promises";
import { dirname, join, resolve } from "node:path";
import { inputs } from "./inputs.mjs";

const root = resolve(import.meta.dirname, "../../..");
const dist = join(root, "packages/npm/dist/skill");
const paths = execFileSync("git", ["ls-files", "--error-unmatch", "-z", "--", ...inputs],
  { cwd: root, encoding: "utf8" }).split("\0").filter(Boolean);
await rm(dist, { recursive: true, force: true });
for (const path of paths) {
  const src = join(root, path);
  const dest = join(dist, path);
  await mkdir(dirname(dest), { recursive: true });
  await copyFile(src, dest);
}
console.log("Packed", paths.length, "tracked skill files");
