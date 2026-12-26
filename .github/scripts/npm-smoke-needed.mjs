// Compare the actual checkout (including the PR merge) with its base. A
// rename out of the package must still show up as a deletion on the old path.
import { spawnSync } from "node:child_process";
import { inputs } from "../../packages/npm/scripts/inputs.mjs";

const base = process.env.BASE;
function unchanged(paths) {
  if (!/^[0-9a-f]{40}$/.test(base)) return false;
  const result = spawnSync("git", [
    "diff", "--quiet", "--no-renames", "--ignore-submodules=none",
    base, "HEAD", "--", ...paths,
  ], { stdio: "inherit" });
  return result.status === 0; // A missing base or a diff error runs all checks.
}

const unrelated = [
  "README.md", "CONTRIBUTING.md", "CHANGELOG.md", "ROADMAP.md", "SECURITY.md",
  "docs/", "media/", ".devcontainer/", "examples/README.md",
  "skills/test-integrity-gate/README.md",
  ".github/actions/test-integrity/", ".github/workflows/test-integrity-action.yml",
];
// New or unknown inputs run by default. A future vendored doc also wins over
// the exclusions, using the same Git pathspecs as the actual package build.
const skip = unchanged([".", ...unrelated.map(path => ":(exclude,top)" + path)])
  && unchanged(inputs);
console.log(`needed=${!skip}`);
