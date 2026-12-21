"""Predicates that ask only the kind of a node (an initial block, a function declaration, a case statement, a shift).

A question that reads more than the kind belongs to the module of the shape it describes (see `tests/meta/test_predicate_placement.py`).
"""
from ..node_access import kind_of
from ..syntax_kinds import (
    ALIAS_STATEMENT_KIND,
    ALWAYS_COMB_BLOCK_KIND,
    ALWAYS_FF_BLOCK_KIND,
    ALWAYS_LATCH_BLOCK_KIND,
    BIND_DIRECTIVE_KIND,
    CHANDLE_TYPE_KIND,
    CONCATENATION_EXPRESSION_KIND,
    CHECKER_DECLARATION_KIND,
    CLASS_DECLARATION_KIND,
    CLOCKING_DECLARATION_KIND,
    CONFIG_DECLARATION_KIND,
    COVERGROUP_DECLARATION_KIND,
    DPI_IMPORT_EXPORT_KINDS,
    EXPECT_RESTRICT_PROPERTY_KINDS,
    FINAL_BLOCK_KIND,
    FUNCTION_DECLARATION_KIND,
    HIERARCHY_INSTANTIATION_KIND,
    INVOCATION_EXPRESSION_KIND,
    NAMED_ARGUMENT_KIND,
    ORDERED_ARGUMENT_KIND,
    IF_GENERATE_KIND,
    INITIAL_BLOCK_KIND,
    INTERFACE_DECLARATION_KIND,
    LET_DECLARATION_KIND,
    LOOP_GENERATE_KIND,
    MODPORT_DECLARATION_KIND,
    PACKAGE_DECLARATION_KIND,
    PRIMITIVE_DECLARATION_KIND,
    PROGRAM_DECLARATION_KIND,
    PROPERTY_DECLARATION_KIND,
    QUEUE_DIMENSION_SPECIFIER_KIND,
    RANDSEQUENCE_STATEMENT_KIND,
    RANGE_DIMENSION_SPECIFIER_KIND,
    REAL_TYPE_KINDS,
    SEQUENCE_DECLARATION_KIND,
    SPECIFY_BLOCK_KIND,
    STRING_TYPE_KIND,
    TASK_DECLARATION_KIND,
    VARIABLE_DIMENSION_KIND,
    VIRTUAL_INTERFACE_TYPE_KIND,
    WILDCARD_DIMENSION_SPECIFIER_KIND,
    ASSIGNMENT_KINDS,
    BLOCK_STATEMENT_KINDS,
    CASE_STATEMENT_KIND,
    COMPARISON_EXPRESSION_KINDS,
    CONCURRENT_ASSERTION_KINDS,
    CONDITIONAL_STATEMENT_KIND,
    CONTINUOUS_ASSIGN_KIND,
    DELAY_CONTROL_KINDS,
    DIVIDE_EXPRESSION_KIND,
    DO_WHILE_STATEMENT_KIND,
    IMMEDIATE_ASSERTION_KINDS,
    INTEGER_LITERAL_EXPRESSION_KIND,
    UNBASED_UNSIZED_LITERAL_EXPRESSION_KIND,
    MOD_EXPRESSION_KIND,
    PROCEDURAL_BLOCK_KINDS,
    READ_WRITE_ASSIGNMENT_KINDS,
    READ_WRITE_UNARY_KINDS,
    SHIFT_EXPRESSION_KINDS,
)
from ..types import (
    CaseGenerateNode,
    DataTypeNode,
    IfGenerateNode,
    LoopGenerateNode,
    CaseStatementNode,
    IDENTIFIER_NAME_NODE_TYPES,
    ProceduralBlockNode,
)


def is_initial_block(raw: object) -> bool:
    return kind_of(raw) == INITIAL_BLOCK_KIND


def is_final_block(raw: object) -> bool:
    return kind_of(raw) == FINAL_BLOCK_KIND


def is_always_latch_block(raw: object) -> bool:
    return kind_of(raw) == ALWAYS_LATCH_BLOCK_KIND


def is_always_ff_block(raw: object) -> bool:
    return kind_of(raw) == ALWAYS_FF_BLOCK_KIND


def is_always_comb_block(raw: object) -> bool:
    return kind_of(raw) == ALWAYS_COMB_BLOCK_KIND


def is_case_generate_node(raw: object) -> bool:
    return isinstance(raw, CaseGenerateNode)


def is_checker_declaration_node(raw: object) -> bool:
    return kind_of(raw) == CHECKER_DECLARATION_KIND


def is_clocking_declaration_node(raw: object) -> bool:
    return kind_of(raw) == CLOCKING_DECLARATION_KIND


def is_interface_declaration_node(raw: object) -> bool:
    return kind_of(raw) == INTERFACE_DECLARATION_KIND


def is_modport_declaration_node(raw: object) -> bool:
    return kind_of(raw) == MODPORT_DECLARATION_KIND


def is_loop_generate_node(raw: object) -> bool:
    return isinstance(raw, LoopGenerateNode) or kind_of(raw) == LOOP_GENERATE_KIND


def is_if_generate_node(raw: object) -> bool:
    return isinstance(raw, IfGenerateNode) or kind_of(raw) == IF_GENERATE_KIND


def is_task_declaration_node(raw: object) -> bool:
    return kind_of(raw) == TASK_DECLARATION_KIND


def is_function_declaration_node(raw: object) -> bool:
    return kind_of(raw) == FUNCTION_DECLARATION_KIND


def is_class_declaration_node(raw: object) -> bool:
    return kind_of(raw) == CLASS_DECLARATION_KIND


def is_covergroup_declaration_node(raw: object) -> bool:
    return kind_of(raw) == COVERGROUP_DECLARATION_KIND


def is_sequence_declaration_node(raw: object) -> bool:
    return kind_of(raw) == SEQUENCE_DECLARATION_KIND


def is_property_declaration_node(raw: object) -> bool:
    return kind_of(raw) == PROPERTY_DECLARATION_KIND


def is_let_declaration_node(raw: object) -> bool:
    return kind_of(raw) == LET_DECLARATION_KIND


def is_config_declaration_node(raw: object) -> bool:
    return kind_of(raw) == CONFIG_DECLARATION_KIND


def is_randsequence_statement_node(raw: object) -> bool:
    return kind_of(raw) == RANDSEQUENCE_STATEMENT_KIND


def is_expect_restrict_property_node(raw: object) -> bool:
    return kind_of(raw) in EXPECT_RESTRICT_PROPERTY_KINDS


def is_virtual_interface_type_node(raw: object) -> bool:
    return kind_of(raw) == VIRTUAL_INTERFACE_TYPE_KIND


def is_dpi_import_export_node(raw: object) -> bool:
    return kind_of(raw) in DPI_IMPORT_EXPORT_KINDS


def is_real_type_node(raw: object) -> bool:
    return kind_of(raw) in REAL_TYPE_KINDS


def is_string_type_node(raw: object) -> bool:
    return kind_of(raw) == STRING_TYPE_KIND


def is_chandle_type_node(raw: object) -> bool:
    return kind_of(raw) == CHANDLE_TYPE_KIND


def is_dynamic_array_dimension_node(raw: object) -> bool:
    """True for a bare `[]` dimension (`int arr[];`) -- a dynamic array. The same
    `VariableDimensionSyntax` node is used for every unpacked dimension form; a
    dynamic array is the one with no `specifier` child at all (contrast a fixed
    size `[4]`, a range `[3:0]`, a queue `[$]`, or an associative index `[string]`,
    all of which populate `specifier`)."""
    return kind_of(raw) == VARIABLE_DIMENSION_KIND and getattr(raw, "specifier", None) is None


def is_queue_dimension_node(raw: object) -> bool:
    return kind_of(raw) == QUEUE_DIMENSION_SPECIFIER_KIND


def is_associative_array_dimension_node(raw: object) -> bool:
    """True for an associative-array dimension: a wildcard index (`arr[*]`), or an
    explicit built-in-type index (`arr[string]`, `arr[int]`, `arr[byte]`, ...).

    A user-defined-type index (`arr[my_type_t]`) is deliberately NOT recognized:
    it parses as an ordinary `IdentifierNameSyntax` under the same
    `RangeDimensionSpecifier` -> `BitSelect` shape as a perfectly ordinary
    parameter-sized fixed array (`arr[WIDTH]`), and telling the two apart needs
    type/symbol resolution this syntax-only check doesn't have -- guessing would
    misfire on completely ordinary, rule-compliant RTL. `sl.DataTypeSyntax` is the
    real discriminator for the recognized cases: a dimension index is always an
    expression syntactically, so a genuine type-keyword node there (`KeywordTypeSyntax`
    for `string`, `IntegerTypeSyntax` for `int`/`byte`/`bit`/...) is unambiguous.
    """
    kind = kind_of(raw)
    if kind == WILDCARD_DIMENSION_SPECIFIER_KIND:
        return True
    if kind != RANGE_DIMENSION_SPECIFIER_KIND:
        return False
    selector = getattr(raw, "selector", None)
    index_expr = getattr(selector, "expr", None)
    return isinstance(index_expr, DataTypeNode)


def is_program_declaration_node(raw: object) -> bool:
    return kind_of(raw) == PROGRAM_DECLARATION_KIND


def is_package_declaration_node(raw: object) -> bool:
    return kind_of(raw) == PACKAGE_DECLARATION_KIND


def is_specify_block_node(raw: object) -> bool:
    return kind_of(raw) == SPECIFY_BLOCK_KIND


def is_primitive_declaration_node(raw: object) -> bool:
    return kind_of(raw) == PRIMITIVE_DECLARATION_KIND


def is_alias_statement_node(raw: object) -> bool:
    return kind_of(raw) == ALIAS_STATEMENT_KIND


def is_bind_directive_node(raw: object) -> bool:
    return kind_of(raw) == BIND_DIRECTIVE_KIND


def is_assignment_expression(raw: object) -> bool:
    return kind_of(raw) in ASSIGNMENT_KINDS


def is_read_write_assignment_expression(raw: object) -> bool:
    return kind_of(raw) in READ_WRITE_ASSIGNMENT_KINDS


def is_read_write_unary_expression(raw: object) -> bool:
    return kind_of(raw) in READ_WRITE_UNARY_KINDS


def is_procedural_block(raw: object) -> bool:
    return isinstance(raw, ProceduralBlockNode) or kind_of(raw) in PROCEDURAL_BLOCK_KINDS


def is_continuous_assign(raw: object) -> bool:
    return kind_of(raw) == CONTINUOUS_ASSIGN_KIND


def is_identifier_name_node(raw: object) -> bool:
    return isinstance(raw, IDENTIFIER_NAME_NODE_TYPES)


def is_unsized_literal(raw: object) -> bool:
    return kind_of(raw) == INTEGER_LITERAL_EXPRESSION_KIND


def is_width_adaptive_literal(raw: object) -> bool:
    """True for a literal with no width of its own: an unbased unsized fill (`'0`, `'1`, `'x`, `'z`) or an
    unsized decimal (`0`). It tests the node itself; a parenthesized literal is `is_width_adaptive_operand`."""
    return kind_of(raw) in (INTEGER_LITERAL_EXPRESSION_KIND, UNBASED_UNSIZED_LITERAL_EXPRESSION_KIND)


def is_comparison_expression(raw: object) -> bool:
    """True if `raw` is a comparison expression (==, !=, <, <=, >, >=, ===, !==, ==?, !=?)."""
    return kind_of(raw) in COMPARISON_EXPRESSION_KINDS


def is_shift_expression(raw: object) -> bool:
    return kind_of(raw) in SHIFT_EXPRESSION_KINDS


def is_hierarchy_instantiation(raw: object) -> bool:
    return kind_of(raw) == HIERARCHY_INSTANTIATION_KIND


def is_concatenation_expression(raw: object) -> bool:
    return kind_of(raw) == CONCATENATION_EXPRESSION_KIND


def is_ordered_argument(raw: object) -> bool:
    return kind_of(raw) == ORDERED_ARGUMENT_KIND


def is_named_argument(raw: object) -> bool:
    return kind_of(raw) == NAMED_ARGUMENT_KIND


def is_invocation_expression(raw: object) -> bool:
    return kind_of(raw) == INVOCATION_EXPRESSION_KIND


def is_divide_or_mod_expression(raw: object) -> bool:
    return kind_of(raw) in (DIVIDE_EXPRESSION_KIND, MOD_EXPRESSION_KIND)


def is_case_statement(raw: object) -> bool:
    return isinstance(raw, CaseStatementNode) or kind_of(raw) == CASE_STATEMENT_KIND


def is_delay_control_node(raw: object) -> bool:
    return kind_of(raw) in DELAY_CONTROL_KINDS


def is_immediate_assertion_node(raw: object) -> bool:
    return kind_of(raw) in IMMEDIATE_ASSERTION_KINDS


def is_concurrent_assertion_node(raw: object) -> bool:
    return kind_of(raw) in CONCURRENT_ASSERTION_KINDS


def is_do_while_statement(raw: object) -> bool:
    return kind_of(raw) == DO_WHILE_STATEMENT_KIND


def is_conditional_statement(raw: object) -> bool:
    return kind_of(raw) == CONDITIONAL_STATEMENT_KIND


def is_block_statement(raw: object) -> bool:
    return kind_of(raw) in BLOCK_STATEMENT_KINDS
