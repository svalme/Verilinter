"""How port-connection resolution and package scanning grow with ports and package declarations."""
from __future__ import annotations

from pathlib import Path

from src.pkg.engine import analyze
from tests.support.designs import instance_port_connections, package_declarations
from tests.support.pass_counting import count_calls


def _write(root: Path, files: dict[str, str]) -> list[Path]:
    root.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []
    for name, text in files.items():
        path = root / name
        path.write_bytes(text.encode("utf-8"))
        paths.append(path)
    return paths


def _analyze_counts(root: Path, files: dict[str, str], names: list[str]) -> dict[str, int]:
    paths = _write(root, files)
    return count_calls(lambda: analyze(paths, jobs=1, use_cache=False), names)


def test_port_connection_work_grows_linearly_with_ports_of_one_instance(tmp_path: Path) -> None:
    # one instance stays one instance-level call regardless of port count; per-port recording and matching grow linearly
    # with the number of ports (no quadratic port-to-connection rescan)
    per_instance = [
        "elaborated_widths.py:_add_instance",
        "connection_records.py:build_connection_records",
        "connection_records.py:_with_elaborated_widths",
    ]
    exact_per_port = [
        "elaborated_widths.py:_connected_width",
        "elaborated_widths.py:connection_widths",
        "connection_records.py:_record",
        "connection_records.py:_on_pair",
    ]
    linear_per_port = ["port_connection.py:get"]
    names = [*per_instance, *exact_per_port, *linear_per_port]

    four, eight, sixteen = (
        _analyze_counts(tmp_path / f"n{n}", instance_port_connections(n), names) for n in (4, 8, 16)
    )

    for name in per_instance:
        assert four[name] > 0, (name, four[name])
        assert four[name] == eight[name] == sixteen[name], (name, four[name], eight[name], sixteen[name])

    for name in exact_per_port:
        assert eight[name] - four[name] == 4, (name, four[name], eight[name], sixteen[name])
        assert sixteen[name] - eight[name] == 8, (name, four[name], eight[name], sixteen[name])

    for name in linear_per_port:
        assert eight[name] > four[name], (name, four[name], eight[name])
        assert sixteen[name] - eight[name] == 2 * (eight[name] - four[name]), (
            name,
            four[name],
            eight[name],
            sixteen[name],
        )


def test_package_parses_stay_constant_and_walk_grows_linearly_with_declarations(tmp_path: Path) -> None:
    # adding declarations to one package does not re-parse the package file or repeat the package scan; symbol
    # declaration and definition work grows linearly with declaration count
    constant = [
        "slang:fromFile",
        "prescans.py:scan_packages",
        "package_registry.py:record_packages_from_symbol_table",
    ]
    linear = [
        "declarator_handler.py:update_context",
        "scope.py:define",
    ]
    names = [*constant, *linear]

    eight, sixteen, thirty_two = (
        _analyze_counts(tmp_path / f"n{n}", package_declarations(n), names) for n in (8, 16, 32)
    )

    for name in constant:
        assert eight[name] > 0, (name, eight[name])
        assert eight[name] == sixteen[name] == thirty_two[name], (name, eight[name], sixteen[name], thirty_two[name])

    for name in linear:
        assert sixteen[name] > eight[name], (name, eight[name], sixteen[name])
        assert thirty_two[name] - sixteen[name] == 2 * (sixteen[name] - eight[name]), (
            name,
            eight[name],
            sixteen[name],
            thirty_two[name],
        )
