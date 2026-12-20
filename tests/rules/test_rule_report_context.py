"""A rule's finding is made with the walk's context, and a rule that does not use it reports as before."""
from __future__ import annotations

from typing import Any
from unittest.mock import Mock

from src.pkg.rules.base_rule import Rule
from src.pkg.rules.rule_runner import RuleRunner
from src.pkg.vnodes.base_vnode import BaseVNode


def _vnode() -> Mock:
    vnode = Mock(spec=BaseVNode)
    vnode.location = {"line": 3, "col": 5}
    vnode.raw = None
    return vnode


class _PlainRule(Rule):
    code = "PLAIN"
    message = "plain"

    def applies(self, vnode: Any, ctx: Any) -> bool:
        return True


class _ContextRule(Rule):
    code = "WITH_CONTEXT"
    message = "with context"
    seen: list[object]

    def applies(self, vnode: Any, ctx: Any) -> bool:
        return True

    def report_in(self, vnode: Any, ctx: Any) -> dict[str, Any]:
        self.seen.append(ctx)
        return self.report_at({"line": 9, "col": 1})


def test_a_rule_that_overrides_only_report_is_reported_through_it() -> None:
    class OwnReport(_PlainRule):
        def report(self, vnode: Any) -> dict[str, Any]:
            return self.report_at({"line": 7, "col": 2}, "own message")

    runner = RuleRunner([OwnReport()])
    [finding] = runner.check(_vnode(), Mock())
    assert (finding["line"], finding["col"], finding["message"]) == (7, 2, "own message")


def test_a_rule_that_overrides_nothing_reports_at_the_node() -> None:
    [finding] = RuleRunner([_PlainRule()]).check(_vnode(), Mock())
    assert (finding["code"], finding["line"], finding["col"]) == ("PLAIN", 3, 5)


def test_the_context_of_the_walk_reaches_a_rule_that_asks_for_it() -> None:
    rule = _ContextRule()
    rule.seen = []
    ctx = Mock()
    [finding] = RuleRunner([rule]).check(_vnode(), ctx)
    assert rule.seen == [ctx]
    assert (finding["line"], finding["col"]) == (9, 1)


def test_a_finding_is_not_made_for_a_node_the_rule_does_not_apply_to() -> None:
    class Never(_ContextRule):
        def applies(self, vnode: Any, ctx: Any) -> bool:
            return False

    rule = Never()
    rule.seen = []
    assert RuleRunner([rule]).check(_vnode(), Mock()) == []
    assert rule.seen == []
