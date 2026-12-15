from __future__ import annotations

from typing import Any

from ...parser.syntax import named_parameter_override_name, node_location, parameter_override_expression, parameter_override_list, parameter_override_style, source_text_for_node
from ...semantic.models import ParameterOverride
from ...vocabulary.symbols.binding_style import BindingStyle, InstanceOverrideStyle


class ParameterOverrideExtractor:
    """Extracts typed parameter override records and style from an instantiation syntax node."""

    def extract(
        self,
        raw_node: Any,
        tree: Any,
    ) -> tuple[list[ParameterOverride], InstanceOverrideStyle]:
        parameter_overrides: list[ParameterOverride] = []
        parameter_override_kinds: set[BindingStyle] = set()

        for param in parameter_override_list(raw_node):
            expr = parameter_override_expression(param)
            expr_text = source_text_for_node(expr, tree) if expr is not None else None

            binding = parameter_override_style(param)
            if binding is BindingStyle.NAMED:
                parameter_overrides.append(
                    ParameterOverride(
                        kind=BindingStyle.NAMED,
                        param_name=named_parameter_override_name(param),
                        location=node_location(param, tree),
                        expr_text=expr_text,
                    )
                )
                parameter_override_kinds.add(BindingStyle.NAMED)
            elif binding is BindingStyle.ORDERED:
                parameter_overrides.append(
                    ParameterOverride(
                        kind=BindingStyle.ORDERED,
                        location=node_location(param, tree),
                        expr_text=expr_text,
                    )
                )
                parameter_override_kinds.add(BindingStyle.ORDERED)

        if len(parameter_override_kinds) > 1:
            overall_style = InstanceOverrideStyle.MIXED
        elif parameter_override_kinds:
            overall_style = InstanceOverrideStyle(next(iter(parameter_override_kinds)))
        else:
            overall_style = InstanceOverrideStyle.NONE

        return parameter_overrides, overall_style
