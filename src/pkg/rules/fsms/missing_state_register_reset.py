from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...classifiers.reset import classify_reset
from ...classifiers.reset_uses import reset_covers_register
from ...parser.syntax import is_case_statement
from ...analysis.structures.fsm import state_machine_model
from ...parser.types import CaseStatementNode
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule
from ..rule_runner import rule_runner

if TYPE_CHECKING:
    from ...walk.context import Context


def _is_missing_state_register_reset(vnode: BaseVNode, ctx: "Context") -> bool:
    if not is_case_statement(vnode.raw):
        return False
    model = state_machine_model(vnode.raw, ctx)
    if model is None:
        return False

    reset = classify_reset(model.sequential_block)
    if not reset.is_async:
        return False

    return not reset_covers_register(reset, model.state_name)


@rule_runner.register
class MissingStateRegisterResetRule(Rule):
    """Flags a state-register case statement in an async-reset-classified
    procedural block where the state register is never assigned inside the
    reset-asserted conditional -- its post-reset value is undefined.

    Deliberately async-only: a sync-reset block's reset signal has no
    structural marker distinguishing it from any other identifier, the same
    restraint `ASYNC_RESET_XZ_VALUE`/`RESET_SIGNAL_NAMING` already document.
    The reset is the one `classify_reset` finds (stated, or implied by an edge
    signal tested after the first statement); a block whose second edge signal
    no condition tests has no reset branch to report on. The reset branch is
    the one the reset's edge names, and a condition that does not say which
    branch asserts the reset leaves the register uncovered-unknown: not reported.
    """

    code = "MISSING_STATE_REGISTER_RESET"
    claim = Claim.RISK
    mechanism = "omission"
    message = "State register is not assigned inside the reset branch; its post-reset value is undefined"
    category = RuleCategory.RTL_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)
    target_node_types = (CaseStatementNode,)

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        return _is_missing_state_register_reset(vnode, ctx)
