"""Declarator/port metadata queries: name, initializer, kind (port/parameter/
localparam), direction, packed/unpacked dimensions, bit width, signedness,
and clocking-declaration signal extraction."""

from typing import Iterator

from ..syntax_kinds import (
    ALL_PORT_DECLARATION_KINDS,
    ANSI_PORT_KINDS,
    CLOCKING_DECLARATION_KIND,
    DATA_DECLARATION_KINDS,
    EMPTY_NON_ANSI_PORT_KIND,
    ENUM_TYPE_KIND,
    STRUCT_UNION_MEMBER_KIND,
    EVENT_TYPE_KIND,
    FUNCTION_PORT_KIND,
    IDENTIFIER_NAME_KIND,
    IDENTIFIER_SELECT_NAME_KIND,
    IDENTIFIER_TOKEN_KIND,
    IMPLICIT_TYPE_KIND,
    INTERFACE_PORT_HEADER_KIND,
    LOCALPARAM_TOKEN_KIND,
    NAMED_TYPE_KIND,
    SCOPED_NAME_KIND,
    NET_DECLARATION_KINDS,
    PARAMETER_DECLARATION_KIND,
    PARAMETER_DECLARATION_KINDS,
    PARAMETER_DECLARATION_STATEMENT_KIND,
    PORT_DECLARATION_KIND,
    PORT_DIRECTION_TOKEN_KINDS,
)
from ..preorder import preorder
from ..types import SyntaxNode, SyntaxTree
from .shared import identifier_name, node_location, raw_node_children, source_text_for_node, token_location
from .node_cache import MISSING, memoized_node_query, node_cache_get, node_cache_put



def declarator_name(raw: object) -> str | None:
    name = getattr(raw, "name", None)
    value = getattr(name, "value", None)
    return value if isinstance(value, str) and value else None


def declarator_has_initializer(raw: object) -> bool:
    return getattr(raw, "initializer", None) is not None


def is_empty_non_ansi_port(raw: object) -> bool:
    return getattr(raw, "kind", None) == EMPTY_NON_ANSI_PORT_KIND


def declarator_initializer_value(raw: object, scope: object = None) -> int | None:
    """Return a declarator's initializer expression constant-folded to an
    `int` (via `evaluate_constant_expression`), else `None` -- used to populate
    `Symbol.value` for `parameter`/`localparam` declarators whose RHS is a
    resolvable constant expression."""
    from ..syntax_queries import evaluate_constant_expression

    initializer = getattr(raw, "initializer", None)
    expr = getattr(initializer, "expr", None)
    if expr is None:
        return None
    return evaluate_constant_expression(expr, scope=scope)


def declarator_initializer_expression(raw: object) -> SyntaxNode | None:
    initializer = getattr(raw, "initializer", None)
    expr = getattr(initializer, "expr", None)
    return expr if isinstance(expr, SyntaxNode) else None



def declarator_is_port(ctx: "Context") -> bool:
    for ancestor in ctx.iter_ancestors():
        raw = ancestor.raw
        kind = getattr(raw, "kind", None)
        if kind in ALL_PORT_DECLARATION_KINDS:
            return True
        if kind in DATA_DECLARATION_KINDS:
            return False
    return False


def declarator_is_parameter(ctx: "Context") -> bool:
    """True if the declarator being processed belongs to a `parameter`/`localparam`
    declaration (`ParameterDeclarationSyntax`) rather than an ordinary net/variable
    declaration or a port. Both `parameter` and `localparam` share this same node
    kind -- pyslang distinguishes them only via the declaration's own `keyword`
    field, which this project's rules have no current need to tell apart."""
    for ancestor in ctx.iter_ancestors():
        raw = ancestor.raw
        kind = getattr(raw, "kind", None)
        if kind in PARAMETER_DECLARATION_KINDS:
            return True
        if (
            kind in DATA_DECLARATION_KINDS
            or kind in ALL_PORT_DECLARATION_KINDS
            or kind in NET_DECLARATION_KINDS
        ):
            return False
    return False


def declarator_is_enum_member(ctx: "Context") -> bool:
    """True if the declarator being processed belongs to an `enum` definition
    (`EnumTypeSyntax`) rather than an ordinary variable/signal declaration."""
    for ancestor in ctx.iter_ancestors():
        raw = ancestor.raw
        kind = getattr(raw, "kind", None)
        if kind == ENUM_TYPE_KIND:
            return True
        if (
            kind in DATA_DECLARATION_KINDS
            or kind in PARAMETER_DECLARATION_KINDS
            or kind in ALL_PORT_DECLARATION_KINDS
            or kind in NET_DECLARATION_KINDS
        ):
            return False
    return False


def declarator_is_struct_or_union_member(ctx: "Context") -> bool:
    """True if the declarator being processed is a member of a `struct` or `union` type
    (`StructUnionMemberSyntax`). A member is a name inside a type; only an object declared with the type
    is a variable. A declarator that declares such an object is not a member, even when the struct is
    written in its declaration."""
    for ancestor in ctx.iter_ancestors():
        raw = ancestor.raw
        kind = getattr(raw, "kind", None)
        if kind == STRUCT_UNION_MEMBER_KIND:
            return True
        if (
            kind in DATA_DECLARATION_KINDS
            or kind in PARAMETER_DECLARATION_KINDS
            or kind in ALL_PORT_DECLARATION_KINDS
            or kind in NET_DECLARATION_KINDS
        ):
            return False
    return False


def declarator_is_localparam(ctx: "Context") -> bool:
    """True if the declarator being processed belongs to a `localparam` declaration."""
    for ancestor in ctx.iter_ancestors():
        raw = ancestor.raw
        kind = getattr(raw, "kind", None)
        if kind == PARAMETER_DECLARATION_STATEMENT_KIND:
            param = getattr(raw, "parameter", None)
            kw = getattr(param, "keyword", None)
            if getattr(kw, "kind", None) == LOCALPARAM_TOKEN_KIND:
                return True
        elif kind == PARAMETER_DECLARATION_KIND:
            kw = getattr(raw, "keyword", None)
            if getattr(kw, "kind", None) == LOCALPARAM_TOKEN_KIND:
                return True
        if (
            kind in DATA_DECLARATION_KINDS
            or kind in ALL_PORT_DECLARATION_KINDS
            or kind in NET_DECLARATION_KINDS
        ):
            return False
    return False


def _explicit_port_direction(raw: object) -> str | None:
    header = getattr(raw, "header", None)
    direction = getattr(header, "direction", None)
    return PORT_DIRECTION_TOKEN_KINDS.get(getattr(direction, "kind", None))


def _iter_ansi_ports(node: object) -> Iterator[object]:
    """The ANSI ports below `node` in source order; the search does not go into a port."""

    def children(current: object) -> list[object]:
        if current is not node and getattr(current, "kind", None) in ANSI_PORT_KINDS:
            return []
        return [child for child in raw_node_children(current) if isinstance(child, SyntaxNode)]

    for found in preorder(node, children):
        if found is not node and getattr(found, "kind", None) in ANSI_PORT_KINDS:
            yield found


def _module_cache(ctx: object) -> dict[object, object] | None:
    module_frame = getattr(ctx, "module_frame", None)
    if module_frame is not None and isinstance(module_frame.cache, dict):
        return module_frame.cache
    data = getattr(ctx, "data", None)
    if isinstance(data, dict):
        cache = data.get("module_cache")
        if isinstance(cache, dict):
            return cache
    return None


@memoized_node_query(tag="ansi_port_items", node_arg="list_node", ctx_arg="ctx")
def _ansi_port_list_items(list_node: object, ctx: object = None) -> list[object]:
    """Flatten an `AnsiPortListSyntax` down to its ordered `ImplicitAnsiPortSyntax`
    items, looking through the intermediate separated-list wrapper pyslang puts
    between the list and its items."""
    if list_node is None:
        return []
    return list(_iter_ansi_ports(list_node))



def _inherited_port_direction(raw: object, ctx: object = None) -> str | None:
    """A port that omits its own direction keyword (`input clk, wen,` -- `wen`
    has no keyword of its own) inherits the *previous* port's direction in the
    same ANSI port list. pyslang models this literally: `wen`'s own
    `ImplicitAnsiPortSyntax.header.direction` is an empty token, not a copy of
    `clk`'s. This scans
    backward through the enclosing port list's ordered items for the nearest
    preceding one that does carry an explicit direction."""
    parent = getattr(raw, "parent", None)
    if parent is None:
        return None
    siblings = _ansi_port_list_items(parent, ctx)
    try:
        index = next(i for i, sibling in enumerate(siblings) if sibling is raw)
    except StopIteration:
        return None
    for sibling in reversed(siblings[:index]):
        direction = _explicit_port_direction(sibling)
        if direction is not None:
            return direction
    return None


@memoized_node_query(tag="port_data_type", node_arg="raw", ctx_arg="ctx")
def _effective_port_data_type(raw: object, ctx: object = None) -> object:
    """Inherit omitted ANSI types, stopping at direction/type boundaries."""
    def explicit(port: object) -> bool:
        header = getattr(port, "header", None)
        data_type = getattr(header, "dataType", None)
        return (
            _explicit_port_direction(port) is not None
            or getattr(data_type, "kind", None) != IMPLICIT_TYPE_KIND
            or bool(getattr(data_type, "dimensions", ()))
            or bool(getattr(getattr(data_type, "signing", None), "valueText", ""))
            or any(getattr(getattr(header, field, None), "valueText", "")
                   for field in ("netType", "varKeyword"))
        )

    own_type = getattr(getattr(raw, "header", None), "dataType", None)
    result = own_type
    if getattr(raw, "kind", None) in ANSI_PORT_KINDS and not explicit(raw):
        inherited = own_type
        for sibling in _ansi_port_list_items(getattr(raw, "parent", None), ctx):
            if explicit(sibling):
                inherited = getattr(getattr(sibling, "header", None), "dataType", None)
            if sibling == raw:
                result = inherited
                break
    return result



def _effective_function_port_data_type(raw: object) -> object | None:
    """Resolve effective `dataType` for a `FunctionPortSyntax`, inheriting across
    comma-grouped subroutine ports that omit both direction and dataType."""
    own_type = getattr(raw, "dataType", None)
    own_dir = PORT_DIRECTION_TOKEN_KINDS.get(getattr(getattr(raw, "direction", None), "kind", None))
    if own_type is not None or own_dir is not None:
        return own_type
    parent = getattr(raw, "parent", None)
    inherited = None
    for port in getattr(parent, "ports", None) or ():
        if getattr(port, "kind", None) != FUNCTION_PORT_KIND:
            continue
        p_dir = PORT_DIRECTION_TOKEN_KINDS.get(getattr(getattr(port, "direction", None), "kind", None))
        p_type = getattr(port, "dataType", None)
        if p_dir is not None or p_type is not None:
            inherited = p_type
        if port is raw:
            return inherited
    return own_type


def _declarator_owner_data_type(ctx: "Context") -> object | None:
    for ancestor in ctx.iter_ancestors():
        raw = ancestor.raw
        kind = getattr(raw, "kind", None)
        dt = None
        if kind == FUNCTION_PORT_KIND:
            return _effective_function_port_data_type(raw)
        if kind in ANSI_PORT_KINDS or kind == PORT_DECLARATION_KIND:
            if getattr(raw, "header", None) is not None:
                dt = _effective_port_data_type(raw, ctx)
        elif (
            kind in DATA_DECLARATION_KINDS
            or kind in NET_DECLARATION_KINDS
            or kind in PARAMETER_DECLARATION_KINDS
        ):
            dt = getattr(raw, "type", None)
        if dt is not None:
            return dt
    return None


def declarator_interface_type_name(ctx: "Context") -> str | None:
    """Name of the interface (or other named type) a port or variable is declared
    with -- `dummy_if d`, `dummy_if.mp d` -- else None. Whether the name denotes an
    interface is only known once its declaration is resolved."""
    for ancestor in ctx.iter_ancestors():
        raw = ancestor.raw
        if getattr(raw, "kind", None) in ANSI_PORT_KINDS or getattr(raw, "kind", None) == PORT_DECLARATION_KIND:
            header = getattr(raw, "header", None)
            if getattr(header, "kind", None) == INTERFACE_PORT_HEADER_KIND:
                token = getattr(header, "nameOrKeyword", None)
                if getattr(token, "kind", None) == IDENTIFIER_TOKEN_KIND:
                    return getattr(token, "valueText", None) or None
                return None
            break
    data_type = _declarator_owner_data_type(ctx)
    if getattr(data_type, "kind", None) != NAMED_TYPE_KIND:
        return None
    name = getattr(data_type, "name", None)
    if getattr(name, "kind", None) != IDENTIFIER_NAME_KIND:
        return None
    return identifier_name(name)


def declarator_named_type_reference(ctx: "Context") -> tuple[str | None, str] | None:
    """`(package, type name)` of a declaration that uses a type name: `s_t x` and `s_t [1:0] x` give
    `(None, "s_t")`, `pkg::s_t x` gives `("pkg", "s_t")`. None when the declaration has no type name."""
    data_type = _declarator_owner_data_type(ctx)
    if getattr(data_type, "kind", None) != NAMED_TYPE_KIND:
        return None
    name = getattr(data_type, "name", None)
    if getattr(name, "kind", None) == SCOPED_NAME_KIND:
        package, member = identifier_name(getattr(name, "left", None)), identifier_name(getattr(name, "right", None))
        return (package, member) if package and member else None
    type_name = identifier_name(name)
    return (None, type_name) if type_name else None


def declarator_named_type_dimensions_width(ctx: "Context") -> int | None:
    """The bits that the packed dimensions after a type name give (`s_t [1:0] x` gives 2), 1 when there are
    none, or None when the declaration has no type name or a dimension is unknown."""
    from .expressions.type_widths import named_type_dimensions_width

    data_type = _declarator_owner_data_type(ctx)
    if getattr(data_type, "kind", None) != NAMED_TYPE_KIND:
        return None
    return named_type_dimensions_width(getattr(data_type, "name", None), getattr(ctx, "scope", lambda: None)())


def declarator_named_type_dimension_count(ctx: "Context") -> int | None:
    """None unless the declaration uses a type name (`sel_t s`, `sel_t [N-1:0] s`, `pkg::t s`); then the
    number of dimensions written after the name. The name's own width is not known from the declaration."""
    data_type = _declarator_owner_data_type(ctx)
    if getattr(data_type, "kind", None) != NAMED_TYPE_KIND:
        return None
    name = getattr(data_type, "name", None)
    if getattr(name, "kind", None) == IDENTIFIER_SELECT_NAME_KIND:
        return len([s for s in getattr(name, "selectors", ()) if isinstance(s, SyntaxNode)])
    return 0


def declarator_port_direction(ctx: "Context") -> str | None:
    """Return "input" / "output" / "inout" / "ref" for a port declarator, else
    None. Falls back to `_inherited_port_direction` for an ANSI port that
    shares a preceding port's direction keyword instead of repeating it."""
    for ancestor in ctx.iter_ancestors():
        raw = ancestor.raw
        kind = getattr(raw, "kind", None)
        if kind == FUNCTION_PORT_KIND:
            # Function/task ANSI arguments default to input and inherit omitted
            # directions from earlier arguments in the same prototype.
            direction = "input"
            parent = getattr(raw, "parent", None)
            ports = getattr(parent, "ports", None) or ()
            for port in ports:
                if getattr(port, "kind", None) != FUNCTION_PORT_KIND:
                    continue
                dir_tok = getattr(port, "direction", None)
                direction = PORT_DIRECTION_TOKEN_KINDS.get(getattr(dir_tok, "kind", None), direction)
                if port is raw:
                    return direction
            return direction
        if kind in ANSI_PORT_KINDS or kind == PORT_DECLARATION_KIND:
            direction = _explicit_port_direction(raw)
            if direction is not None:
                return direction
            return _inherited_port_direction(raw, ctx)
        if kind in DATA_DECLARATION_KINDS:
            return None
    return None


def declarator_is_net_declaration(ctx: "Context") -> bool:
    """True if the declarator belongs to a net declaration (`wire w;`, `tri t;`). A port is not judged here: its
    header says whether it is a net only through its type, so a port that is a net is not recognized."""
    for ancestor in ctx.iter_ancestors():
        kind = getattr(ancestor.raw, "kind", None)
        if kind in NET_DECLARATION_KINDS:
            return True
        if kind in DATA_DECLARATION_KINDS or kind in ALL_PORT_DECLARATION_KINDS or kind in PARAMETER_DECLARATION_KINDS:
            return False
    return False


def declarator_is_event(ctx: "Context") -> bool:
    """True if the declarator's declared data type is `event`."""
    if EVENT_TYPE_KIND is None:
        return False
    dt = _declarator_owner_data_type(ctx)
    return dt is not None and getattr(dt, "kind", None) == EVENT_TYPE_KIND


def _declarator_owner_packed_dimensions(ctx: "Context") -> list[SyntaxNode]:
    dt = _declarator_owner_data_type(ctx)
    if dt is not None and hasattr(dt, "dimensions"):
        return [d for d in dt.dimensions if isinstance(d, SyntaxNode)]
    return []


def declarator_packed_dimension_texts(ctx: "Context", tree: SyntaxTree | None) -> list[tuple[str, str]]:
    """Return [(msb_text, lsb_text), ...] raw text representation of packed dimensions
    for the declarator, or [] if scalar or dimensionless."""
    dims = _declarator_owner_packed_dimensions(ctx)
    result: list[tuple[str, str]] = []
    for dim in dims:
        spec = getattr(dim, "specifier", None)
        selector = getattr(spec, "selector", None)
        if selector is not None:
            left = getattr(selector, "left", None)
            right = getattr(selector, "right", None)
            if left is not None and right is not None:
                left_text = source_text_for_node(left, tree)
                right_text = source_text_for_node(right, tree)
                if left_text and right_text:
                    result.append((left_text.strip(), right_text.strip()))
    return result


def declarator_packed_dimension_widths(ctx: "Context") -> list[int | None]:
    """Return [width, ...] for each packed dimension of the declarator."""
    dims = _declarator_owner_packed_dimensions(ctx)
    if not dims:
        return []
    from ..syntax_queries import evaluate_constant_expression

    scope = getattr(ctx, "scope", lambda: None)()
    result: list[int | None] = []
    for dim in dims:
        spec = getattr(dim, "specifier", None)
        selector = getattr(spec, "selector", None)
        dim_w = None
        if selector is not None:
            left = getattr(selector, "left", None)
            right = getattr(selector, "right", None)
            if left is not None and right is not None:
                msb = evaluate_constant_expression(left, scope=scope)
                lsb = evaluate_constant_expression(right, scope=scope)
                if msb is not None and lsb is not None:
                    dim_w = abs(msb - lsb) + 1
        result.append(dim_w)
    return result


def declarator_unpacked_dimension_texts(raw: object, tree: SyntaxTree | None) -> list[tuple[str, str]]:
    """Return [(msb_text, lsb_text), ...] raw text representation of unpacked dimensions
    for the declarator, or [] if non-array."""
    dims = getattr(raw, "dimensions", None)
    if not dims:
        return []
    result: list[tuple[str, str]] = []
    for dim in dims:
        spec = getattr(dim, "specifier", None)
        selector = getattr(spec, "selector", None)
        if selector is not None:
            left = getattr(selector, "left", None)
            right = getattr(selector, "right", None)
            if left is not None and right is not None:
                left_text = source_text_for_node(left, tree)
                right_text = source_text_for_node(right, tree)
                if left_text and right_text:
                    result.append((left_text.strip(), right_text.strip()))
                    continue
            expr = getattr(selector, "expr", None)
            if expr is not None:
                expr_text = source_text_for_node(expr, tree)
                if expr_text:
                    result.append(("0", expr_text.strip()))
                    continue
    return result


def declarator_unpacked_dimension_widths(raw: object, scope: object = None) -> list[int | None]:
    """Return [size, ...] element count for each unpacked dimension of the declarator."""
    dims = getattr(raw, "dimensions", None)
    if not dims:
        return []
    from ..syntax_queries import evaluate_constant_expression

    result: list[int | None] = []
    for dim in dims:
        spec = getattr(dim, "specifier", None)
        selector = getattr(spec, "selector", None)
        dim_w = None
        if selector is not None:
            left = getattr(selector, "left", None)
            right = getattr(selector, "right", None)
            if left is not None and right is not None:
                msb = evaluate_constant_expression(left, scope=scope)
                lsb = evaluate_constant_expression(right, scope=scope)
                if msb is not None and lsb is not None:
                    dim_w = abs(msb - lsb) + 1
            else:
                expr = getattr(selector, "expr", None)
                if expr is not None:
                    dim_w = evaluate_constant_expression(expr, scope=scope)
        result.append(dim_w)
    return result


def declarator_bit_width(ctx: "Context") -> int | None:
    dims = _declarator_owner_packed_dimensions(ctx)
    if dims:
        from ..syntax_queries import evaluate_constant_expression

        scope = getattr(ctx, "scope", lambda: None)()
        total_width = 1
        all_folded = True
        for dim in dims:
            spec = getattr(dim, "specifier", None)
            selector = getattr(spec, "selector", None)
            if selector is not None:
                left = getattr(selector, "left", None)
                right = getattr(selector, "right", None)
                if left is not None and right is not None:
                    msb = evaluate_constant_expression(left, scope=scope)
                    lsb = evaluate_constant_expression(right, scope=scope)
                    if msb is not None and lsb is not None:
                        total_width *= (abs(msb - lsb) + 1)
                        continue
            all_folded = False
            break
        if all_folded:
            return total_width
        return None

    # When there are no packed dimensions, determine scalar width directly from AST keyword
    dt = _declarator_owner_data_type(ctx)
    if dt is not None:
        kw = getattr(getattr(dt, "keyword", None), "valueText", None)
        if kw in ("integer", "int"):
            return 32
        if kw in ("time", "longint"):
            return 64
        if kw in ("shortint",):
            return 16
        if kw in ("byte",):
            return 8
        if getattr(dt, "kind", None) == IMPLICIT_TYPE_KIND and declarator_is_parameter(ctx):
            # `parameter N = 4` has the width of its value, not a declared one.
            return None
        if kw in ("logic", "bit", "reg", "wire") or getattr(dt, "kind", None) == IMPLICIT_TYPE_KIND:
            return 1

    return None


def declarator_is_signed(ctx: "Context") -> bool | None:
    dt = _declarator_owner_data_type(ctx)
    if dt is not None:
        signing_tok = getattr(dt, "signing", None)
        if signing_tok is not None:
            st = getattr(signing_tok, "valueText", "")
            if st == "signed":
                return True
            if st == "unsigned":
                return False
        kw = getattr(getattr(dt, "keyword", None), "valueText", None)
        if kw in ("integer", "int", "shortint", "longint", "byte"):
            return True
        if getattr(dt, "kind", None) == IMPLICIT_TYPE_KIND and declarator_is_parameter(ctx):
            return None
        if kw in ("time", "logic", "bit", "reg", "wire") or getattr(dt, "kind", None) == IMPLICIT_TYPE_KIND:
            return False

    return None


def declarator_packed_range(ctx: "Context") -> tuple[int | None, int | None]:
    dims = _declarator_owner_packed_dimensions(ctx)
    if dims:
        from ..syntax_queries import evaluate_constant_expression

        dim = dims[0]
        spec = getattr(dim, "specifier", None)
        selector = getattr(spec, "selector", None)
        if selector is not None:
            left = getattr(selector, "left", None)
            right = getattr(selector, "right", None)
            if left is not None and right is not None:
                scope = getattr(ctx, "scope", lambda: None)()
                msb = evaluate_constant_expression(left, scope=scope)
                lsb = evaluate_constant_expression(right, scope=scope)
                if msb is not None and lsb is not None:
                    return msb, lsb
        return None, None

    # When there are no packed dimensions, a declared scalar signal has implicit range (0, 0)
    width = declarator_bit_width(ctx)
    if width == 1:
        return 0, 0
    return None, None


def clocking_declaration_signals(
    raw: object, tree: SyntaxTree | None = None
) -> list[tuple[str, bool, bool, dict[str, object] | None]]:
    """Extract (signal_name, is_input, is_output, location) for clocking declaration items."""
    results: list[tuple[str, bool, bool, dict[str, object] | None]] = []
    if getattr(raw, "kind", None) != CLOCKING_DECLARATION_KIND:
        return results

    for item in getattr(raw, "items", []):
        direction = getattr(item, "direction", None)
        if direction is None:
            continue
        input_tok = getattr(direction, "input", None)
        output_tok = getattr(direction, "output", None)
        input_kind_name = getattr(getattr(input_tok, "kind", None), "name", "")
        output_kind_name = getattr(getattr(output_tok, "kind", None), "name", "")

        is_input = input_kind_name in ("InputKeyword", "InOutKeyword")
        is_output = output_kind_name == "OutputKeyword" or input_kind_name == "InOutKeyword"

        for decl in getattr(item, "decls", []):
            val = getattr(decl, "value", None)
            name: str | None = None
            if val is not None and hasattr(val, "expr"):
                name = identifier_name(val.expr)
            elif hasattr(decl, "name") and hasattr(decl.name, "valueText"):
                name = decl.name.valueText
            if not name:
                continue
            loc = node_location(decl, tree) if tree is not None else None
            results.append((name, is_input, is_output, loc))

    return results


def clocking_declaration_event(raw: object) -> object | None:
    """Return the event control node for a clocking declaration, if present."""
    if getattr(raw, "kind", None) != CLOCKING_DECLARATION_KIND:
        return None
    return getattr(raw, "event", None)


def type_parameter_names_and_locations(
    raw: object, tree: SyntaxTree | None = None
) -> list[tuple[str, dict[str, object] | None]]:
    """Return (name, location) for each name declared by `parameter type a = ..., b = ...;`."""
    declared: list[tuple[str, dict[str, object] | None]] = []
    for item in getattr(raw, "declarators", None) or []:
        token = getattr(item, "name", None)  # the list also yields the comma tokens
        name = identifier_name(token) if token is not None and not hasattr(item, "rawText") else None
        if name:
            declared.append((name, token_location(token, tree)))
    return declared


def genvar_declaration_names_and_locations(
    raw: object, tree: SyntaxTree | None = None
) -> list[tuple[str, dict[str, object] | None]]:
    """Return (name, location) for each identifier declared by a `genvar a, b;` declaration."""
    declared: list[tuple[str, dict[str, object] | None]] = []
    for item in getattr(raw, "identifiers", None) or []:
        token = getattr(item, "identifier", None)  # the list also yields the comma tokens
        name = identifier_name(item) if token is not None else None
        if name:
            declared.append((name, token_location(token, tree)))
    return declared


def typedef_declaration_name_and_location(
    raw: object, tree: SyntaxTree | None = None
) -> tuple[str | None, dict[str, object] | None]:
    """Return (name, location) for a typedef or forward typedef declaration node."""
    name_token = getattr(raw, "name", None)
    if name_token is None:
        return None, None
    name = identifier_name(name_token)
    if not name:
        return None, None
    loc = token_location(name_token, tree)
    return name, loc
