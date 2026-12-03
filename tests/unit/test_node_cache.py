from src.pkg.parser._syntax_queries.node_cache import MISSING, node_cache_get, node_cache_put


class _Node:
    pass


def test_hit_returns_value_for_the_same_node() -> None:
    cache: dict[object, object] = {}
    node = _Node()
    node_cache_put(cache, "tag", node, 42)
    assert node_cache_get(cache, "tag", node) == 42


def test_cached_none_is_distinguished_from_a_miss() -> None:
    cache: dict[object, object] = {}
    node = _Node()
    node_cache_put(cache, "tag", node, None)
    assert node_cache_get(cache, "tag", node) is None
    assert node_cache_get(cache, "tag", _Node()) is MISSING


def test_entry_whose_node_differs_is_a_miss_even_with_a_colliding_key() -> None:
    cache: dict[object, object] = {}
    stored, queried = _Node(), _Node()
    cache[("tag", id(queried))] = (stored, "stale")  # what a recycled id would look like
    assert node_cache_get(cache, "tag", queried) is MISSING


def test_entry_keeps_its_node_alive_so_the_id_cannot_be_recycled() -> None:
    import sys

    cache: dict[object, object] = {}
    node = _Node()
    before = sys.getrefcount(node)
    node_cache_put(cache, "tag", node, 1)
    assert sys.getrefcount(node) > before


def test_tags_are_independent_and_missing_cache_is_a_miss() -> None:
    cache: dict[object, object] = {}
    node = _Node()
    node_cache_put(cache, "a", node, 1)
    assert node_cache_get(cache, "b", node) is MISSING
    assert node_cache_get(None, "a", node) is MISSING
    node_cache_put(None, "a", node, 1)


def test_memoized_node_query_decorator() -> None:
    from src.pkg.parser._syntax_queries.node_cache import memoized_node_query

    call_count = 0

    @memoized_node_query(tag="test_query", node_arg=0, ctx_arg=1)
    def compute(node: object, ctx: object = None) -> int:
        nonlocal call_count
        call_count += 1
        return 99

    node = _Node()
    cache: dict[object, object] = {}

    # Call with direct cache dict as ctx
    assert compute(node, cache) == 99
    assert call_count == 1

    # Second call hits cache
    assert compute(node, cache) == 99
    assert call_count == 1

    # Different node triggers new call
    other_node = _Node()
    assert compute(other_node, cache) == 99
    assert call_count == 2

    # Without cache, runs function directly without crashing
    assert compute(node, None) == 99
    assert call_count == 3


def test_memoized_node_query_extracts_from_context_object() -> None:
    from src.pkg.parser._syntax_queries.node_cache import memoized_node_query

    class MockContext:
        def __init__(self) -> None:
            self.node_cache: dict = {}

    call_count = 0

    @memoized_node_query(tag="query_tag", node_arg="raw_node", ctx_arg="ctx")
    def inspect_node(raw_node: object, ctx: object) -> str:
        nonlocal call_count
        call_count += 1
        return "result"

    ctx = MockContext()
    node = _Node()

    assert inspect_node(raw_node=node, ctx=ctx) == "result"
    assert call_count == 1
    assert inspect_node(raw_node=node, ctx=ctx) == "result"
    assert call_count == 1


def test_memoized_node_query_unwraps_vnode_raw() -> None:
    from src.pkg.parser._syntax_queries.node_cache import memoized_node_query

    raw_node = _Node()

    class FakeVNode:
        raw = raw_node

    cache: dict[object, object] = {}
    calls = 0

    @memoized_node_query(tag="vnode_tag")
    def get_val(node: object, cache: object = None) -> str:
        nonlocal calls
        calls += 1
        return "ok"

    vnode = FakeVNode()
    assert get_val(vnode, cache=cache) == "ok"
    assert calls == 1

    # Calling with the raw node itself also hits the exact same cache entry
    assert get_val(raw_node, cache=cache) == "ok"
    assert calls == 1


def test_node_cache_get_put_clear_and_close_lifecycle() -> None:
    import gc
    import weakref
    import pytest
    from src.pkg.parser._syntax_queries.node_cache import NodeCache, extract_module_cache

    cache = NodeCache()
    node = _Node()
    node_ref = weakref.ref(node)

    assert not cache.closed
    assert len(cache) == 0
    assert extract_module_cache(cache) is cache

    node_cache_put(cache, "t", node, None)
    assert len(cache) == 1
    assert node_cache_get(cache, "t", node) is None
    assert node_cache_get(cache, "t", _Node()) is MISSING

    # clear() drops pinned node references while leaving the cache reusable
    cache.clear()
    assert len(cache) == 0
    assert not cache.closed
    del node
    assert node_ref() is None

    node2 = _Node()
    cache.put("t", node2, "v")
    assert cache.get("t", node2) == "v"

    # close() clears entries, returns MISSING on read, rejects writes, and breaks cycles without cyclic GC
    cycle_holder: dict[str, object] = {"back": cache}
    cache.put("cycle", node2, cycle_holder)
    cache_ref = weakref.ref(cache)
    del cycle_holder

    was_enabled = gc.isenabled()
    gc.disable()
    try:
        cache.close()
        assert cache.closed
        assert len(cache) == 0
        assert cache.get("t", node2) is MISSING
        with pytest.raises(RuntimeError, match="closed"):
            cache.put("t", node2, "after_close")
        del cache
        assert cache_ref() is None
    finally:
        if was_enabled:
            gc.enable()


def test_extract_module_cache_prefers_node_cache_attribute() -> None:
    from src.pkg.parser._syntax_queries.node_cache import NodeCache, extract_module_cache

    cache = NodeCache()

    class _Ctx:
        def __init__(self) -> None:
            self.node_cache = cache

    assert extract_module_cache(_Ctx()) is cache




def test_a_context_carries_the_container_cache_only_as_node_cache() -> None:
    import dataclasses

    from src.pkg.parser._syntax_queries.node_cache import NodeCache, extract_module_cache
    from src.pkg.walk.context import Context, ModuleFrame

    class OnlyData:
        data = {"module_cache": {}}

    class OnlyFrame:
        module_frame = ModuleFrame(module_raw=object())

    cache = NodeCache()
    ctx = Context(scope=None).with_node_cache(cache).with_module_frame(ModuleFrame(module_raw=object()))

    assert "cache" not in {field.name for field in dataclasses.fields(ModuleFrame)}
    assert "module_cache" not in ctx.data
    assert extract_module_cache(ctx) is cache
    assert extract_module_cache(OnlyData()) is None
    assert extract_module_cache(OnlyFrame()) is None
