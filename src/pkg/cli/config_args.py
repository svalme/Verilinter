"""The configuration of a run: the configuration file merged with the flags of the command line."""
from __future__ import annotations

import argparse
from pathlib import Path

from ..config import LintConfig, config_from_cli, find_default_config, load_config, merge_config


def resolve_config(args: argparse.Namespace) -> LintConfig:
    config = LintConfig()
    config_path: Path | None = None

    if getattr(args, "config", None):
        config_path = Path(args.config).resolve()
    else:
        config_path = find_default_config()

    if config_path is not None:
        config = merge_config(config, load_config(config_path))

    cli_config = config_from_cli(
        profile=getattr(args, "profile", None),
        rules=getattr(args, "rules", None),
        categories=getattr(args, "categories", None),
        defines=getattr(args, "defines", None),
        fmt=getattr(args, "fmt", None),
        jobs=getattr(args, "jobs", None),
        severity=getattr(args, "severity", None),
        baseline=getattr(args, "baseline", None),
        store=getattr(args, "store", None),
        no_cache=getattr(args, "no_cache", False),
        output=getattr(args, "output", None),
        fail_on_error=getattr(args, "fail_on_error", False),
        fail_on_warning=getattr(args, "fail_on_warning", False),
        exit_zero=getattr(args, "exit_zero", False),
        verbose=getattr(args, "verbose", False),
    )
    return merge_config(config, cli_config)
