"""The files the single-file fast path compiles: the changed ones, the non-module files, and everything instantiated below."""
from __future__ import annotations

from pathlib import Path

from src.pkg.combos_incremental import _compile_files
from src.pkg.elaboration.combos.interface_profile import FileProfile

PATHS = {name: Path(name) for name in ("top.sv", "mid.sv", "leaf.sv", "other.sv", "pkg.sv")}
FACTS = {
    "top.sv": {"eligible": True, "instantiated": ["mid"]},
    "mid.sv": {"eligible": True, "instantiated": ["leaf"]},
    "leaf.sv": {"eligible": True, "instantiated": []},
    "other.sv": {"eligible": True, "instantiated": ["leaf"]},
    "pkg.sv": {"eligible": False, "instantiated": []},
}
DECLARED_IN = {"top": "top.sv", "mid": "mid.sv", "leaf": "leaf.sv", "other": "other.sv"}


def profile(*instantiated: str) -> FileProfile:
    return FileProfile(True, "fingerprint", tuple(instantiated))


def test_every_module_below_the_changed_file_is_compiled_not_only_its_children() -> None:
    files = _compile_files(["top.sv"], FACTS, DECLARED_IN, PATHS, {"top.sv": profile("mid")})
    assert files == ["leaf.sv", "mid.sv", "pkg.sv", "top.sv"]


def test_a_file_that_nothing_below_the_changed_file_instantiates_is_left_out() -> None:
    files = _compile_files(["leaf.sv"], FACTS, DECLARED_IN, PATHS, {"leaf.sv": profile()})
    assert files == ["leaf.sv", "pkg.sv"]


def test_the_instantiations_of_the_changed_text_decide_not_the_stored_ones() -> None:
    files = _compile_files(["top.sv"], FACTS, DECLARED_IN, PATHS, {"top.sv": profile("other")})
    assert files == ["leaf.sv", "other.sv", "pkg.sv", "top.sv"]
