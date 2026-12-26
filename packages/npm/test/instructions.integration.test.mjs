import { test } from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { mkdir, mkdtemp, readFile, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";

const CLI = resolve(import.meta.dirname, "../bin/cql.mjs");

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
