"""The generated top module that replays stored parameter combinations.

A module is elaborated under one stored combination by instantiating it, with the stored values, inside a generated top
module. A value given on the instantiation keeps its own type, which is what the instances of the whole run had (a parameter
with no declared type takes the type of the value it is given). An option that overrides a parameter by name converts the
value to the declared type instead, so the widths it gives can differ.
"""
from __future__ import annotations

from collections.abc import Iterable

import pyslang as sl

REPLAY_TOP = "verilinter_replay_top"

Request = tuple[str, tuple[tuple[str, str], ...]]  # a module name and its (parameter, value text) pairs


def replay_source(
    requests: Iterable[Request], types: dict[tuple[str, str], str] | None = None, imports: Iterable[str] = ()
) -> str:
    """The text of a top module with one instance for each requested combination. `types` names the type of a parameter
    declared with a named type (by module and parameter): its value is given as a cast to that type, because an enum
    parameter takes no number otherwise. A type that the generated module cannot see by that name makes the
    combination not come back, and the caller then elaborates the whole run. `imports` are package imports of the changed
    files, written in the generated module so that a type named through one of them is visible."""
    types = types or {}
    lines = [f"module {REPLAY_TOP};", *(f"  {text}" for text in imports if types)]
    for index, (module, params) in enumerate(requests):
        if params:
            given = ", ".join(f".{name}({_given(types.get((module, name)), value)})" for name, value in params)
            lines.append(f"  {module} #({given}) replay_{index}();")
        else:
            lines.append(f"  {module} replay_{index}();")
    lines.append("endmodule")
    return "\n".join(lines) + "\n"


def plain_type_spelling(text: str) -> bool:
    """Whether a type written as `text` means the same where the generated module gives it: a built-in type with ranges, or
    a name inside a package. A spelling with a dot (an alias of a parameter of another module), a brace (a struct or an enum
    written out) or a quote is not one."""
    return bool(text) and all(char.isalnum() or char in "_$:[] " for char in text)


def _given(type_name: str | None, value: str) -> str:
    return value if type_name is None else f"{type_name}'({value})"


def replay_tree(
    requests: Iterable[Request],
    manager: sl.SourceManager,
    bag: sl.Bag,
    types: dict[tuple[str, str], str] | None = None,
    imports: Iterable[str] = (),
) -> sl.SyntaxTree:
    return sl.SyntaxTree.fromText(replay_source(requests, types, imports), manager, "replay", "", bag)
