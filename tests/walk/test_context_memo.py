"""`Context.nearest` and `Context.collect`: the answer of a question is kept per context, so a use deep in a chain of
contexts asks once per step up for the whole descent and not once per use."""
from __future__ import annotations

from tests.support.fakes import fake_vnode
from tests.support.termination import terminates_within
from src.pkg.walk.context import Context


def _chain(kinds: list[object]) -> list[Context]:
    contexts: list[Context] = []
    ctx = Context()
    for kind in kinds:
        ctx = ctx.push(fake_vnode(kind))
        contexts.append(ctx)
    return contexts


def test_nearest_is_the_innermost_match_this_context_included() -> None:
    contexts = _chain(["block", "if", "if", "assign"])

    assert contexts[3].nearest("if", lambda v: v.raw.kind == "if") is contexts[2]._vnode
    assert contexts[2].nearest("if", lambda v: v.raw.kind == "if") is contexts[2]._vnode
    assert contexts[3].nearest("block", lambda v: v.raw.kind == "block") is contexts[0]._vnode
    assert contexts[3].nearest("none", lambda v: v.raw.kind == "absent") is None


def test_nearest_matches_the_walk_it_replaces_for_every_context_and_question() -> None:
    contexts = _chain(["a", "b", "a", "c", "b", "d"])

    for kind in ("a", "b", "c", "d", "e"):
        for ctx in contexts:
            expected = ctx.enclosing(lambda v, kind=kind: v.raw.kind == kind, include_self=True)
            assert ctx.nearest(f"is_{kind}", lambda v, kind=kind: v.raw.kind == kind) is expected


def test_a_sibling_under_the_same_parent_reads_the_answer_of_the_parent() -> None:
    contexts = _chain(["block"] + ["link"] * 50)
    deepest = contexts[-1]
    calls = []

    def predicate(vnode) -> bool:
        calls.append(vnode)
        return vnode.raw.kind == "block"

    first = deepest.push(fake_vnode("use")).nearest("block", predicate)
    walked_for_the_first = len(calls)
    second = deepest.push(fake_vnode("use")).nearest("block", predicate)

    assert first is second is contexts[0]._vnode
    assert walked_for_the_first == 52  # the use, the 50 links and the block
    assert len(calls) - walked_for_the_first == 1  # the second use asks about itself only


def test_collect_gives_the_values_innermost_first_and_skips_none() -> None:
    contexts = _chain(["loop", "if", "loop", "assign"])

    def loop_id(vnode):
        return f"loop{id(vnode) % 7}" if vnode.raw.kind == "loop" else None

    values = contexts[3].collect("loops", loop_id)

    assert values == (loop_id(contexts[2]._vnode), loop_id(contexts[0]._vnode))
    assert contexts[1].collect("loops", loop_id) == (loop_id(contexts[0]._vnode),)
    assert contexts[3].collect("none", lambda v: None) == ()


def test_the_questions_end_on_a_cycle_of_contexts() -> None:
    first = Context(_vnode=fake_vnode("a"), _parent=None)
    second = Context(_vnode=fake_vnode("b"), _parent=first)
    first._parent = second

    with terminates_within(budget_s=2):
        assert second.nearest("c", lambda v: v.raw.kind == "c") is None
        assert second.nearest("a", lambda v: v.raw.kind == "a") is first._vnode
        assert len(second.collect("all", lambda v: v.raw.kind)) == 2

    itself = Context(_vnode=fake_vnode("a"), _parent=None)
    itself._parent = itself
    with terminates_within(budget_s=2):
        assert itself.nearest("b", lambda v: v.raw.kind == "b") is None
        assert itself.collect("all", lambda v: v.raw.kind) == ("a",)


def test_collect_above_pairs_each_ancestor_with_the_vnode_just_below_it() -> None:
    contexts = _chain(["a", "b", "c", "d"])

    def pair(ancestor, child):
        return (ancestor.raw.kind, child.raw.kind)

    assert contexts[3].collect_above("pairs", pair) == (("c", "d"), ("b", "c"), ("a", "b"))
    assert contexts[1].collect_above("pairs", pair) == (("a", "b"),)
    assert contexts[0].collect_above("pairs", pair) == ()
    assert Context().collect_above("pairs", pair) == ()


def test_collect_above_matches_a_walk_for_every_context_and_skips_none() -> None:
    contexts = _chain(["a", "b", "a", "c", "b", "d"])

    def only_a(ancestor, child):
        return (ancestor.raw.kind, child.raw.kind) if ancestor.raw.kind == "a" else None

    for ctx in contexts:
        walked = list(ctx.iter_ancestors())
        expected = tuple(
            (walked[i].raw.kind, walked[i - 1].raw.kind) for i in range(1, len(walked)) if walked[i].raw.kind == "a"
        )
        assert ctx.collect_above("only_a", only_a) == expected


def test_collect_above_asks_about_each_ancestor_once_for_the_whole_descent() -> None:
    contexts = _chain(["root"] + ["link"] * 40)
    calls = []

    def count(ancestor, child):
        calls.append(ancestor)
        return None

    for _ in range(5):
        contexts[-1].push(fake_vnode("use")).collect_above("count", count)
    contexts[20].push(fake_vnode("use")).collect_above("count", count)

    assert len(calls) == 42 + 5 - 1  # the 41 ancestors and the link above them once, then one step for each later use


def test_collect_above_ends_on_a_cycle_of_contexts() -> None:
    first = Context(_vnode=fake_vnode("a"), _parent=None)
    second = Context(_vnode=fake_vnode("b"), _parent=first)
    first._parent = second

    with terminates_within(budget_s=2):
        assert len(second.collect_above("x", lambda ancestor, child: ancestor.raw.kind)) <= 2


def test_fold_gives_the_value_built_from_the_root_down_to_the_context() -> None:
    contexts = _chain(["root", "if", "if", "assign", "if"])

    def depth(vnode, above):
        return above + (1 if vnode.raw.kind == "if" else 0)

    assert [ctx.fold("d", depth) for ctx in contexts] == [0, 1, 2, 2, 3]
    assert [ctx.fold("d2", depth, include_self=False) for ctx in contexts] == [0, 0, 1, 2, 2]
    assert Context().fold("d", depth, 7) == 7
    assert Context().fold("d", depth, 7, include_self=False) == 7


def test_fold_restarts_where_the_step_says_and_matches_a_walk() -> None:
    contexts = _chain(["a", "if", "block", "if", "if", "assign"])

    def depth(vnode, above):
        if vnode.raw.kind == "block":
            return 0  # a procedural block starts the count again
        return above + (1 if vnode.raw.kind == "if" else 0)

    for ctx in contexts:
        walked = list(ctx.iter_ancestors(include_self=False))
        expected = 0
        for ancestor in walked:  # the walk that fold replaces, nearest ancestor first
            if ancestor.raw.kind == "block":
                break
            expected += 1 if ancestor.raw.kind == "if" else 0
        assert ctx.fold("restart", depth, include_self=False) == expected


def test_fold_takes_one_step_per_context_for_the_whole_descent() -> None:
    contexts = _chain(["root"] + ["link"] * 40)
    calls = []

    def step(vnode, above):
        calls.append(vnode)
        return above + 1

    for _ in range(5):
        contexts[-1].push(fake_vnode("use")).fold("n", step, include_self=False)
    contexts[20].push(fake_vnode("use")).fold("n", step, include_self=False)

    assert len(calls) == 41  # the root and the 40 links once, and no step for the uses (they are asked above)


def test_fold_ends_on_a_cycle_of_contexts() -> None:
    first = Context(_vnode=fake_vnode("a"), _parent=None)
    second = Context(_vnode=fake_vnode("b"), _parent=first)
    first._parent = second

    with terminates_within(budget_s=2):
        assert second.fold("c", lambda vnode, above: above + 1) == 2
