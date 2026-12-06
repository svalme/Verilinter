# vnode/identifier_vnode.py
from ..parser.syntax import identifier_name, raw_node_children
from ..parser.types import RawNode, SyntaxNode, SyntaxTree
from ..vnodes.syntax_vnode import SyntaxVNode


class IdentifierNameVNode(SyntaxVNode):
    def __init__(self, raw: SyntaxNode, tree: SyntaxTree) -> None:
        super().__init__(raw, tree)

    @property
    def identifier_name(self) -> str:
        return identifier_name(self.raw) or ""

    @property
    def raw_children(self) -> list[RawNode]:
        return raw_node_children(self.raw)
