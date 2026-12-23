"""The arm of a generate construct that a block symbol of the compilation belongs to.

The compiler makes a block symbol for every arm of an `if` or `case` generate, and marks the ones no instance elaborates as
uninstantiated; a loop is a block array with one block for each iteration. The arm is named by the text of its construct, as
`analysis/generate/arms.py` names it from the syntax alone, so the two stages agree on which arm is meant."""
from __future__ import annotations

import pyslang as sl

from ...source_keys.generate_arm import GenerateArm
from ...source_keys.keys import source_key

_CASE_ITEMS = frozenset({sl.SyntaxKind.StandardCaseItem, sl.SyntaxKind.DefaultCaseItem})


def arm_of_block(block: object, manager: sl.SourceManager) -> GenerateArm | None:
    """The arm that the block symbol or block array `block` is the body of; None for a block that is no arm of any construct
    (one written directly in a module or an unconditional generate region) and for text with no key (written by two macros)."""
    syntax = block.syntax
    if syntax is None:
        return None
    if block.kind == sl.SymbolKind.GenerateBlockArray:
        construct, arm = syntax, 0
    else:
        parent = syntax.parent
        if parent is None:
            return None
        if parent.kind in (sl.SyntaxKind.IfGenerate, sl.SyntaxKind.LoopGenerate):
            construct, arm = parent, 0
        elif parent.kind == sl.SyntaxKind.ElseClause:
            construct, arm = parent.parent, 1
        elif parent.kind in _CASE_ITEMS:
            construct = parent.parent
            arm = next((index for index, item in enumerate(construct.items) if item is parent), -1)
            if arm < 0:
                return None
        else:
            return None
    key = source_key(manager, construct.sourceRange)
    return None if key is None else GenerateArm(key, arm)
