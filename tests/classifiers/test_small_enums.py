"""Edge kind, reset branch, assignment style and case pragma are enums that read and write as the words the language uses."""
from __future__ import annotations

from src.pkg.classifiers.assignment_style import AssignmentStyle
from src.pkg.classifiers.reset_polarity import ResetBranch, asserted_branch
from src.pkg.parser.syntax import CasePragma, EdgeKind


def test_the_members_are_the_words_the_language_uses() -> None:
    assert [str(m) for m in EdgeKind] == ["posedge", "negedge", "any"]
    assert [str(m) for m in ResetBranch] == ["then", "else"]
    assert [str(m) for m in AssignmentStyle] == ["blocking", "nonblocking"]
    assert [str(m) for m in CasePragma] == ["full_case", "parallel_case"]


def test_a_reset_with_no_edge_or_an_edge_that_has_no_level_has_no_asserted_branch() -> None:
    assert asserted_branch(object(), "rst_n", None) is None
    assert asserted_branch(object(), "rst_n", EdgeKind.ANY) is None
