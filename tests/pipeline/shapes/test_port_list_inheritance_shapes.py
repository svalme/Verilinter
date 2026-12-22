"""Shape test for the ports of one ANSI port list that omit their direction or type.

A port that states no direction or type takes them from the nearest earlier port that does (`input logic a, b`: `b`). Answering
that for each port by a scan of the ports before it costs `n * n / 2` steps for a list of `n` ports. The list is passed over once
and each port reads its answer, so the checks of an explicit direction (`_explicit_port_direction`, one per port per pass) grow
with `n`.
"""
from __future__ import annotations

from pathlib import Path

from src.pkg.pipeline.engine import analyze
from tests.support.pass_counting import count_calls

COUNTED = "declarators.py:_explicit_port_direction"


def _ports_design(ports: int) -> str:
    names = ", ".join(f"a{index}" for index in range(ports))
    return f"module m (input logic {names}, output logic y);\n  assign y = a0;\nendmodule\n"


def _direction_checks(root: Path, ports: int) -> int:
    path = root / f"ports_{ports}.sv"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(_ports_design(ports).encode("utf-8"))
    return count_calls(lambda: analyze([path], jobs=1, use_cache=False), [COUNTED])[COUNTED]


def test_the_ports_of_one_list_are_not_scanned_again_for_each_port(tmp_path: Path) -> None:
    # the work must grow linearly with the number of ports, not as ports times ports
    sixteen, thirty_two, sixty_four = (_direction_checks(tmp_path, ports) for ports in (16, 32, 64))

    assert sixty_four - thirty_two == 2 * (thirty_two - sixteen), (sixteen, thirty_two, sixty_four)
