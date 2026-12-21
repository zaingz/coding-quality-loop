#!/usr/bin/env node
// Entry point for `npx coding-quality-loop` and the installed `cql` binary.
// Kept tiny; all logic lives in src/cli.mjs so the entry stays under 20 lines.
import { run } from "../src/cli.mjs";

run(process.argv.slice(2)).then(
  (code) => { process.exitCode = code ?? 0; },
  (err) => {
    console.error(`error: ${err.message}`);
    process.exitCode = 1;
  },
);
