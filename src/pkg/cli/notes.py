"""The lines a run writes to `stderr` besides its output, and when each is written.

Two kinds, because the order and the visibility differ: the lines that report a limit the analysis hit are written as soon as the
analysis ends (before `--write-baseline` returns, and whatever `--report` asks for); the summary and the report notes are written
after the output, and only by a normal run, because `--report` replaces the findings they describe.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import TextIO

from ..pipeline.engine import AnalysisResult


@dataclass
class Notes:
    always: list[str] = field(default_factory=list)
    normal_run: list[str] = field(default_factory=list)

    def write_always(self, stream: TextIO) -> None:
        stream.write("".join(self.always))
        self.always.clear()

    def write_normal_run(self, stream: TextIO) -> None:
        stream.write("".join(self.normal_run))
        self.normal_run.clear()


def truncation_notes(analysis: AnalysisResult, verbose: bool) -> list[str]:
    """The warning about the depth limit of a syntax traversal: one line, or one line for each truncation with `verbose`."""
    truncations = getattr(analysis, "truncations", None)
    if not truncations:
        return []
    if not verbose:
        return [f"warning: analysis depth limit reached for {len(truncations)} AST traversal(s); rerun with -v/--verbose for details\n"]
    lines = []
    for truncation in truncations:
        place = [str(truncation["file"])] if truncation.get("file") else []
        if truncation.get("line"):
            place.append(str(truncation["line"]))
            if truncation.get("col"):
                place.append(str(truncation["col"]))
        where = f" at {':'.join(place)}" if place else ""
        lines.append(
            f"warning: [TRUNCATION] {truncation['reason']} reached during query '{truncation['query_name']}'{where} "
            f"(depth={truncation['depth']}, limit={truncation['limit']})\n"
        )
    return lines
