from typing import TYPE_CHECKING

from ....vocabulary.findings.claim import Claim
from ....vocabulary.findings.profile import RuleProfile
from ....vocabulary.findings.category import RuleCategory
from ....parser.syntax import is_event_trigger_token
from ....parser.types import Token
from ....parser import token_rule_kinds
from ....vnodes.base_vnode import BaseVNode
from ...base_rule import Rule

if TYPE_CHECKING:
    from ....walk.context import Context


class NoEventTriggerRule(Rule):
    code = "NO_EVENT_TRIGGER"
    claim = Claim.CONVENTION
    message = "Use of event trigger statements is discouraged in synthesizable RTL"
    category = RuleCategory.RTL_SUBSET
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET)
    target_node_types = (Token,)
    target_token_kinds = token_rule_kinds.EVENT_TRIGGER

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        return is_event_trigger_token(vnode.raw, ctx)
