import { parseArgs as parseOptions } from "node:util";
import { resolve } from "node:path";
import { detectHosts, KNOWN_HOSTS } from "./detect.mjs";
import { confirm, select } from "./prompts.mjs";
import { runHelper, runInstall, checkInstall, readSkillVersion } from "./install.mjs";
import { c, header, info, ok, warn, fail, box } from "./report.mjs";

const HELP = `
${c.bold("coding-quality-loop")} — one-command installer for the Coding Quality Loop skill.

${c.bold("Usage")}
  npx coding-quality-loop init              interactive install (auto-detects host)
  npx coding-quality-loop init --yes        accept all defaults (non-interactive)
  npx coding-quality-loop init --host <h>   install for a specific host
  npx coding-quality-loop init --dry-run    preview without writing files
  npx coding-quality-loop add <host>        add wiring for one host to an existing project
  npx coding-quality-loop check             verify a prior install against its manifest
  npx coding-quality-loop compare --base <commit>   compare committed outcomes (advisory)
  npx coding-quality-loop dashboard         index local project sessions and serve on 127.0.0.1
  npx coding-quality-loop remove            uninstall: remove manifest-listed files, reverse hook wiring
  npx coding-quality-loop --version         print version
  npx coding-quality-loop --help            show this help

${c.bold("Hosts")}
  claude-code, codex, droid, git, github
  (cursor and pi: advisory rules recipes live in the repo's examples/ — no runtime install)

${c.bold("Examples")}
  npx coding-quality-loop init
  npx coding-quality-loop init --host claude-code --yes
  npx coding-quality-loop add git
  npx coding-quality-loop check

Docs: https://github.com/zaingz/coding-quality-loop
`.trim();

export function parseArgs(args) {
  const { positionals, values } = parseOptions({
    args, allowPositionals: true,
    options: {
      host: { type: "string" }, target: { type: "string" },
      yes: { type: "boolean" }, "dry-run": { type: "boolean" },
      help: { type: "boolean", short: "h" }, version: { type: "boolean", short: "v" },
    },
  });
  return { _: positionals, flags: { ...values } };
}

async function commandInit(args) {
  const assumeYes = Boolean(args.flags.yes);
  const dryRun = Boolean(args.flags["dry-run"]);
  const target = resolve(String(args.flags.target ?? process.cwd()));

  header(
    `Coding Quality Loop v${await readSkillVersion()}`,
    "Agree first. Build small. Prove it.",
  );

  const { hosts: detected, hints, gitRepo } = await detectHosts(target);
  if (detected.length > 0) {
    ok(`Detected host${detected.length > 1 ? "s" : ""}: ${c.bold(detected.join(", "))} ${c.dim(`(${hints.join(", ")})`)}`);
  } else {
    info("No existing host wiring detected.");
  }
  ok(`Target: ${c.bold(target)}`);
  ok(`Git repo: ${gitRepo ? "yes" : c.yellow("no (git backstop will be skipped)")}`);

  let host = args.flags.host;
  if (host === undefined) {
    const options = [...KNOWN_HOSTS, "all"];
    // Detection may surface hosts the picker no longer offers (cursor/pi are
    // advisory recipes now); only preselect a host we can actually install.
    const preferred = detected.find((h) => options.includes(h)) ?? "claude-code";
    host = await select({
      question: "Which host should the loop wire up?",
      choices: options,
      default: preferred,
      assumeYes,
    });
  }

  const wireGit = gitRepo && host !== "git" && host !== "all" && await confirm({
    question: "Also wire the git pre-commit backstop (recommended)?",
    default: true,
    assumeYes,
  });

  console.log("");
  info(`Installing loop for ${c.bold(host)}${dryRun ? c.yellow(" (dry run)") : ""}...`);
  const primary = runInstall({ host, target, dryRun, wireGit });
  const display = dryRun ? info : ok;
  primary.report.forEach(display);
  box(dryRun ? "Preview" : "Next steps", primary.footer);
  return 0;
}

async function commandAdd(args) {
  const host = args._[1];
  if (!host) {
    fail("Missing host. Usage: cql add <host>");
    console.log(`Available hosts: ${KNOWN_HOSTS.join(", ")}, git, github`);
    return 1;
  }
  const target = resolve(String(args.flags.target ?? process.cwd()));
  const dryRun = Boolean(args.flags["dry-run"]);
  header(`Add ${host}`, `Target: ${target}`);
  const result = runInstall({ host, target, dryRun });
  result.report.forEach(dryRun ? info : ok);
  return 0;
}

async function commandCheck(args) {
  const target = resolve(String(args.flags.target ?? process.cwd()));
  header("Check", `Target: ${target}`);
  const result = await checkInstall(target);
  console.log("");
  if (result.findings.length > 0) {
    warn(`${result.findings.length} missing item${result.findings.length === 1 ? "" : "s"} — run \`cql init\` to fix`);
    return 1;
  }
  ok("Install looks healthy.");
  return 0;
}

async function commandRemove(args) {
  const target = resolve(String(args.flags.target ?? process.cwd()));
  const dryRun = Boolean(args.flags["dry-run"]);
  header(`Remove${dryRun ? " (dry run)" : ""}`, `Target: ${target}`);
  const result = runInstall({ target, dryRun, uninstall: true });
  console.log("");
  result.report.forEach((line) => (result.code === 0 ? ok(line) : warn(line)));
  return result.code === 0 ? 0 : 1;
}

export async function run(argv) {
  if (argv[0] === "compare") return runHelper("compare", argv.slice(1));
  if (argv[0] === "dashboard") return runHelper("control-serve", argv.slice(1));
  const args = parseArgs(argv);
  if (args.flags.help || args._[0] === "help") {
    console.log(HELP);
    return 0;
  }
  if (args.flags.version) {
    console.log(await readSkillVersion());
    return 0;
  }
  const cmd = args._[0] ?? "init";
  if (args.flags.host !== undefined && cmd !== "init") throw new Error("--host belongs to init.");
  if (args._.length > (cmd === "add" ? 2 : 1)) throw new Error("Unexpected argument. See cql --help.");
  switch (cmd) {
    case "init":
      return commandInit(args);
    case "add":
      return commandAdd(args);
    case "check":
      return commandCheck(args);
    case "remove":
      return commandRemove(args);
    default:
      fail(`Unknown command: ${cmd}`);
      console.log(HELP);
      return 1;
  }
}
