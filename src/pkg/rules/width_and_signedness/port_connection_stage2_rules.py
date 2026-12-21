"""The port connection width rules over the verdicts of Stage 2 (see `stage2_width_rule`).

A finding sits at the connection (`.p(expr)`, or the expression of an ordered connection), and at the instance for a `.*` connection.
The width and signedness rules judge the explicit and the positional connection, which is an assignment the language accepts at
any width. A `.name` or `.*` connection must join equivalent types, so a difference there is not these rules' claim. The unknown
width rule judges every style.
"""
from __future__ import annotations

from abc import abstractmethod
from collections.abc import Iterable
from typing import Any

from ...analysis.assignments.width_sites import WidthSiteFamily
from ...source_keys.keys import SourcePosition
from ...vocabulary.findings.category import RuleCategory
from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.confidence import Confidence
from ...vocabulary.findings.profile import RuleProfile
from .port_connection_stage2 import PortConnectionRule, PortVerdict
from ..stage2.stage2_width_rule import Stage2WidthRule


class _PortConnectionStage2Rule(Stage2WidthRule):
    category = RuleCategory.MODULE_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET)

    @property
    @abstractmethod
    def rule(self) -> PortConnectionRule: ...

    def failures(self, judgments: Any) -> Iterable[tuple[SourcePosition, tuple[PortVerdict, ...]]]:
        for outcome in judgments.outcomes_of(WidthSiteFamily.PORT_CONNECTION):
            failing = outcome.failing(self.rule)
            if failing:
                yield outcome.site.position, failing


class PortConnectionWidthMismatchStage2Rule(_PortConnectionStage2Rule):
    """Flags an explicit or positional connection whose expression has a different width from its port in an elaborated instance."""

    code = "PORT_CONNECTION_WIDTH_MISMATCH"
    rule = PortConnectionRule.WIDTH_MISMATCH
    message = "Port connection width does not match the port's width"


class PortConnectionSignednessMismatchStage2Rule(_PortConnectionStage2Rule):
    """Flags an explicit or positional connection whose expression has a different signedness from its port in an elaborated instance."""

    code = "PORT_CONNECTION_SIGNEDNESS_MISMATCH"
    rule = PortConnectionRule.SIGNEDNESS_MISMATCH
    message = "Port connection signedness does not match the port's signedness"


class PortConnectionArithmeticTruncationStage2Rule(_PortConnectionStage2Rule):
    """Flags an explicit or positional input connection whose sum or product can fill more bits than the port holds.

    The connection is sized at the port, so the width rule sees no difference, but the upper bits of the result are lost
    (the same capacity policy as `ARITHMETIC_RESULT_TRUNCATION`, with the port as the target)."""

    code = "PORT_CONNECTION_ARITHMETIC_TRUNCATION"
    rule = PortConnectionRule.ARITHMETIC_TRUNCATION
    message = "Arithmetic result of a port connection is wider than its port, causing implicit truncation"


class ImplicitPortTypeMismatchStage2Rule(_PortConnectionStage2Rule):
    """Flags a `.name` or `.*` connection that joins a signal to a port whose type is not equivalent to the signal's.

    The language requires the two to be equivalent: the same number of bits, both signed or both unsigned, both 2-state or
    both 4-state. An explicit `.p(expr)` is an assignment that is legal at any width, so the width and signedness rules judge
    those as a risk. Here the code is one the language does not accept as written."""

    code = "IMPLICIT_PORT_TYPE_MISMATCH"
    rule = PortConnectionRule.IMPLICIT_TYPE_MISMATCH
    claim = Claim.DEFECT
    message = "Implicit port connection joins types that are not equivalent"


class PortConnectionWidthUnknownStage2Rule(_PortConnectionStage2Rule):
    """Flags a connection in whose instance the width of the port or of the connection is not known."""

    code = "PORT_CONNECTION_WIDTH_UNKNOWN"
    rule = PortConnectionRule.WIDTH_UNKNOWN
    claim = Claim.ANALYSIS_LIMIT
    category = RuleCategory.ANALYSIS_LIMITS
    confidence = Confidence.ANALYSIS_LIMIT
    message = "Cannot infer the width of a port connection confidently"
