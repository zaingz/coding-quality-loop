"""Run one GitHub Actions batch. Each harness still owns its checks and exit code."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import sys
import unittest

import run_compare_evals


# Two independent harnesses and part of the long comparison suite per runner.
BATCHES = {
    "behavior": ("run_evals.py", "run_memory_evals.py"),
    "reality": ("run_reality_evals.py", "run_routing_evals.py"),
    "hooks": ("run_hook_evals.py", "run_control_evals.py"),
    "delivery": ("run_delivery_evals.py", "run_study_evals.py"),
}


def commands(batch, index, total):
    if total != len(BATCHES) or not 0 <= index < total or tuple(BATCHES)[index] != batch:
        raise SystemExit("The evals matrix must match BATCHES in order")
    scripts = [script for pair in BATCHES.values() for script in pair] + ["run_compare_evals.py"]
    discovered = sorted(p.name for p in Path(__file__).parent.glob("run*evals.py"))
    if sorted(scripts) != discovered:
        raise SystemExit("Assign each eval harness exactly once in evals/ci.py")

    suite = unittest.defaultTestLoader.loadTestsFromModule(run_compare_evals)
    # Pass Class.method names to the original script's unittest.main().
    names = [case.id().removeprefix("run_compare_evals.") for group in suite for case in group]
    part = names[index::total]
    if not part:
        raise SystemExit("Empty comparison shard")
    return [[script] for script in BATCHES[batch]] + [["run_compare_evals.py", *part]]


def run(args):
    return subprocess.run([sys.executable, f"evals/{args[0]}", *args[1:]],
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)


if __name__ == "__main__":
    batch, index, total = sys.argv[1:]
    jobs = commands(batch, int(index), int(total))
    failed = False
    with ThreadPoolExecutor(max_workers=len(jobs)) as pool:
        for args, result in zip(jobs, pool.map(run, jobs), strict=True):
            print(f"::group::{args[0]}\n{result.stdout}\n::endgroup::", flush=True)
            if result.returncode:
                print(f"::error::{args[0]} exited with {result.returncode}")
                failed = True
    raise SystemExit(failed)
