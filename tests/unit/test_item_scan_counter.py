from __future__ import annotations

from types import ModuleType

import pytest

from tests.support.pass_counting import count_items_scanned

_SOURCE = (
    "def position_of(items, wanted):\n"
    "    return next(index for index, item in enumerate(items) if item == wanted)\n"
    "def first_of(items):\n"
    "    return items[0]\n"
)


def _module() -> ModuleType:
    module = ModuleType("scan_probe")
    exec(compile(_SOURCE, "scan_probe", "exec"), module.__dict__)
    return module


def test_the_items_an_enumerate_hands_out_are_counted_where_the_scan_is_hidden_in_one_call() -> None:
    module = _module()
    items = list(range(50))

    found = []
    scanned = count_items_scanned(lambda: found.append(module.position_of(items, 9)), module)

    assert found == [9]
    assert scanned == 10  # the scan stops at the wanted item: the count is the steps, not the length of the list


def test_a_scan_that_grows_with_the_list_shows_as_a_count_that_grows() -> None:
    module = _module()

    counts = [count_items_scanned(lambda size=size: module.position_of(list(range(size)), size - 1), module) for size in (8, 16, 32)]

    assert counts == [8, 16, 32]


def test_work_that_does_not_use_the_name_counts_zero() -> None:
    module = _module()

    assert count_items_scanned(lambda: module.first_of([1, 2, 3]), module) == 0


def test_the_name_is_put_back_after_the_run_even_when_the_run_fails() -> None:
    module = _module()

    def fail() -> None:
        raise RuntimeError("stop")

    with pytest.raises(RuntimeError):
        count_items_scanned(fail, module)

    assert "enumerate" not in vars(module)  # the module had no name of its own: the built-in is used again
    assert module.position_of([4, 5], 5) == 1


def test_a_name_the_module_defines_is_restored_to_its_own_definition() -> None:
    module = _module()
    own = module.first_of
    module.__dict__["pairs"] = lambda items: iter([(0, items[0])])

    assert count_items_scanned(lambda: list(module.pairs([7])), module, "pairs") == 1
    assert module.pairs.__name__ == "<lambda>"
    assert module.first_of is own
