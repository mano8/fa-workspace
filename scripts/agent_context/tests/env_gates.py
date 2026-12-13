"""Reviewed child-checkout gate for the root agent-context suite.

fa-workspace is not a monorepo: CI checks out the root alone, so no child
repository sits beside it. A few tests recompute frozen evidence from the live
bytes of a child checkout (``fa-auth-m8/CLAUDE.md`` and the like). Only those
tests may skip, and only while the whole child checkout is absent; a present
child that lacks a file still fails.

Every gated test class is named in ``REVIEWED_CHILD_CHECKOUT_CLASSES``. A gate
in any other class fails the test, and ``test_env_gates`` keeps the list equal
to the gates the suite actually contains, so the skipped set cannot grow
silently.

Set ``M8_REQUIRE_CHILD_CHECKOUTS=1`` to turn every such skip into a failure,
for a full run with every child checked out.
"""

from __future__ import annotations

import json
import os
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
STRICT_ENVIRONMENT_VARIABLE = "M8_REQUIRE_CHILD_CHECKOUTS"

REVIEWED_CHILD_CHECKOUT_CLASSES = frozenset({
    "test_w12_claude_adapter.W12ClaudeFrozenClassificationTests",
    "test_w12_claude_mode_fixtures.W12ClaudeLiveTreeResolverParityTests",
    "test_w12_claude_native_evidence.W12ClaudeNativeEvidenceFreezeTests",
})


def registered_children() -> frozenset[str]:
    registry = json.loads((ROOT / ".workspace/repo-types.json").read_text(encoding="utf-8"))
    return frozenset(repository["path"] for repository in registry["repositories"])


def child_of(relative_path: str) -> str | None:
    """The registered child a workspace-relative path lives in, if any."""
    first = Path(relative_path).parts[0] if Path(relative_path).parts else ""
    return first if first in registered_children() else None


def class_key(test: unittest.TestCase) -> str:
    cls = type(test)
    return f"{cls.__module__.removeprefix('agent_context.tests.')}.{cls.__qualname__}"


def require_child_checkouts(test: unittest.TestCase, *children: str) -> None:
    """Skip ``test`` (or its current subtest) unless every named child is checked out."""
    key = class_key(test)
    if key not in REVIEWED_CHILD_CHECKOUT_CLASSES:
        raise AssertionError(f"unreviewed child-checkout gate in {key}")
    registered = registered_children()
    unknown = sorted(child for child in children if child not in registered)
    if unknown:
        raise AssertionError(f"not a registered child repository: {', '.join(unknown)}")
    missing = sorted(child for child in set(children) if not (ROOT / child).is_dir())
    if not missing:
        return
    message = f"child checkout absent: {', '.join(missing)}"
    if os.environ.get(STRICT_ENVIRONMENT_VARIABLE) == "1":
        test.fail(f"{message} ({STRICT_ENVIRONMENT_VARIABLE}=1)")
    test.skipTest(message)
