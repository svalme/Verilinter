from abc import ABC
from typing import Any

from ..vnodes.base_vnode import BaseVNode
from ..vocabulary.findings.category import RuleCategory
from ..vocabulary.findings.claim import Claim
from ..vocabulary.findings.confidence import Confidence
from ..vocabulary.findings.profile import RuleProfile


class BaseDiagnostic(ABC):
    code: str = "UNSPEC"
    message: str = "No message"
    category: RuleCategory = RuleCategory.UNCATEGORIZED
    # How much the tool trusts a finding; the members of `Confidence` say what each level means.
    confidence: Confidence = Confidence.UNREVIEWED
    # What a finding asserts: "defect" (the language rules the code out or it cannot work), "risk" (legal code
    # that can go wrong and that the code does not show to be safe), "convention" (a project choice that
    # claims no behavior), or "analysis_limit" (the finding reports that the tool could not decide and asserts
    # nothing about the code). None until the rule has been assigned one; tests/meta/test_rule_claims.py keeps
    # the unassigned list from growing.
    claim: Claim | None = None
    # How the problem arises, when it is known: only "omission" (a piece the construct normally has is absent)
    # is defined; a further value is added when a rule needs one.
    mechanism: str | None = None
    default_profiles: tuple[RuleProfile, ...] = ()
    # The width records a rule reads. The engine builds a record only when an enabled rule says it needs it:
    # `needs_file_widths` for the widths slang gives the expressions of the rule's own file (the record of the file,
    # read through the expression type resolver), `needs_connection_widths` for the widths of the port connections of
    # every elaborated instance (the whole-set record, read through the connection records). A rule that reads a
    # record without saying so stops the analysis with `UndeclaredRecordRead` when the record was not built.
    needs_file_widths: bool = False
    needs_connection_widths: bool = False
    # `needs_assignment_judgments` for the verdicts of the assignment width sites in every instance of the file set
    # (Stage 2): the workers collect the sites and the run judges them once the whole set is known.
    needs_assignment_judgments: bool = False
    # Purely declarative cross-reference: other rule codes that can plausibly
    # co-fire with (or need to be suppressed relative to) this one on the same
    # symbol/construct. Has no runtime effect -- runners still just concatenate
    # every rule's diagnostics (see symbol_rule_runner.py). Its only purpose is
    # to be machine-checked against tests/rules/overlap/test_rule_overlap_harness.py so a
    # known overlap can never silently lose its regression test; see
    # tests/rules/overlap/test_rule_overlap_metadata.py and docs/RULE_IMPLEMENTATION.md.
    overlaps_with: tuple[str, ...] = ()

    def report(self, vnode: BaseVNode) -> dict[str, Any]:
        return self.report_at(vnode.location or {})

    def report_at(self, loc: dict[str, Any], message: str | None = None) -> dict[str, Any]:
        """A finding at a stored location (a vnode's or a symbol's), with `file` and `expansion` when the location has them."""
        diagnostic: dict[str, Any] = {
            "code": self.code,
            "line": loc.get("line", 0),
            "col": loc.get("col", 0),
            "message": self.message if message is None else message,
        }
        if "file" in loc:
            diagnostic["file"] = loc["file"]
        if "expansion" in loc:
            diagnostic["expansion"] = loc["expansion"]
        return diagnostic
