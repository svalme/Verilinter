"""The recorded shape of an expression whose width a rule judges later, and its plain-data form.

A width-check site keeps the part of an expression that decides its width: where the operands are and how the
operators between them combine their widths. Operands whose width the compiler states for the whole operand
(names, selects, concatenations, replications, casts, calls, sized literals) are one `Leaf` that points at a source
span. Only the operators that take the width of their surroundings need a node of their own. `evaluation`
fills the leaves from an elaborated instance and combines them; this module holds only the data and its payload form.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class ShapeKind(StrEnum):
    """The kinds of node in a payload, written under `kind`."""

    LEAF = "leaf"
    WIDTHLESS_LITERAL = "widthless_lit"
    UNARY = "unary_op"
    BINARY = "binary_op"
    CONDITIONAL = "conditional"


class UnaryShapeOp(StrEnum):
    """Unary operators that take the width and signedness of their operand."""

    BIT_NOT = "~"
    PLUS = "+"
    MINUS = "-"


class BinaryShapeOp(StrEnum):
    """Binary operators that are sized by their surroundings."""

    ADD = "+"
    SUB = "-"
    MUL = "*"
    DIV = "/"
    MOD = "%"
    BIT_AND = "&"
    BIT_OR = "|"
    BIT_XOR = "^"
    BIT_XNOR = "~^"
    BIT_XNOR_REVERSED = "^~"
    POWER = "**"
    SHIFT_LEFT = "<<"
    SHIFT_RIGHT = ">>"
    ARITHMETIC_SHIFT_LEFT = "<<<"
    ARITHMETIC_SHIFT_RIGHT = ">>>"


LEFT_OPERAND_ONLY_OPS = frozenset(
    {
        BinaryShapeOp.POWER,
        BinaryShapeOp.SHIFT_LEFT,
        BinaryShapeOp.SHIFT_RIGHT,
        BinaryShapeOp.ARITHMETIC_SHIFT_LEFT,
        BinaryShapeOp.ARITHMETIC_SHIFT_RIGHT,
    }
)
"""Operators whose width and signedness come from the left operand alone; the right operand is self-determined."""

CONTEXT_DETERMINED_OPS = frozenset(
    {
        BinaryShapeOp.ADD,
        BinaryShapeOp.SUB,
        BinaryShapeOp.MUL,
        BinaryShapeOp.SHIFT_LEFT,
        BinaryShapeOp.ARITHMETIC_SHIFT_LEFT,
    }
)
"""Operators whose result can need more bits than its operands, so a target wider than the operands is sized on purpose."""


@dataclass(frozen=True)
class Leaf:
    """An operand whose width the compiler gives for the whole operand, found by its source span.

    `path` and `span` are the file and the start and end offsets of the operand. For an operand written by a macro they
    are the file and offsets of its origin (the macro body, or the argument as the user wrote it), and `call_site` is the
    file and offset of the outermost macro use; the pair tells two uses of one macro apart. `call_site` is None for text
    that no macro wrote.
    """

    path: str
    span: tuple[int, int]
    is_name: bool
    call_site: tuple[str, int] | None = None
    is_string: bool = False
    """A string literal. Its width is eight bits a character, but the language pads a shorter string on the left, so the
    width is a floor and a shorter string in a wider target is not a mismatch."""

    @property
    def expanded(self) -> bool:
        return self.call_site is not None


@dataclass(frozen=True)
class WidthlessLiteral:
    """An unsized literal (`0`, `5`, `'0`). It has no width of its own; `value` is None when it has no number."""

    value: int | None
    signed: bool


@dataclass(frozen=True)
class UnaryShape:
    op: UnaryShapeOp
    operand: "ExprShape"


@dataclass(frozen=True)
class BinaryShape:
    op: BinaryShapeOp
    left: "ExprShape"
    right: "ExprShape"


@dataclass(frozen=True)
class ConditionalShape:
    """`condition ? then : otherwise`. The condition does not size the result. It is kept as a leaf, when it is one plain
    expression with a key, so that an instance where it is a constant can say which arm is taken."""

    then: "ExprShape"
    otherwise: "ExprShape"
    condition: "Leaf | None" = None


ExprShape = Leaf | WidthlessLiteral | UnaryShape | BinaryShape | ConditionalShape

MAX_SHAPE_DEPTH = 256
"""How deeply a shape may nest. A deeper payload is refused, and a deeper shape is unknown when evaluated."""


def shape_to_payload(shape: ExprShape, depth: int = 0) -> dict:
    """Plain data for `shape`, with the keys of the design's site payload. Raises ValueError past the depth limit."""
    if depth >= MAX_SHAPE_DEPTH:
        raise ValueError("width shape is nested too deeply")
    if isinstance(shape, Leaf):
        return {
            "kind": ShapeKind.LEAF,
            "path": shape.path,
            "span": list(shape.span),
            "is_name": shape.is_name,
            "call_site": None if shape.call_site is None else list(shape.call_site),
            "is_string": shape.is_string,
        }
    if isinstance(shape, WidthlessLiteral):
        return {"kind": ShapeKind.WIDTHLESS_LITERAL, "value": shape.value, "signed": shape.signed}
    if isinstance(shape, UnaryShape):
        return {"kind": ShapeKind.UNARY, "op": str(shape.op), "operand": shape_to_payload(shape.operand, depth + 1)}
    if isinstance(shape, BinaryShape):
        return {
            "kind": ShapeKind.BINARY,
            "op": str(shape.op),
            "left": shape_to_payload(shape.left, depth + 1),
            "right": shape_to_payload(shape.right, depth + 1),
        }
    payload = {
        "kind": ShapeKind.CONDITIONAL,
        "then": shape_to_payload(shape.then, depth + 1),
        "else": shape_to_payload(shape.otherwise, depth + 1),
    }
    if shape.condition is not None:
        payload["condition"] = shape_to_payload(shape.condition, depth + 1)
    return payload


def shape_from_payload(payload: dict, depth: int = 0) -> ExprShape:
    """Rebuild a shape from `shape_to_payload` data. Raises ValueError for an unknown kind, operator or shape."""
    if depth >= MAX_SHAPE_DEPTH:
        raise ValueError("width shape payload is nested too deeply")
    try:
        kind = ShapeKind(payload["kind"])
        if kind is ShapeKind.LEAF:
            start, end = payload["span"]
            call_site = payload["call_site"]
            return Leaf(
                str(payload["path"]),
                (int(start), int(end)),
                bool(payload["is_name"]),
                None if call_site is None else (str(call_site[0]), int(call_site[1])),
                bool(payload.get("is_string", False)),
            )
        if kind is ShapeKind.WIDTHLESS_LITERAL:
            value = payload["value"]
            return WidthlessLiteral(None if value is None else int(value), bool(payload["signed"]))
        if kind is ShapeKind.UNARY:
            return UnaryShape(UnaryShapeOp(payload["op"]), shape_from_payload(payload["operand"], depth + 1))
        if kind is ShapeKind.BINARY:
            return BinaryShape(
                BinaryShapeOp(payload["op"]), shape_from_payload(payload["left"], depth + 1), shape_from_payload(payload["right"], depth + 1)
            )
        condition = payload.get("condition")
        return ConditionalShape(
            shape_from_payload(payload["then"], depth + 1),
            shape_from_payload(payload["else"], depth + 1),
            None if condition is None else shape_from_payload(condition, depth + 1),
        )
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError(f"width shape payload is malformed: {error}") from error


def leaf_from_payload(payload: dict) -> Leaf:
    """Rebuild a leaf from `shape_to_payload` data. Raises ValueError when the payload is another shape."""
    leaf = shape_from_payload(payload)
    if not isinstance(leaf, Leaf):
        raise ValueError("the payload is not a leaf")
    return leaf
