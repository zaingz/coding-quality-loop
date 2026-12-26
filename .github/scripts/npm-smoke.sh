#!/usr/bin/env bash
# Run in packages/npm. Each pair needs its own dist/skill for prepack.
set -euo pipefail
node_major=$1
python_minor=$2
node -e 'if (process.versions.node.split(".")[0] !== process.argv[1]) throw Error(process.version)' "$node_major"

node scripts/prepack.mjs
npm test
node bin/cql.mjs --version
node bin/cql.mjs --help

target="$(mktemp -d)"
git init -q "$target"
node bin/cql.mjs init --yes --host all --target "$target"
node bin/cql.mjs check --target "$target"
node bin/cql.mjs dashboard --help
node bin/cql.mjs remove --target "$target"
test -z "$(git -C "$target" status --porcelain)"

target="$(mktemp -d)"
node bin/cql.mjs init --yes --host claude-code --target "$target"
# Force a deterministic JSON response: an unreadable record makes the
# stop gate emit {"decision":"block", ...} regardless of git state.
mkdir -p "$target/.quality-loop"
printf '{invalid json' > "$target/.quality-loop/agent-record.json"
# Run the EXACT command+args written into settings.json. This is what
# catches the Windows bare-"python3" class: if install wrote a launcher
# this host cannot exec, spawnSync fails and the step goes red.
QL_TARGET="$target" QL_PYTHON="$python_minor" node --input-type=module <<'EOF'
import { readFileSync } from "node:fs";
import { spawnSync } from "node:child_process";
import { isAbsolute } from "node:path";
const target = process.env.QL_TARGET;
const settings = JSON.parse(readFileSync(target + "/.claude/settings.json", "utf8"));
const hook = settings.hooks.Stop[0].hooks[0];
const sub = (s) => s.replaceAll("${CLAUDE_PROJECT_DIR}", target);
const cmd = sub(hook.command);
const args = (hook.args || []).map(sub);
if (process.platform === "win32" && process.env.QL_PYTHON === "3.10" && !isAbsolute(cmd)) {
  throw new Error("Expected the installed hook to use the absolute path to python.exe");
}
const py = spawnSync(cmd, ["-c", "import sys; print('%d.%d' % sys.version_info[:2])"], { encoding: "utf8" });
if (py.status !== 0 || py.stdout.trim() !== process.env.QL_PYTHON) {
  throw new Error(`Expected Python ${process.env.QL_PYTHON}, got ${py.stdout || py.stderr || py.error}`);
}
console.log("Testing installed hook on", process.version, "with Python", py.stdout.trim());
const payload = JSON.stringify({ cwd: target, hook_event_name: "Stop", stop_hook_active: false });
const r = spawnSync(cmd, args, { input: payload, encoding: "utf8" });
if (r.error) { console.error("spawn failed:", r.error); process.exit(1); }
if (r.status !== 0) { console.error("hook exited", r.status, "stderr:", r.stderr); process.exit(1); }
let parsed;
try { parsed = JSON.parse(r.stdout); }
catch { console.error("stop hook stdout is not valid JSON:", JSON.stringify(r.stdout)); process.exit(1); }
if (parsed.decision !== "block") { console.error("expected a block decision, got:", r.stdout); process.exit(1); }
console.log("Stop hook fired and returned valid JSON:", JSON.stringify(parsed.decision));
EOF

npm pack --dry-run
