from src.pkg.rules.unused_and_dead_code.unused_naming import is_intentionally_unused
from src.pkg.semantic.symbol import Symbol


def test_intentionally_unused_matches_unused_marker_case_insensitively() -> None:
    assert is_intentionally_unused(Symbol(name="unused_sig", kind="variable"))
    assert is_intentionally_unused(Symbol(name="data_UNUSED", kind="variable"))
    assert not is_intentionally_unused(Symbol(name="valid_data", kind="variable"))
