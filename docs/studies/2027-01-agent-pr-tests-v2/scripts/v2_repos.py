"""Use the same repositories when running and aggregating the v2 sample."""
import json
from pathlib import Path


# The frozen run list has these PRs under both names (same PR number and head).
RENAMED = {
    "567-labs/instructor": "instructor-ai/instructor",
    "jazzband/pip-tools": "pypa/pip-tools",
}


def selected_repos(study):
    with (Path(study) / "scripts" / "run_v2.json").open() as f:
        repos = json.load(f)
    return {repo: prs for repo, prs in repos.items() if repo not in RENAMED}
