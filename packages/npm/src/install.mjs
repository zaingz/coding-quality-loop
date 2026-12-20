// Delegate the actual file copying + host wiring to the bundled Python
// install.py, which is the same script the repo ships. This keeps the Node
// layer as a thin UX shell and means the two installers (CLI and repo-local)
// can never disagree.
import { spawnSync } from "node:child_process";
import { access, readFile } from "node:fs/promises";
import { existsSync } from "node:fs";
import { join, resolve } from "node:path";
import { info, ok, warn } from "./report.mjs";

const PACKAGE_ROOT = resolve(import.meta.dirname, "..");
// The build script exists only in the source checkout. Never search a
// consumer's parent directories for executable code.
const SKILL_ROOT = existsSync(join(PACKAGE_ROOT, "scripts/prepack.mjs"))
  ? resolve(PACKAGE_ROOT, "../..")
  : join(PACKAGE_ROOT, "dist/skill");

async function pathExists(p) {
  try {
    await access(p);
    return true;
  } catch {
    return false;
  }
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

export function runInstall({ host, target, dryRun, wireGit, uninstall }) {
  const args = [join(SKILL_ROOT, "scripts/install.py"), "--target", target, "--json"];
  if (uninstall) args.push("--uninstall");
  else args.push("--host", host);
  if (wireGit) args.push("--host", "git");
  if (dryRun) args.push("--dry-run");
  const result = spawnSync(python(), args, { encoding: "utf8", stdio: ["ignore", "pipe", "inherit"] });
  if (result.error) throw result.error;
  if (!result.stdout) throw new Error("Installer exited without a report.");
  const payload = JSON.parse(result.stdout);
  if (host && result.status !== 0) throw new Error(payload.failures.join("\n"));
  return { ...payload, code: result.status ?? 1 };
}

/**
 * Verify a prior install against its manifest. Read-only, cheap, and
 * host-aware: the manifest records exactly what that host's install wrote,
 * so nothing hand-maintained can drift out of sync with install.py.
 * @param {string} target
 */
export async function checkInstall(target) {
  const manifestRel = ".quality-loop/install-manifest.json";
  const findings = [];
  let manifest;
  try {
    manifest = JSON.parse(await readFile(join(target, manifestRel), "utf8"));
  } catch (err) {
    if (err?.code === "ENOENT") {
      warn(`no install manifest found at ${manifestRel}`);
      info("nothing is recorded to verify — installs before v6.0.0 wrote no manifest. Run `cql init` to (re)install and record one.");
    } else {
      warn(`could not read ${manifestRel}: ${err.message}`);
      info("delete the manifest and run `cql init` to regenerate it.");
    }
    return { findings: [manifestRel], foundHosts: [] };
  }
  // Shape validation: an empty or wrong-shaped manifest ({}, missing host,
  // empty files, traversing paths) must FAIL the check, not read as healthy.
  const SUPPORTED_HOSTS = new Set(["claude-code", "codex", "cursor", "droid", "pi", "git", "github"]);
  const hosts = String(manifest.host ?? "").split(",").filter(Boolean);
  const allFiles = Array.isArray(manifest.files) ? manifest.files : [];
  const isUnsafe = (f) =>
    typeof f !== "string" || f.trim() === "" ||
    /^[\\/]/.test(f) ||
    /^[A-Za-z]:[\\/]/.test(f) ||
    f.split(/[\\/]+/).includes("..");
  const files = allFiles.filter((f) => !isUnsafe(f));
  const shapeProblems = [];
  if (manifest.version !== 1) {
    shapeProblems.push(`manifest version is ${JSON.stringify(manifest.version ?? null)} (expected 1)`);
  }
  if (hosts.length === 0) {
    shapeProblems.push("manifest records no host");
  }
  for (const h of hosts) {
    if (!SUPPORTED_HOSTS.has(h)) shapeProblems.push(`manifest records unsupported host: ${h}`);
  }
  if (files.length === 0) {
    shapeProblems.push("manifest lists no installed files");
  }
  for (const f of allFiles) {
    if (isUnsafe(f)) shapeProblems.push(`manifest lists an unsafe path (absolute or ..): ${f}`);
  }
  if (shapeProblems.length > 0) {
    for (const p of shapeProblems) warn(p);
    info("the manifest is not a valid install record — run `cql init` to reinstall and regenerate it.");
    findings.push(...shapeProblems);
  }
  let present = 0;
  for (const rel of files) {
    if (await pathExists(join(target, rel))) {
      present++;
    } else {
      warn(`missing ${rel}`);
      findings.push(rel);
    }
  }
  ok(`${present}/${files.length} recorded files present (host${hosts.length === 1 ? "" : "s"}: ${hosts.join(", ") || "unknown"})`);
  const groups = manifest.hook_groups;
  if (!Array.isArray(groups)) {
    warn("Missing hook groups in the install manifest.");
    return { findings: [...findings, "hook_groups"], foundHosts: hosts };
  }
  for (const g of groups) {
    if (isUnsafe(g?.file) || typeof g.key !== "string") {
      findings.push("invalid hook group");
      continue;
    }
    let wired = false;
    try {
      const body = await readFile(join(target, g.file), "utf8");
      if (g.key === "managed-section") {
        wired = body.includes("BEGIN coding-quality-loop") && body.includes("END coding-quality-loop");
      } else {
        const wiredGroups = JSON.parse(body)?.hooks?.[g.key];
        const script = { SessionStart: "sessionstart_context", SessionEnd: "control_plane",
          PreToolUse: "pretooluse_guard", Stop: "stop_gate" }[g.key];
        wired = script && Array.isArray(wiredGroups) && wiredGroups.some(group =>
          group.hooks?.some(hook => [hook.command, ...(hook.args ?? [])]
            .some(arg => arg.includes(`hosts/claude-code/${script}.py`))));
      }
    } catch {
      wired = false;
    }
    if (wired) {
      ok(`${g.file} wires ${g.key}`);
    } else {
      warn(`${g.file} no longer wires ${g.key}`);
      findings.push(`${g.file}#${g.key}`);
    }
  }
  return { findings, foundHosts: hosts };
}

export async function readSkillVersion() {
  return JSON.parse(await readFile(join(PACKAGE_ROOT, "package.json"), "utf8")).version;
}
