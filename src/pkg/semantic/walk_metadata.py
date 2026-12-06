"""Per-file walk metadata: current file, default_nettype state, deferred hierarchical uses, and walk event sinks."""
from __future__ import annotations

from typing import TYPE_CHECKING

from .models.reset_style_event import ResetStyleEvent
from .resolution import UnresolvedReference

if TYPE_CHECKING:
    from ..vocabulary.findings.location import Location
    from .scope import Scope


class WalkMetadata:
    """Holds per-file traversal context, deferred resolution queues, and walk-collected rule events."""

    def __init__(self) -> None:
        self.current_file: str | None = None
        self._file_default_nettype_none: dict[str, bool] = {}
        # (module_name, the reset the block states ("sync"|"async", with the signals it rests on) or silent, location,
        # the generate branches the block is in: branches of one construct are never built together)
        self.reset_style_events: list[ResetStyleEvent] = []
        self.pending_hierarchical_uses: list[tuple[Scope, list[str], str, Location | None, dict[str, object]]] = []
        self.unresolved_references: list[UnresolvedReference] = []  # names used with no declaration, in walk order

    def set_current_file(self, path: str) -> None:
        """Signal that a new file is about to be walked. Stamps all subsequent scopes."""
        self.current_file = path

    def set_current_file_default_nettype_none(self, enabled: bool) -> None:
        if self.current_file is None:
            raise RuntimeError("current_file must be set before default_nettype metadata")
        self._file_default_nettype_none[self.current_file] = enabled

    def current_file_uses_default_nettype_none(self) -> bool:
        if self.current_file is None:
            return False
        return self._file_default_nettype_none.get(self.current_file, False)

    def register_reset_style_event(self, event: ResetStyleEvent) -> None:
        """Record the reset a procedural block states (or that it is silent), and the generate branches it sits in,
        for `NO_MIXED_RESET_STYLE`."""
        self.reset_style_events.append(event)

    def record_hierarchical_use(
        self,
        scope: Scope,
        segments: list[str],
        member: str,
        location: Location | None,
        use_kwargs: dict[str, object],
    ) -> None:
        """Queue a read/write of `member` reached through the path `segments` written in `scope`.

        The path may name a block, instance, interface or module declared later in the file, so the use is
        applied by `resolve_hierarchical_uses` (`hierarchical_resolver.py`) once the whole file has been walked."""
        self.pending_hierarchical_uses.append((scope, segments, member, location, use_kwargs))
