"""The generate constructs around a node: the loops, and the `if` and `case` branches the node sits in.

Both questions of `analysis/generate/` (the values of the enclosing loops, and whether the default parameters switch off an
enclosing branch) start from this chain, so a node's parents are climbed for it once. The chain of a node is its own step up in
front of its parent's chain: with a cache (the module cache, or a context that holds one) each node on the way up keeps its
chain, a node under a deep nest reads the chain of the first ancestor already known, and nodes with no generate construct
between them share one chain object. The branch links are objects compared by identity, so a memo keyed on one is a lookup and
not a comparison of everything above it."""
from __future__ import annotations

from dataclasses import dataclass

from ...caching.tags import cache_tag
from ...parser.node_access import kind_of
from ...parser.syntax import chain_value, is_case_generate_node, is_if_generate_node
from ...parser.syntax_kinds import LOOP_GENERATE_KIND

_CHAIN_TAG = cache_tag("generate_chain", __name__)


@dataclass(frozen=True, eq=False)
class BranchLink:
    """One `if` or `case` generate that a node sits under: the construct, the child of it on the way down to the node (the
    branch), and the link of the next construct out, or None."""

    construct: object
    branch: object
    outer: "BranchLink | None"


@dataclass(frozen=True)
class GenerateChain:
    """`loops` are the generate loops above a node, innermost first; `branches` is the link of the innermost `if` or `case`
    generate above it."""

    loops: tuple[object, ...] = ()
    branches: BranchLink | None = None


_NO_CHAIN = GenerateChain()


def branch_links(chain: GenerateChain) -> list[BranchLink]:
    """The links of the chain, innermost first."""
    links: list[BranchLink] = []
    link = chain.branches
    while link is not None:
        links.append(link)
        link = link.outer
    return links


def generate_chain(raw: object, cache: object | None = None) -> GenerateChain:
    """The generate loops and the `if` and `case` branches above `raw`."""

    def step(child: object, above: object, chain: GenerateChain) -> GenerateChain:
        if kind_of(above) == LOOP_GENERATE_KIND:
            return GenerateChain((above,) + chain.loops, chain.branches)
        if is_if_generate_node(above) or is_case_generate_node(above):
            return GenerateChain(chain.loops, BranchLink(above, child, chain.branches))
        return chain

    return chain_value(raw, cache, _CHAIN_TAG, lambda _last: _NO_CHAIN, step)
