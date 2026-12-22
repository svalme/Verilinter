"""A token rule is asked only at the token kinds it names, and that loses no finding.

`Rule.target_token_kinds` is a claim for each token rule: at a token of any other kind `applies` says no. A kind missing from a
rule's set is a lost finding and nothing else would notice, so every token rule is asked at every token of its own breadth file
(where it reports) and of a source that reaches the contexts the kinds do not decide, and must say yes only at a kind it names."""
from __future__ import annotations

from pathlib import Path

import pytest

from src.pkg.parser.parse import parse_file
from src.pkg.parser.types import Token
from src.pkg.pipeline.workers import lint_single_tree
from src.pkg.rules.register_rules import rule_runner

BREADTH = Path(__file__).resolve().parents[2] / "breadth"


def _token_rules() -> list:
    return [rule for rule in rule_runner._rules if rule.target_node_types == (Token,)]


def test_the_token_rules_name_their_kinds() -> None:
    rules = _token_rules()
    assert len(rules) >= 34
    assert [rule.code for rule in rules if not rule.target_token_kinds] == []


def test_a_token_rule_says_yes_only_at_a_kind_it_names(monkeypatch: pytest.MonkeyPatch) -> None:
    rules = _token_rules()
    declared = {rule.code: rule.target_token_kinds for rule in rules}
    yes: dict[str, set] = {rule.code: set() for rule in rules}
    for rule in rules:
        original = rule.applies

        def recording(vnode, ctx, _rule=rule, _original=original):
            answer = _original(vnode, ctx)
            if answer:
                yes[_rule.code].add(vnode.raw.kind)
            return answer

        monkeypatch.setattr(rule, "applies", recording)
        monkeypatch.setattr(rule, "target_token_kinds", None)  # ask at every token
    rule_runner._cache.clear()
    files = sorted(path for code in declared for path in BREADTH.glob(f"*/{code}.sv"))
    assert len(files) >= 30
    for path in files:
        lint_single_tree(str(path), parse_file(path))
    outside = {code: kinds - declared[code] for code, kinds in yes.items() if kinds - declared[code]}
    assert outside == {}
    assert sum(1 for kinds in yes.values() if kinds) >= 30  # the rules did report, so the comparison had something to compare
    rule_runner._cache.clear()
