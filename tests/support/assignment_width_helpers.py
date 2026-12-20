"""Helpers shared by the assignment width rule tests."""
from pathlib import Path
import tempfile

from src.pkg.pipeline.engine import analyze
from src.pkg.handlers.register_handlers import *
from src.pkg.vocabulary.findings.rule_selection import RuleSelection


def _diagnostics(code: str, rule_code: str) -> list[dict]:
    """The findings of `rule_code` on `code` written to a file and analyzed as a whole set (the assignment width rules
    judge each site in every instance of the set)."""
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "case.sv"
        path.write_bytes(code.encode("utf-8"))
        result = analyze([path], jobs=1, use_cache=False, rule_selection=RuleSelection(enabled_codes=frozenset([rule_code])))
    return [d for d in result.diagnostics if d["code"] == rule_code]
