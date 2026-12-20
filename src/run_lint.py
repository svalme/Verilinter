"""The entry point of the command line.

The command itself lives in `pkg/cli/`. This module hands it the `analyze` function it holds, and keeps the names that tests and
callers import from here (`main`, `analyze`, `run`, `collect_paths`, the rule runners and the parse functions the pipeline reads
back from this module).
"""
from __future__ import annotations

import argparse

try:
    from src.pkg.cli.config_args import resolve_config
    from src.pkg.cli.arguments import build_lint_parser
    from src.pkg.cli.reports import build_reports
    from src.pkg.cli.run import main as run_command
    from src.pkg.config import LintConfig
    from src.pkg.pipeline.engine import (
        AnalysisResult,
        WorkerResult,
        analyze,
        collect_paths,
        run,
    )
    from src.pkg.parser.parse import extract_parse_diagnostics, file_uses_default_nettype_none, parse_file
    from src.pkg.rules.register_rules import module_rule_runner, rule_runner, symbol_rule_runner
    from src.pkg.walk.walker import Walker
except ImportError:
    from pkg.cli.config_args import resolve_config
    from pkg.cli.arguments import build_lint_parser
    from pkg.cli.reports import build_reports
    from pkg.cli.run import main as run_command
    from pkg.config import LintConfig
    from pkg.pipeline.engine import (
        AnalysisResult,
        WorkerResult,
        analyze,
        collect_paths,
        run,
    )
    from pkg.parser.parse import extract_parse_diagnostics, file_uses_default_nettype_none, parse_file
    from pkg.rules.register_rules import module_rule_runner, rule_runner, symbol_rule_runner
    from pkg.walk.walker import Walker

__all__ = [
    "AnalysisResult",
    "Walker",
    "WorkerResult",
    "analyze",
    "collect_paths",
    "extract_parse_diagnostics",
    "file_uses_default_nettype_none",
    "main",
    "module_rule_runner",
    "parse_file",
    "rule_runner",
    "run",
    "symbol_rule_runner",
]


def main(argv: list[str] | None = None) -> int:
    return run_command(argv, analyze)


def _build_lint_parser() -> argparse.ArgumentParser:
    return build_lint_parser(build_reports())


def _resolve_config(args: argparse.Namespace) -> LintConfig:
    return resolve_config(args)


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    """Helper kept for the test suites."""
    return _build_lint_parser().parse_args(argv)


if __name__ == "__main__":
    raise SystemExit(main())
