"""How many structural-name predicates run for the identifiers of a design.

Each predicate reads the parent of an identifier and says yes only under its own parent kinds. The filter tries a predicate only
under a parent kind it lists, so the number of calls follows the identifiers under those kinds and not every identifier."""
from __future__ import annotations

from pathlib import Path

from src.pkg.pipeline.engine import analyze
from tests.support.pass_counting import count_calls

PREDICATES = [
    f"structural_name_predicates.py:{name}"
    for name in (
        "is_bind_directive_target",
        "is_subroutine_prototype_name",
        "is_defparam_target",
        "is_disable_statement_target",
        "is_named_type_reference",
        "is_invocation_callee",
        "is_bare_subroutine_call_statement",
        "is_cover_cross_item",
        "is_extends_clause_base_name",
    )
] + ["package_scoping.py:is_member_selector", "package_scoping.py:is_scoped_name_qualifier"]


def _design(fillers: int) -> str:
    wires = "".join(f"  wire w{i};\n  assign w{i} = a & b;\n" for i in range(fillers))
    return "module top (input logic a, input logic b);\n  logic y;\n  assign y = a | b;\n" + wires + "endmodule\n"


def _calls(root: Path, fillers: int) -> int:
    root.mkdir(parents=True, exist_ok=True)
    path = root / "design.sv"
    path.write_bytes(_design(fillers).encode("utf-8"))
    counts = count_calls(lambda: analyze([path], jobs=1, use_cache=False), PREDICATES)
    return sum(counts[name] for name in PREDICATES)


def test_plain_identifiers_run_no_parent_predicate(tmp_path: Path) -> None:
    none, ten, forty = (_calls(tmp_path / f"n{n}", n) for n in (0, 10, 40))

    assert none == ten == forty, (none, ten, forty)
