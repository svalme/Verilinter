"""Every operand a width-check site names has the same key in a compilation of the same files, whether its text was
written plainly, by a macro, or in an included header."""
from __future__ import annotations

from pathlib import Path

import pytest

from src.pkg.analysis.expressions.width_shapes.model import Leaf
from tests.support.width_site_helpers import compiled_keys, leaf_key, leaves_of, sites_of, write

PLAIN = """module m;
  logic [7:0] a; logic [3:0] b; logic [3:0] o1, o2;
  assign o1 = a + b;
  assign o2 = {a[3:0], b[0]} ^ b;
endmodule
"""

MACRO_BODY_AND_ARGS = """`define SUM a + b
`define ADD(x, y) (x + y)
module m;
  logic [7:0] a; logic [3:0] b; logic [3:0] o1, o2, o3;
  assign o1 = `SUM;
  assign o2 = `ADD(a, b);
  assign o3 = `ADD(b, b);
endmodule
"""

NESTED_MACROS = """`define ADD(x, y) (x + y)
`define ADD2(p, q) `ADD(p, q)
`define SUM a + b
`define ID(z) z
module m;
  logic [7:0] a; logic [3:0] b; logic [3:0] o1, o2, o3, o4;
  assign o1 = `ADD2(a, b);
  assign o2 = `ADD(`SUM, b);
  assign o3 = `ADD(`ID(a), `ID(b));
  assign o4 = `ID(`ID(`ID(a)));
endmodule
"""

TOKEN_PASTING = """`define PASTE(n) sig_``n
`define MKADD(n, m) (v_``n + v_``m)
module m;
  logic [7:0] sig_a; logic [3:0] sig_b; logic [7:0] v_p; logic [3:0] v_q; logic [3:0] o1, o2, o3;
  assign o1 = `PASTE(a);
  assign o2 = `PASTE(a) + `PASTE(b);
  assign o3 = `MKADD(p, q);
endmodule
"""


def _agreeing_leaves(tmp_path: Path, name: str, text: str) -> list[Leaf]:
    path = write(tmp_path, name, text)
    sites = sites_of(path)
    leaves = [leaf for site in sites for leaf in leaves_of(site.rhs)]
    assert leaves, "the file gave no operand to check"
    compiled = compiled_keys([path])
    missing = [leaf for leaf in leaves if leaf_key(leaf) not in compiled]
    assert not missing, f"operands with no compiled counterpart: {missing}"
    return leaves


@pytest.mark.parametrize(
    "name,text,expected_expanded",
    [
        ("plain.sv", PLAIN, 0),
        ("body_args.sv", MACRO_BODY_AND_ARGS, 6),
        ("nested.sv", NESTED_MACROS, 8),
        ("pasting.sv", TOKEN_PASTING, 5),
    ],
)
def test_operand_keys_agree_with_the_compilation(tmp_path: Path, name: str, text: str, expected_expanded: int) -> None:
    leaves = _agreeing_leaves(tmp_path, name, text)
    assert sum(leaf.expanded for leaf in leaves) == expected_expanded


def test_two_uses_of_one_macro_have_different_call_sites(tmp_path: Path) -> None:
    leaves = _agreeing_leaves(tmp_path, "uses.sv", MACRO_BODY_AND_ARGS)
    call_sites = {leaf.call_site for leaf in leaves if leaf.expanded}
    assert len(call_sites) == 3  # `SUM, `ADD(a, b) and `ADD(b, b)


def test_an_argument_passed_through_three_macros_names_the_users_text(tmp_path: Path) -> None:
    path = write(tmp_path, "deep.sv", NESTED_MACROS)
    deep = [s for s in sites_of(path) if s.position.line == 10][0]
    (leaf,) = leaves_of(deep.rhs)
    text = path.read_text(encoding="utf-8")
    assert text[leaf.span[0] : leaf.span[1]] == "a"
    assert leaf.call_site is not None and leaf.span[0] != leaf.call_site[1]


def test_a_pasted_name_is_a_name_and_two_pastes_of_one_body_position_differ_by_call_site(tmp_path: Path) -> None:
    leaves = _agreeing_leaves(tmp_path, "paste.sv", TOKEN_PASTING)
    pasted = [leaf for leaf in leaves if leaf.expanded]
    assert all(leaf.is_name for leaf in pasted)
    same_origin = [leaf for leaf in pasted if leaf.span == pasted[0].span]
    assert len({leaf.call_site for leaf in same_origin}) == len(same_origin) > 1


HEADER = "assign out = x + y;\n"
FILE_ONE = 'module m1; logic [7:0] x; logic [3:0] y; logic [3:0] out;\n`include "hdr.svh"\nendmodule\n'
FILE_TWO = 'module m2; logic [3:0] x; logic [3:0] y; logic [3:0] out;\n`include "hdr.svh"\nendmodule\n'


def test_a_header_included_by_two_files_gives_each_file_the_same_site_key(tmp_path: Path) -> None:
    header = write(tmp_path, "hdr.svh", HEADER)
    one = write(tmp_path, "f1.sv", FILE_ONE)
    two = write(tmp_path, "f2.sv", FILE_TWO)
    sites_one, sites_two = sites_of(one), sites_of(two)
    assert len(sites_one) == len(sites_two) == 1
    assert sites_one[0].position == sites_two[0].position
    assert sites_one[0].position.path.endswith("hdr.svh")
    leaves_one = [leaf_key(leaf) for leaf in leaves_of(sites_one[0].rhs)]
    assert leaves_one == [leaf_key(leaf) for leaf in leaves_of(sites_two[0].rhs)]
    assert all(key[0].endswith("hdr.svh") for key in leaves_one)
    assert set(leaves_one) <= compiled_keys([one, two], include_dirs=[str(tmp_path)])
    assert header.exists()


def test_a_header_included_twice_into_one_file_gives_two_sites_at_one_position(tmp_path: Path) -> None:
    write(tmp_path, "hdr.svh", HEADER)
    text = (
        'module m1; logic [7:0] x; logic [3:0] y; logic [3:0] out;\n`include "hdr.svh"\nendmodule\n'
        'module m2; logic [3:0] x; logic [3:0] y; logic [3:0] out;\n`include "hdr.svh"\nendmodule\n'
    )
    both = write(tmp_path, "both.sv", text)
    sites = sites_of(both)
    assert len(sites) == 2
    assert sites[0].position == sites[1].position
    assert compiled_keys([both], include_dirs=[str(tmp_path)]) >= {leaf_key(leaf) for leaf in leaves_of(sites[0].rhs)}


def test_a_macro_defined_in_a_header_and_used_in_a_file_keys_body_text_to_the_header(tmp_path: Path) -> None:
    write(tmp_path, "defs.svh", "`define SUM a + b\n")
    text = (
        '`include "defs.svh"\nmodule m;\n  logic [7:0] a; logic [3:0] b; logic [3:0] o1;\n  assign o1 = `SUM;\nendmodule\n'
    )
    path = write(tmp_path, "use.sv", text)
    (site,) = sites_of(path)
    leaves = leaves_of(site.rhs)
    assert [leaf.path.endswith("defs.svh") for leaf in leaves] == [True, True]
    assert all(leaf.call_site is not None and leaf.call_site[0].endswith("use.sv") for leaf in leaves)
    assert {leaf_key(leaf) for leaf in leaves} <= compiled_keys([path], include_dirs=[str(tmp_path)])
