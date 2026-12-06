"""How elaboration parses, width records, and body walks grow with design structure.

Each test builds one synthetic design at three sizes (n, 2n, 4n) that differ only in the named quantity, runs one cold
analysis, and checks the call-count relation across sizes. For body-walk deduplication, the repeated module (`mid`)
instantiates four leaf modules so the stable method `elaborated_widths.py:_add_instance` directly distinguishes walking
`mid` once (+1 outer instance per added unit) from walking it every time (+5 instances per added unit), without relying
on the nested `callback` closure inside `_walk`.
"""
from __future__ import annotations

from pathlib import Path

from src.pkg.engine import analyze
from tests.support.designs import (
    generate_loop_instances,
    module_chain,
    modules_in_one_file,
    non_width_parameter_instances,
    width_parameter_instances,
)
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


def test_parsing_and_width_records_do_not_grow_with_modules_in_one_file(tmp_path: Path) -> None:
    # file parses and per-file / whole-set width record builds depend on the number of files, not modules declared in one
    names = [
        "slang:fromFile",
        "file_width_record.py:file_width_record",
        "elaborated_widths.py:build_from_trees",
    ]
    four, eight, sixteen = (
        _analyze_counts(tmp_path / f"n{n}", {"design.sv": modules_in_one_file(n)}, names) for n in (4, 8, 16)
    )

    for name in names:
        assert four[name] > 0, (name, four[name])
        assert four[name] == eight[name] == sixteen[name], (name, four[name], eight[name], sixteen[name])


def test_index_independent_generate_loop_walks_instantiated_body_once(tmp_path: Path) -> None:
    # each added iteration queues `mid`'s body key and records its outer instance once; `mid`'s four child instances are
    # walked and recorded once regardless of iteration count
    names = ["elaborated_widths.py:_add_instance", "elaborated_widths.py:_body_key"]
    four, eight, sixteen = (
        _analyze_counts(tmp_path / f"n{n}", generate_loop_instances(n, leaves_per_mid=4), names) for n in (4, 8, 16)
    )

    for name in names:
        assert eight[name] - four[name] == 4, (name, four[name], eight[name], sixteen[name])
        assert sixteen[name] - eight[name] == 8, (name, four[name], eight[name], sixteen[name])


def test_module_chain_walks_one_body_per_level(tmp_path: Path) -> None:
    # a chain of depth `n` has `n` distinct bodies and `n - 1` links: adding levels adds one recorded instance per level
    # and two body-key checks per level (one in the per-file width record and one in the whole-set record)
    names = ["elaborated_widths.py:_body_key", "elaborated_widths.py:_add_instance"]
    four, eight, sixteen = (
        _analyze_counts(tmp_path / f"n{n}", {"chain.sv": module_chain(n)}, names) for n in (4, 8, 16)
    )

    for name in names:
        assert sixteen[name] - eight[name] == 2 * (eight[name] - four[name]), (
            name,
            four[name],
            eight[name],
            sixteen[name],
        )
    assert eight["elaborated_widths.py:_add_instance"] - four["elaborated_widths.py:_add_instance"] == 4
    assert sixteen["elaborated_widths.py:_add_instance"] - eight["elaborated_widths.py:_add_instance"] == 8
    assert eight["elaborated_widths.py:_body_key"] - four["elaborated_widths.py:_body_key"] == 8
    assert sixteen["elaborated_widths.py:_body_key"] - eight["elaborated_widths.py:_body_key"] == 16


def test_instances_varying_in_a_non_width_parameter_walk_the_body_once(tmp_path: Path) -> None:
    # instances differing only in a non-width parameter (`ID`) share one body walk (`mid`'s four child instances are
    # recorded once, so each outer instance adds 1), whereas instances differing in a width-affecting parameter (`W`)
    # walk each body separately (each outer instance adds 1 + 4 = 5)
    names = ["elaborated_widths.py:_add_instance", "elaborated_widths.py:_body_key"]
    non_width = {
        n: _analyze_counts(tmp_path / f"nw_{n}", non_width_parameter_instances(n, leaves_per_mid=4), names)
        for n in (4, 8, 16)
    }
    width = {
        n: _analyze_counts(tmp_path / f"w_{n}", width_parameter_instances(n, leaves_per_mid=4), names)
        for n in (4, 8, 16)
    }

    for name in names:
        nw_4, nw_8, nw_16 = (non_width[n][name] for n in (4, 8, 16))
        w_4, w_8, w_16 = (width[n][name] for n in (4, 8, 16))
        assert nw_8 - nw_4 == 4 and nw_16 - nw_8 == 8, (name, nw_4, nw_8, nw_16)
        assert w_8 - w_4 == 20 and w_16 - w_8 == 40, (name, w_4, w_8, w_16)
        assert nw_4 < w_4 and nw_8 < w_8 and nw_16 < w_16, (name, (nw_4, nw_8, nw_16), (w_4, w_8, w_16))
