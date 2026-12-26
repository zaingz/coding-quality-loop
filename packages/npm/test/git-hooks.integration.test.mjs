import { test } from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { mkdir, mkdtemp, readFile, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";

const HERE = import.meta.dirname;
const CLI = resolve(HERE, "../bin/cql.mjs");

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
