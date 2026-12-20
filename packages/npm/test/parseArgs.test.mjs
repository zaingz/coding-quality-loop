// CLI arguments must be checked before any project files change.
import { test } from "node:test";
import assert from "node:assert/strict";
import { parseArgs } from "../src/cli.mjs";

test("bare command sets positional", () => {
  const a = parseArgs(["init"]);
  assert.deepEqual(a._, ["init"]);
  assert.deepEqual(a.flags, {});
});

test("boolean flag with no value", () => {
  const a = parseArgs(["init", "--yes"]);
  assert.equal(a.flags.yes, true);
});

test("flag with =value inline", () => {
  const a = parseArgs(["init", "--host=claude-code"]);
  assert.equal(a.flags.host, "claude-code");
});

test("flag with space-separated value", () => {
  const a = parseArgs(["init", "--host", "codex"]);
  assert.equal(a.flags.host, "codex");
});

test("multiple flags parse independently", () => {
  const a = parseArgs(["init", "--host", "droid", "--dry-run", "--yes"]);
  assert.equal(a.flags.host, "droid");
  assert.equal(a.flags["dry-run"], true);
  assert.equal(a.flags.yes, true);
});

test("-h short flag maps to help", () => {
  const a = parseArgs(["-h"]);
  assert.equal(a.flags.help, true);
});

test("-v short flag maps to version", () => {
  const a = parseArgs(["-v"]);
  assert.equal(a.flags.version, true);
});

test("subcommand + positional arg", () => {
  const a = parseArgs(["add", "git"]);
  assert.deepEqual(a._, ["add", "git"]);
});

test("--target with a leading dot value is treated as a value, not a flag", () => {
  // Our parser only treats the *next* argv as a value if it doesn't start with
  // a dash. Passing a value that starts with "." (e.g. ".") is valid.
  const a = parseArgs(["init", "--target", "."]);
  assert.equal(a.flags.target, ".");
});

test("boolean flag before a command does not swallow it", () => {
  // Regression: `cql --dry-run check` must run `check` in dry-run mode, not
  // parse as {dry-run: "check"} and fall back to `init`.
  const a = parseArgs(["--dry-run", "check"]);
  assert.equal(a.flags["dry-run"], true);
  assert.deepEqual(a._, ["check"]);
});

test("--yes before a command stays boolean", () => {
  const a = parseArgs(["--yes", "init"]);
  assert.equal(a.flags.yes, true);
  assert.deepEqual(a._, ["init"]);
});

test("value flags still consume the following token", () => {
  const a = parseArgs(["--host", "codex", "--target", "some/dir", "remove"]);
  assert.equal(a.flags.host, "codex");
  assert.equal(a.flags.target, "some/dir");
  assert.deepEqual(a._, ["remove"]);
});

test("invalid options cannot silently trigger a real install", () => {
  for (const argv of [["init", "--dryrun"], ["--target"], ["--host"], ["--dry-run=false"]]) {
    assert.throws(() => parseArgs(argv));
  }
});
