from __future__ import annotations

from enum import StrEnum


class OperandKind(StrEnum):
    """What kind of expression an operand of a comparison is, which decides what its width and value can mean."""

    LITERAL = "literal"  # a number the parser can fold (`4'd3`, `-1`)
    CONSTANT_SYMBOL = "constant_symbol"  # a parameter or enum member: its value, not a declared range, fixes its behavior
    WIDTH_BOUNDED = "width_bounded"  # a name, select or concatenation: a value limited to its declared width
    COMPUTED = "computed"  # any other expression; it is evaluated at the context width and can exceed its operands' width
