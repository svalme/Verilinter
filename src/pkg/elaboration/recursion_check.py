"""Whether slang finds an instantiation cycle to recurse without end.

A module may instantiate itself under a generate guard that stops the recursion. The instantiation graph has
no guards and no parameter values, so a cycle in it is a candidate: elaborating the design decides. The
real top modules are elaborated, then the modules of one cycle as tops of their own with their default
parameters, and the cycle is endless when slang reports a recursion error for an instance of one of its
modules in either."""
from __future__ import annotations

from collections.abc import Callable, Sequence
from pathlib import Path

import pyslang as sl

_RECURSION_ERRORS = ("InfinitelyRecursiveHierarchy", "MaxInstanceDepthExceeded")

RecursionCheck = Callable[[Sequence[str]], bool]


def _is_recursion_error(diagnostic: object) -> bool:
    return diagnostic.isError() and any(name in str(diagnostic.code) for name in _RECURSION_ERRORS)


def _instantiated_module(diagnostic: object) -> str | None:
    definition = getattr(diagnostic.symbol, "definition", None)
    return getattr(definition, "name", None)


def make_path_recursion_check(
    paths: Sequence[str | Path], include_dirs: list[str] | None = None, defines: list[str] | None = None
) -> RecursionCheck:
    """The check over source files, parsed with the options the lint run used."""

    def parse() -> list:
        manager = sl.SourceManager()
        for directory in include_dirs or []:
            if Path(directory).is_dir():
                manager.addUserDirectories(directory)
        bag = sl.Bag()
        if defines:
            preprocessor = sl.PreprocessorOptions()
            preprocessor.predefines = list(defines)
            bag.preprocessorOptions = preprocessor
        return [sl.SyntaxTree.fromFile(str(path), manager, options=bag) for path in paths]

    return make_recursion_check(parse)


def _recursive_modules(trees: list, top_modules: Sequence[str] | None) -> set[str | None]:
    """The modules slang reports an endless instantiation of (None for an error that names none), elaborating
    `top_modules`, or the default tops when it is None. slang stops at the first endless recursion it meets, so
    each question gets its own compilation."""
    options = sl.CompilationOptions()
    if top_modules is not None:
        options.topModules = set(top_modules)
    bag = sl.Bag()
    bag.compilationOptions = options
    compilation = sl.Compilation(bag)
    for tree in trees:
        compilation.addSyntaxTree(tree)
    compilation.getRoot()
    return {_instantiated_module(d) for d in compilation.getAllDiagnostics() if _is_recursion_error(d)}


def make_recursion_check(trees: Callable[[], list]) -> RecursionCheck:
    """A check over the trees `trees()` returns, parsed on the first question and added to each compilation
    the check builds. A cycle is endless when the design's own tops, or the cycle's modules as tops with their
    defaults, give an endless recursion that names one of its modules."""
    state: dict[str, object] = {}

    def from_real_tops() -> set[str | None]:
        if "trees" not in state:
            state["trees"] = trees()
            state["real"] = _recursive_modules(state["trees"], None)  # type: ignore[arg-type]
        return state["real"]  # type: ignore[return-value]

    def ends_never(cycle_modules: Sequence[str]) -> bool:
        members = set(cycle_modules)
        try:
            real = from_real_tops()
            if None in real or members & real:
                return True
            own = _recursive_modules(state["trees"], cycle_modules)  # type: ignore[arg-type]
        except RuntimeError:
            return True  # slang takes no trees of different source managers: with no answer the cycle stays reported
        return None in own or bool(members & own)

    return ends_never
