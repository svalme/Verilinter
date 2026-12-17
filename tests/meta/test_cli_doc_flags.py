"""`docs/CLI.md` names exactly the options the command line has, and every report.

The options are read from the parsers (the lint command and the `store` subcommands), so adding a flag or a report without
documenting it, or documenting one that does not exist, fails here.
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path

from src.pkg.cli.arguments import build_lint_parser, build_store_parser
from src.pkg.cli.reports import build_reports

CLI_DOC = Path(__file__).resolve().parents[2] / "docs" / "CLI.md"


def _long_options(parser: argparse.ArgumentParser) -> set[str]:
    found: set[str] = set()
    for action in parser._actions:
        found.update(option for option in action.option_strings if option.startswith("--"))
        if isinstance(action, argparse._SubParsersAction):
            for subparser in action.choices.values():
                found |= _long_options(subparser)
    return found - {"--help"}


def _documented_options() -> set[str]:
    return set(re.findall(r"(?<![\w-])(--[a-z][a-z0-9-]*)", CLI_DOC.read_text(encoding="utf-8")))


def test_every_option_of_the_command_line_is_documented() -> None:
    options = _long_options(build_lint_parser(build_reports())) | _long_options(build_store_parser())

    assert sorted(options - _documented_options()) == []


def test_every_option_the_documentation_names_exists() -> None:
    options = _long_options(build_lint_parser(build_reports())) | _long_options(build_store_parser())

    assert sorted(_documented_options() - options) == []


def test_every_report_is_documented_with_its_own_section() -> None:
    text = CLI_DOC.read_text(encoding="utf-8")

    assert [report.name for report in build_reports() if f"### `--report {report.name}`" not in text] == []


def test_the_report_choices_are_the_registered_reports() -> None:
    parser = build_lint_parser(build_reports())
    choices = next(action.choices for action in parser._actions if action.dest == "report")

    assert list(choices) == [report.name for report in build_reports()]
