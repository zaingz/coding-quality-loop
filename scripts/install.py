#!/usr/bin/env python3
"""Idempotent installer for Coding Quality Loop host integrations."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import re
import shlex
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path, PureWindowsPath
from typing import Any

ROOT = Path(__file__).resolve().parent.parent

MANIFEST_REL = ".quality-loop/install-manifest.json"

AGENTS_BEGIN = "<!-- BEGIN coding-quality-loop managed section -->"
AGENTS_END = "<!-- END coding-quality-loop managed section -->"
AGENTS_SECTION_KEY = "managed-section"

# Suppress human-readable dry-run/backup prints when --json is active so the
# emitted JSON on stdout stays machine-parseable. Off by default.
_QUIET = False

# Opt-in for the control plane (quality_loop_control.py, the control_plane.py
# hook shim and dashboard). Off by default since v6.
_WITH_CONTROL_PLANE = False

# Build one plan for preview and install. Check every destination before the
# first write so an unrelated backup cannot leave a half-installed project.
_FILES: dict[Path, Path | bytes] = {}
_MANIFEST_HOOK_GROUPS: list[dict[str, str]] = []
_OWNED: set[Path] = set()


def _say(msg: str) -> None:
    if not _QUIET:
        print(msg)


def _record_hook_group(rel_file: str, key: str) -> None:
    entry = {"file": rel_file, "key": key}
    if entry not in _MANIFEST_HOOK_GROUPS:
        _MANIFEST_HOOK_GROUPS.append(entry)


def apply_files(target: Path, backups: dict[str, str], dry_run: bool) -> set[str]:
    preexisting = set()
    writes = {}
    for path, source in _FILES.items():
        rel = path.relative_to(target).as_posix()
        if path.is_symlink() or not _resolves_inside_target(target, rel):
            raise ValueError(f"Unsafe installation path: {rel}")
        body = source.read_bytes() if isinstance(source, Path) else source
        if path.exists():
            if path.read_bytes() == body:
                if path not in _OWNED:
                    preexisting.add(rel)
                continue
            if path not in _OWNED:
                backup = Path(str(path) + ".bak")
                if backup.exists() or backup.is_symlink():
                    raise ValueError(f"Backup already exists: {backup}. Move it before installing.")
                backups[rel] = ".bak"
            elif source == GIT_HOOK:
                raise ValueError(f"Git hook changed since installation. Review {rel} before reinstalling.")
        if dry_run:
            _say(f"would copy {source} -> {path}" if isinstance(source, Path) else f"would write {path}")
        else:
            writes[path] = source

    for path, source in writes.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists() and path not in _OWNED:
            backup = Path(str(path) + ".bak")
            with path.open("rb") as original, backup.open("xb") as saved:
                shutil.copyfileobj(original, saved)
            shutil.copymode(path, backup)
            _say(f"backup: {backup}")
        if isinstance(source, Path):
            shutil.copy2(source, path)
            if source == GIT_HOOK:
                path.chmod(0o755)
        else:
            path.write_bytes(source)
    return preexisting


def load_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


_AGENT_MODEL_LINE = re.compile(r"^model:.*$", flags=re.MULTILINE)
_AGENT_THINKING_LINE = re.compile(r"^(?:effort|reasoningEffort):.*\n", flags=re.MULTILINE)


def plan_agent(src: Path, dest: Path) -> None:
    """Prepare a role-subagent file with any routing pins neutralized.

    The source repo's agent files may carry an operator's activated routing
    (``model:`` / ``effort:`` frontmatter written by ``setup-models``), but
    shipped templates stay host-neutral at rest — consumers wire models via
    their own ``model_routing`` + ``setup-models``. Only the leading
    frontmatter block is touched: ``model:`` resets to ``inherit`` and the
    thinking key is dropped.
    """
    body = src.read_text(encoding="utf-8")
    if body.startswith("---\n"):
        end = body.find("\n---", 4)
        if end != -1:
            head = _AGENT_MODEL_LINE.sub("model: inherit", body[: end + 4])
            head = _AGENT_THINKING_LINE.sub("", head)
            body = head + body[end + 4:]
    _FILES[dest] = body.encode("utf-8")


def install_runtime(target: Path, hosts: set[str]) -> list[str]:
    # One implementation for the standalone skill, packaged CLI and both hosts.
    for src in (ROOT / "skills" / "test-integrity-gate" / "scripts").glob("quality_loop_*.py"):
        _FILES[target / "scripts" / src.name] = src
    for src in (ROOT / "scripts").glob("quality_loop*.py"):
        if src.name == "quality_loop_control.py" and not _WITH_CONTROL_PLANE:
            continue
        _FILES[target / "scripts" / src.name] = src
    report = ["Runtime: copied the Python checks"]
    if hosts & {"claude-code", "codex"} or _WITH_CONTROL_PLANE:
        for src in (ROOT / "hosts/claude-code").glob("*.py"):
            if src.name != "control_plane.py" or _WITH_CONTROL_PLANE:
                _FILES[target / src.relative_to(ROOT)] = src
    if hosts & {"claude-code", "codex", "droid"}:
        # Keep one project copy for render-prompt, setup-models and the skill.
        for pattern in ("quality-loop.config.*.json", "prompts/*.md", "routing/*.json", "routing/README.md"):
            for src in sorted((ROOT / "assets").glob(pattern)):
                _FILES[target / src.relative_to(ROOT)] = src
        report.append("Project: model presets, prompt cards and configuration example in assets/")
    if _WITH_CONTROL_PLANE:
        # Control-plane dashboard: control-serve looks for it next to scripts/.
        for src in sorted((ROOT / "assets" / "control-plane").glob("*")):
            if src.is_file():
                _FILES[target / "assets" / "control-plane" / src.name] = src
        report.append(
            "Control plane: opted in — copied quality_loop_control.py, the control_plane.py "
            "hook shim, and the dashboard"
        )
    return report


def merge_hooks(existing: dict[str, Any], incoming: dict[str, Any]) -> dict[str, Any]:
    out = dict(existing)
    hooks = dict(out.get("hooks") or {})
    for event, groups in (incoming.get("hooks") or {}).items():
        current = list(hooks.get(event) or [])
        for group in groups:
            if group not in current:
                current.append(group)
        hooks[event] = current
    out["hooks"] = hooks
    return out


def _strip_control_plane_hooks(incoming: dict[str, Any], with_control: bool) -> dict[str, Any]:
    """Drop hook groups that invoke the control plane unless --with-control-plane
    opted in — wiring hooks to a script the install does not copy would make
    every session print a missing-file error."""
    if with_control:
        return incoming
    hooks: dict[str, Any] = {}
    for event, groups in (incoming.get("hooks") or {}).items():
        kept = [g for g in groups if "control_plane.py" not in json.dumps(g)]
        if kept:
            hooks[event] = kept
    out = dict(incoming)
    out["hooks"] = hooks
    return out


_HOOK_FILES = {
    "claude-code": (".claude/settings.json", "hosts/claude-code/settings.json"),
    "codex": (".codex/hooks.json", "hosts/codex/hooks.json"),
}


def _hook_config(host: str, with_control: bool) -> dict:
    config = _strip_control_plane_hooks(load_json(ROOT / _HOOK_FILES[host][1]), with_control)
    launcher = _launcher_interpreter()
    if launcher:
        _rewrite_python_launcher(config, launcher)
    return config


def _wire_hooks(host: str, target: Path) -> None:
    rel = _HOOK_FILES[host][0]
    incoming = _hook_config(host, _WITH_CONTROL_PLANE)
    dest = target / rel
    existing = load_json(dest)
    data = merge_hooks(existing, incoming)
    _FILES[dest] = dest.read_bytes() if data == existing else (json.dumps(data, indent=2) + "\n").encode("utf-8")
    for event in incoming["hooks"]:
        _record_hook_group(rel, event)


def install_claude(target: Path) -> list[str]:
    report = [
        "Claude Code: SKILL.md + references/ + assets/ copied to .claude/skills/coding-quality-loop/",
        "Claude Code: advisory project hooks merged into .claude/settings.json",
        "Claude Code: role subagents copied to .claude/agents/",
    ]
    install_skill_bundle(target / ".claude" / "skills" / "coding-quality-loop")
    _wire_hooks("claude-code", target)
    for src in (ROOT / ".claude" / "agents").glob("quality-loop-*.md"):
        plan_agent(src, target / ".claude" / "agents" / src.name)
    return report


def _instructions() -> tuple[str, str]:
    # Leave project-specific commands and notes outside the managed section.
    template = (ROOT / "assets/AGENTS.template.md").read_text(encoding="utf-8").rstrip("\n")
    return template, template[template.index("## How To Work Here"):template.index("## Project-Specific Notes")].strip()


def _agent_text(path: Path) -> tuple[str, str]:
    text = path.read_bytes().decode("utf-8") if path.exists() else ""
    return text.replace("\r\n", "\n"), "\r\n" if "\r\n" in text else "\n"


def install_agents_md(target: Path) -> str:
    """Manage one marked section, even when CQL creates AGENTS.md."""
    dest = target / "AGENTS.md"
    template, body = _instructions()
    existing, newline = _agent_text(dest)
    section = f"{AGENTS_BEGIN}\n{body}\n{AGENTS_END}"
    if AGENTS_BEGIN in existing or AGENTS_END in existing:
        head, _, rest = existing.partition(AGENTS_BEGIN)
        content, end, tail = rest.partition(AGENTS_END)
        if not end or content.strip() not in (template, body):
            raise ValueError("AGENTS.md has an edited managed section. Move your edits outside the markers first.")
        updated = head + section + tail
    elif body in existing:
        if dest not in _OWNED:
            _FILES[dest] = dest.read_bytes()
            return "Codex: AGENTS.md already contains the template"
        updated = existing.replace(template if template in existing else body, section, 1)
    else:
        updated = (existing.rstrip("\n") + "\n\n" if existing else "") + section + "\n"
    _record_hook_group("AGENTS.md", AGENTS_SECTION_KEY)
    _FILES[dest] = updated.replace("\n", newline).encode("utf-8")
    return "Codex: managed Quality Loop section in AGENTS.md"


def install_codex(target: Path) -> list[str]:
    report = ["Codex: advisory project hooks in .codex/hooks.json; user must trust via /hooks"]
    _wire_hooks("codex", target)
    if os.name != "posix":
        report.append(
            "Codex: WARNING — the Codex hooks resolve the repo root via a POSIX "
            "$(git rev-parse --show-toplevel) substitution; on this non-POSIX platform they may "
            "not fire. Run Codex from a POSIX shell (WSL/Git Bash) or wire the hooks by hand."
        )
    if not _is_git_repo(target):
        report.append(
            "Codex: WARNING — the target is not a git repository, so every wired hook's "
            "$(git rev-parse --show-toplevel) will fail at runtime. Run `git init` in the target "
            "before relying on the Codex hooks."
        )
    report.append(install_agents_md(target))
    return report


def install_droid(target: Path) -> list[str]:
    report = ["Droid: role droids copied to .factory/droids/ (model: inherit; run setup-models to wire models)"]
    src_dir = ROOT / "examples" / "droid" / ".factory" / "droids"
    for src in src_dir.glob("*.md"):
        _FILES[target / ".factory" / "droids" / src.name] = src
    return report


def install_skill_bundle(dest_skill_dir: Path) -> None:
    """Keep skill references and work templates together. Runtime assets live at the project root."""
    _FILES[dest_skill_dir / "SKILL.md"] = ROOT / "SKILL.md"
    for pattern in ("references/*.md", "assets/*.md", "assets/*.schema.json"):
        for src in sorted(ROOT.glob(pattern)):
            if src.name not in {"AGENTS.template.md", "quality-loop.config.schema.json"}:
                _FILES[dest_skill_dir / src.relative_to(ROOT)] = src


def _launcher_interpreter() -> str | None:
    """Interpreter to write into hook JSON, or None to keep the portable
    ``python3`` literal. Only substitute when ``python3`` is genuinely absent
    from PATH (the Windows/minimal-image case): hook settings are often
    committed and shared, and a machine-specific absolute path in a shared
    file silently disables the gates on every other machine."""
    if shutil.which("python3"):
        return None
    return sys.executable


def _rewrite_python_launcher(obj: Any, interpreter: str) -> None:
    """In-place: replace the literal ``python3`` launcher in hook commands with
    the resolved interpreter so hosts where ``python3`` is absent from PATH
    (Windows, minimal images) still fire the gates. Two hook shapes are handled:

      - Claude Code: ``{"command": "python3", "args": [...]}`` — the command is
        exec'd directly, so the interpreter path is dropped in verbatim.
      - Codex: ``{"command": "python3 \"$(git rev-parse ...)/x.py\" ..."}`` — the
        whole invocation is a single shell string; only the leading ``python3``
        token is swapped (quoted), leaving the POSIX ``$(...)`` substitution the
        Codex format inherently requires intact.
    """
    if isinstance(obj, dict):
        for key, value in obj.items():
            if key == "command" and isinstance(value, str):
                if value == "python3":
                    obj[key] = interpreter
                elif value.startswith("python3 "):
                    obj[key] = shlex.quote(interpreter) + value[len("python3"):]
            else:
                _rewrite_python_launcher(value, interpreter)
    elif isinstance(obj, list):
        for item in obj:
            _rewrite_python_launcher(item, interpreter)


def _is_git_repo(target: Path) -> bool:
    """True when ``target`` is inside a git work tree. Used to warn before wiring
    Codex hooks, whose $(git rev-parse --show-toplevel) dies at runtime outside
    a repo."""
    try:
        proc = subprocess.run(
            ["git", "-C", str(target), "rev-parse", "--is-inside-work-tree"],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            check=False,
        )
    except OSError:
        return False
    return proc.returncode == 0 and proc.stdout.strip() == "true"


GIT_HOOK = ROOT / "hosts/git/pre-commit"


def _local_git_hooks(target: Path) -> bool:
    """Never write outside the selected project, even in a nested worktree."""
    hooks = target / ".git/hooks"
    if not (target / ".git").is_dir() or not _resolves_inside_target(target, ".git/hooks/pre-commit"):
        return False
    proc = subprocess.run(
        ["git", "rev-parse", "--git-path", "hooks"], cwd=target, text=True, capture_output=True,
    )
    return proc.returncode == 0 and (target / proc.stdout.strip()).resolve() == hooks.resolve()


def install_git(target: Path) -> list[str]:
    _FILES[target / ".git/hooks/pre-commit"] = GIT_HOOK
    return ["Git: pre-commit runs the staged audit. git commit --no-verify bypasses it."]


def install_github(target: Path) -> list[str]:
    report = ["GitHub: composite action available; example workflow copied under .github/workflows"]
    _FILES[target / ".github/workflows/quality-loop.yml"] = ROOT / "hosts/github/quality-loop-example.yml"
    return report


def write_manifest(target: Path, hosts_installed: list[str], previous: dict, preexisting: set[str]) -> None:
    """Keep earlier hosts and the original backups across repeat installs."""
    path = target / MANIFEST_REL
    hosts = set(hosts_installed)
    files = {p.relative_to(target).as_posix() for p in _FILES}
    groups = list(_MANIFEST_HOOK_GROUPS)
    preexisting.update(set(previous.get("preexisting", [])) - files)
    hosts.update(h for h in str(previous.get("host") or "").split(",") if h)
    files.update(previous.get("files", []))
    for group in previous.get("hook_groups", []):
        if group not in groups:
            groups.append(group)
    manifest = {
        "version": 2,
        "backups": previous["backups"],
        "host": ",".join(sorted(hosts)),
        "files": sorted(files),
        "preexisting": sorted(preexisting),
        "hook_groups": groups,
        "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# Uninstall
# ---------------------------------------------------------------------------

def _rel_inside_target(rel: str) -> bool:
    return (isinstance(rel, str) and bool(rel.strip()) and "\x00" not in rel
            and not PureWindowsPath(rel).anchor and ".." not in PureWindowsPath(rel).parts)


def _resolves_inside_target(target: Path, rel: str) -> bool:
    """True only when target/rel, after resolving symlinks in EVERY component,
    still lands inside the target root. A lexically-safe manifest entry like
    'linkdir/file.txt' escapes when 'linkdir' is a symlink to '../victim';
    uninstall must never unlink/move/write through such a path."""
    try:
        return (target / rel).resolve().is_relative_to(target.resolve())
    except OSError:
        return False


def _quality_loop_hook_markers() -> set[str]:
    """The stable identity of our hook groups: the ``hosts/<host>/<shim>.py``
    script paths the shipped host configs reference. Uninstall matches groups
    by these markers rather than by dict equality, so a group written with an
    interpreter that has since moved (python upgrade, different machine) is
    still recognised as ours and removed instead of orphaned."""
    markers: set[str] = set()
    for rel in (("hosts", "claude-code", "settings.json"), ("hosts", "codex", "hooks.json")):
        try:
            raw = json.dumps(load_json(ROOT.joinpath(*rel)))
        except (json.JSONDecodeError, OSError):
            continue
        markers.update(re.findall(r"hosts/[\w.-]+/[\w.-]+\.py", raw))
    # control_plane.py groups are stripped at install time for non-control
    # installs, but a --with-control-plane install writes them — always ours.
    markers.add("hosts/claude-code/control_plane.py")
    return markers


def _is_quality_loop_group(group: dict[str, Any], markers: set[str]) -> bool:
    """A hook group is ours iff it invokes one of our shipped shim scripts,
    whatever interpreter token or absolute path prefix it was written with."""
    text = json.dumps(group)
    return any(marker in text for marker in markers)


def _remove_agents_section(path: Path, rel: str, backup: Path | None, dry_run: bool) -> list[str]:
    """Remove just the managed section. Preserve edits made since installation."""
    body, newline = _agent_text(path)
    if AGENTS_BEGIN not in body or AGENTS_END not in body:
        return [f"left {rel} alone (no managed Quality Loop section found)"]
    head, _, rest = body.partition(AGENTS_BEGIN)
    content, _, tail = rest.partition(AGENTS_END)
    if content.strip() not in _instructions():
        return [f"Keep {rel} and any original backup. Move your edits outside the managed section before reinstalling."]
    if dry_run:
        return [f"would remove the managed Quality Loop section from {rel}"]
    updated = head.rstrip("\n") + ("\n" if head else "") + tail.lstrip("\n")
    if backup and backup.read_text(encoding="utf-8").rstrip("\n") == updated.rstrip("\n"):
        shutil.move(str(backup), str(path))
        return [f"restored {rel} from {backup.name}"]
    if not updated and not backup:
        path.unlink()
        return [f"removed {rel} (only the managed section remained)"]
    path.write_bytes(updated.replace("\n", newline).encode("utf-8"))
    return [f"removed the managed Quality Loop section from {rel}"]


def _prune_empty_dirs(target: Path, path: Path) -> None:
    parent = path.parent
    while parent != target and target in parent.parents:
        try:
            parent.rmdir()
        except OSError:
            return
        parent = parent.parent


def uninstall(target: Path, dry_run: bool, manifest: dict) -> tuple[int, list[str]]:
    """Remove installed files and groups, preserving changes to shared files."""
    manifest_path = target / MANIFEST_REL
    report: list[str] = []
    preexisting = set(manifest.get("preexisting", []))
    listed = sorted(set(manifest["files"]) - preexisting)
    files = [f for f in listed if _resolves_inside_target(target, f)]
    lexical_groups = manifest["hook_groups"]
    groups = [g for g in lexical_groups if _resolves_inside_target(target, g["file"])]
    for rel in sorted(set(
        [f for f in listed if f not in files]
        + [g["file"] for g in lexical_groups if g not in groups]
    )):
        report.append(
            f"skipped {rel} (resolves outside the install target through a symlink; not touched)"
        )
    backups = {rel: target / (rel + suffix) for rel, suffix in manifest["backups"].items()}
    for rel, backup in backups.items():
        if not backup.is_file() or backup.is_symlink() or not _resolves_inside_target(target, rel):
            return 1, [f"Cannot restore {rel}. Check the saved backup at {backup}."]
    handled: set[str] = set()
    removed_paths: list[Path] = []
    hook_markers = _quality_loop_hook_markers()

    # Restore the original formatting only when no user changes would be lost.
    by_file: dict[str, list[str]] = {}
    for g in groups:
        if g["file"] not in preexisting:
            by_file.setdefault(g["file"], []).append(g["key"])
    for rel, keys in sorted(by_file.items()):
        path = target / rel
        handled.add(rel)
        if not path.is_file():
            continue
        if AGENTS_SECTION_KEY in keys:
            report.extend(_remove_agents_section(path, rel, backups.get(rel), dry_run))
            continue
        backup = backups.get(rel)
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            report.append(
                f"{rel} is not valid JSON; left untouched — remove the Quality Loop "
                f"hook groups ({', '.join(keys)}) by hand."
            )
            continue
        hooks = data.get("hooks") if isinstance(data.get("hooks"), dict) else {}
        changed = False
        for key in keys:
            current = hooks.get(key)
            if not isinstance(current, list):
                continue
            remaining = [
                g for g in current
                if not (isinstance(g, dict) and _is_quality_loop_group(g, hook_markers))
            ]
            if remaining != current:
                changed = True
                if remaining:
                    hooks[key] = remaining
                else:
                    del hooks[key]
        if not hooks:
            data.pop("hooks", None)
        if backup and load_json(backup) == data:
            if not dry_run:
                shutil.move(str(backup), str(path))
            report.append(f"{'would restore' if dry_run else 'restored'} {rel} from {backup.name}")
        elif not data and rel in files and not backup:
            if dry_run:
                report.append(f"would remove {rel} (only Quality Loop hooks remained)")
            else:
                path.unlink()
                removed_paths.append(path)
                report.append(f"removed {rel} (only Quality Loop hooks remained)")
        elif changed:
            if dry_run:
                report.append(f"would remove Quality Loop hook groups ({', '.join(keys)}) from {rel}")
            else:
                path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
                report.append(f"removed Quality Loop hook groups ({', '.join(keys)}) from {rel}")

    # 2) Remove manifest-listed files, restoring backups where present.
    for rel in files:
        if rel in handled:
            continue
        path = target / rel
        if not path.is_file():
            continue
        # 6.x copied the whole unmarked template when it created AGENTS.md.
        if rel == "AGENTS.md" and _agent_text(path)[0].rstrip("\n") != _instructions()[0]:
            report.append(f"left {rel} alone (edited project instructions)")
            continue
        if rel == ".git/hooks/pre-commit" and path.read_bytes().replace(b"\r\n", b"\n") != GIT_HOOK.read_bytes():
            report.append(f"left {rel} alone (hook changed since installation)")
            continue
        backup = backups.get(rel)
        if dry_run:
            report.append(f"would {'restore' if backup else 'remove'} {rel}")
            continue
        if backup is not None:
            shutil.move(str(backup), str(path))
            report.append(f"restored {rel} from {backup.name}")
            if rel == ".git/hooks/pre-commit" and os.name == "posix" and not os.access(path, os.X_OK):
                report.append("The restored pre-commit hook is not executable. Review it before enabling it.")
        else:
            path.unlink()
            removed_paths.append(path)
            report.append(f"removed {rel}")

    # A backup can differ from the user's current contents. Leave both intact.
    if not dry_run:
        for backup in backups.values():
            if backup.exists():
                report.append(f"Kept original backup at {backup}. Review and move it before reinstalling.")

    # 3) Drop the manifest itself and prune now-empty directories.
    if dry_run:
        report.append(f"would remove {MANIFEST_REL}")
    elif not _resolves_inside_target(target, MANIFEST_REL):
        report.append(
            f"skipped {MANIFEST_REL} (resolves outside the install target through a symlink; not touched)"
        )
        for path in removed_paths:
            _prune_empty_dirs(target, path)
    else:
        manifest_path.unlink()
        removed_paths.append(manifest_path)
        for path in removed_paths:
            _prune_empty_dirs(target, path)
        report.append(f"removed {MANIFEST_REL}")
    return 0, report


INSTALLERS = {
    "claude-code": install_claude,
    "codex": install_codex,
    "droid": install_droid,
    "git": install_git,
    "github": install_github,
}


def read_manifest(target: Path, uninstall: bool) -> dict:
    path = target / MANIFEST_REL
    if not _resolves_inside_target(target, MANIFEST_REL):
        raise ValueError("unsafe path")
    if not path.exists():
        return {}
    data = load_json(path)
    if not isinstance(data, dict):
        raise ValueError("expected an object")
    problems = []
    if data.get("version") not in (1, 2):
        problems.append("unsupported manifest version")
    hosts = data.get("host")
    if not isinstance(hosts, str) or not hosts:
        problems.append("manifest records no host")
    elif not set(hosts.split(",")) <= INSTALLERS.keys() | ({"cursor", "pi"} if uninstall and data.get("version") == 1 else set()):
        problems.append("manifest records an unsupported host")
    files = data.get("files")
    if not isinstance(files, list) or not files:
        problems.append("manifest lists no installed files")
    elif not all(map(_rel_inside_target, files)):
        problems.append("unsafe path in manifest")
    groups = data.get("hook_groups")
    if not isinstance(groups, list) or any(
        not isinstance(g, dict) or not _rel_inside_target(g.get("file")) or not isinstance(g.get("key"), str)
        for g in groups
    ):
        problems.append("invalid hook groups")
    elif isinstance(files, list):
        for rel, _ in _HOOK_FILES.values():
            if rel in files and not any(g["file"] == rel for g in groups):
                problems.append(f"missing hook inventory for {rel}")
    existing = data.get("preexisting", [])
    if not isinstance(existing, list) or not all(map(_rel_inside_target, existing)):
        problems.append("invalid preexisting files")
    if problems:
        raise ValueError(", ".join(problems))
    owned = (set(files) | {g["file"] for g in groups}) - set(existing)
    if data["version"] == 1:
        # Only the v6 Git installer used a different suffix. Never guess a
        # backup from disk for new manifests, even after a repeat install.
        data["backups"] = {}
        for rel in owned:
            suffix = ".pre-quality-loop-backup" if rel == ".git/hooks/pre-commit" else ".bak"
            if (target / (rel + suffix)).is_file():
                data["backups"][rel] = suffix
    backups = data.get("backups")
    if not isinstance(backups, dict) or any(
        rel not in owned or not (suffix == ".bak" or
            (rel == ".git/hooks/pre-commit" and suffix == ".pre-quality-loop-backup"))
        for rel, suffix in backups.items()
    ):
        raise ValueError("invalid backup inventory")
    return data


def check_install(target: Path, manifest: dict) -> list[str]:
    """Check files and the same event groups that installation writes."""
    errors = []
    for rel in manifest["files"]:
        if not _resolves_inside_target(target, rel) or not (target / rel).is_file():
            errors.append(f"missing or outside project: {rel}")
    groups = {(g["file"], g["key"]) for g in manifest["hook_groups"]}
    hosts = manifest["host"].split(",")
    for host in _HOOK_FILES.keys() & set(hosts):
        rel = _HOOK_FILES[host][0]
        actual = load_json(target / rel)
        events = actual.get("hooks") if isinstance(actual, dict) else None
        for key, expected in _hook_config(host, (rel, "SessionEnd") in groups)["hooks"].items():
            wired = events.get(key) if isinstance(events, dict) else None
            if ((rel, key) not in groups or not isinstance(wired, list)
                    or any(group not in wired for group in expected)):
                errors.append(f"{rel} no longer wires {key}")
    if ("AGENTS.md", AGENTS_SECTION_KEY) in groups:
        body = (target / "AGENTS.md").read_text(encoding="utf-8")
        if AGENTS_BEGIN not in body or AGENTS_END not in body:
            errors.append("AGENTS.md is missing the managed section")
    if "git" in hosts:
        hook = target / ".git/hooks/pre-commit"
        if (not _local_git_hooks(target) or not hook.is_file() or hook.read_bytes() != GIT_HOOK.read_bytes()
                or (os.name == "posix" and not os.access(hook, os.X_OK))):
            errors.append("Git pre-commit no longer runs the staged audit")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description="Install Coding Quality Loop host wiring")
    parser.add_argument("--target", default=".", help="Project root to install into")
    parser.add_argument(
        "--host",
        choices=["all", *INSTALLERS],
        action="append", help="Repeat to install multiple hosts together (default all runtime hosts)",
    )
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--json", action="store_true", help="emit the wiring report as JSON on stdout")
    parser.add_argument(
        "--with-control-plane",
        action="store_true",
        help="also install the optional control plane (quality_loop_control.py, hook shim and dashboard)",
    )
    operation = parser.add_mutually_exclusive_group()
    operation.add_argument("--check", action="store_true", help="check installed files and hook wiring")
    operation.add_argument(
        "--uninstall",
        action="store_true",
        help="remove the files recorded in .quality-loop/install-manifest.json and reverse merged hook groups",
    )
    args = parser.parse_args()

    global _QUIET, _WITH_CONTROL_PLANE
    _QUIET = args.json
    _WITH_CONTROL_PLANE = args.with_control_plane
    requested = args.host or ["all"]

    target = Path(args.target).resolve()
    try:
        manifest = read_manifest(target, args.uninstall)
    except (OSError, ValueError) as exc:
        message = f"Invalid {MANIFEST_REL}: {exc}. Restore it before running cql init."
        if args.json:
            print(json.dumps({"report": [message]}))
        else:
            print(message)
        return 1

    if args.uninstall or args.check:
        if not manifest:
            code, report = 1, [f"No install manifest at {MANIFEST_REL}. Run cql init first."]
        elif args.check:
            try:
                errors = check_install(target, manifest)
            except (OSError, ValueError) as exc:
                errors = [f"Cannot check installed files: {exc}"]
            code, report = int(bool(errors)), errors or [f"Install looks healthy. {len(manifest['files'])} files verified."]
        else:
            code, report = uninstall(target, args.dry_run, manifest)
        if args.json:
            print(json.dumps({"action": "check" if args.check else "uninstall",
                              "target": str(target), "dry_run": args.dry_run, "report": report}))
        else:
            print("\n".join(report))
        return code

    # An existing AGENTS.md may record only the managed section, not the whole file.
    _OWNED.update(target / rel for rel in manifest.get("files", []))
    _OWNED.update(target / group["file"] for group in manifest.get("hook_groups", []))
    _OWNED.difference_update(target / rel for rel in manifest.get("preexisting", []))
    selected = INSTALLERS if "all" in requested else {host: INSTALLERS[host] for host in requested}
    report: list[str] = []
    try:
        if "git" in selected and (not args.dry_run or (target / ".git").exists()) and not _local_git_hooks(target):
            raise ValueError("Git requires a repository root with local .git/hooks. Check core.hooksPath "
                             "or use cql add <host> to install an agent without Git.")
        if {"claude-code", "codex", "droid", "git"} & selected.keys():
            report.extend(install_runtime(target, set(selected)))
        for installer in selected.values():
            report.extend(installer(target))
        preexisting = apply_files(target, manifest.setdefault("backups", {}), args.dry_run)
        if not args.dry_run:
            write_manifest(target, sorted(selected), manifest, preexisting)
    except (OSError, ValueError) as exc:
        print(json.dumps({"report": [str(exc)]}) if args.json else str(exc))
        return 1
    if args.dry_run:
        footer = ["No files changed. Run without --dry-run to install."]
    else:
        footer = ["Review the installed files and commit them separately from your task."]
        if (target / "agent-record.json").is_file() and not (target / ".quality-loop/agent-record.json").exists():
            footer.append("Move agent-record.json to .quality-loop/agent-record.json.")
        if (target / ".quality-loop" / "config.json").is_file():
            footer.append("Move .quality-loop/config.json settings to the project root quality-loop.config.json.")
        if {"claude-code", "codex", "droid"} & selected.keys():
            footer.append("Ask your agent to use Coding Quality Loop on one small change.")
            footer.append("For cross-family review, follow assets/routing/README.md and check the actual models.")
        if "github" in selected:
            footer.append("Review the base and action pin in .github/workflows/quality-loop.yml.")
    if args.dry_run:
        report = [f"Preview — {line}" for line in report]
    if args.json:
        payload = {
            "host": ",".join(requested),
            "target": str(target),
            "dry_run": args.dry_run,
            "hosts_installed": sorted(selected.keys()),
            "report": report,
            "manifest": None if args.dry_run else MANIFEST_REL,
            "footer": footer,
        }
        print(json.dumps(payload, indent=2))
    else:
        print("Quality Loop wiring report:")
        for line in report:
            print(f"- {line}")
        for line in footer:
            print(f"- {line}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
