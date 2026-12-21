import { parseArgs as parseOptions } from "node:util";
import { resolve } from "node:path";
import { detectHosts, KNOWN_HOSTS } from "./detect.mjs";
import { select } from "./prompts.mjs";
import { runHelper, runInstall, readPrompt, readSkillVersion } from "./install.mjs";
import { c, header, info, ok, warn, fail, box } from "./report.mjs";

const HELP = `
${c.bold("coding-quality-loop")} — a prompt for your coding agent.

${c.bold("Usage")}
  npx coding-quality-loop                   print the prompt without changing the project
  npx coding-quality-loop prompt            same, ready to pipe or copy

${c.bold("Optional project setup · requires Python 3.10+ and Git")}
  npx coding-quality-loop init              choose a host and install project checks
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
  npx coding-quality-loop init --host claude-code --dry-run
  npx coding-quality-loop add git          install the Git hook explicitly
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
  const target = resolve(args.flags.target ?? process.cwd());

  header(
    `Coding Quality Loop v${await readSkillVersion()}`,
    "Agree first. Build small. Prove it.",
  );

  const { hosts: detected, hints, gitRepo } = detectHosts(target);
  if (detected.length > 0) {
    ok(`Detected host${detected.length > 1 ? "s" : ""}: ${c.bold(detected.join(", "))} ${c.dim(`(${hints.join(", ")})`)}`);
  } else {
    info("No existing host wiring detected.");
  }
  ok(`Target: ${c.bold(target)}`);
  ok(`Local Git directory: ${gitRepo ? "yes" : c.yellow("no")}`);

  let host = args.flags.host;
  if (host === undefined) {
    const options = [...KNOWN_HOSTS, "all"];
    host = await select({
      question: "Which host should the loop wire up?",
      choices: options,
      default: detected[0],
      assumeYes,
    });
  }

  console.log("");
  info(`Installing loop for ${c.bold(host)}${dryRun ? c.yellow(" (dry run)") : ""}...`);
  const primary = runInstall({ host, target, dryRun });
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
  const target = resolve(args.flags.target ?? process.cwd());
  const dryRun = Boolean(args.flags["dry-run"]);
  header(`Add ${host}`, `Target: ${target}`);
  const result = runInstall({ host, target, dryRun });
  result.report.forEach(dryRun ? info : ok);
  return 0;
}

function inspectOrRemove(args, check) {
  const target = resolve(args.flags.target ?? process.cwd());
  header(check ? "Check" : "Remove", `Target: ${target}`);
  const result = runInstall({ target, check, uninstall: !check, dryRun: args.flags["dry-run"] });
  result.report.forEach(result.code === 0 ? ok : warn);
  return result.code;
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
  const cmd = args._[0] ?? "prompt";
  if (cmd === "prompt") {
    if (args._.length > 1 || Object.keys(args.flags).length) {
      throw new Error("The prompt takes no options. Use init for project setup.");
    }
    process.stdout.write(await readPrompt());
    return 0;
  }
  if (args.flags.target?.trim() === "") throw new Error("--target needs a project path.");
  const host = cmd === "add" ? args._[1] : args.flags.host;
  if (host !== undefined && ![...KNOWN_HOSTS, "git", "github", "all"].includes(host)) {
    throw new Error(`Unknown host "${host}". See cql --help.`);
  }
  if (args.flags.host !== undefined && cmd !== "init") throw new Error("--host belongs to init.");
  if (args._.length > (cmd === "add" ? 2 : 1)) throw new Error("Unexpected argument. See cql --help.");
  switch (cmd) {
    case "init":
      return commandInit(args);
    case "add":
      return commandAdd(args);
    case "check":
      return inspectOrRemove(args, true);
    case "remove":
      return inspectOrRemove(args, false);
    default:
      fail(`Unknown command: ${cmd}`);
      console.log(HELP);
      return 1;
  }
}
