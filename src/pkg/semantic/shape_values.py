"""Reading the parameter values a walk was given for one module (`vocabulary/generate/shape.py`)."""
from __future__ import annotations

from ..vocabulary.generate.shape import ShapeAnswer


def shape_value(shape: ShapeAnswer, module: str, parameter: str) -> int | None:
    """The value of `parameter` of `module` under `shape`, None for another module or a parameter the shape does not name."""
    if module != shape.module:
        return None
    return next((value for name, value in shape.values if name == parameter), None)
