#!/usr/bin/env python3
"""Run the Workspace policy lint CI job locally, exactly as CI runs it.

The job's ``run:`` steps are read from
``.github/workflows/workspace-policy-lint.yml`` itself, so this gate cannot
drift from CI. They run in order, stopping at the first failure, in a fresh
clone of the commit under test, as on the runner:

- the root alone, with no child repository beside it;
- tracked bytes and file modes only, without working-tree edits or ignored
  files;
- a throwaway ``HOME`` and a minimal environment;
- the Python version the workflow pins, in a cached virtual environment that
  the workflow's own hash-locked install step fills.

A workflow step this gate cannot reproduce faithfully (an unknown action, a
job- or step-level ``env:``, ``working-directory:`` or ``shell:``) fails
closed instead of being skipped.

    python3 scripts/workspace_policy_gate.py              # HEAD
    python3 scripts/workspace_policy_gate.py --commit REV

``.githooks/pre-push`` runs it for every commit a ``git push`` sends.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

WORKFLOW = ".github/workflows/workspace-policy-lint.yml"
LOCK = ".github/workflows/root-tooling.requirements.lock"
# Setup actions the gate reproduces itself: the clone stands in for checkout,
# and the cached virtual environment for setup-python.
REPRODUCED_ACTIONS = ("actions/checkout@", "actions/setup-python@")
UNSUPPORTED_KEYS = ("env:", "working-directory:", "shell:", "container:", "services:", "if:")


class GateError(Exception):
    """The gate could not reproduce the CI job faithfully."""


@dataclass(frozen=True)
class Step:
    name: str
    run: str


def _git(*args: str, cwd: Path | None = None) -> str:
    return subprocess.run(
        ["git", *args], cwd=cwd, check=True, capture_output=True, text=True
    ).stdout.strip()


def parse_workflow(text: str) -> tuple[str, list[Step]]:
    """Return the pinned Python version and the job's ``run:`` steps in order."""
    lines = text.splitlines()
    for line in lines:
        stripped = line.strip()
        if any(stripped.startswith(key) for key in UNSUPPORTED_KEYS):
            raise GateError(f"workflow uses {stripped.split(':')[0]!r}, which the gate cannot reproduce")
    jobs = [index for index, line in enumerate(lines) if re.match(r"^  [A-Za-z0-9_-]+:\s*$", line)]
    if "jobs:" not in lines or len([i for i in jobs if i > lines.index("jobs:")]) != 1:
        raise GateError("expected exactly one job in the workflow")
    python_version = None
    steps: list[Step] = []
    name = ""
    index = 0
    while index < len(lines):
        line = lines[index]
        stripped = line.strip()
        if stripped.startswith("- "):
            name = ""
            stripped = stripped[2:]
        if stripped.startswith("uses:"):
            action = stripped.split(":", 1)[1].strip()
            if not action.startswith(REPRODUCED_ACTIONS):
                raise GateError(f"workflow step uses {action}, which the gate cannot reproduce")
        elif stripped.startswith("python-version:"):
            python_version = stripped.split(":", 1)[1].strip().strip("'\"")
        elif stripped.startswith("name:") and line.startswith("      "):
            name = stripped.split(":", 1)[1].strip()
        elif stripped.startswith("run:"):
            value = stripped.split(":", 1)[1].strip()
            if value in ("|", "|-"):
                indent = len(line) - len(line.lstrip())
                body: list[str] = []
                index += 1
                while index < len(lines) and (
                    not lines[index].strip() or len(lines[index]) - len(lines[index].lstrip()) > indent
                ):
                    body.append(lines[index])
                    index += 1
                width = min(len(item) - len(item.lstrip()) for item in body if item.strip())
                value = "\n".join(item[width:] for item in body).strip("\n") + "\n"
                steps.append(Step(name or value.splitlines()[0], value))
                continue
            steps.append(Step(name or value, value))
        index += 1
    if not python_version or not re.fullmatch(r"3\.\d+", python_version):
        raise GateError("workflow pins no python-version the gate can match")
    if not steps:
        raise GateError("workflow has no run steps")
    return python_version, steps


def _virtual_environment(source_root: Path, python_version: str) -> Path:
    interpreter = shutil.which(f"python{python_version}")
    if interpreter is None:
        raise GateError(f"python{python_version} is not installed; CI runs Python {python_version}")
    lock_sha256 = hashlib.sha256((source_root / LOCK).read_bytes()).hexdigest()[:16]
    cache = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
    venv = cache / "m8-workspace-policy-gate" / f"py{python_version}-{lock_sha256}"
    if not (venv / "bin" / "python").is_file():
        venv.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run([interpreter, "-m", "venv", "--clear", str(venv)], check=True)
    return venv


def run_gate(repository: Path, commit: str) -> int:
    sha = _git("rev-parse", "--verify", f"{commit}^{{commit}}", cwd=repository)
    with tempfile.TemporaryDirectory(prefix="m8-policy-gate-") as temporary:
        # The runner checks the root out alone into .../fa-workspace/fa-workspace.
        clone = Path(temporary) / "runner" / "fa-workspace"
        home = Path(temporary) / "home"
        home.mkdir()
        _git("clone", "--quiet", "--no-checkout", str(repository), str(clone))
        _git("-c", "advice.detachedHead=false", "checkout", "--quiet", "--detach", sha, cwd=clone)
        python_version, steps = parse_workflow((clone / WORKFLOW).read_text(encoding="utf-8"))
        venv = _virtual_environment(clone, python_version)
        environment = {
            "PATH": f"{venv / 'bin'}{os.pathsep}{os.environ.get('PATH', '/usr/bin:/bin')}",
            "HOME": str(home),
            "LANG": "C.UTF-8",
            "CI": "true",
            "VIRTUAL_ENV": str(venv),
        }
        print(f"workspace policy gate: {sha[:12]} in a clean clone, Python {python_version}", flush=True)
        for number, step in enumerate(steps, 1):
            print(f"[{number}/{len(steps)}] {step.name}", flush=True)
            result = subprocess.run(
                ["bash", "-e", "-c", step.run], cwd=clone, env=environment,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, check=False,
            )
            if result.returncode != 0:
                print(result.stdout, end="", flush=True)
                print(f"workspace policy gate: FAILED at step {number}: {step.name}", file=sys.stderr)
                return 1
    print("workspace policy gate: passed, as the Workspace policy lint job will", flush=True)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--commit", default="HEAD", help="commit to check (default: HEAD)")
    parser.add_argument(
        "--repository", type=Path, default=Path(__file__).resolve().parents[1],
        help="fa-workspace clone to read the commit from",
    )
    arguments = parser.parse_args(argv)
    try:
        return run_gate(arguments.repository.resolve(), arguments.commit)
    except (GateError, subprocess.CalledProcessError) as error:
        detail = getattr(error, "stderr", None) or ""
        print(f"workspace policy gate: cannot run: {error} {detail}".strip(), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
