from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

import pytest

from tests.support.termination import (
    TIME_SCALE_ENV,
    TerminationBudgetExceeded,
    terminates_within,
    time_scale,
)


def test_fast_block_passes() -> None:
    with terminates_within(budget_s=1.0):
        pass


def test_slow_block_reports_slowness_with_guidance(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(TIME_SCALE_ENV, raising=False)
    with pytest.raises(TerminationBudgetExceeded) as info:
        with terminates_within("my query", budget_s=0.01):
            time.sleep(0.05)
    message = str(info.value)
    assert "my query" in message
    assert "budget 0.010s" in message
    assert "slowness and not an infinite loop" in message
    assert TIME_SCALE_ENV in message


def test_time_scale_widens_the_budget(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(TIME_SCALE_ENV, "100")
    with terminates_within(budget_s=0.01):
        time.sleep(0.05)


def test_default_label_is_the_running_test_id() -> None:
    with pytest.raises(TerminationBudgetExceeded, match="test_default_label_is_the_running_test_id"):
        with terminates_within(budget_s=0.0):
            time.sleep(0.01)


def test_exception_inside_block_is_not_reported_as_timing() -> None:
    with pytest.raises(RecursionError):
        with terminates_within(budget_s=0.0):
            raise RecursionError("real bug")


@pytest.mark.parametrize("bad", ["abc", "0", "-2"])
def test_invalid_time_scale_is_rejected(monkeypatch: pytest.MonkeyPatch, bad: str) -> None:
    monkeypatch.setenv(TIME_SCALE_ENV, bad)
    with pytest.raises(ValueError, match=TIME_SCALE_ENV):
        time_scale()


REPO_ROOT = Path(__file__).resolve().parents[2]


def _run_script(script: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, "-c", script], cwd=REPO_ROOT, capture_output=True, text=True, timeout=120)


def test_a_block_that_never_returns_is_stopped_with_a_dump_of_where_it_was() -> None:
    done = _run_script(
        "import itertools\n"
        "from tests.support.termination import terminates_within\n"
        "def stuck_in_this_loop():\n"
        "    with terminates_within('hang', budget_s=0.01, hang_after_s=1.0):\n"
        "        for _ in itertools.count():\n"
        "            pass\n"
        "stuck_in_this_loop()\n"
        "print('returned')\n"
    )

    assert done.returncode != 0
    assert "returned" not in done.stdout
    assert "stuck_in_this_loop" in done.stderr


def test_a_block_that_returns_in_time_leaves_no_watchdog_behind() -> None:
    done = _run_script(
        "import time\n"
        "from tests.support.termination import terminates_within\n"
        "with terminates_within(budget_s=1.0, hang_after_s=0.5):\n"
        "    pass\n"
        "time.sleep(1.5)\n"
        "print('alive')\n"
    )

    assert done.returncode == 0
    assert "alive" in done.stdout


def test_nested_blocks_keep_the_outer_watchdog_until_the_outer_block_ends() -> None:
    done = _run_script(
        "import itertools\n"
        "from tests.support.termination import terminates_within\n"
        "def stuck_after_the_inner_block():\n"
        "    with terminates_within(budget_s=60.0, hang_after_s=1.0):\n"
        "        with terminates_within(budget_s=60.0, hang_after_s=60.0):\n"
        "            pass\n"
        "        for _ in itertools.count():\n"
        "            pass\n"
        "stuck_after_the_inner_block()\n"
    )

    assert done.returncode != 0
    assert "stuck_after_the_inner_block" in done.stderr
