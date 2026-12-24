"""Every cache tag is created by `cache_tag`, so two modules cannot share one by accident.

A bare string passed as a tag to the cache functions, or a module-level tag constant assigned a string, would escape the
registry of `caching/tags.py`."""
from __future__ import annotations

import ast
from pathlib import Path

SRC_ROOT = Path(__file__).resolve().parents[2] / "src" / "pkg"

# function -> position of its tag argument (a keyword `tag` is also read)
TAG_ARGUMENT = {"node_cache_get": 1, "node_cache_put": 1, "chain_value": 2, "memoized_node_query": 0}
# the questions a walk context keeps for its ancestors: the key is the first argument
CONTEXT_QUERIES = {"nearest", "collect", "collect_above", "fold"}
# the module that defines the cache functions and passes a tag it was given
EXEMPT = {"caching/node_cache.py"}


def _is_bare_string(node: ast.expr | None) -> bool:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return True
    # an f-string must start with a name that was registered, as in f"{_TAG}:{suffix}"
    return isinstance(node, ast.JoinedStr) and not (node.values and isinstance(node.values[0], ast.FormattedValue))


def _calls_with_bare_tags(tree: ast.Module) -> list[int]:
    lines: list[int] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        function = node.func
        name = function.id if isinstance(function, ast.Name) else function.attr if isinstance(function, ast.Attribute) else None
        if name not in TAG_ARGUMENT:
            continue
        keywords = {keyword.arg: keyword.value for keyword in node.keywords}
        position = TAG_ARGUMENT[name]
        tag = keywords.get("tag") or (node.args[position] if len(node.args) > position else None)
        if _is_bare_string(tag):
            lines.append(node.lineno)
    return lines


def _tag_constants_with_strings(tree: ast.Module) -> list[int]:
    lines: list[int] = []
    for node in tree.body:
        if not (isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)):
            continue
        name = node.targets[0].id
        if (name.endswith("_TAG") or name.endswith("_COUNT")) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
            lines.append(node.lineno)
    return lines


def test_no_cache_tag_is_a_bare_string() -> None:
    found: list[str] = []
    for path in sorted(SRC_ROOT.rglob("*.py")):
        relative = path.relative_to(SRC_ROOT).as_posix()
        if "__pycache__" in path.parts or relative in EXEMPT:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        found += [f"{relative}:{line} passes a string as a cache tag" for line in _calls_with_bare_tags(tree)]
        found += [f"{relative}:{line} assigns a string to a tag constant" for line in _tag_constants_with_strings(tree)]

    assert not found, (
        "Create a cache tag with `cache_tag(name, __name__)` from `caching/tags.py`, so that no other module can use the same "
        "name:\n" + "\n".join(found)
    )


def test_the_check_finds_a_bare_string_tag() -> None:
    tree = ast.parse('node_cache_get(cache, "a_tag", node)\nchain_value(raw, cache, f"plain", base, step)\nX_TAG = "name"\n')

    assert _calls_with_bare_tags(tree) == [1, 2]
    assert _tag_constants_with_strings(tree) == [3]


def test_the_check_accepts_a_registered_tag_and_a_suffix_built_from_one() -> None:
    tree = ast.parse('node_cache_get(cache, _TAG, node)\nchain_value(raw, cache, f"{_TAG}:{n}", base, step)\n_TAG = cache_tag("x", __name__)\n')

    assert _calls_with_bare_tags(tree) == []
    assert _tag_constants_with_strings(tree) == []


def _context_queries_with_bare_keys(tree: ast.Module) -> list[int]:
    return [
        node.lineno
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr in CONTEXT_QUERIES
        and node.args
        and _is_bare_string(node.args[0])
    ]


def test_no_context_query_key_is_a_bare_string() -> None:
    found: list[str] = []
    for path in sorted(SRC_ROOT.rglob("*.py")):
        relative = path.relative_to(SRC_ROOT).as_posix()
        if "__pycache__" in path.parts:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        found += [f"{relative}:{line} passes a string as a context query key" for line in _context_queries_with_bare_keys(tree)]

    assert not found, (
        "Create a context query key with `query_key(name, __name__)` from `caching/tags.py`, so that no other module can "
        "use the same name:\n" + "\n".join(found)
    )


def test_the_check_finds_a_bare_string_context_query_key() -> None:
    tree = ast.parse('ctx.nearest("a_key", test)\nctx.fold(KEY, step, 0)\n')

    assert _context_queries_with_bare_keys(tree) == [1]
