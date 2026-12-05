"""The reset a clocked procedural block has: one in its sensitivity list, or one it tests only on its clock edge."""
from __future__ import annotations

from enum import StrEnum


class ResetStyle(StrEnum):
    """The values are the strings the records have always stored, so a stored record and a plain string compare equal."""

    ASYNC = "async"  # the reset is an edge of the sensitivity list: `always_ff @(posedge clk or negedge rst_n)`
    SYNC = "sync"  # the reset is tested in the block and takes effect on the clock edge
