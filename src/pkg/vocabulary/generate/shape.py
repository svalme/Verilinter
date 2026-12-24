"""One module walked under the parameter values of one combination of the compilation, named so that the walk, the cache key and the merge agree."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ShapeAnswer:
    """The integer values of the port parameters of one module, as one combination of the compilation has them. The walk of a
    file given a shape reads those values in place of the module's defaults, so the widths, loops and branches that depend on them
    follow. `values` is sorted by name, so equal shapes are equal and have one key."""

    module: str
    values: tuple[tuple[str, int], ...]
