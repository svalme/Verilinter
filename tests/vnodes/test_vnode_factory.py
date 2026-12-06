from __future__ import annotations

from unittest.mock import Mock

from src.pkg.parser.types import SyntaxNode, SyntaxTree, Token
from src.pkg.vnodes.base_vnode import BaseVNode
from src.pkg.vnodes.register_vnodes import build_vnode_factory
from src.pkg.vnodes.syntax_vnode import SyntaxVNode
from src.pkg.vnodes.token_vnode import TokenVNode
from src.pkg.vnodes.vnode_factory import VNodeFactory, vnode_factory


class TestVNodeFactory:
    """Test cases for VNodeFactory class."""

    def test_vnode_factory_is_default_instance(self) -> None:
        """Test that vnode_factory is an instance of VNodeFactory."""
        assert isinstance(vnode_factory, VNodeFactory)

    def test_register_decorator_stores_vnode_class(self) -> None:
        """Test that register decorator stores vnode classes on the factory instance."""
        factory = VNodeFactory()
        mock_type = Mock()

        class TestVNode(BaseVNode):
            pass

        registered = factory.register(mock_type)(TestVNode)

        assert registered is TestVNode
        assert factory._node_map.get(mock_type) is TestVNode

    def test_create_returns_registered_vnode_for_token(self) -> None:
        """Test that create returns the registered vnode class for a Token."""
        factory = VNodeFactory()
        mock_token = Mock(spec=Token)
        mock_tree = Mock(spec=SyntaxTree)

        mock_vnode_class = Mock()
        mock_vnode_instance = Mock(spec=BaseVNode)
        mock_vnode_class.return_value = mock_vnode_instance

        factory._node_map[type(mock_token)] = mock_vnode_class

        result = factory.create(mock_token, mock_tree)

        mock_vnode_class.assert_called_once_with(mock_token, mock_tree)
        assert result is mock_vnode_instance

    def test_create_returns_default_token_vnode_for_unregistered_token(self) -> None:
        """Test that create returns TokenVNode for unregistered Token types."""
        factory = VNodeFactory()
        mock_token = Mock(spec=Token)
        mock_tree = Mock(spec=SyntaxTree)

        result = factory.create(mock_token, mock_tree)

        assert isinstance(result, TokenVNode)
        assert result.raw is mock_token
        assert result.tree is mock_tree

    def test_create_returns_default_syntax_vnode_for_unregistered_syntax_node(self) -> None:
        """Test that create returns SyntaxVNode for unregistered SyntaxNode types."""
        factory = VNodeFactory()
        mock_syntax_node = Mock(spec=SyntaxNode)
        mock_tree = Mock(spec=SyntaxTree)

        result = factory.create(mock_syntax_node, mock_tree)

        assert isinstance(result, SyntaxVNode)
        assert result.raw is mock_syntax_node
        assert result.tree is mock_tree

    def test_create_with_registered_syntax_node_type(self) -> None:
        """Test create with a registered SyntaxNode type."""
        factory = VNodeFactory()
        mock_syntax_node = Mock(spec=SyntaxNode)
        mock_tree = Mock(spec=SyntaxTree)

        class CustomSyntaxVNode(SyntaxVNode):
            pass

        factory._node_map[type(mock_syntax_node)] = CustomSyntaxVNode

        result = factory.create(mock_syntax_node, mock_tree)

        assert isinstance(result, CustomSyntaxVNode)
        assert result.raw is mock_syntax_node
        assert result.tree is mock_tree

    def test_create_falls_back_to_token_vnode_when_map_is_empty(self) -> None:
        """Test that create returns TokenVNode when no type is registered for the given token."""
        factory = VNodeFactory()
        mock_token = Mock(spec=Token)
        mock_tree = Mock(spec=SyntaxTree)

        result = factory.create(mock_token, mock_tree)

        assert isinstance(result, TokenVNode)

    def test_register_with_multiple_vnodes(self) -> None:
        """Test registering multiple vnode types."""
        factory = VNodeFactory()
        mock_type1 = Mock(name="Type1")
        mock_type2 = Mock(name="Type2")

        class TestVNode1(BaseVNode):
            pass

        class TestVNode2(BaseVNode):
            pass

        factory.register(mock_type1)(TestVNode1)
        factory.register(mock_type2)(TestVNode2)

        assert factory._node_map.get(mock_type1) is TestVNode1
        assert factory._node_map.get(mock_type2) is TestVNode2

    def test_vnode_factory_instances_are_isolated(self) -> None:
        """Test that separate VNodeFactory instances do not share mutable registry state."""
        factory1 = VNodeFactory()
        factory2 = VNodeFactory()

        class CustomVNode(BaseVNode):
            pass

        factory1.register(int)(CustomVNode)

        assert factory1._node_map is not factory2._node_map
        assert int in factory1._node_map
        assert int not in factory2._node_map

    def test_build_vnode_factory_returns_populated_isolated_copy(self) -> None:
        """Test that build_vnode_factory copies default registrations into an isolated instance."""
        built = build_vnode_factory()

        assert built is not vnode_factory
        assert built._node_map == vnode_factory._node_map
        assert built._node_map is not vnode_factory._node_map
