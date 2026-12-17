"""The argument parsers of the command line: the lint command (with its legacy store flags) and the `store` subcommand.

The choices of `--report` and their help text come from the reports the caller passes, so the parser does not name a report.
"""
from __future__ import annotations

import argparse
from collections.abc import Sequence

from ..config import OutputFormat
from ..rules.profiles import available_rule_profiles
from .reports import Report


def build_lint_parser(reports: Sequence[Report]) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="verilinter",
        description="SystemVerilog static analyzer",
        fromfile_prefix_chars="@",
    )
    parser.add_argument(
        "paths",
        nargs="*",
        help="Verilog/SystemVerilog source files or directories",
    )
    parser.add_argument(
        "--exclude",
        action="append",
        metavar="PATTERN",
        help="skip files matching this glob pattern (matched from the right, "
        "e.g. '*_tb.v' or 'dhrystone/*'); repeat to exclude multiple",
    )
    parser.add_argument(
        "--include-dir",
        "-I",
        action="append",
        metavar="DIR",
        help="search this directory to resolve an `include compiler directive "
        "that references a header outside the source file's own directory "
        "(e.g. a vendored shared macro/assertion header); repeat for multiple",
    )
    parser.add_argument(
        "--jobs",
        "-j",
        type=int,
        default=None,
        metavar="N",
        help="number of worker processes to lint with",
    )
    parser.add_argument(
        "--profile",
        choices=available_rule_profiles(),
        help="built-in rule profile to enable",
    )
    parser.add_argument(
        "--rule",
        action="append",
        dest="rules",
        help="enable only the given rule code; repeat to allow multiple",
    )
    parser.add_argument(
        "--category",
        action="append",
        dest="categories",
        help="enable only the given rule category; repeat to allow multiple",
    )
    parser.add_argument(
        "-D",
        "--define",
        action="append",
        dest="defines",
        metavar="NAME[=VALUE]",
        help="define a preprocessor macro; repeat to allow multiple",
    )
    parser.add_argument(
        "--format",
        choices=[str(output_format) for output_format in OutputFormat],
        dest="fmt",
        default=None,
        help="render diagnostics as plain text, json, or sarif",
    )
    parser.add_argument(
        "-o",
        "--output",
        metavar="FILE",
        help="write output directly to the specified file in UTF-8 instead of stdout",
    )
    parser.add_argument(
        "--config",
        help="path to a .verilinter.toml configuration file",
    )
    parser.add_argument(
        "--severity",
        action="append",
        help="override severity for a rule, e.g. NO_SELF_ASSIGNMENT=error",
    )
    parser.add_argument(
        "--baseline",
        help="path to a JSON baseline file used to suppress known diagnostics",
    )
    parser.add_argument(
        "--write-baseline",
        help="write the current diagnostics to a baseline JSON file and exit",
    )
    parser.add_argument(
        "--report",
        choices=[report.name for report in reports],
        help="print a report instead of diagnostics: " + "; ".join(f"{report.name}: {report.help}" for report in reports),
    )
    parser.add_argument(
        "--store",
        help="path to a local SQLite analysis store",
    )
    parser.add_argument(
        "--no-cache",
        action="store_true",
        help="disable reuse of cached per-file analysis results from the local store",
    )
    parser.add_argument(
        "--fail-on-error",
        action="store_true",
        help="exit with non-zero status code if any unsuppressed error-severity diagnostics exist",
    )
    parser.add_argument(
        "--fail-on-warning",
        action="store_true",
        help="exit with non-zero status code if any unsuppressed warning- or error-severity diagnostics exist",
    )
    parser.add_argument(
        "--exit-zero",
        action="store_true",
        help="always exit with status code 0 unless an unhandled error occurs",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="enable verbose output, including analysis truncation and depth ceiling logs",
    )

    # Backward-compatible legacy store maintenance flags on top-level parser
    parser.add_argument(
        "--prune-cache-days",
        type=int,
        metavar="N",
        help="(Legacy) delete cached per-file results older than N days from --store, then exit",
    )
    parser.add_argument(
        "--prune-runs-keep",
        type=int,
        metavar="N",
        help="(Legacy) keep only the N most recently recorded runs in --store, deleting the rest, then exit",
    )
    parser.add_argument(
        "--vacuum-store",
        action="store_true",
        help="(Legacy) reclaim disk space in --store after pruning, then exit",
    )
    return parser


def build_store_parser() -> argparse.ArgumentParser:
    common_parser = argparse.ArgumentParser(add_help=False)
    common_parser.add_argument(
        "--store",
        help="path to the SQLite store database",
    )

    parser = argparse.ArgumentParser(
        prog="verilinter store",
        description="Manage the local SQLite analysis store",
        parents=[common_parser],
    )
    subparsers = parser.add_subparsers(dest="store_action", required=True)

    prune_parser = subparsers.add_parser(
        "prune",
        parents=[common_parser],
        help="prune cached file analysis records older than specified days",
    )
    prune_parser.add_argument(
        "--days",
        type=int,
        required=True,
        metavar="N",
        help="delete cache records older than N days",
    )

    runs_parser = subparsers.add_parser(
        "prune-runs",
        parents=[common_parser],
        help="prune historical run records, keeping only the most recent N",
    )
    runs_parser.add_argument(
        "--keep",
        type=int,
        required=True,
        metavar="N",
        help="number of recent runs to keep",
    )

    subparsers.add_parser("vacuum", parents=[common_parser], help="reclaim unused disk space in the store")
    subparsers.add_parser("status", parents=[common_parser], help="display store statistics and storage metrics")
    return parser
