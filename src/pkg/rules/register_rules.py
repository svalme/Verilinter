# src/pkg/rules/register_rules.py
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .base_rule import Rule
from .rule_runner import RuleRunner
from .symbol_rule_runner import SymbolRuleRunner

# syntax rules (fire during the walk)
from .sequential_logic.no_blocking_sequential_logic import NoBlockingAssignmentInSequentialRule
from .combinational_logic.no_nonblocking_comb import NoNonBlockingAssignmentInCombRule
from .conditional_and_case_statements.default_case import DefaultCaseRule
from .conditional_and_case_statements.no_default_case_statement import NoDefaultCaseStatementRule
from .conditional_and_case_statements.no_casex_casez import NoCaseXCaseZRule
from .combinational_logic.no_mixed_assignment_style import NoMixedAssignmentStyleRule
from .simulation_vs_synthesis.procedural.no_initial_block import NoInitialBlockRule
from .simulation_vs_synthesis.procedural.no_final_block import NoFinalBlockRule
from .sequential_logic.no_always_ff import NoAlwaysFFRule
from .sequential_logic.multi_clock_procedural_block import MultiClockProceduralBlockRule
from .latches.no_always_latch import NoAlwaysLatchRule
from .latches.no_latch_in_always_latch import NoLatchInAlwaysLatchRule
from .parameters_and_generate_logic.no_case_generate import NoCaseGenerateRule
from .parameters_and_generate_logic.no_duplicate_case_generate_item import NoDuplicateCaseGenerateItemRule
from .conditional_and_case_statements.no_case_inside import NoCaseInsideRule
from .assertions_and_verification.no_checker_declaration import NoCheckerDeclarationRule
from .simulation_vs_synthesis.declarations.no_clocking_declaration import NoClockingDeclarationRule
from .simulation_vs_synthesis.procedural.no_do_while_loop import NoDoWhileLoopRule
from .simulation_vs_synthesis.procedural.no_for_loop import NoForLoopRule
from .parameters_and_generate_logic.no_generate_for import NoGenerateForRule
from .parameters_and_generate_logic.no_if_generate import NoIfGenerateRule
from .simulation_vs_synthesis.declarations.no_interface_declaration import NoInterfaceDeclarationRule
from .simulation_vs_synthesis.declarations.no_modport_declaration import NoModportDeclarationRule
from .simulation_vs_synthesis.declarations.no_package_declaration import NoPackageDeclarationRule
from .simulation_vs_synthesis.declarations.no_program_declaration import NoProgramDeclarationRule
from .simulation_vs_synthesis.procedural.no_forever_loop import NoForeverLoopRule
from .simulation_vs_synthesis.declarations.no_task_declaration import NoTaskDeclarationRule
from .conditional_and_case_statements.no_full_parallel_case import NoFullParallelCaseRule
from .conditional_and_case_statements.no_inside_operator import NoInsideOperatorRule
from .simulation_vs_synthesis.procedural.no_event_trigger import NoEventTriggerRule
from .simulation_vs_synthesis.procedural.no_foreach_loop import NoForeachLoopRule
from .conditional_and_case_statements.no_priority_if import NoPriorityIfRule
from .conditional_and_case_statements.no_unique0_case import NoUnique0CaseRule
from .conditional_and_case_statements.no_unique_if import NoUniqueIfRule
from .conditional_and_case_statements.no_unique_priority_case import NoUniquePriorityCaseRule
from .connectivity_and_hierarchy.drivers.no_inout_internal import NoInternalInoutRule
from .connectivity_and_hierarchy.drivers.no_non_ansi_inout_port import NoNonAnsiInoutPortRule
from .combinational_logic.no_latch_in_always_comb import NoLatchInAlwaysCombRule
from .simulation_vs_synthesis.procedural.no_disable_statement import NoDisableStatementRule
from .parameters_and_generate_logic.no_defparam import NoDefparamRule
from .simulation_vs_synthesis.procedural.no_fork_join import NoForkJoinRule
from .simulation_vs_synthesis.procedural.no_force_release import NoForceReleaseRule
from .simulation_vs_synthesis.procedural.no_repeat_loop import NoRepeatLoopRule
from .simulation_vs_synthesis.procedural.no_while_loop import NoWhileLoopRule
from .simulation_vs_synthesis.procedural.no_assign_deassign import NoAssignDeassignRule
from .declarations_and_types.no_wand_wor import NoWandWorRule
from .declarations_and_types.no_trireg import NoTriregRule
from .declarations_and_types.no_supply0_supply1 import NoSupply0Supply1Rule
from .combinational_logic.no_tran_rtran import NoTranRtranRule
from .combinational_logic.no_tranif_rtranif import NoTranifRtranifRule
from .combinational_logic.no_incomplete_sensitivity_list import NoIncompleteSensitivityListRule
from .simulation_vs_synthesis.procedural.no_wait_statement import NoWaitStatementRule
from .simulation_vs_synthesis.declarations.no_specify_block import NoSpecifyBlockRule
from .combinational_logic.no_primitive_declaration import NoPrimitiveDeclarationRule
from .combinational_logic.no_gate_primitive import NoGatePrimitiveRule
from .connectivity_and_hierarchy.no_alias_statement import NoAliasStatementRule
from .connectivity_and_hierarchy.no_bind_directive import NoBindDirectiveRule
from .simulation_vs_synthesis.procedural.no_delay_control import NoDelayControlRule
from .assertions_and_verification.no_immediate_assertion import NoImmediateAssertionRule
from .assertions_and_verification.no_concurrent_assertion import NoConcurrentAssertionRule
from .simulation_vs_synthesis.system_tasks.no_display_system_task import NoDisplaySystemTaskRule
from .simulation_vs_synthesis.system_tasks.no_simulation_control_task import NoSimulationControlTaskRule
from .simulation_vs_synthesis.declarations.no_class_declaration import NoClassDeclarationRule
from .assertions_and_verification.no_covergroup_declaration import NoCovergroupDeclarationRule
from .assertions_and_verification.no_sequence_declaration import NoSequenceDeclarationRule
from .assertions_and_verification.no_property_declaration import NoPropertyDeclarationRule
from .simulation_vs_synthesis.declarations.no_function_declaration import NoFunctionDeclarationRule
from .declarations_and_types.no_uwire import NoUwireRule
from .combinational_logic.no_self_assignment import NoSelfAssignmentRule
from .sequential_logic.no_multiple_nonblocking_writes import NoMultipleNonblockingWritesRule
from .conditional_and_case_statements.case_item_value_unknown import CaseItemValueUnknownRule
from .conditional_and_case_statements.no_duplicate_case_item import NoDuplicateCaseItemRule
from .simulation_vs_synthesis.declarations.no_let_declaration import NoLetDeclarationRule
from .simulation_vs_synthesis.declarations.no_config_declaration import NoConfigDeclarationRule
from .assertions_and_verification.no_randsequence import NoRandsequenceRule
from .assertions_and_verification.no_expect_restrict_property import NoExpectRestrictPropertyRule
from .simulation_vs_synthesis.declarations.no_virtual_interface import NoVirtualInterfaceRule
from .simulation_vs_synthesis.declarations.no_dpi_import_export import NoDpiImportExportRule
from .declarations_and_types.no_real_type import NoRealTypeRule
from .declarations_and_types.no_implicit_real_conversion import NoImplicitRealConversionRule
from .declarations_and_types.no_string_type import NoStringTypeRule
from .declarations_and_types.no_chandle_type import NoChandleTypeRule
from .simulation_vs_synthesis.system_tasks.no_random_system_function import NoRandomSystemFunctionRule
from .simulation_vs_synthesis.system_tasks.no_time_system_function import NoTimeSystemFunctionRule
from .simulation_vs_synthesis.system_tasks.no_vcd_dump_task import NoVcdDumpTaskRule
from .simulation_vs_synthesis.system_tasks.no_file_io_system_task import NoFileIoSystemTaskRule
from .simulation_vs_synthesis.system_tasks.no_plusargs_system_function import NoPlusargsSystemFunctionRule
from .assertions_and_verification.no_assertion_control_task import NoAssertionControlTaskRule
from .arrays_and_indexing.no_queue import NoQueueRule
from .arrays_and_indexing.no_dynamic_array import NoDynamicArrayRule
from .arrays_and_indexing.no_associative_array import NoAssociativeArrayRule
from .conditional_and_case_statements.no_unique0_if import NoUnique0IfRule
from .combinational_logic.no_switch_primitive import NoSwitchPrimitiveRule
from .width_and_signedness.no_unsized_literal import NoUnsizedLiteralRule
from .maintainability_and_complexity.no_if_without_begin_end import NoIfWithoutBeginEndRule, NoElseWithoutBeginEndRule
from .simulation_vs_synthesis.missing_timescale_directive import MissingTimescaleDirectiveRule
from .parameters_and_generate_logic.missing_generate_block_label import MissingGenerateBlockLabelRule
from .syntax_and_structure.one_module_per_file import OneModulePerFileRule
from .naming_and_style.module_filename_mismatch import ModuleFilenameMismatchRule
from .arrays_and_indexing.array_index_width_too_narrow import ArrayIndexWidthTooNarrowRule
from .width_and_signedness.assignment_stage2_rules import (
    ArithmeticOverflowCarryStage2Rule,
    ArithmeticResultTruncationStage2Rule,
    ArithmeticUnderflowBorrowStage2Rule,
    AssignmentSignednessMismatchStage2Rule,
    AssignmentTruncationStage2Rule,
    AssignmentWidthMismatchStage2Rule,
)
from .width_and_signedness.shift_stage2_rules import ShiftAmountOutOfRangeStage2Rule
from .width_and_signedness.literal_width_overflow import LiteralWidthOverflowRule
from .width_and_signedness.explicit_xz_literal import ExplicitXZLiteralRule
from .conditional_and_case_statements.casex_casez_wildcard_case_item import CasexCasezWildcardCaseItemRule
from .conditional_and_case_statements.conditional_constant_expression import ConditionalConstantExpressionRule
from .conditional_and_case_statements.case_overlapping_items import CaseOverlappingItemsRule
from .operators_and_expressions.xz_equality_comparison import XZEqualityComparisonRule
from .operators_and_expressions.assignment_in_expression import AssignmentInExpressionRule
from .operators_and_expressions.parenthesized_assignment_expression import ParenthesizedAssignmentExpressionRule
from .conditional_and_case_statements.unique_priority_if_without_else import UniquePriorityIfWithoutElseRule
from .conditional_and_case_statements.full_parallel_case_not_held import FullParallelCaseNotHeldRule
from .clock_and_reset.x_valued_reset_value import AsyncResetXZValueRule
from .clock_and_reset.async_reset_as_data import AsyncResetAsDataRule
from .naming_and_style.module_name_casing import ModuleNameCasingRule
from .naming_and_style.signal_name_casing import SignalNameCasingRule
from .naming_and_style.parameter_name_casing import ParameterNameCasingRule
from .naming_and_style.port_direction_suffix import PortDirectionSuffixRule
from .naming_and_style.reset_signal_naming import ResetSignalNamingRule
from .naming_and_style.clock_signal_naming import ClockSignalNamingRule
from .naming_and_style.instance_name_prefix import InstanceNamePrefixRule
from .naming_and_style.system_task_name_collision import SystemTaskNameCollisionRule
from .width_and_signedness.comparison_stage2_rules import (
    ComparisonAlwaysConstantStage2Rule,
    ComparisonSignednessMismatchStage2Rule,
    ComparisonWidthMismatchStage2Rule,
)
from .operators_and_expressions.self_comparison import SelfComparisonRule
from .operators_and_expressions.division_by_zero_constant import DivisionByZeroConstantRule
from .arrays_and_indexing.constant_index_out_of_range import ConstantIndexOutOfRangeRule
from .arrays_and_indexing.indexed_part_select_width import IndexedPartSelectWidthRule
from .arrays_and_indexing.reversed_indexed_part_select import ReversedIndexedPartSelectRule
from .maintainability_and_complexity.deeply_nested_block import DeeplyNestedBlockRule
from .maintainability_and_complexity.long_else_if_chain import LongElseIfChainRule
from .maintainability_and_complexity.empty_conditional_branch import EmptyConditionalBranchRule
from .maintainability_and_complexity.infinite_loop import InfiniteLoopRule
from .parameters_and_generate_logic.duplicate_generate_block_label import DuplicateGenerateBlockLabelRule
from .fsms.missing_default_on_state_case import MissingDefaultOnStateCaseRule
from .fsms.missing_state_register_reset import MissingStateRegisterResetRule
from .connectivity_and_hierarchy.instance_connections.null_port import NullPortRule

# symbol rules (single-file, post-walk)
from .unused_and_dead_code.unused_variable_rule import UnusedVariableRule
from .declarations_and_types.undeclared_variable import UndeclaredVariableRule
from .declarations_and_types.no_implicit_net import NoImplicitNetRule
from .combinational_logic.no_multiple_drivers import NoMultipleDriversRule
from .combinational_logic.multiple_procedural_drivers import MultipleProceduralDriversRule
from .combinational_logic.multiple_net_drivers import MultipleNetDriversRule
from .connectivity_and_hierarchy.drivers.no_undriven_signal import NoUndrivenSignalRule
from .connectivity_and_hierarchy.drivers.no_undriven_output_port import NoUndrivenOutputPortRule
from .connectivity_and_hierarchy.drivers.undriven_subroutine_output import UndrivenSubroutineOutputRule
from .unused_and_dead_code.no_write_only_input_port import NoWriteOnlyInputPortRule
from .connectivity_and_hierarchy.drivers.no_input_port_write import NoInputPortWriteRule
from .connectivity_and_hierarchy.drivers.input_net_port_write import InputNetPortWriteRule
from .unused_and_dead_code.no_write_only_variable import NoWriteOnlyVariableRule
from .unused_and_dead_code.no_unused_parameter import NoUnusedParameterRule
from .declarations_and_types.redeclared_variable import RedeclaredVariableRule
from .combinational_logic.read_before_write_rule import ReadBeforeWriteRule
from .clock_and_reset.no_mixed_reset_style import NoMixedResetStyleRule
from .combinational_logic.combinational_loop import CombinationalLoopRule
from .connectivity_and_hierarchy.drivers.undriven_tristate_signal import UndrivenTristateSignalRule
from .simulation_vs_synthesis.procedural.procedural_assignment_to_initialized_variable import ProceduralAssignmentToInitializedVariableRule

# module rules (cross-file)
from .syntax_and_structure.duplicate_module_definition import DuplicateModuleDefinitionRule
from .connectivity_and_hierarchy.undefined_module import UndefinedModuleRule
from .connectivity_and_hierarchy.circular_module_instantiation import CircularModuleInstantiationRule
from .connectivity_and_hierarchy.instance_connections.no_unconnected_instance_ports import NoUnconnectedInstancePortsRule
from .connectivity_and_hierarchy.instance_connections.no_duplicate_named_port_connection import NoDuplicateNamedPortConnectionRule
from .connectivity_and_hierarchy.instance_connections.no_mixed_port_connection_style import NoMixedPortConnectionStyleRule
from .parameters_and_generate_logic.no_ordered_parameter_overrides import NoOrderedParameterOverridesRule
from .connectivity_and_hierarchy.instance_connections.no_ordered_port_connections import NoOrderedPortConnectionsRule
from .width_and_signedness.call_argument_stage2_rules import (
    CallArgumentArithmeticTruncationStage2Rule,
    CallArgumentSignednessMismatchStage2Rule,
    CallArgumentTruncationStage2Rule,
    CallArgumentWidthMismatchStage2Rule,
)
from .width_and_signedness.port_connection_stage2_rules import (
    ImplicitPortTypeMismatchStage2Rule,
    PortConnectionArithmeticTruncationStage2Rule,
    PortConnectionSignednessMismatchStage2Rule,
    PortConnectionWidthMismatchStage2Rule,
    PortConnectionWidthUnknownStage2Rule,
)
from .connectivity_and_hierarchy.instance_connections.unknown_named_port_connection import UnknownNamedPortConnectionRule
from .connectivity_and_hierarchy.instance_connections.no_wildcard_port_connection import NoWildcardPortConnectionRule
from .connectivity_and_hierarchy.instance_connections.unread_instance_output import UnreadInstanceOutputRule
from .parameters_and_generate_logic.unknown_named_parameter_override import UnknownNamedParameterOverrideRule
from .parameters_and_generate_logic.no_duplicate_named_parameter_override import NoDuplicateNamedParameterOverrideRule
from .parameters_and_generate_logic.no_mixed_parameter_override_style import NoMixedParameterOverrideStyleRule
from .connectivity_and_hierarchy.instance_connections.extra_ordered_port_connection import ExtraOrderedPortConnectionRule
from .connectivity_and_hierarchy.drivers.instance_output_driver_conflict import InstanceOutputDriverConflictRule
from .connectivity_and_hierarchy.drivers.instance_output_net_driver_conflict import InstanceOutputNetDriverConflictRule
from .connectivity_and_hierarchy.drivers.multiple_instance_driver_conflict import MultipleInstanceDriverConflictRule
from .connectivity_and_hierarchy.drivers.multiple_instance_net_drivers import MultipleInstanceNetDriversRule


# Order is the evaluation and diagnostic order.
SYNTAX_RULE_CLASSES: tuple[type[Rule], ...] = (
    NoBlockingAssignmentInSequentialRule,
    NoNonBlockingAssignmentInCombRule,
    DefaultCaseRule,
    NoDefaultCaseStatementRule,
    NoCaseXCaseZRule,
    NoMixedAssignmentStyleRule,
    NoInitialBlockRule,
    NoFinalBlockRule,
    NoAlwaysFFRule,
    MultiClockProceduralBlockRule,
    NoAlwaysLatchRule,
    NoLatchInAlwaysLatchRule,
    NoCaseGenerateRule,
    NoCaseInsideRule,
    NoCheckerDeclarationRule,
    NoClockingDeclarationRule,
    NoDoWhileLoopRule,
    NoForLoopRule,
    NoGenerateForRule,
    NoIfGenerateRule,
    NoInterfaceDeclarationRule,
    NoModportDeclarationRule,
    NoPackageDeclarationRule,
    NoProgramDeclarationRule,
    NoForeverLoopRule,
    NoTaskDeclarationRule,
    NoFullParallelCaseRule,
    NoInsideOperatorRule,
    NoEventTriggerRule,
    NoForeachLoopRule,
    NoPriorityIfRule,
    NoUnique0CaseRule,
    NoUniqueIfRule,
    NoUniquePriorityCaseRule,
    NoInternalInoutRule,
    NoNonAnsiInoutPortRule,
    NoLatchInAlwaysCombRule,
    NoDisableStatementRule,
    NoDefparamRule,
    NoForkJoinRule,
    NoForceReleaseRule,
    NoRepeatLoopRule,
    NoWhileLoopRule,
    NoAssignDeassignRule,
    NoWandWorRule,
    NoTriregRule,
    NoSupply0Supply1Rule,
    NoTranRtranRule,
    NoTranifRtranifRule,
    NoIncompleteSensitivityListRule,
    NoWaitStatementRule,
    NoSpecifyBlockRule,
    NoPrimitiveDeclarationRule,
    NoGatePrimitiveRule,
    NoAliasStatementRule,
    NoBindDirectiveRule,
    NoDelayControlRule,
    NoImmediateAssertionRule,
    NoConcurrentAssertionRule,
    NoDisplaySystemTaskRule,
    NoSimulationControlTaskRule,
    NoClassDeclarationRule,
    NoCovergroupDeclarationRule,
    NoSequenceDeclarationRule,
    NoPropertyDeclarationRule,
    NoFunctionDeclarationRule,
    NoUwireRule,
    NoSelfAssignmentRule,
    NoMultipleNonblockingWritesRule,
    NoLetDeclarationRule,
    NoConfigDeclarationRule,
    NoRandsequenceRule,
    NoExpectRestrictPropertyRule,
    NoVirtualInterfaceRule,
    NoDpiImportExportRule,
    NoRealTypeRule,
    NoImplicitRealConversionRule,
    NoStringTypeRule,
    NoChandleTypeRule,
    NoRandomSystemFunctionRule,
    NoTimeSystemFunctionRule,
    NoVcdDumpTaskRule,
    NoFileIoSystemTaskRule,
    NoPlusargsSystemFunctionRule,
    NoAssertionControlTaskRule,
    NoQueueRule,
    NoDynamicArrayRule,
    NoAssociativeArrayRule,
    NoUnique0IfRule,
    NoSwitchPrimitiveRule,
    NoUnsizedLiteralRule,
    NoIfWithoutBeginEndRule,
    NoElseWithoutBeginEndRule,
    MissingTimescaleDirectiveRule,
    MissingGenerateBlockLabelRule,
    OneModulePerFileRule,
    ModuleFilenameMismatchRule,
    LiteralWidthOverflowRule,
    ExplicitXZLiteralRule,
    CasexCasezWildcardCaseItemRule,
    ConditionalConstantExpressionRule,
    XZEqualityComparisonRule,
    AssignmentInExpressionRule,
    ParenthesizedAssignmentExpressionRule,
    UniquePriorityIfWithoutElseRule,
    AsyncResetXZValueRule,
    AsyncResetAsDataRule,
    ModuleNameCasingRule,
    SignalNameCasingRule,
    ParameterNameCasingRule,
    PortDirectionSuffixRule,
    ResetSignalNamingRule,
    ClockSignalNamingRule,
    InstanceNamePrefixRule,
    SystemTaskNameCollisionRule,
    SelfComparisonRule,
    ReversedIndexedPartSelectRule,
    DeeplyNestedBlockRule,
    LongElseIfChainRule,
    EmptyConditionalBranchRule,
    InfiniteLoopRule,
    DuplicateGenerateBlockLabelRule,
    MissingDefaultOnStateCaseRule,
    MissingStateRegisterResetRule,
    NullPortRule,
)

SYMBOL_RULE_CLASSES: tuple[type[Any], ...] = (
    UnusedVariableRule,
    UndeclaredVariableRule,
    NoImplicitNetRule,
    NoMultipleDriversRule,
    MultipleProceduralDriversRule,
    MultipleNetDriversRule,
    NoUndrivenSignalRule,
    NoUndrivenOutputPortRule,
    UndrivenSubroutineOutputRule,
    NoWriteOnlyInputPortRule,
    NoInputPortWriteRule,
    InputNetPortWriteRule,
    NoWriteOnlyVariableRule,
    NoUnusedParameterRule,
    RedeclaredVariableRule,
    ReadBeforeWriteRule,
    NoMixedResetStyleRule,
    CombinationalLoopRule,
    UndrivenTristateSignalRule,
    ProceduralAssignmentToInitializedVariableRule,
    InstanceOutputDriverConflictRule,
    InstanceOutputNetDriverConflictRule,
    MultipleInstanceDriverConflictRule,
    MultipleInstanceNetDriversRule,
)

MODULE_RULE_CLASSES: tuple[type[Any], ...] = (
    AssignmentWidthMismatchStage2Rule,
    AssignmentSignednessMismatchStage2Rule,
    AssignmentTruncationStage2Rule,
    ArithmeticResultTruncationStage2Rule,
    ArithmeticOverflowCarryStage2Rule,
    ArithmeticUnderflowBorrowStage2Rule,
    ShiftAmountOutOfRangeStage2Rule,
    ArrayIndexWidthTooNarrowRule,
    ConstantIndexOutOfRangeRule,
    IndexedPartSelectWidthRule,
    DivisionByZeroConstantRule,
    ComparisonWidthMismatchStage2Rule,
    ComparisonSignednessMismatchStage2Rule,
    ComparisonAlwaysConstantStage2Rule,
    FullParallelCaseNotHeldRule,
    NoDuplicateCaseItemRule,
    NoDuplicateCaseGenerateItemRule,
    CaseItemValueUnknownRule,
    CaseOverlappingItemsRule,
    DuplicateModuleDefinitionRule,
    UndefinedModuleRule,
    CircularModuleInstantiationRule,
    NoUnconnectedInstancePortsRule,
    NoDuplicateNamedPortConnectionRule,
    NoMixedPortConnectionStyleRule,
    NoOrderedParameterOverridesRule,
    NoOrderedPortConnectionsRule,
    PortConnectionWidthMismatchStage2Rule,
    PortConnectionWidthUnknownStage2Rule,
    PortConnectionSignednessMismatchStage2Rule,
    PortConnectionArithmeticTruncationStage2Rule,
    CallArgumentWidthMismatchStage2Rule,
    CallArgumentTruncationStage2Rule,
    CallArgumentArithmeticTruncationStage2Rule,
    CallArgumentSignednessMismatchStage2Rule,
    ImplicitPortTypeMismatchStage2Rule,
    UnknownNamedPortConnectionRule,
    NoWildcardPortConnectionRule,
    UnreadInstanceOutputRule,
    UnknownNamedParameterOverrideRule,
    NoDuplicateNamedParameterOverrideRule,
    NoMixedParameterOverrideStyleRule,
    ExtraOrderedPortConnectionRule,
)


@dataclass(frozen=True)
class RuleRunners:
    """Isolated bundle of syntax, symbol, and module rule runners."""

    node: RuleRunner
    symbol: SymbolRuleRunner
    module: SymbolRuleRunner


def build_rule_runners() -> RuleRunners:
    """Return fresh RuleRunner and two SymbolRuleRunner instances (per-file and cross-file)."""
    return RuleRunners(
        node=RuleRunner([cls() for cls in SYNTAX_RULE_CLASSES]),
        symbol=SymbolRuleRunner([cls() for cls in SYMBOL_RULE_CLASSES]),
        module=SymbolRuleRunner([cls() for cls in MODULE_RULE_CLASSES]),
    )


_DEFAULT_RUNNERS = build_rule_runners()
rule_runner: RuleRunner = _DEFAULT_RUNNERS.node
symbol_rule_runner: SymbolRuleRunner = _DEFAULT_RUNNERS.symbol
module_rule_runner: SymbolRuleRunner = _DEFAULT_RUNNERS.module
