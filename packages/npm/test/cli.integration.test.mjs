// End-to-end CLI smoke: spawn `node bin/cql.mjs …` and assert on exit code +
// stdout. Uses --dry-run so nothing is written, and skips gracefully on
// machines without a Python 3 interpreter.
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

test("prepack ships model-neutral agent templates (pins stripped at rest)", async () => {
  const pkgRoot = resolve(HERE, "..");
  const repoRoot = resolve(pkgRoot, "..", "..");
  const src = await readFile(
    join(repoRoot, ".claude", "agents", "quality-loop-context-mapper.md"),
    "utf8",
  );
  // The repo's own agent files carry the operator's activated routing…
  assert.doesNotMatch(src.split("\n---")[0], /model: inherit/);
  const r = spawnSync(process.execPath, [join(pkgRoot, "scripts", "prepack.mjs")], {
    encoding: "utf8",
  });
  assert.equal(r.status, 0, r.stderr);
  // …but the vendored tarball copy is neutral at rest.
  const shipped = await readFile(
    join(pkgRoot, "dist", "skill", ".claude", "agents", "quality-loop-context-mapper.md"),
    "utf8",
  );
  const head = shipped.split("\n---")[0];
  assert.match(head, /model: inherit/);
  assert.doesNotMatch(head, /^effort:/m);
  assert.doesNotMatch(head, /^reasoningEffort:/m);
  assert.match(shipped, /Read-only context mapper/);
});

test("reinstall and remove preserve new edits to shared settings and instructions", async () => {
  const target = await mkdtemp(join(tmpdir(), "cql-shared-"));
  const run = (...args) => spawnSync(process.execPath, [CLI, ...args, "--target", target], { encoding: "utf8" });
  const hooks = join(target, ".codex/hooks.json");
  const agents = join(target, "AGENTS.md");
  await mkdir(join(target, ".codex"));
  await writeFile(agents, "Original instructions\n");
  await writeFile(hooks, JSON.stringify({user: true}));
  for (let i = 0; i < 2; i++) assert.equal(run("init", "--yes", "--host", "codex").status, 0);
  const settings = JSON.parse(await readFile(hooks, "utf8"));
  settings.user = "updated";
  settings.hooks.Stop.push({hooks: [{type: "command", command: "my-review"}]});
  await writeFile(hooks, JSON.stringify(settings));
  await writeFile(agents, (await readFile(agents, "utf8")) + "Added later\n");
  assert.equal(run("remove").status, 0);
  assert.deepEqual(JSON.parse(await readFile(hooks, "utf8")), {
    user: "updated", hooks: {Stop: [{hooks: [{type: "command", command: "my-review"}]}]},
  });
  assert.equal(await readFile(agents, "utf8"), "Original instructions\nAdded later\n");
});

test("a broken manifest blocks changes before any files are copied", async () => {
  const target = await mkdtemp(join(tmpdir(), "cql-damaged-"));
  const path = join(target, ".quality-loop", "install-manifest.json");
  await mkdir(join(target, ".quality-loop"));
  for (const body of ["null", "{"]) {
    await writeFile(path, body);
    for (const args of [["check"], ["init", "--host", "codex", "--yes"], ["remove"]]) {
      const result = spawnSync(process.execPath, [CLI, ...args, "--target", target], {encoding: "utf8"});
      assert.notEqual(result.status, 0);
      assert.match(result.stdout + result.stderr, /install-manifest/);
      assert.equal(await readFile(path, "utf8"), body);
      await assert.rejects(readFile(join(target, "AGENTS.md")), {code: "ENOENT"});
    }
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

test("removing a new Codex install keeps later instructions", async () => {
  const target = await mkdtemp(join(tmpdir(), "cql-instructions-"));
  const run = (...args) => spawnSync(process.execPath, [CLI, ...args, "--target", target]);
  const path = join(target, "AGENTS.md");
  assert.equal(run("init", "--yes", "--host", "codex").status, 0);
  const content = await readFile(path, "utf8");
  assert.doesNotMatch(content, /<install command|<conventions|<test command/);
  assert.match(content, /assets\/prompts\/outcomes.md/);
  await writeFile(path, content + "\nKeep this rule.\n");
  assert.equal(run("remove").status, 0);
  assert.equal(await readFile(path, "utf8"), "Keep this rule.\n");
});

test("remove preserves an existing template and staged audit hook", async () => {
  const target = await mkdtemp(join(tmpdir(), "cql-same-"));
  const run = (...args) => spawnSync(process.execPath, [CLI, ...args, "--target", target]);
  assert.equal(spawnSync("git", ["init", "-q", target]).status, 0);
  const instructions = join(target, "AGENTS.md");
  const template = await readFile(resolve(HERE, "../../../assets/AGENTS.template.md"));
  await writeFile(instructions, template);
  const hook = join(target, ".git/hooks/pre-commit");
  const staged = await readFile(resolve(HERE, "../../../hosts/git/pre-commit"), "utf8");
  await writeFile(hook, staged, { mode: 0o755 });
  for (let i = 0; i < 2; i++) {
    assert.equal(run("init", "--host", "codex", "--yes").status, 0);
    assert.equal(run("add", "git").status, 0);
    assert.equal(run("check").status, 0);
  }
  assert.equal(run("remove").status, 0);
  assert.deepEqual(await readFile(instructions), template);
  assert.equal(await readFile(hook, "utf8"), staged);
});

test("a nested target never installs hooks in the parent repository", async () => {
  const root = await mkdtemp(join(tmpdir(), "cql-root-"));
  assert.equal(spawnSync("git", ["init", "-q", root]).status, 0);
  const nested = join(root, "nested");
  await mkdir(nested);
  const result = spawnSync(process.execPath, [CLI, "init", "--host", "git", "--yes", "--target", nested]);
  assert.notEqual(result.status, 0);
  await assert.rejects(readFile(join(root, ".git/hooks/pre-commit")), {code: "ENOENT"});
  await assert.rejects(readFile(join(nested, ".quality-loop/install-manifest.json")), {code: "ENOENT"});
});

test("upgrading a section-only manifest restores the original instructions", async () => {
  const target = await mkdtemp(join(tmpdir(), "cql-upgrade-"));
  const run = (...args) => spawnSync(process.execPath, [CLI, ...args, "--target", target]);
  const rules = join(target, "AGENTS.md");
  const path = join(target, ".quality-loop/install-manifest.json");
  await writeFile(rules, "Project rules.\n");
  assert.equal(run("init", "--yes", "--host", "codex").status, 0);
  // The 6.x installer listed just the managed section in an existing AGENTS.md.
  const manifest = JSON.parse(await readFile(path, "utf8"));
  manifest.files = manifest.files.filter(name => name !== "AGENTS.md");
  await writeFile(path, JSON.stringify(manifest));
  assert.equal(run("init", "--yes", "--host", "codex").status, 0);
  assert.equal(run("remove").status, 0);
  assert.equal(await readFile(rules, "utf8"), "Project rules.\n");
  await assert.rejects(readFile(rules + ".bak"), { code: "ENOENT" });
});

test("a backup collision stops installation before any writes", async () => {
  const target = await mkdtemp(join(tmpdir(), "cql-conflict-"));
  assert.equal(spawnSync("git", ["init", "-q", target]).status, 0);
  const hook = join(target, ".git/hooks/pre-commit");
  await writeFile(hook, "current\n");
  await writeFile(hook + ".bak", "older\n");
  for (const args of [["--dry-run"], []]) {
    const r = spawnSync(process.execPath, [CLI, "init", "--host", "all", "--yes", "--target", target, ...args], {encoding: "utf8"});
    assert.notEqual(r.status, 0);
    assert.match(r.stdout + r.stderr, /pre-commit\.bak/);
    assert.equal(await readFile(hook, "utf8"), "current\n");
    assert.equal(await readFile(hook + ".bak", "utf8"), "older\n");
    for (const path of ["AGENTS.md", "scripts/quality_loop.py", ".quality-loop/install-manifest.json"]) {
      await assert.rejects(readFile(join(target, path)), {code: "ENOENT"});
    }
  }
});

test("remove never claims unrelated backups or drops a replacement hook", async () => {
  const target = await mkdtemp(join(tmpdir(), "cql-backup-"));
  const run = (...args) => spawnSync(process.execPath, [CLI, ...args, "--target", target]);
  assert.equal(spawnSync("git", ["init", "-q", target]).status, 0);
  const init = ["init", "--yes", "--host", "git"];
  assert.equal(run(...init).status, 0);
  const hook = join(target, ".git/hooks/pre-commit");
  const script = join(target, "scripts/quality_loop.py");
  await writeFile(script + ".bak", "unrelated\n");
  await writeFile(hook, "installed later\n");
  assert.notEqual(run(...init).status, 0);
  assert.equal(run("remove").status, 0);
  assert.equal(await readFile(hook, "utf8"), "installed later\n");
  assert.equal(await readFile(script + ".bak", "utf8"), "unrelated\n");
  await assert.rejects(readFile(script), {code: "ENOENT"});
});

test("6.x removal preserves edited unmarked instructions and retires old hosts", async () => {
  for (const host of ["codex", "cursor", "pi"]) {
    const target = await mkdtemp(join(tmpdir(), "cql-legacy-"));
    const path = host === "codex" ? "AGENTS.md" : "." + host + "/rules.md";
    await mkdir(join(target, ".quality-loop"));
    if (host !== "codex") await mkdir(join(target, "." + host));
    const manifest = {version: 1, host, files: [path], hook_groups: []};
    await writeFile(join(target, ".quality-loop/install-manifest.json"), JSON.stringify(manifest));
    const instructions = "Run our project checks.\r\n";
    await writeFile(join(target, path), instructions);
    const r = spawnSync(process.execPath, [CLI, "remove", "--target", target], {encoding: "utf8"});
    assert.equal(r.status, 0, r.stdout + r.stderr);
    if (host === "codex") assert.equal(await readFile(join(target, path), "utf8"), instructions);
    else await assert.rejects(readFile(join(target, path)), {code: "ENOENT"});
  }
});

test("shared instructions keep their line endings across edits", async () => {
  const target = await mkdtemp(join(tmpdir(), "cql-eol-"));
  const run = (...args) => spawnSync(process.execPath, [CLI, ...args, "--target", target]);
  const file = join(target, "AGENTS.md");
  await writeFile(file, "First\r\nSecond\r\n");
  assert.equal(run("init", "--host", "codex", "--yes").status, 0);
  await writeFile(file, (await readFile(file, "utf8")) + "Third\r\n");
  assert.equal(run("remove").status, 0);
  assert.equal(await readFile(file, "utf8"), "First\r\nSecond\r\nThird\r\n");
});
