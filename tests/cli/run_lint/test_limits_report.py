"""`--report limits` lists what the analysis did not check; a normal run writes one line when there is something to list.

The gaps are not findings: they are not in the diagnostics, in the JSON or SARIF, in the run summary or in the exit code.
"""
from __future__ import annotations

import json
from pathlib import Path

from src.pkg.cli.limits_text import limits_note, render_limits_report
from src.pkg.elaboration.limits.analysis_limits import AnalysisLimits
from src.pkg.vocabulary.expressions.constant_unknown_reason import ConstantUnknownReason
from src.run_lint import main

HOLDER = """module holder #(parameter bit EN = 1'b0) (input logic [3:0] a_i, output logic [3:0] y_o);
  if (EN) begin : g_on
    assign y_o = a_i[6];
  end else begin : g_off
    assign y_o = a_i;
  end
endmodule
module dead (input logic [3:0] a_i, output logic [3:0] y_o);
  assign y_o = a_i;
endmodule
module top (input logic [3:0] a_i, output logic [3:0] y_o);
  holder u_h (.a_i(a_i), .y_o(y_o));
  if (1'b0) begin : g_dead
    dead u_d (.a_i(a_i), .y_o());
  end
endmodule
"""

PLAIN = """module plain (input logic [3:0] a_i, output logic [3:0] y_o);
  assign y_o = a_i;
endmodule
"""


def _write(tmp_path: Path, text: str, name: str = "design.sv") -> Path:
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def test_the_report_lists_the_modules_with_no_instance_and_the_places_not_checked(tmp_path: Path, capsys) -> None:
    path = _write(tmp_path, HOLDER)

    main(["--report", "limits", str(path)])
    out = capsys.readouterr().out

    assert "Modules with no elaborated instance (1)" in out
    assert "module 'dead'" in out
    assert "Places not checked" in out
    assert "design.sv:3 module 'holder'" in out


def test_the_report_replaces_the_findings_and_the_run_summary(tmp_path: Path, capsys) -> None:
    path = _write(tmp_path, HOLDER)

    main(["--report", "limits", str(path)])
    captured = capsys.readouterr()

    assert "[WARNING]" not in captured.out
    assert "Verilinter 0.1.0" not in captured.err
    assert "note: checks skipped for" not in captured.err


def test_a_design_with_no_gap_says_so(tmp_path: Path, capsys) -> None:
    path = _write(tmp_path, PLAIN)

    main(["--report", "limits", str(path)])

    assert capsys.readouterr().out.startswith("No analysis limits")


def test_a_normal_run_writes_one_line_after_the_summary_when_there_is_a_gap(tmp_path: Path, capsys) -> None:
    path = _write(tmp_path, HOLDER)

    main([str(path)])
    lines = capsys.readouterr().err.splitlines()

    assert lines[0].startswith("Verilinter 0.1.0")
    assert lines[1] == "note: checks skipped for 1 unelaborated module and inactive branches in 2 modules; run --report limits for details"
    assert len(lines) == 2


def test_a_normal_run_with_no_gap_writes_no_line(tmp_path: Path, capsys) -> None:
    path = _write(tmp_path, PLAIN)

    main([str(path)])

    assert "analysis limits" not in capsys.readouterr().err


def test_the_gaps_are_in_no_format_of_the_findings(tmp_path: Path, capsys) -> None:
    path = _write(tmp_path, HOLDER)

    main(["--format", "json", str(path)])
    captured = capsys.readouterr()
    codes = {d["code"] for d in json.loads(captured.out)} if isinstance(json.loads(captured.out), list) else set()

    assert "MODULE_NOT_ELABORATED" not in captured.out
    assert "ELABORATION_LIMIT" not in captured.out
    assert not codes & {"MODULE_NOT_ELABORATED", "ELABORATION_LIMIT"}
    assert "note: checks skipped for" in captured.err


def test_the_gaps_do_not_change_the_exit_code(tmp_path: Path) -> None:
    gap = _write(tmp_path, HOLDER, "a.sv")
    plain = _write(tmp_path, PLAIN, "b.sv")

    assert main(["--fail-on-warning", str(gap), "--rule", "NO_LATCH_IN_ALWAYS_COMB"]) == main(
        ["--fail-on-warning", str(plain), "--rule", "NO_LATCH_IN_ALWAYS_COMB"]
    )


def test_the_note_counts_each_kind_and_agrees_in_number() -> None:
    limits = AnalysisLimits(
        unelaborated_modules=(("a", "f.sv", 1, 1, ConstantUnknownReason.NO_ELABORATED_INSTANCE), ("b", "f.sv", 5, 1, ConstantUnknownReason.NO_INSTANCE)),
        capped_modules=(("c", "f.sv", 9, 1),),
        capped_loops=(("g", "f.sv", 12, 1),),
        skipped_places=(("a", "f.sv", 3), ("a", "f.sv", 4), ("b", "f.sv", 6)),
        outside_places=(("p.sv", 2),),
    )

    assert limits_note(limits) == (
        "note: checks skipped for 2 unelaborated modules, parameter combinations in 1 module (per-module limit), generate loops" + chr(10)
        + "      in 1 module (expansion limit), inactive branches in 2 modules, and code outside modules in 1 file;" + chr(10)
        + "      run --report limits for details\n"
    )
    assert limits_note(AnalysisLimits()) == ""


def test_the_report_lists_every_gap_in_a_fixed_order() -> None:
    limits = AnalysisLimits(
        unelaborated_modules=(("a", "f.sv", 1, 1, ConstantUnknownReason.NO_ELABORATED_INSTANCE),),
        capped_modules=(("c", "f.sv", 9, 2),),
        capped_loops=(("g", "f.sv", 12, 3),),
        skipped_places=(("a", "f.sv", 3), ("b", "g.sv", 6)),
        outside_places=(("p.sv", 2), ("p.sv", 7)),
    )

    text = render_limits_report(limits)

    assert (
        text.index("Modules with no elaborated instance (1)")
        < text.index("Modules at the per-module parameter limit (1)")
        < text.index("Modules with generate loops past the expansion limit (1)")
        < text.index("Places not checked (2 in 2 modules)")
        < text.index("Places outside any module (2 in 1 file)")
    )
    assert "  p.sv:7\n" in text
    assert "  f.sv:9:2 module 'c'" in text
    assert "  f.sv:12:3 module 'g'" in text
    assert "  g.sv:6 module 'b'" in text


PACKAGE = """package p;
  function automatic logic f(input logic [3:0] v, input int n);
    logic [3:0] w;
    w = v;
    if (n == 2) return w[2];
    return 1'b0;
  endfunction
endpackage
"""


def test_the_report_lists_the_places_outside_every_module(tmp_path: Path, capsys) -> None:
    path = _write(tmp_path, PACKAGE + PLAIN, "pkg_and_module.sv")

    main(["--report", "limits", str(path)])
    out = capsys.readouterr().out

    assert "Places outside any module (2 in 1 file)" in out
    assert f"  {path}:4" in out and f"  {path}:5" in out


def test_a_normal_run_counts_the_places_outside_every_module(tmp_path: Path, capsys) -> None:
    path = _write(tmp_path, PACKAGE + PLAIN, "pkg_and_module.sv")

    main([str(path)])

    assert "note: checks skipped for code outside modules in 1 file; run --report limits for details" in capsys.readouterr().err


def test_the_note_counts_modules_and_files_not_places() -> None:
    limits = AnalysisLimits(
        skipped_places=tuple(("busy", "f.sv", line) for line in range(1, 40)),
        outside_places=tuple(("p.sv", line) for line in range(1, 30)),
    )

    note = limits_note(limits)

    assert note == (
        "note: checks skipped for inactive branches in 1 module and code outside modules in 1 file;" + chr(10)
        + "      run --report limits for details" + chr(10)
    )
    assert "39" not in note and "29" not in note


def test_each_module_with_no_elaborated_instance_says_why() -> None:
    limits = AnalysisLimits(
        unelaborated_modules=(
            ("a", "f.sv", 1, 1, ConstantUnknownReason.NO_ELABORATED_INSTANCE),
            ("b", "f.sv", 5, 1, ConstantUnknownReason.NO_INSTANCE),
        ),
    )

    text = render_limits_report(limits)

    assert "  f.sv:1:1 module 'a' (instantiated only in places no instance elaborates)" in text
    assert "  f.sv:5:1 module 'b' (a parameter has no default and nothing instantiates the module)" in text
