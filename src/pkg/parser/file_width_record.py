"""The width record of one file: slang compiling the file against the package files, built inside the file's worker.

A walk rule runs before any other file's result exists, so it cannot read the whole-set record. This record is
built from the file alone plus the packages (the facts that live outside a file and that widths depend on), so
it can be built per file, its use is covered by the file's own cache key, and an unchanged file never builds it.
It answers at the module's default parameters: a width that depends on the instance is answered by the whole-set
record after the merge.

The package files are parsed once per run configuration and shared by every file compiled in this process, under
one source manager. The memo holds one entry and is rebuilt after `_MAX_FILES_PER_MANAGER` files, because the
manager keeps the buffer of every file parsed through it."""
from __future__ import annotations

from pathlib import Path

import pyslang as sl

from .elaborated_widths import ElaboratedWidths, _normal_path, _options_bag

# `(path, content hash)` of each package file, the part of a run's inputs the record reads besides the file.
PackageInputs = tuple[tuple[str, str], ...]

_MAX_FILES_PER_MANAGER = 256


class _PackageSet:
    """The package files of one run configuration, parsed under one source manager."""

    def __init__(self, packages: PackageInputs, include_dirs: list[str] | None, defines: list[str] | None) -> None:
        self.manager = sl.SourceManager()
        for directory in include_dirs or []:
            if Path(directory).is_dir():
                self.manager.addUserDirectories(directory)
        self.bag = _options_bag(defines)
        self.paths = {_normal_path(path) for path, _hash in packages}
        self.trees = [sl.SyntaxTree.fromFile(path, self.manager, options=self.bag) for path, _hash in packages]
        self.files_built = 0


_memo: tuple[tuple, _PackageSet] | None = None


def _package_set(packages: PackageInputs, include_dirs: list[str] | None, defines: list[str] | None) -> _PackageSet:
    global _memo
    key = (packages, tuple(include_dirs or ()), tuple(defines or ()))
    if _memo is None or _memo[0] != key or _memo[1].files_built >= _MAX_FILES_PER_MANAGER:
        _memo = (key, _PackageSet(packages, include_dirs, defines))
    return _memo[1]


def file_width_record(
    path: str | Path,
    packages: PackageInputs,
    include_dirs: list[str] | None = None,
    defines: list[str] | None = None,
) -> ElaboratedWidths:
    """Compile `path` with the package files and record the width of every expression of `path`."""
    shared = _package_set(packages, include_dirs, defines)
    shared.files_built += 1
    if _normal_path(path) in shared.paths:
        return ElaboratedWidths.build_from_trees(shared.trees, shared.bag, with_connections=False, only_path=path)
    tree = sl.SyntaxTree.fromFile(str(path), shared.manager, options=shared.bag)
    return ElaboratedWidths.build_from_trees([*shared.trees, tree], shared.bag, with_connections=False, only_path=path)
