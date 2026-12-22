from abc import abstractmethod
from typing import TYPE_CHECKING, Any

from ..vnodes.base_vnode import BaseVNode
from .base_diagnostic import BaseDiagnostic

if TYPE_CHECKING:
    from ..walk.context import Context


class Rule(BaseDiagnostic):
    target_node_types: tuple[type, ...] | None = None
    # For a rule that targets tokens: the token kinds it can say yes at. The runner asks it only at tokens of these kinds;
    # None asks it at every token. The sets are in `parser/token_rule_kinds.py`.
    target_token_kinds: frozenset | None = None
    # True for a rule whose finding depends on parameter values: it is dropped when the reported node sits
    # in a generate branch that the default parameter values switch off (`in_inactive_generate_branch`).
    skip_in_inactive_generate_branch: bool = False

    @abstractmethod
    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool: ...

    def report_in(self, vnode: BaseVNode, ctx: "Context") -> dict[str, Any]:
        """The finding for a node the rule applies to, made with the walk's context. A rule whose location needs a
        question that `applies` asked through the context overrides this to ask it through the context again, so
        the answer kept there is read and not worked out a second time. The default is `report`."""
        return self.report(vnode)

