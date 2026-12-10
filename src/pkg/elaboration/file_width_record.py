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

from dataclasses import dataclass
from pathlib import Path

import pyslang as sl

from .elaborated_widths import ElaboratedWidths, _normal_path
from .width_walker import _options_bag, build_from_trees

# `(path, content hash)` of each package file, the part of a run's inputs the record reads besides the file.
PackageInputs = tuple[tuple[str, str], ...]

_MAX_FILES_PER_MANAGER = 256


@dataclass(frozen=True)
class WidthInputs:
    """What a worker needs to build a file's width record: the package files by content, and a token for the
    run. The token keeps the parsed packages (and every file read through their source manager) from outliving
    the run, because a source manager serves a file it has already read from its own copy: a file edited
    between two runs in one process would otherwise be read stale."""

    package_files: PackageInputs
    run_id: str
    skipped: bool = False  # no enabled rule needs the record: the worker builds none
    collect_sites: bool = False  # the worker also collects the assignment width sites that Stage 2 judges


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


def _package_set(inputs: WidthInputs, include_dirs: list[str] | None, defines: list[str] | None) -> _PackageSet:
    global _memo
    key = (inputs.run_id, inputs.package_files, tuple(include_dirs or ()), tuple(defines or ()))
    if _memo is None or _memo[0] != key or _memo[1].files_built >= _MAX_FILES_PER_MANAGER:
        _memo = (key, _PackageSet(inputs.package_files, include_dirs, defines))
    return _memo[1]


def file_width_record(
    path: str | Path,
    inputs: WidthInputs,
    include_dirs: list[str] | None = None,
    defines: list[str] | None = None,
) -> ElaboratedWidths:
    """Compile `path` with the package files and record the width of every expression of `path`.

    The file is parsed here, apart from the tree the walk uses: a tree that slang has compiled must not be walked
    afterwards. Its `parent` links are not safe to follow once a compilation has used the tree, and the walk's
    predicates follow them (the process crashes in native code), so the two parses cannot be one."""
    shared = _package_set(inputs, include_dirs, defines)
    shared.files_built += 1
    if _normal_path(path) in shared.paths:
        return build_from_trees(shared.trees, shared.bag, with_connections=False, only_path=path)
    tree = sl.SyntaxTree.fromFile(str(path), shared.manager, options=shared.bag)
    return build_from_trees([*shared.trees, tree], shared.bag, with_connections=False, only_path=path)


def text_width_records(sources: dict[str, str], defines: list[str] | None = None) -> dict[str, ElaboratedWidths]:
    """A width record for each of `sources` (name -> text), every one compiled with all the others, as a run over
    files compiles a file with the package files. For in-memory sources: the tests that run a snippet through the
    walk build the same record a file run builds."""
    records: dict[str, ElaboratedWidths] = {}
    for name in sources:
        manager = sl.SourceManager()
        bag = _options_bag(defines)
        trees = [sl.SyntaxTree.fromText(text, manager, name=other, options=bag) for other, text in sources.items()]
        records[name] = build_from_trees(trees, bag, with_connections=False, only_path=name)
    return records
