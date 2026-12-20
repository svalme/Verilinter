"""The stored form of the per-module combinations: slices by declaring file, a path table and a hash without instances."""
from __future__ import annotations

import json
from pathlib import Path

from src.pkg.elaboration.combos.slices import decode_slice, declaring_file, encode_slice, modules_by_file
from src.pkg.elaboration.width_walker import build_elaborated_widths
from tests.elaboration.test_module_combos import PARAMETERIZED
from tests.support.width_site_helpers import leaves_of, sites_of, write


def record_of(*paths: Path, **options: object):
    record = build_elaborated_widths(list(paths), with_combos=True, **options).combos
    assert record is not None
    return record


def test_modules_are_grouped_by_the_file_that_declares_them(tmp_path: Path) -> None:
    one = write(tmp_path, "one.sv", "module one(input logic [3:0] a, output logic [3:0] c); assign c = a; endmodule\n")
    two = write(tmp_path, "two.sv", "module two(input logic [3:0] a, output logic [3:0] c); one u(.a(a), .c(c)); endmodule\n")
    grouped = modules_by_file(record_of(one, two))
    assert {Path(path).name: sorted(key.name for key in modules) for path, modules in grouped.items()} == {
        "one.sv": ["one"],
        "two.sv": ["two"],
    }


def test_a_slice_round_trips(tmp_path: Path) -> None:
    record = record_of(write(tmp_path, "p.sv", PARAMETERIZED))
    for modules in modules_by_file(record).values():
        payload, slice_hash = encode_slice(modules)
        again = decode_slice(json.loads(json.dumps(payload)))
        assert encode_slice(again) == (payload, slice_hash)


def test_a_stored_entry_keeps_the_reason_it_has_no_constant(tmp_path: Path) -> None:
    (modules,) = modules_by_file(record_of(write(tmp_path, "p.sv", PARAMETERIZED))).values()
    payload, _ = encode_slice(modules)
    again = decode_slice(json.loads(json.dumps(payload)))
    reasons = {
        entry.missing
        for found in again.values()
        for combination in found.combinations
        for entries in combination.scopes.values()
        for entry in entries.values()
        if entry is not None and entry.constant is None
    }
    assert reasons and None not in reasons


def test_every_path_is_written_once_in_a_slice(tmp_path: Path) -> None:
    record = record_of(write(tmp_path, "p.sv", PARAMETERIZED))
    (modules,) = modules_by_file(record).values()
    payload, _ = encode_slice(modules)
    assert len(payload["paths"]) == 1
    assert str(tmp_path).lower().replace("\\", "/") not in json.dumps(payload["modules"]).lower().replace("\\\\", "/")


def test_the_hash_ignores_instances_and_follows_combinations(tmp_path: Path) -> None:
    def hash_of(text: str) -> str:
        (modules,) = modules_by_file(record_of(write(tmp_path, "p.sv", text))).values()
        return encode_slice({key: found for key, found in modules.items() if key.name == "leaf"})[1]

    more = PARAMETERIZED.replace(
        "  leaf #(.N(8)) u_large2(.a(a8), .c(c8));\n", "  leaf #(.N(8)) u_large2(.a(a8), .c(c8));\n  leaf #(.N(8)) u_large3(.a(a8), .c(c8));\n"
    )
    assert hash_of(PARAMETERIZED) == hash_of(more)
    assert hash_of(PARAMETERIZED) != hash_of(PARAMETERIZED.replace(".N(8)", ".N(6)"))


def test_only_the_wanted_expressions_are_stored(tmp_path: Path) -> None:
    path = write(tmp_path, "p.sv", PARAMETERIZED)
    record = record_of(path)
    (modules,) = modules_by_file(record).values()
    full, _ = encode_slice(modules)
    wanted = {}
    for site in sites_of(path):
        keys = wanted.setdefault(site.module, set())
        for shape in (site.lhs, site.rhs):
            for leaf in leaves_of(shape):
                keys.update(key for key in record.modules[site.module].combinations[0].scopes[""] if key[0].start == leaf.span[0] and key[1] == leaf.is_name)
    narrow, _ = encode_slice(modules, wanted)
    assert len(json.dumps(narrow)) < len(json.dumps(full))
    stored = decode_slice(narrow)
    leaf_module = next(key for key in stored if key.name == "leaf")
    assert all(len(entries) <= 3 for combination in stored[leaf_module].combinations for entries in combination.scopes.values())
    assert [len(found.instances) for found in stored.values()] == [len(found.instances) for found in modules.values()]


def test_a_module_written_by_a_macro_belongs_to_the_file_of_the_macro_use(tmp_path: Path) -> None:
    text = "`define MK(n) module n(output logic y); assign y = 1'b0; endmodule\n`MK(made)\nmodule top; logic y; made u(.y(y)); endmodule\n"
    path = write(tmp_path, "m.sv", text)
    keys = [key for modules in modules_by_file(record_of(path)).values() for key in modules]
    assert {key.name for key in keys} == {"made", "top"}
    assert {Path(declaring_file(key)).name for key in keys} == {"m.sv"}


def test_a_stored_slice_that_is_not_one_is_refused() -> None:
    import pytest

    with pytest.raises(ValueError):
        decode_slice({"paths": [], "modules": [{"module": ["m"], "combos": []}]})
    with pytest.raises(ValueError):
        decode_slice({"nothing": 1})
