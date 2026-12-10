"""The whole-set judgments that module rules read, kept apart from the symbols and scopes of the symbol table."""
from __future__ import annotations

from typing import Any


class Stage2Records:
    """What a run judged across the whole file set. `assignments` is None when no enabled rule declares that it reads
    the judgments of the assignment sites, so a rule that reads it without declaring it stops the analysis."""

    def __init__(self) -> None:
        self.assignments: Any | None = None
        # True when the run left the judgments out because no enabled rule declares `needs_assignment_judgments`: a rule
        # that reads them then stops the analysis (`UndeclaredRecordRead`). A table built any other way (a run of
        # in-memory trees, a test) holds none, and the rules that read them report nothing.
        self.assignments_skipped = False
