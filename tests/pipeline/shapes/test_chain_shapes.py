"""How the work of the walk grows with the length of an if / else-if chain.

Branch `k` of a chain sits `k` levels below its head, so a query that starts again at the root for each identifier use
pays `k` for it and `n * n / 2` over the chain. The counts below are of one cold analysis of a block with `n` links; each
must grow by a fixed step per link, which means the step from 16 to 32 links is twice the step from 8 to 16."""
from __future__ import annotations

from pathlib import Path

import pytest

from src.pkg.pipeline.engine import analyze
from tests.support.designs import else_if_chain, else_if_chain_of_blocks
from tests.support.pass_counting import count_calls

# the ancestor queries of a use: the block, the continuous assign, the port connection and the writes around it
ANCESTOR_QUERIES = [
    "literals.py:is_procedural_block",
    "literals.py:is_continuous_assign",
    "instantiation.py:is_port_connection_node",
    "access.py:unary_write_operand",
    "access.py:assignment_left",
    "context.py:iter_ancestors",
    "branches.py:_construct_identity",
    # the position of a link in its chain, the generate constructs above a write
    "conditional_shapes.py:is_else_if_continuation",
    "conditional_shapes.py:is_conditional_statement",
    "node_kind_checks.py:is_if_generate_node",
    "node_kind_checks.py:is_case_generate_node",
    "generate_loops.py:_generate_chain",
]

# the same chain with a `begin ... end` block as the branch of every link: the nesting depth of each block
BLOCK_CHAIN_QUERIES = [
    "conditional_shapes.py:is_else_if_continuation",
    "conditional_shapes.py:is_conditional_statement",
    "literals.py:is_procedural_block",
    "context.py:iter_ancestors",
]


def _counts(root: Path, branches: int) -> dict[str, int]:
    root.mkdir(parents=True, exist_ok=True)
    path = root / "design.sv"
    path.write_bytes(else_if_chain(branches).encode("utf-8"))
    return count_calls(lambda: analyze([path], jobs=1, use_cache=False), ANCESTOR_QUERIES)


@pytest.fixture(scope="module")
def counts_by_length(tmp_path_factory: pytest.TempPathFactory) -> dict[int, dict[str, int]]:
    root = tmp_path_factory.mktemp("chains")
    return {n: _counts(root / f"n{n}", n) for n in (8, 16, 32)}


@pytest.mark.parametrize("query", ANCESTOR_QUERIES)
def test_an_ancestor_query_grows_by_one_step_per_link_of_the_chain(counts_by_length, query: str) -> None:
    eight, sixteen, thirty_two = (counts_by_length[n][query] for n in (8, 16, 32))

    assert thirty_two - sixteen == 2 * (sixteen - eight), (query, eight, sixteen, thirty_two)


def _block_chain_counts(root: Path, branches: int) -> dict[str, int]:
    root.mkdir(parents=True, exist_ok=True)
    path = root / "design.sv"
    path.write_bytes(else_if_chain_of_blocks(branches).encode("utf-8"))
    return count_calls(lambda: analyze([path], jobs=1, use_cache=False), BLOCK_CHAIN_QUERIES)


@pytest.fixture(scope="module")
def block_counts_by_length(tmp_path_factory: pytest.TempPathFactory) -> dict[int, dict[str, int]]:
    root = tmp_path_factory.mktemp("block_chains")
    return {n: _block_chain_counts(root / f"n{n}", n) for n in (8, 16, 32)}


@pytest.mark.parametrize("query", BLOCK_CHAIN_QUERIES)
def test_a_query_of_a_chain_of_blocks_grows_by_one_step_per_link(block_counts_by_length, query: str) -> None:
    eight, sixteen, thirty_two = (block_counts_by_length[n][query] for n in (8, 16, 32))

    assert thirty_two - sixteen == 2 * (sixteen - eight), (query, eight, sixteen, thirty_two)
