# src/pkg/rules/rule_runner.py
from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from typing import Any

from ..analysis.structures.generate_branches import in_inactive_generate_branch
from ..parser.node_access import kind_of
from ..parser.types import Token
from ..vnodes.base_vnode import BaseVNode
from ..vocabulary.findings.rule_selection import RuleSelection
from ..walk.context import Context
from .base_rule import Rule
from .rule_selection import allows_rule


class RuleRunner:
    """Orchestrates checking syntax AST rules against walked nodes.

    Supports indexing rules by AST target node type (`dict[type, list[Rule]]`)
    with inheritance (MRO) traversal and lookup caching, replacing the linear
    scan with fast indexed dispatch. Also supports runner injectability with
    explicit rule lists.
    """

    def __init__(self, rules: Sequence[Rule | type[Rule]] | None = None) -> None:
        self._rules: list[Rule] = []
        self._untargeted_rules: list[Rule] = []
        self._indexed_rules: dict[type, list[Rule]] = defaultdict(list)
        self._cache: dict[tuple, list[Rule]] = {}
        if rules is not None:
            for item in rules:
                if isinstance(item, type):
                    self.register(item)
                else:
                    self.add_rule(item)

    def add_rule(self, rule: Rule) -> None:
        self._rules.append(rule)
        targets = getattr(rule, "target_node_types", None)
        if targets:
            for target_type in targets:
                self._indexed_rules[target_type].append(rule)
        else:
            self._untargeted_rules.append(rule)
        self._cache.clear()

    def register(self, rule_cls: type[Rule]) -> type[Rule]:
        rule = rule_cls()
        self.add_rule(rule)
        return rule_cls

    def rules_for(self, selection: RuleSelection | None) -> list:
        """The rules a selection enables."""
        return list(self._selected_rules(selection))

    def _selected_rules(self, selection: RuleSelection | None) -> list[Rule]:
        return [rule for rule in self._rules if allows_rule(selection, rule)]

    def _get_applicable_rules(
        self,
        vnode: BaseVNode,
        selection: RuleSelection | None = None,
    ) -> list[Rule]:
        raw = getattr(vnode, "raw", None)
        raw_type = type(raw)
        vnode_type = type(vnode)
        token_kind = kind_of(raw) if raw_type is Token else None  # the kinds a token rule names decide which rules ask
        key = (selection, raw_type, vnode_type, token_kind)

        cached = self._cache.get(key)
        if cached is not None:
            return cached

        applicable: list[Rule] = [
            r for r in self._untargeted_rules
            if allows_rule(selection, r)
        ]
        seen_ids: set[int] = {id(r) for r in applicable}

        # Traverse MRO of raw node (pyslang syntax node / token)
        for cls in raw_type.__mro__:
            if cls in self._indexed_rules:
                for rule in self._indexed_rules[cls]:
                    if id(rule) not in seen_ids and allows_rule(selection, rule):
                        applicable.append(rule)
                        seen_ids.add(id(rule))

        # Traverse MRO of wrapper vnode (SyntaxVNode, TokenVNode, IdentifierVNode, etc.)
        for cls in vnode_type.__mro__:
            if cls in self._indexed_rules:
                for rule in self._indexed_rules[cls]:
                    if id(rule) not in seen_ids and allows_rule(selection, rule):
                        applicable.append(rule)
                        seen_ids.add(id(rule))

        if token_kind is not None:
            applicable = [r for r in applicable if r.target_token_kinds is None or token_kind in r.target_token_kinds]
        self._cache[key] = applicable
        return applicable

    def check(
        self,
        vnode: BaseVNode,
        ctx: Context,
        selection: RuleSelection | None = None,
    ) -> list[dict[str, Any]]:
        candidate_rules = self._get_applicable_rules(vnode, selection)
        diagnostics: list[dict[str, Any]] = []
        for rule in candidate_rules:
            if not rule.applies(vnode, ctx):
                continue
            if rule.skip_in_inactive_generate_branch and in_inactive_generate_branch(vnode.raw, ctx.scope(), ctx):
                continue
            diagnostics.append(rule.report_in(vnode, ctx))
        return diagnostics

    def for_selection(self, selection: RuleSelection | None) -> RuleRunner:
        filtered_rules = [r for r in self._rules if allows_rule(selection, r)]
        return RuleRunner(filtered_rules)

    def run(
        self,
        walk_results: list[tuple[BaseVNode, Context]],
        selection: RuleSelection | None = None,
    ) -> list[dict[str, Any]]:
        runner = self.for_selection(selection)
        diagnostics: list[dict[str, Any]] = []

        for vnode, ctx in walk_results:
            diagnostics.extend(runner.check(vnode, ctx))

        return diagnostics

