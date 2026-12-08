from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
import shutil
import os
import uuid

import pytest

from .support import scratch as scratch_support
from .support import termination
from .support.lint_harness import (
    LintCaseFile,
    LintCaseResult,
    run_file_lint_case,
    run_inline_lint_case,
    run_inline_lint_case_spec,
    run_paired_lint_case,
)

collect_ignore_glob = ["_tmp_*"]


@pytest.fixture(scope="session", autouse=True)
def termination_watchdog_stderr(request: pytest.FixtureRequest) -> None:
    """Give the termination watchdog the standard error the run started with: capture redirects it for a test."""
    capture = request.config.pluginmanager.getplugin("capturemanager")
    if capture is None:
        termination.remember_real_stderr(os.dup(2))
        return
    with capture.global_and_fixture_disabled():
        termination.remember_real_stderr(os.dup(2))


if os.name == "nt":
    @pytest.fixture(name="tmp_path")
    def workspace_tmp_path() -> Path:
        """Give each test a unique directory with the permissions of the tests folder.

        pytest's default temporary directories are created readable by their owner
        only, which a process running under another account cannot always open, even
        with the base directory inside the workspace. Each test still gets its own
        directory, removed when the test ends, without asking for that restriction.
        """
        root = (Path(__file__).parent / "_tmp_harness").resolve()
        path = root / f"pytest_{uuid.uuid4().hex}"
        path.mkdir(parents=True)
        try:
            yield path
        finally:
            path.resolve().relative_to(root)
            shutil.rmtree(path, ignore_errors=True)


@pytest.fixture(scope="session", autouse=True)
def _sweep_stale_scratch():
    """Start from empty `_tmp_*` roots so leftovers from a crashed run cannot be read."""
    scratch_support.sweep_roots()
    yield


@pytest.fixture(autouse=True)
def _remove_scratch_after_test():
    """Remove every directory the test created through `make_scratch`."""
    yield
    scratch_support.remove_registered()


@pytest.fixture
def lint_inline_case() -> Callable[..., LintCaseResult]:
    """Lint inline HDL snippets without touching the filesystem."""

    def _lint_case(files: dict[str, str], *, allow_parse_errors: bool = False) -> LintCaseResult:
        return run_inline_lint_case(files, allow_parse_errors=allow_parse_errors)

    return _lint_case


@pytest.fixture
def lint_inline_case_spec() -> Callable[..., LintCaseResult]:
    """Lint inline HDL snippets with per-file metadata."""

    def _lint_case(
        files: dict[str, LintCaseFile], *, allow_parse_errors: bool = False
    ) -> LintCaseResult:
        return run_inline_lint_case_spec(files, allow_parse_errors=allow_parse_errors)

    return _lint_case


@pytest.fixture
def lint_temp_file_case() -> Callable[..., LintCaseResult]:
    """Lint generated HDL files through the real file-path parser flow."""
    scratch_root = Path(__file__).parent / "_tmp_harness"
    scratch_root.mkdir(parents=True, exist_ok=True)

    def _lint_case(files: dict[str, str], *, allow_parse_errors: bool = False) -> LintCaseResult:
        case_dir = scratch_root / f"case_{uuid.uuid4().hex}"
        case_dir.mkdir(parents=True, exist_ok=False)

        try:
            paths: list[Path] = []
            for relative_path, contents in files.items():
                path = case_dir / relative_path
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(contents.strip() + "\n", encoding="utf-8")
                paths.append(path)
            return run_file_lint_case(paths, allow_parse_errors=allow_parse_errors)
        finally:
            shutil.rmtree(case_dir, ignore_errors=True)

    return _lint_case


@pytest.fixture
def lint_paired_case(tmp_path: Path) -> Callable[..., LintCaseResult]:
    """Lint HDL snippets verifying identical diagnostics between in-memory and on-disk execution."""

    def _lint_case(
        files: dict[str, str], *, allow_parse_errors: bool = False
    ) -> LintCaseResult:
        return run_paired_lint_case(
            files,
            tmp_path=tmp_path,
            allow_parse_errors=allow_parse_errors,
        )

    return _lint_case


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """Automatically tag collected test items with registered markers according to directory."""
    for item in items:
        rel_parts = Path(item.fspath).parts
        if "meta" in rel_parts:
            item.add_marker(pytest.mark.meta)
        if "stress" in rel_parts:
            item.add_marker(pytest.mark.stress)
        if "rules" in rel_parts:
            item.add_marker(pytest.mark.rules)
            if "overlap" in rel_parts:
                item.add_marker(pytest.mark.overlap)
        if "handlers" in rel_parts:
            item.add_marker(pytest.mark.handlers)
        if "cli" in rel_parts:
            item.add_marker(pytest.mark.cli)
        if "storage" in rel_parts:
            item.add_marker(pytest.mark.storage)
        if "integration" in rel_parts:
            item.add_marker(pytest.mark.integration)
        if any(p in rel_parts for p in ("unit", "vnodes", "walk", "semantic")):
            item.add_marker(pytest.mark.unit)


