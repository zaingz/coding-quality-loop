// Package tracked runtime inputs only. A local checkout can contain whole
// worktrees, private settings and generated files under the same directories.
import { execFileSync } from "node:child_process";
import { copyFile, mkdir, readFile, rm, writeFile } from "node:fs/promises";
import { dirname, join, resolve } from "node:path";

const root = resolve(import.meta.dirname, "../../..");
const dist = join(root, "packages/npm/dist/skill");
const inputs = [
  "SKILL.md", "LICENSE", "scripts", "assets", "references", "hosts",
  "skills/test-integrity-gate/scripts/quality_loop_compare.py",
  "skills/test-integrity-gate/scripts/quality_loop_observer.py",
  "examples/cursor/.cursor", "examples/droid/.factory/droids", "examples/pi/.pi",
  ...["context-mapper", "planner", "reviewer", "security-reviewer"]
    .map(role => ".claude/agents/quality-loop-" + role + ".md"),
];
const paths = execFileSync("git", ["ls-files", "--error-unmatch", "-z", "--", ...inputs],
  { cwd: root, encoding: "utf8" }).split("\0").filter(Boolean);
await rm(dist, { recursive: true, force: true });
for (const path of paths) {
  const src = join(root, path);
  const dest = join(dist, path);
  await mkdir(dirname(dest), { recursive: true });
  if (path.startsWith(".claude/agents/")) {
    // Keep the maintainer's routing out of shipped templates.
    const body = await readFile(src, "utf8");
    await writeFile(dest, body.replace(/^---\r?\n[\s\S]*?\r?\n---/, head => head
      .replace(/^model:.*$/m, "model: inherit")
      .replace(/^(?:effort|reasoningEffort):.*\r?\n/gm, "")));
  } else {
    await copyFile(src, dest);
  }
}
console.log("Packed", paths.length, "tracked skill files");
