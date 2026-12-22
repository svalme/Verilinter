from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...parser.syntax import enclosing_case_statement, is_endcase_token
from ...analysis.structures.fsm import is_state_register_case
from ...constructs.case_statement import case_statement_view
from ...parser.types import Token
from ...parser import token_rule_kinds
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule

if TYPE_CHECKING:
    from ...walk.context import Context


class MissingDefaultOnStateCaseRule(Rule):
    """State-register-aware sibling of `NO_DEFAULT_CASE_STATEMENT`: a missing
    default in an ordinary mux is a style nit, but in a state machine it can
    synthesize an inferred latch or leave the FSM's behavior on an
    out-of-range state value entirely undefined. Always co-fires with
    `NO_DEFAULT_CASE_STATEMENT` on the same construct -- see `overlaps_with`
    and the matching regression case in `tests/rules/overlap/test_rule_overlap_harness.py`.
    """

    code = "MISSING_DEFAULT_ON_STATE_CASE"
    claim = Claim.RISK
    mechanism = "omission"
    message = "State case statement missing default case"
    category = RuleCategory.RTL_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)
    overlaps_with = ("NO_DEFAULT_CASE_STATEMENT",)
    target_node_types = (Token,)
    target_token_kinds = token_rule_kinds.ENDCASE

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        if not is_endcase_token(vnode.raw):
            return False

        case_statement = enclosing_case_statement(ctx)
        if case_statement is None:
            return False

        if not is_state_register_case(case_statement.raw, ctx):
            return False

        case = case_statement_view(case_statement.raw)
        return case is not None and not case.has_default
