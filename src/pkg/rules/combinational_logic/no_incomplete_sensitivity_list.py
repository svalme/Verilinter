from typing import TYPE_CHECKING, Any

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...vocabulary.symbols.symbol_kind import SymbolKind
from ...parser.syntax import identifier_name, is_identifier_name_node
from ...parser.types import IDENTIFIER_NAME_NODE_TYPES
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule
from ..name_lookup import named_symbol
from ..rule_runner import rule_runner

if TYPE_CHECKING:
    from ...walk.context import Context


@rule_runner.register
class NoIncompleteSensitivityListRule(Rule):
    code = "NO_INCOMPLETE_SENSITIVITY_LIST"
    claim = Claim.RISK
    mechanism = "omission"
    message = "Signal is read in this block but missing from its explicit sensitivity list"
    category = RuleCategory.RTL_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)
    target_node_types = IDENTIFIER_NAME_NODE_TYPES

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        if not is_identifier_name_node(vnode.raw):
            return False

        # Computed once per enclosing block by ProceduralBlockHandler rather
        # than re-derived here per node.
        block_frame = getattr(ctx, "block_frame", None)
        missing = (
            block_frame.missing_sensitivity
            if block_frame is not None
            else getattr(ctx, "data", {}).get("missing_sensitivity", {})
        )
        if not any(node is vnode.raw for node in missing.values()):
            return False
        # A parameter, an enum member or a genvar has one value for the whole elaboration, so it cannot change
        # while the block waits and does not belong in a sensitivity list.
        symbol = named_symbol(ctx.scope(), identifier_name(vnode.raw))
        return symbol is None or not (symbol.is_compile_time_constant or symbol.kind is SymbolKind.GENVAR)

    def report(self, vnode: BaseVNode) -> dict[str, Any]:
        diagnostic = super().report(vnode)
        name = identifier_name(vnode.raw)
        diagnostic["message"] = f"Signal '{name}' is read in this block but missing from its sensitivity list"
        return diagnostic
