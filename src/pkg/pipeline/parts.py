"""The functions the pipeline calls to read and walk a file, as one value that a caller can replace.

`LintPipeline` takes a `PipelineParts`; the scans, the workers and the per-file walk read it instead of looking the functions up
in a module. A test that needs a different parse or walk (a counting parse, a fake tree) builds its own and hands it to
`analyze` or `run`; nothing else is patched. A run with other parts is sequential, because a function defined in a test cannot
be sent to a worker process.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from ..parser.parse import file_uses_default_nettype_none, parse_file
from ..walk.walker import Walker


@dataclass(frozen=True)
class PipelineParts:
    walker: Callable[[Any], Any] = Walker  # builds the walker from the handler dispatch
    parse_file: Callable[..., Any] = parse_file
    file_uses_default_nettype_none: Callable[[Any], bool] = file_uses_default_nettype_none


DEFAULT_PARTS = PipelineParts()
