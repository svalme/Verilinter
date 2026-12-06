# src/pkg/handlers/register_handlers.py
from __future__ import annotations

from typing import Any

from ..parser.types import (
    BlockStatementNode,
    CaseGenerateNode,
    CaseStatementNode,
    ClockingDeclarationNode,
    DeclaratorNode,
    ForLoopStatementNode,
    ForwardTypedefDeclarationNode,
    FunctionDeclarationNode,
    GenerateBlockNode,
    GenvarDeclarationNode,
    HierarchyInstantiationNode,
    IDENTIFIER_NAME_NODE_TYPES,
    LoopGenerateNode,
    ModuleDeclarationNode,
    PackageImportDeclarationNode,
    PrimitiveDeclarationNode,
    ProceduralBlockNode,
    ReturnStatementNode,
    SignalEventExpressionNode,
    StructUnionTypeNode,
    SyntaxNode,
    Token,
    TypeParameterDeclarationNode,
    TypedefDeclarationNode,
)
from ..vnodes.vnode_factory import VNodeFactory
from ..walk.dispatch import Dispatch, Handler
from .declarations.clocking_declaration_handler import ClockingDeclarationHandler
from .declarations.declarator_handler import DeclaratorHandler
from .declarations.function_declaration_handler import FunctionDeclarationHandler
from .declarations.module_declaration_handler import ModuleDeclarationHandler
from .declarations.package_import_handler import PackageImportHandler
from .declarations.primitive_declaration_handler import PrimitiveDeclarationHandler
from .declarations.typedef_declaration_handler import (
    TypeParameterDeclarationHandler,
    TypedefDeclarationHandler,
)
from .default_handler import DefaultHandler
from .hierarchy_instantiation_handler import HierarchyInstantiationHandler
from .identifier_name_handler import IdentifierNameHandler
from .statements.block_statement_handler import BlockStatementHandler
from .statements.case_generate_handler import CaseGenerateHandler
from .statements.case_statement_handler import CaseStatementHandler
from .statements.for_loop_statement_handler import ForLoopStatementHandler
from .statements.procedural_block_handler import ProceduralBlockHandler
from .statements.return_statement_handler import ReturnStatementHandler
from .statements.signal_event_expression_handler import SignalEventExpressionHandler
from .statements.type_and_generate_scope_handler import (
    GenerateBlockHandler,
    GenvarDeclarationHandler,
    LoopGenerateHandler,
    StructUnionTypeHandler,
)
from .syntax_node_handler import SyntaxNodeHandler
from .token_handler import TokenHandler

HANDLER_MAPPINGS: tuple[tuple[type[Any], type[Handler]], ...] = (
    (Token, TokenHandler),
    (SyntaxNode, SyntaxNodeHandler),
    (ModuleDeclarationNode, ModuleDeclarationHandler),
    (FunctionDeclarationNode, FunctionDeclarationHandler),
    (PackageImportDeclarationNode, PackageImportHandler),
    (PrimitiveDeclarationNode, PrimitiveDeclarationHandler),
    (ClockingDeclarationNode, ClockingDeclarationHandler),
    (ProceduralBlockNode, ProceduralBlockHandler),
    (CaseStatementNode, CaseStatementHandler),
    (CaseGenerateNode, CaseGenerateHandler),
    (BlockStatementNode, BlockStatementHandler),
    (ForLoopStatementNode, ForLoopStatementHandler),
    (StructUnionTypeNode, StructUnionTypeHandler),
    (LoopGenerateNode, LoopGenerateHandler),
    (GenerateBlockNode, GenerateBlockHandler),
    (GenvarDeclarationNode, GenvarDeclarationHandler),
    (ForwardTypedefDeclarationNode, TypedefDeclarationHandler),
    (TypedefDeclarationNode, TypedefDeclarationHandler),
    (TypeParameterDeclarationNode, TypeParameterDeclarationHandler),
    (ReturnStatementNode, ReturnStatementHandler),
    (SignalEventExpressionNode, SignalEventExpressionHandler),
    (DeclaratorNode, DeclaratorHandler),
    *((raw_type, IdentifierNameHandler) for raw_type in IDENTIFIER_NAME_NODE_TYPES),
    (HierarchyInstantiationNode, HierarchyInstantiationHandler),
)

def build_dispatch(factory: VNodeFactory | None = None) -> Dispatch:
    """Return a fresh Dispatch table populated with new instances of all registered handlers."""
    return Dispatch(
        default_handler=DefaultHandler(factory),
        registry={raw_cls: handler_cls() for raw_cls, handler_cls in HANDLER_MAPPINGS},
    )


dispatch: Dispatch = build_dispatch()
