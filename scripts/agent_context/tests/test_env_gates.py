"""The child-checkout gate is reviewed: its class list equals the gates in use."""

from __future__ import annotations

import ast
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from agent_context.tests import env_gates

TESTS = Path(__file__).resolve().parent


def _gated_classes() -> set[str]:
    """Every test class whose body calls ``require_child_checkouts``."""
    gated: set[str] = set()
    for path in sorted(TESTS.glob("test*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in tree.body:
            if not isinstance(node, ast.ClassDef):
                continue
            for call in ast.walk(node):
                if (
                    isinstance(call, ast.Call)
                    and isinstance(call.func, ast.Name)
                    and call.func.id == "require_child_checkouts"
                ):
                    gated.add(f"{path.stem}.{node.name}")
    return gated


class EnvGateReviewTests(unittest.TestCase):
    def test_the_reviewed_list_equals_the_gates_in_use(self) -> None:
        self.assertEqual(_gated_classes(), set(env_gates.REVIEWED_CHILD_CHECKOUT_CLASSES))

    def test_an_unreviewed_class_cannot_skip(self) -> None:
        with self.assertRaisesRegex(AssertionError, "unreviewed child-checkout gate"):
            env_gates.require_child_checkouts(self, "fa-auth-m8")

    def test_only_registered_children_can_be_gated(self) -> None:
        with (
            mock.patch.object(
                env_gates, "REVIEWED_CHILD_CHECKOUT_CLASSES", {env_gates.class_key(self)}
            ),
            self.assertRaisesRegex(AssertionError, "not a registered child"),
        ):
            env_gates.require_child_checkouts(self, ".workspace")

    def test_paths_map_only_to_registered_children(self) -> None:
        self.assertEqual(env_gates.child_of("fa-auth-m8/CLAUDE.md"), "fa-auth-m8")
        self.assertIsNone(env_gates.child_of(".workspace/context/agent-conventions.md"))
        self.assertIsNone(env_gates.child_of("CLAUDE.md"))

    def test_strict_mode_turns_an_absent_child_into_a_failure(self) -> None:
        with (
            mock.patch.object(
                env_gates, "REVIEWED_CHILD_CHECKOUT_CLASSES", {env_gates.class_key(self)}
            ),
            mock.patch.object(env_gates, "ROOT", TESTS / "no-such-workspace"),
            mock.patch.object(env_gates, "registered_children", lambda: frozenset({"fa-auth-m8"})),
            mock.patch.dict("os.environ", {env_gates.STRICT_ENVIRONMENT_VARIABLE: "1"}),
            self.assertRaisesRegex(AssertionError, "child checkout absent"),
        ):
            env_gates.require_child_checkouts(self, "fa-auth-m8")


if __name__ == "__main__":
    unittest.main()
