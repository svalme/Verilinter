"""The store maintenance commands: the `store` subcommand and the legacy maintenance flags of the lint command."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from ..analysis_store import AnalysisStore
from ..config import find_default_config, load_config


def run_legacy_store_maintenance(args: argparse.Namespace) -> int:
    if not args.store:
        print("Error: --store is required for store maintenance flags", file=sys.stderr)
        return 1

    store = AnalysisStore(Path(args.store))
    if args.prune_cache_days is not None:
        removed = store.prune_cache(older_than_days=args.prune_cache_days)
        print(f"Pruned {removed} cached file result(s) older than {args.prune_cache_days} day(s).")
    if args.prune_runs_keep is not None:
        removed = store.prune_runs(keep_last=args.prune_runs_keep)
        print(f"Pruned {removed} run(s), keeping the {args.prune_runs_keep} most recent.")
    if args.vacuum_store:
        store.vacuum()
        print("Vacuumed store.")
    return 0


def run_store_subcommand(store_args: argparse.Namespace) -> int:
    store_path_str = store_args.store
    if not store_path_str:
        default_cfg = find_default_config()
        if default_cfg:
            cfg = load_config(default_cfg)
            if cfg.store_path:
                store_path_str = str(cfg.store_path)

    if not store_path_str:
        print("Error: --store path is required (or must be configured in .verilinter.toml)", file=sys.stderr)
        return 1

    store = AnalysisStore(Path(store_path_str))
    action = store_args.store_action

    if action == "prune":
        removed = store.prune_cache(older_than_days=store_args.days)
        print(f"Pruned {removed} cached file result(s) older than {store_args.days} day(s).")
    elif action == "prune-runs":
        removed = store.prune_runs(keep_last=store_args.keep)
        print(f"Pruned {removed} run(s), keeping the {store_args.keep} most recent.")
    elif action == "vacuum":
        store.vacuum()
        print("Vacuumed store.")
    elif action == "status":
        stats = store.status()
        print(json.dumps(stats, indent=2))
    return 0
