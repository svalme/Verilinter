"""A breadth pair may name the cause it isolates; both cases of a pair agree, and each classifier rule has a stated / silent pair."""
from __future__ import annotations

from collections import defaultdict
from pathlib import Path

import pytest

from tests.support.breadth_catalog import PAIR_CATEGORIES, all_breadth_cases, parse_breadth_cases

pytestmark = pytest.mark.meta

SNIPPET = "module top(output wire o);\n  assign o = 1'b0;\nendmodule\n"

# classifier -> (the rule that reads it, the pair category that pins what it states). An assignment's style is stated
# or silent by the loop header, so its pair is the header / body pair; a block's kind is implied by a sensitivity list or
# absent, so its pair is implied / silent; the other classifiers have a stated / silent pair.
CLASSIFIER_PAIRS = {
    "classify_reset": ("NO_MIXED_RESET_STYLE", "stated/silent"),
    "classify_clock": ("CLOCK_SIGNAL_NAMING", "stated/silent"),
    "classify_assignment_style": ("NO_MIXED_ASSIGNMENT_STYLE", "header/body"),
    "classify_block_kind": ("COMBINATIONAL_LOOP", "implied/silent"),
}


def _parse(tmp_path: Path, pair_line: str) -> object:
    path = tmp_path / "SOME_RULE.sv"
    path.write_text(f"// breadth: reports | a title\n{pair_line}\n{SNIPPET}", encoding="utf-8")
    return parse_breadth_cases(path)[0]


def test_a_pair_line_without_a_category_has_none(tmp_path: Path) -> None:
    case = _parse(tmp_path, "// pair: boundary")

    assert (case.pair, case.pair_category) == ("boundary", None)


def test_a_pair_line_names_its_category_after_a_bar(tmp_path: Path) -> None:
    case = _parse(tmp_path, "// pair: boundary | stated/silent")

    assert (case.pair, case.pair_category) == ("boundary", "stated/silent")


def test_an_unknown_pair_category_is_refused(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="unknown pair category"):
        _parse(tmp_path, "// pair: boundary | something/else")


def test_both_cases_of_a_pair_carry_the_same_category() -> None:
    categories: dict[tuple[str, str], set[str | None]] = defaultdict(set)
    for case in all_breadth_cases():
        if case.pair:
            categories[(case.rule, case.pair)].add(case.pair_category)

    mixed = [f"{rule}::{pair}: {sorted(map(str, found))}" for (rule, pair), found in categories.items() if len(found) > 1]
    assert not mixed, "a pair has cases with different categories:\n" + "\n".join(mixed)


@pytest.mark.parametrize("classifier", sorted(CLASSIFIER_PAIRS))
def test_each_classifier_rule_has_a_pair_that_pins_what_it_states(classifier: str) -> None:
    rule, category = CLASSIFIER_PAIRS[classifier]
    halves = {case.kind for case in all_breadth_cases() if case.rule == rule and case.pair_category == category}

    assert {"reports", "clean"} <= halves, f"{rule} ({classifier}) needs a `{category}` pair with a `reports` and a `clean` case"


def test_the_category_list_matches_the_documented_causes() -> None:
    assert PAIR_CATEGORIES == ("stated/silent", "header/body", "wrapped/bare", "assign/compare", "written/expanded", "implied/silent")
