"""The width record built for one file: slang compiling the file with the package files, for the walk rules."""
from __future__ import annotations

import hashlib
from pathlib import Path

from src.pkg.parser import file_width_record as module
from src.pkg.parser.file_width_record import WidthInputs, file_width_record


def _inputs(*paths: Path, run_id: str = "run") -> WidthInputs:
    return WidthInputs(tuple((str(path), hashlib.sha256(path.read_bytes()).hexdigest()) for path in paths), run_id)


def _write(path: Path, text: str) -> Path:
    path.write_bytes(text.encode("utf-8"))
    return path


def _width_of(record, path: Path, snippet: str, occurrence: int = 0) -> int | None:
    text = path.read_text(encoding="utf-8")
    start = -1
    for _ in range(occurrence + 1):
        start = text.index(snippet, start + 1)
    found = record.widths_at(path, start, start + len(snippet))
    return None if found is None else found.width


CONSTANTS = """
module top #(parameter N = 5, parameter logic [3:0] T = 4'd1, parameter [2:0] R = 3'd2)(input logic [7:0] a, output logic [4:0] o);
  typedef enum logic [3:0] {E0, E1} explicit_t;
  typedef enum {D0, D1} default_t;
  assign o[0] = a == E1;
  assign o[1] = a == D1;
  assign o[2] = a == N;
  assign o[3] = a == T;
  assign o[4] = a == R;
endmodule
"""


def _operand_width(record, path: Path, name: str) -> int | None:
    """The width the record gives the right operand written `name` in the line `== name;`."""
    return _width_at_token(record, path, f"a == {name};", name)


def _width_at_token(record, path: Path, line: str, token: str) -> int | None:
    text = path.read_text(encoding="utf-8")
    start = text.index(line) + line.index(token)
    found = record.widths_at(path, start, start + len(token))
    return None if found is None else found.width


def test_a_constant_with_a_declared_width_has_that_width(tmp_path: Path) -> None:
    path = _write(tmp_path / "top.sv", CONSTANTS)
    record = file_width_record(path, _inputs())

    assert _operand_width(record, path, "E1") == 4
    assert _operand_width(record, path, "T") == 4
    assert _operand_width(record, path, "R") == 3


def test_a_constant_with_no_declared_width_has_no_entry(tmp_path: Path) -> None:
    path = _write(tmp_path / "top.sv", CONSTANTS)
    record = file_width_record(path, _inputs())

    assert _operand_width(record, path, "D1") is None
    assert _operand_width(record, path, "N") is None


def test_a_package_constant_in_another_file_is_sized_when_the_package_file_is_given(tmp_path: Path) -> None:
    package = _write(tmp_path / "pk.sv", "package pk;\n  localparam logic [11:0] WIDE = 12'd5;\nendpackage\n")
    top = _write(tmp_path / "top.sv", "module top(input logic [7:0] a, output logic o);\n  assign o = a == pk::WIDE;\nendmodule\n")

    with_package = file_width_record(top, _inputs(package))
    without = file_width_record(top, _inputs())

    assert _width_of(with_package, top, "pk::WIDE") == 12
    assert _width_of(without, top, "pk::WIDE") is None


def test_a_package_file_is_its_own_record(tmp_path: Path) -> None:
    package = _write(tmp_path / "pk.sv", "package pk;\n  localparam logic [11:0] WIDE = 12'd5;\n  localparam int N = WIDE;\nendpackage\n")

    record = file_width_record(package, _inputs(package))

    assert record.error_count == 0


def test_the_package_files_are_parsed_once_for_every_file_built_with_them(tmp_path: Path) -> None:
    package = _write(tmp_path / "pk.sv", "package pk;\n  localparam logic [11:0] WIDE = 12'd5;\nendpackage\n")
    one = _write(tmp_path / "one.sv", "module one; logic [pk::WIDE-1:0] x; endmodule\n")
    two = _write(tmp_path / "two.sv", "module two; logic [pk::WIDE-1:0] y; endmodule\n")
    inputs = _inputs(package)

    file_width_record(one, inputs)
    first = module._memo[1]
    file_width_record(two, inputs)

    assert module._memo[1] is first


def test_an_edited_package_file_is_parsed_again(tmp_path: Path) -> None:
    package = _write(tmp_path / "pk.sv", "package pk;\n  localparam logic [11:0] WIDE = 12'd5;\nendpackage\n")
    top = _write(tmp_path / "top.sv", "module top(input logic [7:0] a, output logic o);\n  assign o = a == pk::WIDE;\nendmodule\n")

    before = file_width_record(top, _inputs(package))
    _write(package, "package pk;\n  localparam logic [15:0] WIDE = 16'd5;\nendpackage\n")
    after = file_width_record(top, _inputs(package))

    assert _width_of(before, top, "pk::WIDE") == 12
    assert _width_of(after, top, "pk::WIDE") == 16


def test_the_memo_is_rebuilt_after_a_bounded_number_of_files(tmp_path: Path, monkeypatch) -> None:
    package = _write(tmp_path / "pk.sv", "package pk;\n  localparam int W = 4;\nendpackage\n")
    top = _write(tmp_path / "top.sv", "module top; endmodule\n")
    monkeypatch.setattr(module, "_MAX_FILES_PER_MANAGER", 2)
    inputs = _inputs(package)

    file_width_record(top, inputs)
    first = module._memo[1]
    file_width_record(top, inputs)
    file_width_record(top, inputs)

    assert module._memo[1] is not first


def test_a_file_edited_between_two_runs_is_read_again(tmp_path: Path) -> None:
    top = _write(tmp_path / "top.sv", "module top(output logic [3:0] o); logic [3:0] v; assign o = v; endmodule\n")
    before = file_width_record(top, _inputs(run_id="one"))
    _write(top, "module top(output logic [3:0] o); logic [11:0] v; assign o = v[3:0]; endmodule\n")
    after = file_width_record(top, _inputs(run_id="two"))

    assert before.file_count == 1
    assert _width_of(after, top, "v[3:0]") == 4
