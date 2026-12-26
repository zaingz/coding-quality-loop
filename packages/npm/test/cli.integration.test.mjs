// Node runs test files in parallel. Keep prepack here as the only writer to dist/skill.
// Installation and removal cases in the other files use separate temporary projects.
import { test } from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { mkdir, mkdtemp, readFile, readdir, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";

const HERE = import.meta.dirname;
const CLI = resolve(HERE, "../bin/cql.mjs");

function hasPython() {
  for (const cmd of ["python3", "python"]) {
    const r = spawnSync(cmd, ["--version"], { stdio: "ignore" });
    if (r.status === 0) return true;
  }
  return false;
}

function hasGit() {
  return spawnSync("git", ["--version"], { stdio: "ignore" }).status === 0;
}

// Strip ANSI so we can assert on text regardless of color-support.
function stripAnsi(s) {
  return s.replace(/\x1b\[[0-9;]*m/g, "");
}

test("bare invocation prints only the prompt without Python, Git or project setup", async t => {
  const cwd = await mkdtemp(join(tmpdir(), "cql-prompt-"));
  t.after(() => rm(cwd, {recursive: true, force: true}));
  const prompt = await readFile(resolve(HERE, "../../../assets/prompts/drop-in-prompt.md"), "utf8");
  for (const args of [[], ["prompt"]]) {
    const r = spawnSync(process.execPath, [CLI, ...args], {
      cwd, encoding: "utf8", env: {...process.env, PATH: ""}, timeout: 5000,
    });
    assert.equal(r.status, 0, r.stderr);
    assert.equal(r.stdout, prompt);
    assert.equal(r.stderr, "");
    assert.deepEqual(await readdir(cwd), []);
  }
});

test("install flags need an explicit command", async t => {
  const cwd = await mkdtemp(join(tmpdir(), "cql-no-init-"));
  t.after(() => rm(cwd, {recursive: true, force: true}));
  for (const args of [["--yes"], ["--host", "codex"], ["--target", "."], ["prompt", "--yes"], ["prompt", "init"]]) {
    const r = spawnSync(process.execPath, [CLI, ...args], {cwd, timeout: 5000});
    assert.equal(r.status, 1);
    assert.deepEqual(await readdir(cwd), []);
  }
});

test("--version prints a semver-ish string", () => {
  const r = spawnSync(process.execPath, [CLI, "--version"], { encoding: "utf8" });
  assert.equal(r.status, 0);
  assert.match(r.stdout.trim(), /^\d+\.\d+\.\d+/);
});

test("--help prints usage and exits 0", () => {
  const r = spawnSync(process.execPath, [CLI, "--help"], { encoding: "utf8" });
  assert.equal(r.status, 0);
  const out = stripAnsi(r.stdout);
  assert.match(out, /coding-quality-loop/);
  assert.match(out, /Usage/);
  assert.match(out, /init/);
  // The local binary alias is a different registry package when passed to npx.
  assert.doesNotMatch(out, /\bnpx\s+cql\b/);
  assert.match(out, /npx coding-quality-loop check/);
});

test("unknown command exits non-zero and prints help", () => {
  const r = spawnSync(process.execPath, [CLI, "definitely-not-a-command"], { encoding: "utf8" });
  assert.notEqual(r.status, 0);
});

test("init --dry-run --yes --host claude-code succeeds", { skip: !hasPython() && "python3/python not on PATH" }, async () => {
  const target = await mkdtemp(join(tmpdir(), "cql-cli-"));
  const r = spawnSync(
    process.execPath,
    [CLI, "init", "--dry-run", "--yes", "--host", "claude-code", "--target", target],
    { encoding: "utf8" },
  );
  assert.equal(r.status, 0, `expected exit 0, got ${r.status}. stderr:\n${r.stderr}`);
  const out = stripAnsi(r.stdout);
  // Advertised behavior from the review fix: SKILL.md must land in .claude/skills/
  // Dry-run mode prints "would copy … -> …" lines from install.py.
  // Contract: the install report must mention the Claude skills directory.
  assert.match(out, /\.claude\/skills\/coding-quality-loop/);
});

test("init --dry-run --yes --host git suppresses setup-models step", { skip: !hasPython() && "python3/python not on PATH" }, async () => {
  const target = await mkdtemp(join(tmpdir(), "cql-cli-git-"));
  const r = spawnSync(
    process.execPath,
    [CLI, "init", "--dry-run", "--yes", "--host", "git", "--target", target],
    { encoding: "utf8" },
  );
  assert.equal(r.status, 0, `expected exit 0, got ${r.status}. stderr:\n${r.stderr}`);
  const out = stripAnsi(r.stdout);
  // Regression guard for review Fix 5: `setup-models --host git` is meaningless.
  assert.doesNotMatch(out, /setup-models --host git/);
});

test("post-install next steps never suggest running the evals (not installed)", { skip: !hasPython() && "python3/python not on PATH" }, async () => {
  const target = await mkdtemp(join(tmpdir(), "cql-cli-steps-"));
  const r = spawnSync(
    process.execPath,
    [CLI, "init", "--dry-run", "--yes", "--host", "claude-code", "--target", target],
    { encoding: "utf8" },
  );
  assert.equal(r.status, 0, `expected exit 0, got ${r.status}. stderr:\n${r.stderr}`);
  assert.doesNotMatch(stripAnsi(r.stdout), /run_evals\.py|git add|commit the install/i);
  assert.match(r.stdout, /No files changed/);
});

test(
  "init → check → remove leaves a scratch git repo clean",
  { skip: (!hasPython() && "python3/python not on PATH") || (!hasGit() && "git not on PATH") },
  async () => {
    const target = await mkdtemp(join(tmpdir(), "cql-remove-"));
    assert.equal(spawnSync("git", ["init", "-q"], { cwd: target }).status, 0);

    // A host install should never choose a second host on the user’s behalf.
    const init = spawnSync(
      process.execPath,
      [CLI, "init", "--yes", "--host", "claude-code", "--target", target],
      { encoding: "utf8" },
    );
    assert.equal(init.status, 0, `init failed. stderr:\n${init.stderr}\nstdout:\n${init.stdout}`);

    // The install manifest records what was written.
    const manifest = JSON.parse(
      await readFile(join(target, ".quality-loop", "install-manifest.json"), "utf8"),
    );
    assert.ok(Array.isArray(manifest.files) && manifest.files.length > 0, "manifest lists files");
    assert.equal(manifest.host, "claude-code");
    await assert.rejects(readFile(join(target, ".git/hooks/pre-commit")), {code: "ENOENT"});
    const addGit = spawnSync(process.execPath, [CLI, "add", "git", "--target", target]);
    assert.equal(addGit.status, 0, addGit.stderr.toString());
    assert.match(await readFile(join(target, ".git/hooks/pre-commit"), "utf8"), /diff-audit/);
    assert.ok(manifest.files.includes("assets/quality-loop.config.schema.json"));
    assert.ok(manifest.files.includes("assets/routing/balanced.json"));
    assert.ok(!manifest.files.some(name => name.startsWith(".claude/skills/coding-quality-loop/assets/routing/")));
    assert.ok(!manifest.files.some(name => name.startsWith(".claude/skills/coding-quality-loop/assets/prompts/")));

    // check verifies the manifest and exits 0 on an intact install.
    const check = spawnSync(process.execPath, [CLI, "check", "--target", target], { encoding: "utf8" });
    assert.equal(check.status, 0, `check failed. stdout:\n${stripAnsi(check.stdout)}`);

    // remove reverses the install completely: the working tree ends clean.
    const remove = spawnSync(process.execPath, [CLI, "remove", "--target", target], { encoding: "utf8" });
    assert.equal(remove.status, 0, `remove failed. stdout:\n${stripAnsi(remove.stdout)}\nstderr:\n${remove.stderr}`);
    const status = spawnSync("git", ["status", "--porcelain"], { cwd: target, encoding: "utf8" });
    assert.equal(status.stdout.trim(), "", `expected clean tree after remove, got:\n${status.stdout}`);
  },
);

test(
  "remove leaves a coincidentally-identical pre-existing user file alone",
  { skip: (!hasPython() && "python3/python not on PATH") || (!hasGit() && "git not on PATH") },
  async () => {
    const target = await mkdtemp(join(tmpdir(), "cql-preexist-"));
    assert.equal(spawnSync("git", ["init", "-q"], { cwd: target }).status, 0);
    // The user already has a file byte-identical to one the installer ships.
    const shipped = await readFile(
      resolve(HERE, "..", "..", "..", "assets", "quality-loop.config.example.json"),
      "utf8",
    );
    await mkdir(join(target, "assets"), { recursive: true });
    await writeFile(join(target, "assets", "quality-loop.config.example.json"), shipped);

    const init = spawnSync(
      process.execPath,
      [CLI, "init", "--yes", "--host", "claude-code", "--target", target],
      { encoding: "utf8" },
    );
    assert.equal(init.status, 0, `init failed:\n${init.stderr}`);
    const manifest = JSON.parse(
      await readFile(join(target, ".quality-loop", "install-manifest.json"), "utf8"),
    );
    assert.ok(
      (manifest.preexisting || []).includes("assets/quality-loop.config.example.json"),
      "the coincidental user file is recorded as pre-existing",
    );

    const remove = spawnSync(process.execPath, [CLI, "remove", "--target", target], { encoding: "utf8" });
    assert.equal(remove.status, 0, `remove failed:\n${remove.stderr}`);
    // The user's file must survive uninstall unchanged — we never created it.
    const after = await readFile(join(target, "assets", "quality-loop.config.example.json"), "utf8");
    assert.equal(after, shipped, "pre-existing user file was deleted or altered by uninstall");
  },
);

test("check rejects an unrelated hook under the right event", async () => {
  const target = await mkdtemp(join(tmpdir(), "cql-hooks-"));
  const run = (...args) => spawnSync(process.execPath, [CLI, ...args, "--target", target], {encoding: "utf8"});
  assert.equal(run("init", "--host", "codex", "--yes").status, 0);
  const path = join(target, ".codex/hooks.json");
  const settings = JSON.parse(await readFile(path, "utf8"));
  settings.hooks.Stop = [{hooks: [{type: "command", command: "unrelated"}]}];
  await writeFile(path, JSON.stringify(settings));
  const result = run("check");
  assert.equal(result.status, 1);
  assert.match(result.stdout, /no longer wires Stop/);
  const manifestPath = join(target, ".quality-loop/install-manifest.json");
  const manifest = JSON.parse(await readFile(manifestPath, "utf8"));
  manifest.hook_groups = [];
  await writeFile(manifestPath, JSON.stringify(manifest));
  assert.equal(run("check").status, 1);
});

test("check rejects an empty {} manifest as unhealthy", async () => {
  const target = await mkdtemp(join(tmpdir(), "cql-check-shape-"));
  await mkdir(join(target, ".quality-loop"), { recursive: true });
  await writeFile(join(target, ".quality-loop", "install-manifest.json"), "{}\n");
  const r = spawnSync(process.execPath, [CLI, "check", "--target", target], { encoding: "utf8" });
  assert.notEqual(r.status, 0, `expected non-zero exit, stdout:\n${stripAnsi(r.stdout)}`);
  const out = stripAnsi(r.stdout);
  assert.match(out, /manifest records no host/);
  assert.match(out, /manifest lists no installed files/);
  assert.match(out, /cql init/);
  assert.doesNotMatch(out, /Install looks healthy/);
});

test("check flags unsafe (absolute or ..) manifest paths", async () => {
  const target = await mkdtemp(join(tmpdir(), "cql-check-unsafe-"));
  await mkdir(join(target, ".quality-loop"), { recursive: true });
  await writeFile(
    join(target, ".quality-loop", "install-manifest.json"),
    JSON.stringify({ version: 1, host: "claude-code", files: ["../outside.txt", "/etc/passwd"], hook_groups: [] }),
  );
  const r = spawnSync(process.execPath, [CLI, "check", "--target", target], { encoding: "utf8" });
  assert.notEqual(r.status, 0);
  const out = stripAnsi(r.stdout);
  assert.match(out, /unsafe path/);
  assert.doesNotMatch(out, /Install looks healthy/);
});

test("check without a manifest explains and suggests init", async () => {
  const target = await mkdtemp(join(tmpdir(), "cql-check-empty-"));
  const r = spawnSync(process.execPath, [CLI, "check", "--target", target], { encoding: "utf8" });
  assert.notEqual(r.status, 0);
  const out = stripAnsi(r.stdout);
  assert.match(out, /install-manifest\.json/);
  assert.match(out, /cql init/);
});

test("prepack includes neutral templates and no live host configuration", async () => {
  const pkgRoot = resolve(HERE, "..");
  const r = spawnSync(process.execPath, [join(pkgRoot, "scripts", "prepack.mjs")], {encoding: "utf8"});
  assert.equal(r.status, 0, r.stderr);
  const root = join(pkgRoot, "dist/skill");
  await assert.rejects(readdir(join(root, ".claude")), {code: "ENOENT"});
  const agents = join(root, "hosts/claude-code/agents");
  const templates = await readdir(agents);
  assert.equal(templates.length, 4);
  for (const name of templates) {
    const body = await readFile(join(agents, name), "utf8");
    const head = body.split("\n---")[0];
    assert.match(head, /^model: inherit\r?$/m);
    assert.doesNotMatch(head, /^(effort|reasoningEffort):/m);
  }
});

test("only explicit, supported installation targets are accepted", async () => {
  const cwd = await mkdtemp(join(tmpdir(), "cql-host-"));
  for (const args of [["--host="], ["--host", "cursor"], ["--host", "pi"], ["--target="]]) {
    const result = spawnSync(process.execPath, [CLI, "init", "--yes", ...args], {cwd});
    assert.notEqual(result.status, 0);
    await assert.rejects(readFile(join(cwd, ".quality-loop", "install-manifest.json")), {code: "ENOENT"});
  }
});
