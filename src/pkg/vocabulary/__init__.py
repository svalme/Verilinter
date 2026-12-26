"""The value types that several levels of the package name.

This is the lowest level: it imports nothing else of the package, so any module may import from it and no import can
point the wrong way. It holds only enums, frozen records, named tuples, `TypedDict`s and constants. A module here has no
function (a property or a dunder method of a type is allowed) and no import from the package, at runtime or under
`TYPE_CHECKING` (`tests/meta/test_vocabulary_admission.py` checks both).

A type is admitted when two or more top-level folders name it, or when a folder beneath the one that produces it needs it.
A type that one folder alone uses stays in that folder with its logic, and a type with `@classmethod` constructors or other
behavior stays with the behavior. Import a type from the module that defines it; this package re-exports nothing, so a name
has one import path.

Four folders group the types by what they describe. Each has an `__init__.py` with no code.

Each type below is listed with who produces it and who stores or reads it.

`findings/`: what a rule and a finding say about themselves.

- `location.Location`, `location.Expansion`: where a finding or a record points (a file, a line, a column, and the macro
  body that held the code). Produced by the vnodes and the syntax queries; stored by the records and the symbol table and
  written to every diagnostic.
- `severity.Severity`: how serious a finding is reported to be. Produced by the rule metadata, the parser and the
  configuration overrides; stored in every diagnostic and in the store's history table.
- `parser_error.PARSER_ERROR_CODE`: the code of the finding for a file the parser cannot read. Produced by `parser/parse.py`;
  the metadata of `diagnostics.py` is keyed by it; read by `cli/run.py` (the exit status) and `output.py` (the summary).
- `confidence.Confidence`: how sure the tool is that a finding is right. Produced by the rule metadata; stored in every
  diagnostic.
- `claim.Claim`: what a rule says about the code it reports (a defect, a risk, a convention, or that the tool could
  not decide). Set once on every rule; read by the rule register, `docs/RULES.md` and the run scripts.
- `category.RuleCategory`: the topic group a rule belongs to. Set by each rule; carried by every finding and stored with it;
  selected by `--category` and the `categories` configuration field.
- `profile.RuleProfile`: the built-in rule profiles (`all`, `rtl_strict`, `sv_rtl_subset`, `legacy_verilog`). Listed by each rule in
  `default_profiles`; selected by `--profile`, the `profile` configuration field and the engine's `rule_profile` argument.
- `rule_selection.RuleSelection`: optional filter over rule codes, categories and profiles. Built by the configuration,
  profiles and tests; hashed into cache and run-history keys by `store/` and matched against rule metadata by
  `rules/rule_selection.allows_rule`.

`expressions/`: what the analysis records about the operands of an expression.

- `operand_kind.OperandKind`: whether a comparison operand is a literal, a named constant, a width-bounded value or a
  computed one. Produced by `rules/width_and_signedness/operand.py` (`classify_operand`); stored on the comparison width
  sites of `analysis/comparisons/`; read by the comparison rules.
- `case_bit.CaseBit`: one bit of a case item written as a literal (`0`, `1`, `x`, `z`, `?`).
- `case_style.CaseStyle`: how a case statement compares an item with the selector (`case`, `casez`, `casex`, `case inside`).
  Produced by `rules/conditional_and_case_statements/case_item_site_collection.py`; stored on the case item sites of
  `analysis/case_coverage/`; read by their judgment.
- `constant_unknown_reason.ConstantUnknownReason`: why an expression has no compile-time value in an instance (not constant,
  unfoldable, conflicting, in a dead branch, past the instance limit, and so on). Produced by the combination recorder
  (`elaboration/combos/recorder.py`) and `elaboration/constants/instance_unknown.py`; stored on the entries of
  `elaboration/combos/model.py` and in the stored slices; carried by `LeafFact` in `analysis/assignments/`.

`symbols/`: what the analysis records about declared names, scopes and instances.

- `storage_kind.StorageKind`: whether a declared signal is a net or a variable. Produced by the declaration queries of
  the parser; stored on `Symbol` and read by the driver resolver and the rules about drivers.
- `symbol_kind.SymbolKind`: the kinds of symbol the analysis records (a variable, a parameter, an enum member, and so
  on). Produced by the declaration handlers; stored on `Symbol` and in the store; read by the parser queries, the resolvers
  and the rules.
- `scope_kind.ScopeKind`, `scope_kind.SUBROUTINE_SCOPE_KINDS`, `scope_kind.NAME_OWNING_SCOPE_KINDS`: the kinds of scope the
  symbol table opens and the sets of them the rules ask about. Produced by the scope handlers; stored on `Scope`; read by
  the parser queries, the resolvers and the rules. Which construct opens which scope is the policy table of
  `semantic/scope_kinds.py`.
- `port_direction.PortDirection`, `port_direction.DRIVING_DIRECTIONS`, `port_direction.READING_DIRECTIONS`: the direction
  of a port or of a task or function argument. Produced by the declaration and subroutine queries of the parser; stored on
  `Symbol`, `ConnectionRecord` and the module-port registry; read by the resolvers and the rules about ports and drivers.
  Parsing stored text back to `PortDirection | None` stays in `semantic/models/port_direction.py`.
- `binding_style.BindingStyle`, `binding_style.InstanceConnectionStyle`, `binding_style.InstanceOverrideStyle`,
  `binding_style.POSITIONAL_STYLES`: how an instance binds a port or parameter and the summary style of its binding list.
  Produced by the instantiation queries of the parser and the instantiation handlers; stored on `PortConnection`,
  `ParameterOverride` and `InstanceRecord`; read by the resolvers, the connection rules and the output formatter.

`runs/`: what a run asks of the analysis.

- `analysis_need.AnalysisNeed`: a record or judgment that a caller asks for and no enabled rule declares (the limits report asks
  for the judgments of the whole set). Produced by the reports of `cli/`; passed to `engine.analyze` and read by
  `pipeline/plan.py` (`plan_width_records`).
- `limits.ITERATION_LIMIT`, `limits.COMBINATION_LIMIT` (in `generate/`): how many iterations of a generate loop, and how many
  values of the loops around one statement, the analysis expands before it stops. Applied by `analysis/generate/loops.py`;
  stated by the limits report of `cli/limits_text.py`.
- `shape.ShapeAnswer` (in `generate/`): the integer values of one module's port parameters under one combination of the compilation.
  Produced by `pipeline/shape_pass.py`; read by the walk (`semantic/shape_values.py`, the declarator handler) and by the cache key of
  a file's result (`pipeline/prescans.py`).
  `limits.SHAPE_LIMIT`: how many such combinations of one module the second walk covers before it keeps the default walk.
"""
