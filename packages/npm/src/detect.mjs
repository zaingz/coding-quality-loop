import { existsSync, lstatSync } from "node:fs";
import { join } from "node:path";

const signals = {
  "claude-code": [".claude", "CLAUDE.md"],
  codex: [".codex", "AGENTS.md"],
  droid: [".factory"],
};

export const KNOWN_HOSTS = Object.keys(signals);

export function detectHosts(target) {
  const hints = [];
  const hosts = KNOWN_HOSTS.filter(host => {
    const hint = signals[host].find(path => existsSync(join(target, path)));
    if (hint) hints.push(hint);
    return Boolean(hint);
  });
  // Linked worktrees have a .git file and share the parent repo's hooks.
  const gitRepo = lstatSync(join(target, ".git"), { throwIfNoEntry: false })?.isDirectory() === true;
  return { hosts, hints, gitRepo };
}
