"""How often each pass of the analysis runs on a small design, pinned so that a repeated pass shows as a changed number.

The numbers are call counts of one cold analysis (no store, one worker), not times, so they are the same on every
machine. A count that goes up means a pass or a walk began to repeat work; a count that goes down means a repeat was
removed. Either way the table below is edited with the change, which keeps it true.
"""
from __future__ import annotations

from pathlib import Path

from src.pkg.engine import analyze
from tests.support.pass_counting import count_calls

PACKAGE = "package p; localparam int W = 4; endpackage\n"
LEAF = "module leaf #(parameter int W = 4)(input logic [W-1:0] a, output logic [W-1:0] y);\n  assign y = a;\nendmodule\n"


def _mid(leaf_instances: int) -> str:
    body = "".join(f"  leaf #(4) u_{index}(.a(x), .y());\n" for index in range(leaf_instances))
    return f"import p::*;\nmodule mid(input logic [3:0] x, output logic [3:0] z);\n{body}  leaf u_arr [1:0] (.a(x), .y());\nendmodule\n"


def _top(name: str) -> str:
    return f"module {name}(input logic [3:0] p, output logic [3:0] q);\n  mid u_m(.x(p), .z(q));\nendmodule\n"


def _write(root: Path, leaf_instances: int, tops: int) -> list[Path]:
    files = {"pkg.sv": PACKAGE, "leaf.sv": LEAF, "mid.sv": _mid(leaf_instances)}
    files.update({f"top_{index}.sv": _top(f"top_{index}") for index in range(tops)})
    root.mkdir(parents=True, exist_ok=True)
    paths = []
    for name, text in files.items():
        path = root / name
        path.write_bytes(text.encode("utf-8"))
        paths.append(path)
    return paths


def _counts(root: Path, names: list[str], leaf_instances: int = 2, tops: int = 2) -> dict[str, int]:
    paths = _write(root, leaf_instances, tops)
    return count_calls(lambda: analyze(paths, jobs=1, use_cache=False), names)


# The design: a package, a leaf module, a module `mid` with two instances of the leaf and an array of two, and two top
# modules that each instantiate `mid` (5 files).
EXPECTED_PASS_COUNTS = {
    # slang parses of a file: the pre-scans, each worker, the width record of each file and the whole-set record
    "slang:fromFile": 27,
    "slang:fromText": 13,
    # the whole-set record plus one record per file (the per-file records leave out the port connections)
    "elaborated_widths.py:build_from_trees": 6,
    "elaborated_widths.py:_walk": 6,
    "parameter_invariance.py:from_compilation": 6,
    # one body key per instance body asked about, none computed a second time for the same body
    "elaborated_widths.py:_body_key": 12,
    "elaborated_widths.py:_first_of_its_kind": 12,
    # the instances whose connections are recorded: the two tops' `u_m`, and the four instances of `mid`, once
    "elaborated_widths.py:_add_instance": 6,
    "file_width_record.py:file_width_record": 5,
    "module_ports.py:instantiated_module_names": 5,
}


def test_pass_counts_of_a_small_design_are_the_ones_in_the_table(tmp_path: Path) -> None:
    found = _counts(tmp_path, list(EXPECTED_PASS_COUNTS))

    assert found == EXPECTED_PASS_COUNTS, (
        "A pass runs a different number of times. If a repeat was removed or added on purpose, change the number here "
        f"with the change.\n  found:    {found}\n  expected: {EXPECTED_PASS_COUNTS}"
    )


def test_a_module_shared_by_two_top_modules_is_walked_once_for_its_connections(tmp_path: Path) -> None:
    two = _counts(tmp_path / "two", ["elaborated_widths.py:_add_instance"], tops=2)
    four = _counts(tmp_path / "four", ["elaborated_widths.py:_add_instance"], tops=4)

    # each added top records its own instance of `mid` and nothing else: the instances inside `mid` are recorded once
    assert four["elaborated_widths.py:_add_instance"] - two["elaborated_widths.py:_add_instance"] == 2


def test_parsing_does_not_grow_with_the_number_of_instances_in_a_module(tmp_path: Path) -> None:
    names = ["slang:fromFile", "elaborated_widths.py:build_from_trees", "parameter_invariance.py:from_compilation"]
    few = _counts(tmp_path / "few", names, leaf_instances=2)
    many = _counts(tmp_path / "many", names, leaf_instances=12)

    assert many == few


def _binary_tree(depth: int) -> str:
    return (
        "module node #(parameter int D = 3)(input logic [3:0] i);\n"
        "  if (D > 0) begin : g_kids\n"
        "    node #(D - 1) u_l(.i(i));\n"
        "    node #(D - 1) u_r(.i(i));\n"
        "  end\n"
        "endmodule\n"
        f"module top(input logic [3:0] i);\n  node #({depth}) u_root(.i(i));\nendmodule\n"
    )


def _tree_counts(root: Path, depth: int) -> dict[str, int]:
    root.mkdir(parents=True, exist_ok=True)
    path = root / "tree.sv"
    path.write_bytes(_binary_tree(depth).encode("utf-8"))
    names = ["elaborated_widths.py:_body_key", "elaborated_widths.py:_add_instance"]
    return count_calls(lambda: analyze([path], jobs=1, use_cache=False), names)


def test_a_binary_tree_of_one_module_costs_one_body_per_level_not_one_per_leaf(tmp_path: Path) -> None:
    # `node #(D)` instantiates `node #(D - 1)` twice, so the tree has 2**D leaves but D + 1 different bodies; the work
    # of the walk must follow the number of different bodies
    low, middle, high = (_tree_counts(tmp_path / f"d{depth}", depth) for depth in (3, 6, 9))

    for name in low:
        assert high[name] - middle[name] == middle[name] - low[name], (name, low[name], middle[name], high[name])
        assert high[name] < 2**9, (name, high[name])


def test_the_whole_set_build_of_the_analysis_records_no_expression(tmp_path: Path) -> None:
    # the walk rules read the expressions from the record of their own file; nothing reads them from the whole-set record
    from src.pkg.parser.elaboration.elaborated_widths import ElaboratedWidths

    paths = _write(tmp_path, leaf_instances=2, tops=2)
    names = ["elaborated_widths.py:_add"]
    full = count_calls(lambda: ElaboratedWidths.build(paths), names)
    connections_only = count_calls(lambda: ElaboratedWidths.build(paths, with_expressions=False), names)
    analysis = count_calls(lambda: analyze(paths, jobs=1, use_cache=False), names)

    assert full[names[0]] > 0
    assert connections_only[names[0]] == 0
    # one record per file, each recording the expressions of its own file only, together no more than one build of the
    # whole set records; a whole-set build that recorded them again would double the count
    assert analysis[names[0]] <= full[names[0]]
