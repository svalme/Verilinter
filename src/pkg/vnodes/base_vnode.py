from abc import ABC, abstractmethod
from typing import TypedDict, NotRequired

from ..parser.types import RawNode, SyntaxTree


class Expansion(TypedDict):
    """Where a macro body holds the code a finding is about: the macro, and the place in its body."""

    macro: str
    file: str
    line: int
    col: int


class Location(TypedDict, total=False):
    line: int
    col: int
    file: str
    expansion: NotRequired[Expansion]  # present only when the code was written in a macro body, not at the place reported


class BaseVNode(ABC):
    def __init__(self, raw: RawNode, tree: SyntaxTree) -> None:
        self.raw = raw
        self.tree = tree

    @abstractmethod
    def snippet(self) -> str: ...

    @property
    def location(self) -> Location | None:
        return None

    @property
    def raw_children(self) -> list[RawNode]:
        return []
