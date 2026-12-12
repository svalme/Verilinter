"""The bit pattern of a case item that is a literal, and whether two patterns overlap.

Pure syntax and bit strings: nothing here evaluates an expression or looks at a scope. A pattern is `(width, bits)` with one
character of `bits` per bit (`0`, `1`, `x`, `z` or `?`), most significant bit first.
"""
from __future__ import annotations

from ...parser.node_access import kind_of
from ...parser.syntax import constant_integer_value, unwrap_parentheses
from ...parser.syntax_kinds import INTEGER_VECTOR_EXPRESSION_KIND, UNBASED_UNSIZED_LITERAL_EXPRESSION_KIND

Pattern = tuple[int, str]


def literal_pattern(expr: object) -> Pattern | None:
    """The pattern of a case item written as a literal (an unbased unsized literal, a based vector, a plain decimal, a negated
    one), else None. An item that names a constant or computes one has no literal pattern."""
    unwrapped = unwrap_parentheses(expr)
    kind = kind_of(unwrapped)

    # 1. Unbased unsized literal: '0, '1, 'x, 'z
    if kind == UNBASED_UNSIZED_LITERAL_EXPRESSION_KIND:
        tok = getattr(unwrapped, "literal", None)
        if tok is not None:
            text = str(tok).strip().lstrip("'").lower()
            return 1, text

    # 2. Integer vector expression: sized/unbased vector e.g. 3'b00?, 4'hA, 2'b10
    if kind == INTEGER_VECTOR_EXPRESSION_KIND:
        val_tok = getattr(unwrapped, "value", None)
        size_tok = getattr(unwrapped, "size", None)
        base_tok = getattr(unwrapped, "base", None)
        if val_tok is not None:
            raw_text = str(val_tok).strip().replace("_", "").lower()
            base_text = str(base_tok).strip().lower() if base_tok is not None else ""
            size_int = None
            if size_tok is not None:
                try:
                    size_int = int(str(size_tok).strip())
                except ValueError:
                    pass

            if "b" in base_text:
                bit_str = raw_text
                width = size_int if size_int is not None else len(bit_str)
                if len(bit_str) < width:
                    pad_char = "0"
                    if bit_str and bit_str[0] in ("x", "z", "?"):
                        pad_char = bit_str[0]
                    bit_str = pad_char * (width - len(bit_str)) + bit_str
                return width, bit_str
            elif "o" in base_text:
                oct_to_bin = {
                    "0": "000", "1": "001", "2": "010", "3": "011",
                    "4": "100", "5": "101", "6": "110", "7": "111",
                    "x": "xxx", "z": "zzz", "?": "???"
                }
                if all(ch in oct_to_bin for ch in raw_text):
                    bit_str = "".join(oct_to_bin[ch] for ch in raw_text)
                    width = size_int if size_int is not None else len(bit_str)
                    if len(bit_str) > width:
                        bit_str = bit_str[-width:]
                    elif len(bit_str) < width:
                        pad_char = "0"
                        if bit_str and bit_str[0] in ("x", "z", "?"):
                            pad_char = bit_str[0]
                        bit_str = pad_char * (width - len(bit_str)) + bit_str
                    return width, bit_str
            elif "h" in base_text:
                hex_to_bin = {
                    "0": "0000", "1": "0001", "2": "0010", "3": "0011",
                    "4": "0100", "5": "0101", "6": "0110", "7": "0111",
                    "8": "1000", "9": "1001", "a": "1010", "b": "1011",
                    "c": "1100", "d": "1101", "e": "1110", "f": "1111",
                    "x": "xxxx", "z": "zzzz", "?": "????"
                }
                if all(ch in hex_to_bin for ch in raw_text):
                    bit_str = "".join(hex_to_bin[ch] for ch in raw_text)
                    width = size_int if size_int is not None else len(bit_str)
                    if len(bit_str) > width:
                        bit_str = bit_str[-width:]
                    elif len(bit_str) < width:
                        pad_char = "0"
                        if bit_str and bit_str[0] in ("x", "z", "?"):
                            pad_char = bit_str[0]
                        bit_str = pad_char * (width - len(bit_str)) + bit_str
                    return width, bit_str

    val = constant_integer_value(unwrapped)
    return None if val is None else pattern_of_value(val)


def pattern_of_value(val: int) -> Pattern:
    """The pattern of an integer: its fewest bits, and for a negative one 32 bits of two's complement."""
    if val >= 0:
        width = max(1, val.bit_length())
        return width, bin(val)[2:].zfill(width)
    return 32, bin((1 << 32) + val)[2:].zfill(32)


def patterns_overlap(pat1: tuple[int, str], pat2: tuple[int, str], wildcards: str) -> bool:
    w1, s1 = pat1
    w2, s2 = pat2
    max_w = max(w1, w2)
    s1_ext = "0" * (max_w - w1) + s1
    s2_ext = "0" * (max_w - w2) + s2
    for b1, b2 in zip(s1_ext, s2_ext):
        if b1 in wildcards or b2 in wildcards:
            continue
        if b1 != b2:
            return False
    return True


