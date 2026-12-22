"""pyslang syntax and token kinds, one named constant per kind.

Exception to the 700-line rule: this is one table of constants. It has no logic to split by concern, and
the kind names are looked up here and nowhere else (`tests/meta/test_file_size_limits.py` lists it).
"""
import pyslang as sl


def _syntax_kind(name: str) -> object | None:
    return getattr(sl.SyntaxKind, name, None)


def _token_kind(name: str) -> object | None:
    return getattr(sl.TokenKind, name, None)


ALWAYS_BLOCK_KIND = sl.SyntaxKind.AlwaysBlock
ALWAYS_COMB_BLOCK_KIND = sl.SyntaxKind.AlwaysCombBlock
ALWAYS_FF_BLOCK_KIND = _syntax_kind("AlwaysFFBlock") or sl.SyntaxKind.AlwaysFFBlock
ALWAYS_LATCH_BLOCK_KIND = sl.SyntaxKind.AlwaysLatchBlock
INITIAL_BLOCK_KIND = sl.SyntaxKind.InitialBlock
FINAL_BLOCK_KIND = sl.SyntaxKind.FinalBlock
CONTINUOUS_ASSIGN_KIND = sl.SyntaxKind.ContinuousAssign
GENERATE_BLOCK_KIND = sl.SyntaxKind.GenerateBlock
GENERATE_REGION_KIND = sl.SyntaxKind.GenerateRegion
GENVAR_KEYWORD_KIND = _token_kind("GenVarKeyword")
CLOCKING_DECLARATION_KIND = _syntax_kind("ClockingDeclaration")
CONDITIONAL_STATEMENT_KIND = _syntax_kind("ConditionalStatement")
CONDITIONAL_EXPRESSION_KIND = _syntax_kind("ConditionalExpression")
ELSE_CLAUSE_KIND = _syntax_kind("ElseClause")
MODULE_DECLARATION_KIND = _syntax_kind("ModuleDeclaration")
EVENT_TYPE_KIND = _syntax_kind("EventType")
ENUM_TYPE_KIND = _syntax_kind("EnumType")
STRUCT_UNION_MEMBER_KIND = _syntax_kind("StructUnionMember")
VOID_TYPE_KIND = _syntax_kind("VoidType")
COMPILATION_UNIT_KIND = _syntax_kind("CompilationUnit")
INTEGER_LITERAL_EXPRESSION_KIND = _syntax_kind("IntegerLiteralExpression")
INTEGER_VECTOR_EXPRESSION_KIND = _syntax_kind("IntegerVectorExpression")
VALUE_RANGE_EXPRESSION_KIND = _syntax_kind("ValueRangeExpression")
REAL_LITERAL_EXPRESSION_KIND = _syntax_kind("RealLiteralExpression")
TIME_LITERAL_EXPRESSION_KIND = _syntax_kind("TimeLiteralExpression")
UNBASED_UNSIZED_LITERAL_EXPRESSION_KIND = _syntax_kind("UnbasedUnsizedLiteralExpression")
EQUALITY_EXPRESSION_KIND = _syntax_kind("EqualityExpression")
INEQUALITY_EXPRESSION_KIND = _syntax_kind("InequalityExpression")
GREATER_THAN_EXPRESSION_KIND = _syntax_kind("GreaterThanExpression")
GREATER_THAN_EQUAL_EXPRESSION_KIND = _syntax_kind("GreaterThanEqualExpression")
LESS_THAN_EXPRESSION_KIND = _syntax_kind("LessThanExpression")
LESS_THAN_EQUAL_EXPRESSION_KIND = _syntax_kind("LessThanEqualExpression")
CASE_EQUALITY_EXPRESSION_KIND = _syntax_kind("CaseEqualityExpression")
CASE_INEQUALITY_EXPRESSION_KIND = _syntax_kind("CaseInequalityExpression")
WILDCARD_EQUALITY_EXPRESSION_KIND = _syntax_kind("WildcardEqualityExpression")
WILDCARD_INEQUALITY_EXPRESSION_KIND = _syntax_kind("WildcardInequalityExpression")
INSIDE_EXPRESSION_KIND = _syntax_kind("InsideExpression")

COMPARISON_EXPRESSION_KINDS = {
    kind
    for kind in (
        EQUALITY_EXPRESSION_KIND,
        INEQUALITY_EXPRESSION_KIND,
        GREATER_THAN_EXPRESSION_KIND,
        GREATER_THAN_EQUAL_EXPRESSION_KIND,
        LESS_THAN_EXPRESSION_KIND,
        LESS_THAN_EQUAL_EXPRESSION_KIND,
        CASE_EQUALITY_EXPRESSION_KIND,
        CASE_INEQUALITY_EXPRESSION_KIND,
        WILDCARD_EQUALITY_EXPRESSION_KIND,
        WILDCARD_INEQUALITY_EXPRESSION_KIND,
    )
    if kind is not None
}
FOR_LOOP_STATEMENT_KIND = _syntax_kind("ForLoopStatement")
CASE_STATEMENT_KIND = _syntax_kind("CaseStatement")
STANDARD_CASE_ITEM_KIND = _syntax_kind("StandardCaseItem")
DEFAULT_CASE_ITEM_KIND = _syntax_kind("DefaultCaseItem")
PATTERN_CASE_ITEM_KIND = _syntax_kind("PatternCaseItem")
CASE_ITEM_KINDS = {
    kind
    for kind in (
        STANDARD_CASE_ITEM_KIND,
        DEFAULT_CASE_ITEM_KIND,
        PATTERN_CASE_ITEM_KIND,
    )
    if kind is not None
}
TIMESCALE_DIRECTIVE_KIND = _syntax_kind("TimeScaleDirective")
MACRO_USAGE_KIND = _syntax_kind("MacroUsage")
DEFAULT_NETTYPE_DIRECTIVE_KIND = _syntax_kind("DefaultNetTypeDirective")
CHECKER_DECLARATION_KIND = _syntax_kind("CheckerDeclaration")
DO_WHILE_STATEMENT_KIND = _syntax_kind("DoWhileStatement")
INTERFACE_DECLARATION_KIND = _syntax_kind("InterfaceDeclaration")
LOOP_GENERATE_KIND = _syntax_kind("LoopGenerate")
MODPORT_DECLARATION_KIND = _syntax_kind("ModportDeclaration")
PACKAGE_DECLARATION_KIND = _syntax_kind("PackageDeclaration")
PACKAGE_IMPORT_DECLARATION_KIND = _syntax_kind("PackageImportDeclaration")
PROGRAM_DECLARATION_KIND = _syntax_kind("ProgramDeclaration")
TASK_DECLARATION_KIND = _syntax_kind("TaskDeclaration")
TIMING_CONTROL_STATEMENT_KIND = _syntax_kind("TimingControlStatement")
EXPRESSION_STATEMENT_KIND = _syntax_kind("ExpressionStatement")
IF_GENERATE_KIND = _syntax_kind("IfGenerate")
CASE_GENERATE_KIND = _syntax_kind("CaseGenerate")
SYSTEM_NAME_KIND = _syntax_kind("SystemName")
FUNCTION_PORT_KIND = _syntax_kind("FunctionPort")
ARGUMENT_LIST_KIND = _syntax_kind("ArgumentList")
ORDERED_ARGUMENT_KIND = _syntax_kind("OrderedArgument")
NAMED_ARGUMENT_KIND = _syntax_kind("NamedArgument")
EMPTY_ARGUMENT_KIND = _syntax_kind("EmptyArgument")
NAMED_PORT_CONNECTION_KIND = _syntax_kind("NamedPortConnection")
ORDERED_PORT_CONNECTION_KIND = _syntax_kind("OrderedPortConnection")
WILDCARD_PORT_CONNECTION_KIND = _syntax_kind("WildcardPortConnection")
EMPTY_PORT_CONNECTION_KIND = _syntax_kind("EmptyPortConnection")
EMPTY_NON_ANSI_PORT_KIND = _syntax_kind("EmptyNonAnsiPort")
PORT_CONNECTION_KINDS = {
    kind
    for kind in (
        NAMED_PORT_CONNECTION_KIND,
        ORDERED_PORT_CONNECTION_KIND,
        WILDCARD_PORT_CONNECTION_KIND,
        EMPTY_PORT_CONNECTION_KIND,
    )
    if kind is not None
}
NAMED_PARAM_ASSIGNMENT_KIND = _syntax_kind("NamedParamAssignment")
ORDERED_PARAM_ASSIGNMENT_KIND = _syntax_kind("OrderedParamAssignment")
PARAM_ASSIGNMENT_KINDS = {
    kind
    for kind in (
        NAMED_PARAM_ASSIGNMENT_KIND,
        ORDERED_PARAM_ASSIGNMENT_KIND,
    )
    if kind is not None
}
CONDITIONAL_STATEMENT_KIND = _syntax_kind("ConditionalStatement")
ELSE_CLAUSE_KIND = _syntax_kind("ElseClause")
ASSIGNMENT_PATTERN_ITEM_KIND = _syntax_kind("AssignmentPatternItem")
IMPLICIT_ANSI_PORT_KIND = _syntax_kind("ImplicitAnsiPort")
EXPLICIT_ANSI_PORT_KIND = _syntax_kind("ExplicitAnsiPort")
ANSI_PORT_KINDS = {
    kind
    for kind in (
        IMPLICIT_ANSI_PORT_KIND,
        EXPLICIT_ANSI_PORT_KIND,
    )
    if kind is not None
}
PORT_DECLARATION_KIND = _syntax_kind("PortDeclaration")
ALL_PORT_DECLARATION_KINDS = {
    kind
    for kind in (
        IMPLICIT_ANSI_PORT_KIND,
        EXPLICIT_ANSI_PORT_KIND,
        PORT_DECLARATION_KIND,
        FUNCTION_PORT_KIND,
    )
    if kind is not None
}
DATA_DECLARATION_KIND = _syntax_kind("DataDeclaration")
CHECKER_DATA_DECLARATION_KIND = _syntax_kind("CheckerDataDeclaration")
DATA_DECLARATION_KINDS = {
    kind
    for kind in (
        DATA_DECLARATION_KIND,
        CHECKER_DATA_DECLARATION_KIND,
    )
    if kind is not None
}
NET_DECLARATION_KIND = _syntax_kind("NetDeclaration")
USER_DEFINED_NET_DECLARATION_KIND = _syntax_kind("UserDefinedNetDeclaration")
NET_DECLARATION_KINDS = {
    kind
    for kind in (
        NET_DECLARATION_KIND,
        USER_DEFINED_NET_DECLARATION_KIND,
    )
    if kind is not None
}
PARAMETER_DECLARATION_KIND = _syntax_kind("ParameterDeclaration")
PARAMETER_DECLARATION_STATEMENT_KIND = _syntax_kind("ParameterDeclarationStatement")
PARAMETER_DECLARATION_KINDS = {
    kind
    for kind in (
        PARAMETER_DECLARATION_KIND,
        PARAMETER_DECLARATION_STATEMENT_KIND,
    )
    if kind is not None
}
IMPLICIT_TYPE_KIND = _syntax_kind("ImplicitType")
NET_PORT_HEADER_KIND = _syntax_kind("NetPortHeader")
TIME_UNITS_DECLARATION_KIND = _syntax_kind("TimeUnitsDeclaration")
PROCEDURAL_ASSIGN_STATEMENT_KIND = _syntax_kind("ProceduralAssignStatement")
PROCEDURAL_FORCE_STATEMENT_KIND = _syntax_kind("ProceduralForceStatement")
SIGNAL_EVENT_EXPRESSION_KIND = _syntax_kind("SignalEventExpression")
TIMING_CONTROL_EXPRESSION_KIND = _syntax_kind("TimingControlExpression")
PORT_REFERENCE_KIND = _syntax_kind("PortReference")
NON_ANSI_PORT_LIST_KIND = _syntax_kind("NonAnsiPortList")
VARIABLE_PORT_HEADER_KIND = _syntax_kind("VariablePortHeader")
BLOCK_STATEMENT_KINDS = {
    kind
    for kind in (
        _syntax_kind("BlockStatement"),
        _syntax_kind("SequentialBlockStatement"),
        _syntax_kind("ParallelBlockStatement"),
    )
    if kind is not None
}
PARALLEL_BLOCK_STATEMENT_KIND = _syntax_kind("ParallelBlockStatement")
ENDCASE_TOKEN_KIND = sl.TokenKind.EndCaseKeyword
DISABLE_TOKEN_KIND = sl.TokenKind.DisableKeyword
DO_TOKEN_KIND = sl.TokenKind.DoKeyword
EVENT_CONTROL_KINDS = {
    kind
    for kind in (
        _syntax_kind("EventControl"),
        _syntax_kind("EventControlWithExpression"),
        _syntax_kind("ImplicitEventControl"),
        _syntax_kind("RepeatedEventControl"),
    )
    if kind is not None
}
EVENT_EXPRESSION_KINDS = {
    kind
    for kind in (
        _syntax_kind("SignalEventExpression"),
        _syntax_kind("BinaryEventExpression"),
        _syntax_kind("ParenthesizedEventExpression"),
        _syntax_kind("BinaryBlockEventExpression"),
        _syntax_kind("PrimaryBlockEventExpression"),
    )
    if kind is not None
}
EVENT_CONTROL_OR_EXPRESSION_KINDS = EVENT_CONTROL_KINDS | EVENT_EXPRESSION_KINDS
UNARY_LOGICAL_NOT_EXPRESSION_KIND = _syntax_kind("UnaryLogicalNotExpression")
SIMPLE_PROPERTY_EXPR_KIND = _syntax_kind("SimplePropertyExpr")
SIMPLE_SEQUENCE_EXPR_KIND = _syntax_kind("SimpleSequenceExpr")
EVENT_TRIGGER_TOKEN_KINDS = {
    sl.TokenKind.MinusArrow,
    sl.TokenKind.MinusDoubleArrow,
}
FOR_TOKEN_KIND = sl.TokenKind.ForKeyword
FOREACH_TOKEN_KIND = sl.TokenKind.ForeachKeyword
FOREVER_TOKEN_KIND = sl.TokenKind.ForeverKeyword
INSIDE_TOKEN_KIND = sl.TokenKind.InsideKeyword
REPEAT_TOKEN_KIND = sl.TokenKind.RepeatKeyword
WAIT_TOKEN_KIND = sl.TokenKind.WaitKeyword
WHILE_TOKEN_KIND = sl.TokenKind.WhileKeyword
CASE_TOKEN_KINDS = {
    sl.TokenKind.CaseKeyword,
    sl.TokenKind.CaseXKeyword,
    sl.TokenKind.CaseZKeyword,
}
LOCALPARAM_TOKEN_KIND = sl.TokenKind.LocalParamKeyword
PARAMETER_TOKEN_KIND = sl.TokenKind.ParameterKeyword

ASSIGNMENT_EXPRESSION_KIND = _syntax_kind("AssignmentExpression")
NONBLOCKING_ASSIGNMENT_KIND = _syntax_kind("NonblockingAssignmentExpression")
SIGNED_CAST_EXPRESSION_KIND = _syntax_kind("SignedCastExpression")
CAST_EXPRESSION_KIND = _syntax_kind("CastExpression")
INTEGER_TYPE_KINDS = {
    kind
    for kind in (
        _syntax_kind("IntType"),
        _syntax_kind("IntegerType"),
        _syntax_kind("LongIntType"),
        _syntax_kind("ShortIntType"),
        _syntax_kind("ByteType"),
    )
    if kind is not None
}
ADD_ASSIGNMENT_KIND = _syntax_kind("AddAssignmentExpression")
SUBTRACT_ASSIGNMENT_KIND = _syntax_kind("SubtractAssignmentExpression")
POSTINCREMENT_EXPRESSION_KIND = _syntax_kind("PostincrementExpression")
PREINCREMENT_EXPRESSION_KIND = _syntax_kind("UnaryPreincrementExpression")
POSTDECREMENT_EXPRESSION_KIND = _syntax_kind("PostdecrementExpression")
PREDECREMENT_EXPRESSION_KIND = _syntax_kind("UnaryPredecrementExpression")

SIMPLE_ASSIGNMENT_KINDS = {
    ASSIGNMENT_EXPRESSION_KIND,
    NONBLOCKING_ASSIGNMENT_KIND,
}

READ_WRITE_ASSIGNMENT_KINDS = {
    kind
    for kind in (
        _syntax_kind("AddAssignmentExpression"),
        _syntax_kind("SubtractAssignmentExpression"),
        _syntax_kind("MultiplyAssignmentExpression"),
        _syntax_kind("DivideAssignmentExpression"),
        _syntax_kind("ModAssignmentExpression"),
        _syntax_kind("AndAssignmentExpression"),
        _syntax_kind("OrAssignmentExpression"),
        _syntax_kind("XorAssignmentExpression"),
        _syntax_kind("LogicalLeftShiftAssignmentExpression"),
        _syntax_kind("LogicalRightShiftAssignmentExpression"),
        _syntax_kind("ArithmeticLeftShiftAssignmentExpression"),
        _syntax_kind("ArithmeticRightShiftAssignmentExpression"),
    )
    if kind is not None
}

ADD_ASSIGNMENT_KIND = _syntax_kind("AddAssignmentExpression")
SUBTRACT_ASSIGNMENT_KIND = _syntax_kind("SubtractAssignmentExpression")

SHIFT_ASSIGNMENT_KINDS = {
    kind
    for kind in (
        _syntax_kind("LogicalLeftShiftAssignmentExpression"),
        _syntax_kind("LogicalRightShiftAssignmentExpression"),
        _syntax_kind("ArithmeticLeftShiftAssignmentExpression"),
        _syntax_kind("ArithmeticRightShiftAssignmentExpression"),
    )
    if kind is not None
}

READ_WRITE_UNARY_KINDS = {
    kind
    for kind in (
        _syntax_kind("UnaryPreincrementExpression"),
        _syntax_kind("UnaryPredecrementExpression"),
        _syntax_kind("PostincrementExpression"),
        _syntax_kind("PostdecrementExpression"),
    )
    if kind is not None
}

ASSIGNMENT_KINDS = SIMPLE_ASSIGNMENT_KINDS | READ_WRITE_ASSIGNMENT_KINDS

ASSIGNMENT_STATEMENT_PARENT_KINDS = {
    kind
    for kind in (
        CONTINUOUS_ASSIGN_KIND,
        EXPRESSION_STATEMENT_KIND,
        _syntax_kind("ProceduralAssignStatement"),
        _syntax_kind("ProceduralForceStatement"),
    )
    if kind is not None
}

PROCEDURAL_BLOCK_KINDS = {
    ALWAYS_BLOCK_KIND,
    ALWAYS_COMB_BLOCK_KIND,
    ALWAYS_FF_BLOCK_KIND,
    ALWAYS_LATCH_BLOCK_KIND,
    INITIAL_BLOCK_KIND,
    FINAL_BLOCK_KIND,
}

CASE_STYLE_TOKEN_KINDS = {
    sl.TokenKind.CaseXKeyword,
    sl.TokenKind.CaseZKeyword,
}

UNIQUE_PRIORITY_TOKEN_KINDS = {
    sl.TokenKind.UniqueKeyword,
    sl.TokenKind.PriorityKeyword,
}

UNIQUE0_TOKEN_KIND = getattr(sl.TokenKind, "Unique0Keyword", None)

DEFPARAM_TOKEN_KIND = _syntax_kind("DefParamKeyword") or sl.TokenKind.DefParamKeyword

STAR_TOKEN_KIND = getattr(sl.TokenKind, "Star", None)
DOT_TOKEN_KIND = _token_kind("Dot")
CASE_KEYWORD_TOKEN_KIND = _token_kind("CaseKeyword")
CASEX_KEYWORD_TOKEN_KIND = _token_kind("CaseXKeyword")
CASEZ_KEYWORD_TOKEN_KIND = _token_kind("CaseZKeyword")
ENDCASE_KEYWORD_TOKEN_KIND = _token_kind("EndCaseKeyword")
POSEDGE_KEYWORD_TOKEN_KIND = _token_kind("PosEdgeKeyword")
NEGEDGE_KEYWORD_TOKEN_KIND = _token_kind("NegEdgeKeyword")
EDGE_KEYWORD_TOKEN_KIND = _token_kind("EdgeKeyword")
EQUALS_TOKEN_KIND = _token_kind("Equals")
LESS_THAN_EQUALS_TOKEN_KIND = _token_kind("LessThanEquals")
INOUT_KEYWORD_TOKEN_KIND = _token_kind("InOutKeyword")
UNIQUE_KEYWORD_TOKEN_KIND = _token_kind("UniqueKeyword")
PRIORITY_KEYWORD_TOKEN_KIND = _token_kind("PriorityKeyword")

# pyslang uses `ScopedNameSyntax` for BOTH `pkg::name` package scope resolution
# AND `struct_var.field` member access -- syntactically identical shape at parse
# time (before elaboration can tell a namespace path from a struct/interface
# member path), distinguishable only by `.separator.kind` (DoubleColon vs Dot).
# Any predicate that treats a `ScopedNameSyntax` segment as a package/namespace
# reference MUST check this, or it will misfire on ordinary `var.field` access.
DOUBLE_COLON_TOKEN_KIND = getattr(sl.TokenKind, "DoubleColon", None)

FORCE_RELEASE_TOKEN_KINDS = {
    kind
    for kind in (
        _syntax_kind("ForceKeyword"),
        _syntax_kind("ReleaseKeyword"),
        sl.TokenKind.ForceKeyword,
        sl.TokenKind.ReleaseKeyword,
    )
    if kind is not None
}

ASSIGN_DEASSIGN_TOKEN_KINDS = {
    kind
    for kind in (
        _syntax_kind("AssignKeyword"),
        _syntax_kind("DeassignKeyword"),
        sl.TokenKind.AssignKeyword,
        sl.TokenKind.DeassignKeyword,
    )
    if kind is not None
}

WAND_WOR_TOKEN_KINDS = {
    kind
    for kind in (
        _syntax_kind("WAndKeyword"),
        _syntax_kind("WOrKeyword"),
        sl.TokenKind.WAndKeyword,
        sl.TokenKind.WOrKeyword,
    )
    if kind is not None
}

TRIREG_TOKEN_KIND = _syntax_kind("TriRegKeyword") or sl.TokenKind.TriRegKeyword

SUPPLY0_SUPPLY1_TOKEN_KINDS = {
    kind
    for kind in (
        _syntax_kind("Supply0Keyword"),
        _syntax_kind("Supply1Keyword"),
        sl.TokenKind.Supply0Keyword,
        sl.TokenKind.Supply1Keyword,
    )
    if kind is not None
}

TRAN_RTRAN_TOKEN_KINDS = {
    kind
    for kind in (
        _syntax_kind("TranKeyword"),
        _syntax_kind("RtranKeyword"),
        sl.TokenKind.TranKeyword,
        sl.TokenKind.RtranKeyword,
    )
    if kind is not None
}

TRANIF_RTRANIF_TOKEN_KINDS = {
    kind
    for kind in (
        _syntax_kind("TranIf0Keyword"),
        _syntax_kind("TranIf1Keyword"),
        _syntax_kind("RtranIf0Keyword"),
        _syntax_kind("RtranIf1Keyword"),
        sl.TokenKind.TranIf0Keyword,
        sl.TokenKind.TranIf1Keyword,
        sl.TokenKind.RtranIf0Keyword,
        sl.TokenKind.RtranIf1Keyword,
    )
    if kind is not None
}


SPECIFY_BLOCK_KIND = _syntax_kind("SpecifyBlock")
PRIMITIVE_DECLARATION_KIND = _syntax_kind("UdpDeclaration")
ALIAS_STATEMENT_KIND = _syntax_kind("NetAlias")
BIND_DIRECTIVE_KIND = _syntax_kind("BindDirective")

GATE_PRIMITIVE_TOKEN_KINDS = {
    kind
    for kind in (
        getattr(sl.TokenKind, name, None)
        for name in (
            "AndKeyword",
            "OrKeyword",
            "NandKeyword",
            "NorKeyword",
            "XorKeyword",
            "XnorKeyword",
            "NotKeyword",
            "BufKeyword",
            "BufIf0Keyword",
            "BufIf1Keyword",
            "NotIf0Keyword",
            "NotIf1Keyword",
        )
    )
    if kind is not None
}

SWITCH_PRIMITIVE_TOKEN_KINDS = {
    kind
    for kind in (
        getattr(sl.TokenKind, name, None)
        for name in (
            "CmosKeyword",
            "RcmosKeyword",
            "NmosKeyword",
            "PmosKeyword",
            "RnmosKeyword",
            "RpmosKeyword",
            "PullUpKeyword",
            "PullDownKeyword",
        )
    )
    if kind is not None
}

DELAY_CONTROL_KINDS = {
    kind
    for kind in (_syntax_kind("DelayControl"), _syntax_kind("Delay3"))
    if kind is not None
}

IMMEDIATE_ASSERTION_KINDS = {
    kind
    for kind in (
        _syntax_kind("ImmediateAssertStatement"),
        _syntax_kind("ImmediateAssumeStatement"),
        _syntax_kind("ImmediateCoverStatement"),
    )
    if kind is not None
}

CONCURRENT_ASSERTION_KINDS = {
    kind
    for kind in (
        _syntax_kind("AssertPropertyStatement"),
        _syntax_kind("AssumePropertyStatement"),
        _syntax_kind("CoverPropertyStatement"),
    )
    if kind is not None
}

CLASS_DECLARATION_KIND = _syntax_kind("ClassDeclaration")
COVERGROUP_DECLARATION_KIND = _syntax_kind("CovergroupDeclaration")
SEQUENCE_DECLARATION_KIND = _syntax_kind("SequenceDeclaration")
PROPERTY_DECLARATION_KIND = _syntax_kind("PropertyDeclaration")
FUNCTION_DECLARATION_KIND = _syntax_kind("FunctionDeclaration")
FUNCTION_PROTOTYPE_KIND = _syntax_kind("FunctionPrototype")
PRIMITIVE_INSTANTIATION_KIND = _syntax_kind("PrimitiveInstantiation")
HIERARCHY_INSTANTIATION_KIND = _syntax_kind("HierarchyInstantiation")
SCOPED_NAME_KIND = _syntax_kind("ScopedName")
DEFPARAM_ASSIGNMENT_KIND = _syntax_kind("DefParamAssignment")
DISABLE_STATEMENT_KIND = _syntax_kind("DisableStatement")
DISABLE_IFF_KIND = _syntax_kind("DisableIff")
NAMED_TYPE_KIND = _syntax_kind("NamedType")
INTERFACE_PORT_HEADER_KIND = _syntax_kind("InterfacePortHeader")
INVOCATION_EXPRESSION_KIND = _syntax_kind("InvocationExpression")
COVER_CROSS_KIND = _syntax_kind("CoverCross")
EXTENDS_CLAUSE_KIND = _syntax_kind("ExtendsClause")
BLOCKING_EVENT_TRIGGER_STATEMENT_KIND = _syntax_kind("BlockingEventTriggerStatement")
NONBLOCKING_EVENT_TRIGGER_STATEMENT_KIND = _syntax_kind("NonblockingEventTriggerStatement")
EVENT_TRIGGER_STATEMENT_KINDS = {
    kind
    for kind in (BLOCKING_EVENT_TRIGGER_STATEMENT_KIND, NONBLOCKING_EVENT_TRIGGER_STATEMENT_KIND)
    if kind is not None
}

UWIRE_TOKEN_KIND = getattr(sl.TokenKind, "UWireKeyword", None)

LET_DECLARATION_KIND = _syntax_kind("LetDeclaration")
CONFIG_DECLARATION_KIND = _syntax_kind("ConfigDeclaration")
RANDSEQUENCE_STATEMENT_KIND = _syntax_kind("RandSequenceStatement")
EXPECT_RESTRICT_PROPERTY_KINDS = {
    kind
    for kind in (_syntax_kind("ExpectPropertyStatement"), _syntax_kind("RestrictPropertyStatement"))
    if kind is not None
}
VIRTUAL_INTERFACE_TYPE_KIND = _syntax_kind("VirtualInterfaceType")
DPI_IMPORT_EXPORT_KINDS = {
    kind
    for kind in (_syntax_kind("DPIImport"), _syntax_kind("DPIExport"))
    if kind is not None
}
REAL_TYPE_KINDS = {
    kind
    for kind in (_syntax_kind("RealType"), _syntax_kind("ShortRealType"), _syntax_kind("RealTimeType"))
    if kind is not None
}
STRING_TYPE_KIND = _syntax_kind("StringType")
CHANDLE_TYPE_KIND = _syntax_kind("CHandleType")

VARIABLE_DIMENSION_KIND = _syntax_kind("VariableDimension")
QUEUE_DIMENSION_SPECIFIER_KIND = _syntax_kind("QueueDimensionSpecifier")
WILDCARD_DIMENSION_SPECIFIER_KIND = _syntax_kind("WildcardDimensionSpecifier")
RANGE_DIMENSION_SPECIFIER_KIND = _syntax_kind("RangeDimensionSpecifier")

SHIFT_EXPRESSION_KINDS = {
    kind
    for kind in (
        _syntax_kind("LogicalShiftLeftExpression"),
        _syntax_kind("LogicalShiftRightExpression"),
        _syntax_kind("ArithmeticShiftLeftExpression"),
        _syntax_kind("ArithmeticShiftRightExpression"),
    )
    if kind is not None
}
DIVIDE_EXPRESSION_KIND = _syntax_kind("DivideExpression")
MOD_EXPRESSION_KIND = _syntax_kind("ModExpression")
ADD_EXPRESSION_KIND = _syntax_kind("AddExpression")
SUBTRACT_EXPRESSION_KIND = _syntax_kind("SubtractExpression")
ADD_SUBTRACT_EXPRESSION_KINDS = {
    kind for kind in (ADD_EXPRESSION_KIND, SUBTRACT_EXPRESSION_KIND) if kind is not None
}
MULTIPLY_EXPRESSION_KIND = _syntax_kind("MultiplyExpression")
UNARY_MINUS_EXPRESSION_KIND = _syntax_kind("UnaryMinusExpression")
PARENTHESIZED_EXPRESSION_KIND = _syntax_kind("ParenthesizedExpression")
EMPTY_STATEMENT_KIND = _syntax_kind("EmptyStatement")
BIT_SELECT_KIND = _syntax_kind("BitSelect")
ELEMENT_SELECT_KIND = _syntax_kind("ElementSelect")
SIMPLE_RANGE_SELECT_KIND = _syntax_kind("SimpleRangeSelect")
ASCENDING_RANGE_SELECT_KIND = _syntax_kind("AscendingRangeSelect")
DESCENDING_RANGE_SELECT_KIND = _syntax_kind("DescendingRangeSelect")
RANGE_SELECT_KINDS = {
    kind
    for kind in (
        SIMPLE_RANGE_SELECT_KIND,
        ASCENDING_RANGE_SELECT_KIND,
        DESCENDING_RANGE_SELECT_KIND,
    )
    if kind is not None
}
CONCATENATION_EXPRESSION_KIND = _syntax_kind("ConcatenationExpression")
MULTIPLE_CONCATENATION_EXPRESSION_KIND = _syntax_kind("MultipleConcatenationExpression")
IDENTIFIER_NAME_KIND = _syntax_kind("IdentifierName")
STRING_LITERAL_EXPRESSION_KIND = _syntax_kind("StringLiteralExpression")
IDENTIFIER_SELECT_NAME_KIND = _syntax_kind("IdentifierSelectName")
# The kinds of node that carry an `initializer` member: a declarator, and the three other kinds that have one.
INITIALIZER_CARRIER_KINDS = {
    kind
    for kind in (
        _syntax_kind("Declarator"),
        _syntax_kind("CoverageBins"),
        _syntax_kind("NewArrayExpression"),
        _syntax_kind("UdpOutputPortDecl"),
    )
    if kind is not None
}
ROOT_SCOPE_KIND = _syntax_kind("RootScope")
ELEMENT_SELECT_EXPRESSION_KIND = _syntax_kind("ElementSelectExpression")
MEMBER_ACCESS_EXPRESSION_KIND = _syntax_kind("MemberAccessExpression")
ADD_EXPRESSION_KIND = _syntax_kind("AddExpression")
SUBTRACT_EXPRESSION_KIND = _syntax_kind("SubtractExpression")
POWER_EXPRESSION_KIND = _syntax_kind("PowerExpression")
UNARY_PLUS_EXPRESSION_KIND = _syntax_kind("UnaryPlusExpression")
UNARY_BITWISE_NOT_EXPRESSION_KIND = _syntax_kind("UnaryBitwiseNotExpression")
LOGICAL_SHIFT_LEFT_EXPRESSION_KIND = _syntax_kind("LogicalShiftLeftExpression")
LOGICAL_SHIFT_RIGHT_EXPRESSION_KIND = _syntax_kind("LogicalShiftRightExpression")
ARITHMETIC_SHIFT_LEFT_EXPRESSION_KIND = _syntax_kind("ArithmeticShiftLeftExpression")
ARITHMETIC_SHIFT_RIGHT_EXPRESSION_KIND = _syntax_kind("ArithmeticShiftRightExpression")
BINARY_AND_EXPRESSION_KIND = _syntax_kind("BinaryAndExpression")
BINARY_OR_EXPRESSION_KIND = _syntax_kind("BinaryOrExpression")
BINARY_XOR_EXPRESSION_KIND = _syntax_kind("BinaryXorExpression")
LOGICAL_AND_EXPRESSION_KIND = _syntax_kind("LogicalAndExpression")
LOGICAL_OR_EXPRESSION_KIND = _syntax_kind("LogicalOrExpression")
BINARY_XNOR_EXPRESSION_KIND = _syntax_kind("BinaryXnorExpression")
BITWISE_BINARY_EXPRESSION_KINDS = {
    kind
    for kind in (
        BINARY_AND_EXPRESSION_KIND,
        BINARY_OR_EXPRESSION_KIND,
        BINARY_XOR_EXPRESSION_KIND,
        BINARY_XNOR_EXPRESSION_KIND,
    )
    if kind is not None
}
LOGICAL_IMPLICATION_EXPRESSION_KIND = _syntax_kind("LogicalImplicationExpression")
LOGICAL_EQUIVALENCE_EXPRESSION_KIND = _syntax_kind("LogicalEquivalenceExpression")

REDUCTION_EXPRESSION_KINDS = {
    kind
    for kind in (
        _syntax_kind("UnaryBitwiseAndExpression"),
        _syntax_kind("UnaryBitwiseOrExpression"),
        _syntax_kind("UnaryBitwiseXorExpression"),
        _syntax_kind("UnaryBitwiseNandExpression"),
        _syntax_kind("UnaryBitwiseNorExpression"),
        _syntax_kind("UnaryBitwiseXnorExpression"),
    )
    if kind is not None
}

# Operators whose result is one unsigned bit whatever the operand widths:
# comparisons, logical operators and reductions.
ONE_BIT_RESULT_EXPRESSION_KINDS = (
    COMPARISON_EXPRESSION_KINDS
    | REDUCTION_EXPRESSION_KINDS
    | {
        kind
        for kind in (
            LOGICAL_AND_EXPRESSION_KIND,
            LOGICAL_OR_EXPRESSION_KIND,
            UNARY_LOGICAL_NOT_EXPRESSION_KIND,
            LOGICAL_IMPLICATION_EXPRESSION_KIND,
            LOGICAL_EQUIVALENCE_EXPRESSION_KIND,
        )
        if kind is not None
    }
)
# Operators whose result can need more bits than their operands and whose operands are context-determined
# the operation is carried out at the wider of the operand width and the width of the target
# it is assigned or connected to, so a target wider than the operands is sized on purpose to hold the result
# (`a + b`, `a * b`, `a << n`). Bitwise operators, `?:`, division and right shifts never need more bits than
# their operands, so a narrower one is the same extension a plain signal gets.
CONTEXT_DETERMINED_EXPRESSION_KINDS = {
    kind
    for kind in (
        *ADD_SUBTRACT_EXPRESSION_KINDS,
        MULTIPLY_EXPRESSION_KIND,
        LOGICAL_SHIFT_LEFT_EXPRESSION_KIND,
        ARITHMETIC_SHIFT_LEFT_EXPRESSION_KIND,
    )
    if kind is not None
}
TYPEDEF_DECLARATION_KIND = _syntax_kind("TypedefDeclaration")
FORWARD_TYPEDEF_DECLARATION_KIND = _syntax_kind("ForwardTypedefDeclaration")

BLOCK_ITEM_SKIP_KINDS = {
    kind
    for kind in (
        EMPTY_STATEMENT_KIND,
        *DATA_DECLARATION_KINDS,
        *PARAMETER_DECLARATION_KINDS,
        TYPEDEF_DECLARATION_KIND,
        FORWARD_TYPEDEF_DECLARATION_KIND,
        PACKAGE_IMPORT_DECLARATION_KIND,
    )
    if kind is not None
}

DEFPARAM_KEYWORD_TOKEN_KIND = _token_kind("DefParamKeyword")
PARAMETER_KEYWORD_TOKEN_KIND = _token_kind("ParameterKeyword")
FORCE_KEYWORD_TOKEN_KIND = _token_kind("ForceKeyword")
RELEASE_KEYWORD_TOKEN_KIND = _token_kind("ReleaseKeyword")
INITIAL_KEYWORD_TOKEN_KIND = _token_kind("InitialKeyword")
ASSIGN_KEYWORD_TOKEN_KIND = _token_kind("AssignKeyword")
DEASSIGN_KEYWORD_TOKEN_KIND = _token_kind("DeassignKeyword")
WAND_KEYWORD_TOKEN_KIND = _token_kind("WAndKeyword")
WOR_KEYWORD_TOKEN_KIND = _token_kind("WOrKeyword")
LOGIC_KEYWORD_TOKEN_KIND = _token_kind("LogicKeyword")
TRIREG_KEYWORD_TOKEN_KIND = _token_kind("TriRegKeyword")
WIRE_KEYWORD_TOKEN_KIND = _token_kind("WireKeyword")
SUPPLY0_KEYWORD_TOKEN_KIND = _token_kind("Supply0Keyword")
SUPPLY1_KEYWORD_TOKEN_KIND = _token_kind("Supply1Keyword")
TRAN_KEYWORD_TOKEN_KIND = _token_kind("TranKeyword")
RTRAN_KEYWORD_TOKEN_KIND = _token_kind("RtranKeyword")
TRANIF1_KEYWORD_TOKEN_KIND = _token_kind("TranIf1Keyword")
RTRANIF0_KEYWORD_TOKEN_KIND = _token_kind("RtranIf0Keyword")
UDP_DECLARATION_KIND = _syntax_kind("UdpDeclaration")
AND_KEYWORD_TOKEN_KIND = _token_kind("AndKeyword")
BUFIF0_KEYWORD_TOKEN_KIND = _token_kind("BufIf0Keyword")
OR_KEYWORD_TOKEN_KIND = _token_kind("OrKeyword")
CMOS_KEYWORD_TOKEN_KIND = _token_kind("CmosKeyword")
PULLUP_KEYWORD_TOKEN_KIND = _token_kind("PullUpKeyword")
NET_ALIAS_KIND = _syntax_kind("NetAlias")
DELAY_CONTROL_KIND = _syntax_kind("DelayControl")
DELAY3_KIND = _syntax_kind("Delay3")
IMMEDIATE_ASSERT_STATEMENT_KIND = _syntax_kind("ImmediateAssertStatement")
IMMEDIATE_COVER_STATEMENT_KIND = _syntax_kind("ImmediateCoverStatement")
ASSERT_PROPERTY_STATEMENT_KIND = _syntax_kind("AssertPropertyStatement")
COVER_PROPERTY_STATEMENT_KIND = _syntax_kind("CoverPropertyStatement")
UWIRE_KEYWORD_TOKEN_KIND = _token_kind("UWireKeyword")
RAND_SEQUENCE_STATEMENT_KIND = _syntax_kind("RandSequenceStatement")
FOREVER_STATEMENT_KIND = _syntax_kind("ForeverStatement")
EXPECT_PROPERTY_STATEMENT_KIND = _syntax_kind("ExpectPropertyStatement")
RESTRICT_PROPERTY_STATEMENT_KIND = _syntax_kind("RestrictPropertyStatement")
DPI_IMPORT_KIND = _syntax_kind("DPIImport")
DPI_EXPORT_KIND = _syntax_kind("DPIExport")
REAL_TYPE_KIND = _syntax_kind("RealType")
SHORT_REAL_TYPE_KIND = _syntax_kind("ShortRealType")
REAL_TIME_TYPE_KIND = _syntax_kind("RealTimeType")
ALWAYS_TOKEN_KIND = _token_kind("AlwaysKeyword")
ALWAYS_KEYWORD_TOKEN_KIND = ALWAYS_TOKEN_KIND
DISABLE_KEYWORD_TOKEN_KIND = _token_kind("DisableKeyword")
DO_KEYWORD_TOKEN_KIND = _token_kind("DoKeyword")
FOR_KEYWORD_TOKEN_KIND = _token_kind("ForKeyword")
FOREACH_KEYWORD_TOKEN_KIND = _token_kind("ForeachKeyword")
FOREVER_KEYWORD_TOKEN_KIND = _token_kind("ForeverKeyword")
GREATER_THAN_TOKEN_KIND = _token_kind("GreaterThan")
IDENTIFIER_TOKEN_KIND = _token_kind("Identifier")
INSIDE_KEYWORD_TOKEN_KIND = _token_kind("InsideKeyword")
MATCHES_KEYWORD_TOKEN_KIND = _token_kind("MatchesKeyword")
MINUS_ARROW_TOKEN_KIND = _token_kind("MinusArrow")
MINUS_DOUBLE_ARROW_TOKEN_KIND = _token_kind("MinusDoubleArrow")
RETURN_KEYWORD_TOKEN_KIND = _token_kind("ReturnKeyword")
SEQUENTIAL_BLOCK_STATEMENT_KIND = _syntax_kind("SequentialBlockStatement")
BREAK_KEYWORD_TOKEN_KIND = _token_kind("BreakKeyword")
CONTINUE_KEYWORD_TOKEN_KIND = _token_kind("ContinueKeyword")
COLON_TOKEN_KIND = _token_kind("Colon")
PLUS_COLON_TOKEN_KIND = _token_kind("PlusColon")
MINUS_COLON_TOKEN_KIND = _token_kind("MinusColon")
PLUS_TOKEN_KIND = _token_kind("Plus")
MINUS_TOKEN_KIND = _token_kind("Minus")
LOOP_STATEMENT_KIND = _syntax_kind("LoopStatement")
JUMP_STATEMENT_KIND = _syntax_kind("JumpStatement")
RETURN_STATEMENT_KIND = _syntax_kind("ReturnStatement")
WAIT_STATEMENT_KIND = _syntax_kind("WaitStatement")
WAIT_FORK_STATEMENT_KIND = _syntax_kind("WaitForkStatement")
WAIT_ORDER_STATEMENT_KIND = _syntax_kind("WaitOrderStatement")
EVENT_TRIGGER_STATEMENT_KIND = _syntax_kind("EventTriggerStatement")


__all__ = [
    "SIGNED_CAST_EXPRESSION_KIND",
    "CAST_EXPRESSION_KIND",
    "INTEGER_TYPE_KINDS",
    "ADD_ASSIGNMENT_KIND",
    "SUBTRACT_ASSIGNMENT_KIND",
    "POSTINCREMENT_EXPRESSION_KIND",
    "PREINCREMENT_EXPRESSION_KIND",
    "POSTDECREMENT_EXPRESSION_KIND",
    "PREDECREMENT_EXPRESSION_KIND",
    "ADD_EXPRESSION_KIND",
    "ADD_EXPRESSION_KIND",
    "ADD_SUBTRACT_EXPRESSION_KINDS",
    "ALIAS_STATEMENT_KIND",
    "ALWAYS_BLOCK_KIND",
    "ALWAYS_COMB_BLOCK_KIND",
    "ALWAYS_FF_BLOCK_KIND",
    "ALWAYS_LATCH_BLOCK_KIND",
    "ARITHMETIC_SHIFT_LEFT_EXPRESSION_KIND",
    "ARITHMETIC_SHIFT_RIGHT_EXPRESSION_KIND",
    "ALL_PORT_DECLARATION_KINDS",
    "ANSI_PORT_KINDS",
    "ASCENDING_RANGE_SELECT_KIND",
    "ASSIGNMENT_EXPRESSION_KIND",
    "ASSIGNMENT_KINDS",
    "ASSIGNMENT_STATEMENT_PARENT_KINDS",
    "ASSIGN_DEASSIGN_TOKEN_KINDS",
    "ASSIGNMENT_PATTERN_ITEM_KIND",
    "BINARY_AND_EXPRESSION_KIND",
    "BINARY_OR_EXPRESSION_KIND",
    "BINARY_XOR_EXPRESSION_KIND",
    "BIND_DIRECTIVE_KIND",
    "BINARY_XNOR_EXPRESSION_KIND",
    "BIT_SELECT_KIND",
    "BITWISE_BINARY_EXPRESSION_KINDS",
    "BLOCK_ITEM_SKIP_KINDS",
    "BLOCK_STATEMENT_KINDS",
    "BLOCKING_EVENT_TRIGGER_STATEMENT_KIND",
    "ARGUMENT_LIST_KIND",
    "CASEX_KEYWORD_TOKEN_KIND",
    "CASEZ_KEYWORD_TOKEN_KIND",
    "CASE_EQUALITY_EXPRESSION_KIND",
    "CASE_GENERATE_KIND",
    "CASE_INEQUALITY_EXPRESSION_KIND",
    "CASE_ITEM_KINDS",
    "CASE_KEYWORD_TOKEN_KIND",
    "CASE_STATEMENT_KIND",
    "CASE_STYLE_TOKEN_KINDS",
    "CASE_TOKEN_KINDS",
    "CHANDLE_TYPE_KIND",
    "CHECKER_DECLARATION_KIND",
    "CLASS_DECLARATION_KIND",
    "CLOCKING_DECLARATION_KIND",
    "COMPARISON_EXPRESSION_KINDS",
    "COMPILATION_UNIT_KIND",
    "CONCATENATION_EXPRESSION_KIND",
    "CONCURRENT_ASSERTION_KINDS",
    "CONDITIONAL_EXPRESSION_KIND",
    "CONDITIONAL_STATEMENT_KIND",
    "CONFIG_DECLARATION_KIND",
    "CONTINUOUS_ASSIGN_KIND",
    "COVERGROUP_DECLARATION_KIND",
    "COVER_CROSS_KIND",
    "DATA_DECLARATION_KIND",
    "DATA_DECLARATION_KINDS",
    "DEFAULT_CASE_ITEM_KIND",
    "DEFAULT_NETTYPE_DIRECTIVE_KIND",
    "DELAY_CONTROL_KINDS",
    "DESCENDING_RANGE_SELECT_KIND",
    "DISABLE_IFF_KIND",
    "DISABLE_STATEMENT_KIND",
    "DISABLE_TOKEN_KIND",
    "DIVIDE_EXPRESSION_KIND",
    "DOT_TOKEN_KIND",
    "DOUBLE_COLON_TOKEN_KIND",
    "DO_TOKEN_KIND",
    "DO_WHILE_STATEMENT_KIND",
    "DEFPARAM_ASSIGNMENT_KIND",
    "DEFPARAM_TOKEN_KIND",
    "DPI_IMPORT_EXPORT_KINDS",
    "ELEMENT_SELECT_EXPRESSION_KIND",
    "MEMBER_ACCESS_EXPRESSION_KIND",
    "ELEMENT_SELECT_KIND",
    "ELSE_CLAUSE_KIND",
    "EMPTY_ARGUMENT_KIND",
    "EMPTY_NON_ANSI_PORT_KIND",
    "EMPTY_PORT_CONNECTION_KIND",
    "EMPTY_STATEMENT_KIND",
    "ENUM_TYPE_KIND",
    "STRUCT_UNION_MEMBER_KIND",
    "ENDCASE_KEYWORD_TOKEN_KIND",
    "ENDCASE_TOKEN_KIND",
    "EQUALS_TOKEN_KIND",
    "EQUALITY_EXPRESSION_KIND",
    "EXPECT_RESTRICT_PROPERTY_KINDS",
    "EXPLICIT_ANSI_PORT_KIND",
    "EXPRESSION_STATEMENT_KIND",
    "EVENT_CONTROL_KINDS",
    "EVENT_EXPRESSION_KINDS",
    "EVENT_CONTROL_OR_EXPRESSION_KINDS",
    "EVENT_TRIGGER_STATEMENT_KINDS",
    "EVENT_TRIGGER_TOKEN_KINDS",
    "EXTENDS_CLAUSE_KIND",
    "FOR_LOOP_STATEMENT_KIND",
    "FOR_TOKEN_KIND",
    "FOREACH_TOKEN_KIND",
    "FINAL_BLOCK_KIND",
    "FOREVER_TOKEN_KIND",
    "FORCE_RELEASE_TOKEN_KINDS",
    "FORWARD_TYPEDEF_DECLARATION_KIND",
    "FUNCTION_DECLARATION_KIND",
    "FUNCTION_PORT_KIND",
    "FUNCTION_PROTOTYPE_KIND",
    "GATE_PRIMITIVE_TOKEN_KINDS",
    "GENERATE_BLOCK_KIND",
    "GENERATE_REGION_KIND",
    "GENVAR_KEYWORD_KIND",
    "GREATER_THAN_EQUAL_EXPRESSION_KIND",
    "GREATER_THAN_EXPRESSION_KIND",
    "IDENTIFIER_NAME_KIND",
    "IDENTIFIER_SELECT_NAME_KIND",
    "ROOT_SCOPE_KIND",
    "IF_GENERATE_KIND",
    "IMMEDIATE_ASSERTION_KINDS",
    "IMPLICIT_ANSI_PORT_KIND",
    "IMPLICIT_TYPE_KIND",
    "NET_PORT_HEADER_KIND",
    "TIME_UNITS_DECLARATION_KIND",
    "PROCEDURAL_ASSIGN_STATEMENT_KIND",
    "PROCEDURAL_FORCE_STATEMENT_KIND",
    "SIGNAL_EVENT_EXPRESSION_KIND",
    "TIMING_CONTROL_EXPRESSION_KIND",
    "NON_ANSI_PORT_LIST_KIND",
    "PORT_REFERENCE_KIND",
    "VARIABLE_PORT_HEADER_KIND",
    "INEQUALITY_EXPRESSION_KIND",
    "INITIAL_BLOCK_KIND",
    "INOUT_KEYWORD_TOKEN_KIND",
    "INTEGER_LITERAL_EXPRESSION_KIND",
    "INTEGER_VECTOR_EXPRESSION_KIND",
    "INTERFACE_DECLARATION_KIND",
    "INSIDE_TOKEN_KIND",
    "INVOCATION_EXPRESSION_KIND",
    "LESS_THAN_EQUALS_TOKEN_KIND",
    "LESS_THAN_EQUAL_EXPRESSION_KIND",
    "LESS_THAN_EXPRESSION_KIND",
    "LET_DECLARATION_KIND",
    "LOGICAL_AND_EXPRESSION_KIND",
    "LOGICAL_EQUIVALENCE_EXPRESSION_KIND",
    "LOGICAL_IMPLICATION_EXPRESSION_KIND",
    "LOGICAL_OR_EXPRESSION_KIND",
    "LOGICAL_SHIFT_LEFT_EXPRESSION_KIND",
    "LOGICAL_SHIFT_RIGHT_EXPRESSION_KIND",
    "LOOP_GENERATE_KIND",
    "MODPORT_DECLARATION_KIND",
    "MODULE_DECLARATION_KIND",
    "MOD_EXPRESSION_KIND",
    "MULTIPLE_CONCATENATION_EXPRESSION_KIND",
    "MULTIPLY_EXPRESSION_KIND",
    "NAMED_ARGUMENT_KIND",
    "NAMED_PARAM_ASSIGNMENT_KIND",
    "NAMED_PORT_CONNECTION_KIND",
    "NAMED_TYPE_KIND",
    "INTERFACE_PORT_HEADER_KIND",
    "NET_DECLARATION_KIND",
    "NET_DECLARATION_KINDS",
    "NONBLOCKING_ASSIGNMENT_KIND",
    "NONBLOCKING_EVENT_TRIGGER_STATEMENT_KIND",
    "EDGE_KEYWORD_TOKEN_KIND",
    "NEGEDGE_KEYWORD_TOKEN_KIND",
    "ORDERED_ARGUMENT_KIND",
    "ORDERED_PARAM_ASSIGNMENT_KIND",
    "ORDERED_PORT_CONNECTION_KIND",
    "PACKAGE_DECLARATION_KIND",
    "PACKAGE_IMPORT_DECLARATION_KIND",
    "PARALLEL_BLOCK_STATEMENT_KIND",
    "PARAMETER_DECLARATION_KIND",
    "PARAMETER_DECLARATION_KINDS",
    "PARAMETER_DECLARATION_STATEMENT_KIND",
    "PARAM_ASSIGNMENT_KINDS",
    "PARENTHESIZED_EXPRESSION_KIND",
    "PATTERN_CASE_ITEM_KIND",
    "PORT_CONNECTION_KINDS",
    "PORT_DECLARATION_KIND",
    "POSEDGE_KEYWORD_TOKEN_KIND",
    "POWER_EXPRESSION_KIND",
    "PRIORITY_KEYWORD_TOKEN_KIND",
    "PRIMITIVE_DECLARATION_KIND",
    "HIERARCHY_INSTANTIATION_KIND",
    "PRIMITIVE_INSTANTIATION_KIND",
    "PROGRAM_DECLARATION_KIND",
    "PROCEDURAL_BLOCK_KINDS",
    "PROPERTY_DECLARATION_KIND",
    "QUEUE_DIMENSION_SPECIFIER_KIND",
    "RANDSEQUENCE_STATEMENT_KIND",
    "RANGE_DIMENSION_SPECIFIER_KIND",
    "ONE_BIT_RESULT_EXPRESSION_KINDS",
    "CONTEXT_DETERMINED_EXPRESSION_KINDS",
    "RANGE_SELECT_KINDS",
    "REDUCTION_EXPRESSION_KINDS",
    "READ_WRITE_ASSIGNMENT_KINDS",
    "SHIFT_ASSIGNMENT_KINDS",
    "ADD_ASSIGNMENT_KIND",
    "SUBTRACT_ASSIGNMENT_KIND",
    "READ_WRITE_UNARY_KINDS",
    "REAL_LITERAL_EXPRESSION_KIND",
    "REAL_TYPE_KINDS",
    "REPEAT_TOKEN_KIND",
    "SCOPED_NAME_KIND",
    "SEQUENCE_DECLARATION_KIND",
    "SHIFT_EXPRESSION_KINDS",
    "SUBTRACT_EXPRESSION_KIND",
    "SIMPLE_ASSIGNMENT_KINDS",
    "SIMPLE_PROPERTY_EXPR_KIND",
    "SIMPLE_RANGE_SELECT_KIND",
    "SIMPLE_SEQUENCE_EXPR_KIND",
    "SPECIFY_BLOCK_KIND",
    "STANDARD_CASE_ITEM_KIND",
    "STAR_TOKEN_KIND",
    "STRING_LITERAL_EXPRESSION_KIND",
    "STRING_TYPE_KIND",
    "SUBTRACT_EXPRESSION_KIND",
    "SYSTEM_NAME_KIND",
    "TASK_DECLARATION_KIND",
    "SUPPLY0_SUPPLY1_TOKEN_KINDS",
    "SWITCH_PRIMITIVE_TOKEN_KINDS",
    "TIME_LITERAL_EXPRESSION_KIND",
    "MACRO_USAGE_KIND",
    "TIMESCALE_DIRECTIVE_KIND",
    "TIMING_CONTROL_STATEMENT_KIND",
    "TRANIF_RTRANIF_TOKEN_KINDS",
    "TRAN_RTRAN_TOKEN_KINDS",
    "TRIREG_TOKEN_KIND",
    "TYPEDEF_DECLARATION_KIND",
    "UNARY_BITWISE_NOT_EXPRESSION_KIND",
    "UNARY_LOGICAL_NOT_EXPRESSION_KIND",
    "UNARY_MINUS_EXPRESSION_KIND",
    "UNARY_PLUS_EXPRESSION_KIND",
    "UNBASED_UNSIZED_LITERAL_EXPRESSION_KIND",
    "UNIQUE0_TOKEN_KIND",
    "UNIQUE_KEYWORD_TOKEN_KIND",
    "UNIQUE_PRIORITY_TOKEN_KINDS",
    "UWIRE_TOKEN_KIND",
    "VARIABLE_DIMENSION_KIND",
    "VIRTUAL_INTERFACE_TYPE_KIND",
    "VOID_TYPE_KIND",
    "WAIT_TOKEN_KIND",
    "WHILE_TOKEN_KIND",
    "WAND_WOR_TOKEN_KINDS",
    "WILDCARD_DIMENSION_SPECIFIER_KIND",
    "WILDCARD_EQUALITY_EXPRESSION_KIND",
    "WILDCARD_INEQUALITY_EXPRESSION_KIND",
    "INSIDE_EXPRESSION_KIND",
    "WILDCARD_PORT_CONNECTION_KIND",
    "DEFPARAM_KEYWORD_TOKEN_KIND",
    "PARAMETER_KEYWORD_TOKEN_KIND",
    "FORCE_KEYWORD_TOKEN_KIND",
    "RELEASE_KEYWORD_TOKEN_KIND",
    "INITIAL_KEYWORD_TOKEN_KIND",
    "ASSIGN_KEYWORD_TOKEN_KIND",
    "DEASSIGN_KEYWORD_TOKEN_KIND",
    "WAND_KEYWORD_TOKEN_KIND",
    "WOR_KEYWORD_TOKEN_KIND",
    "LOGIC_KEYWORD_TOKEN_KIND",
    "TRIREG_KEYWORD_TOKEN_KIND",
    "WIRE_KEYWORD_TOKEN_KIND",
    "SUPPLY0_KEYWORD_TOKEN_KIND",
    "SUPPLY1_KEYWORD_TOKEN_KIND",
    "TRAN_KEYWORD_TOKEN_KIND",
    "RTRAN_KEYWORD_TOKEN_KIND",
    "TRANIF1_KEYWORD_TOKEN_KIND",
    "RTRANIF0_KEYWORD_TOKEN_KIND",
    "UDP_DECLARATION_KIND",
    "AND_KEYWORD_TOKEN_KIND",
    "BUFIF0_KEYWORD_TOKEN_KIND",
    "OR_KEYWORD_TOKEN_KIND",
    "CMOS_KEYWORD_TOKEN_KIND",
    "PULLUP_KEYWORD_TOKEN_KIND",
    "NET_ALIAS_KIND",
    "DELAY_CONTROL_KIND",
    "DELAY3_KIND",
    "IMMEDIATE_ASSERT_STATEMENT_KIND",
    "IMMEDIATE_COVER_STATEMENT_KIND",
    "ASSERT_PROPERTY_STATEMENT_KIND",
    "COVER_PROPERTY_STATEMENT_KIND",
    "UWIRE_KEYWORD_TOKEN_KIND",
    "RAND_SEQUENCE_STATEMENT_KIND",
    "FOREVER_STATEMENT_KIND",
    "EXPECT_PROPERTY_STATEMENT_KIND",
    "RESTRICT_PROPERTY_STATEMENT_KIND",
    "DPI_IMPORT_KIND",
    "DPI_EXPORT_KIND",
    "REAL_TYPE_KIND",
    "SHORT_REAL_TYPE_KIND",
    "REAL_TIME_TYPE_KIND",
    "ALWAYS_TOKEN_KIND",
    "ALWAYS_KEYWORD_TOKEN_KIND",
    "DISABLE_KEYWORD_TOKEN_KIND",
    "DO_KEYWORD_TOKEN_KIND",
    "FOR_KEYWORD_TOKEN_KIND",
    "FOREACH_KEYWORD_TOKEN_KIND",
    "FOREVER_KEYWORD_TOKEN_KIND",
    "GREATER_THAN_TOKEN_KIND",
    "IDENTIFIER_TOKEN_KIND",
    "INSIDE_KEYWORD_TOKEN_KIND",
    "MATCHES_KEYWORD_TOKEN_KIND",
    "MINUS_ARROW_TOKEN_KIND",
    "MINUS_DOUBLE_ARROW_TOKEN_KIND",
    "RETURN_KEYWORD_TOKEN_KIND",
    "SEQUENTIAL_BLOCK_STATEMENT_KIND",
    "BREAK_KEYWORD_TOKEN_KIND",
    "CONTINUE_KEYWORD_TOKEN_KIND",
    "COLON_TOKEN_KIND",
    "PLUS_COLON_TOKEN_KIND",
    "MINUS_COLON_TOKEN_KIND",
    "PLUS_TOKEN_KIND",
    "MINUS_TOKEN_KIND",
    "LOOP_STATEMENT_KIND",
    "JUMP_STATEMENT_KIND",
    "RETURN_STATEMENT_KIND",
    "WAIT_STATEMENT_KIND",
    "WAIT_FORK_STATEMENT_KIND",
    "WAIT_ORDER_STATEMENT_KIND",
    "EVENT_TRIGGER_STATEMENT_KIND",
]
