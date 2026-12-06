from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...parser.syntax import same_expression, unwrap_parentheses
from ...analysis.assignments.assignment_records import assignment_record
from ...parser.types import BinaryExpressionNode
from ...semantic.models.assignment_record import AssignmentKind
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule
from ..rule_runner import rule_runner


@rule_runner.register
class NoSelfAssignmentRule(Rule):
    code = "NO_SELF_ASSIGNMENT"
    claim = Claim.RISK
    message = "Self-assignment detected"
    category = RuleCategory.RTL_STYLE
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)
    target_node_types = (BinaryExpressionNode,)

    def applies(self, vnode: BaseVNode, ctx: object) -> bool:
        record = assignment_record(ctx, vnode)
        if record is None or record.kind in (AssignmentKind.COMPOUND, AssignmentKind.INITIALIZER):
            return False
        if len(record.targets) != 1 or record.targets[0].reference is None or record.rhs is None:
            return False
        return same_expression(record.targets[0].reference, unwrap_parentheses(record.rhs))
