// Delegate the actual file copying + host wiring to the bundled Python
// install.py, which is the same script the repo ships. This keeps the Node
// layer as a thin UX shell and means the two installers (CLI and repo-local)
// can never disagree.
import { spawnSync } from "node:child_process";
import { readFile } from "node:fs/promises";
import { existsSync } from "node:fs";
import { join, resolve } from "node:path";

const PACKAGE_ROOT = resolve(import.meta.dirname, "..");
// The build script exists only in the source checkout. Never search a
// consumer's parent directories for executable code.
const SKILL_ROOT = existsSync(join(PACKAGE_ROOT, "scripts/prepack.mjs"))
  ? resolve(PACKAGE_ROOT, "../..")
  : join(PACKAGE_ROOT, "dist/skill");

export function readPrompt() {
  return readFile(join(SKILL_ROOT, "assets/prompts/drop-in-prompt.md"), "utf8");
}

function python() {
  for (const cmd of process.platform === "win32" ? ["python", "python3"] : ["python3"]) {
    const probe = spawnSync(cmd, ["-c", "import sys; sys.exit(sys.version_info < (3, 10))"], { stdio: "ignore" });
    if (probe.status === 0) return cmd;
  }
  throw new Error("Python 3.10 or newer is required on PATH.");
}

export function runHelper(command, args) {
  const result = spawnSync(python(), [join(SKILL_ROOT, "scripts/quality_loop.py"), command, ...args], {
    stdio: "inherit",
    env: { ...process.env, CQL_NPM_CLI: "1" },
  });
  if (result.error) throw result.error;
  return result.status ?? 1;
}

export function runInstall({ host, target, dryRun, uninstall, check }) {
  const args = [join(SKILL_ROOT, "scripts/install.py"), "--target", target, "--json"];
  if (check) args.push("--check");
  else if (uninstall) args.push("--uninstall");
  else args.push("--host", host);
  if (dryRun) args.push("--dry-run");
  const result = spawnSync(python(), args, { encoding: "utf8", stdio: ["ignore", "pipe", "inherit"] });
  if (result.error) throw result.error;
  if (!result.stdout) throw new Error("Installer exited without a report.");
  const payload = JSON.parse(result.stdout);
  if (host && result.status !== 0) throw new Error(payload.report.join("\n"));
  return { ...payload, code: result.status ?? 1 };
}

export async function readSkillVersion() {
  return JSON.parse(await readFile(join(PACKAGE_ROOT, "package.json"), "utf8")).version;
}
