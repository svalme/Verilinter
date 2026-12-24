# Rule Implementation Notes

This file is a contributor-facing guide to how rules are wired in Verilinter.

Use it alongside [RULES.md](RULES.md):

- `RULES.md` answers: "What rules exist and what do they cover?"
- `RULE_IMPLEMENTATION.md` answers: "What parts of the system usually need to change to implement a rule?"

## Rule Standards

These are the default standards for adding or changing a rule in this repo.
If a rule intentionally breaks one of them, document the reason in `RULES.md`
or in this file rather than leaving it implicit.

### Required wiring

Every new rule should, unless there is a documented exception:

- have a stable diagnostic `code`
- have a clear user-facing `message`
- be registered in the appropriate registry
- declare `target_node_types` (imported from `src/pkg/parser/types.py`) when registered with `rule_runner`, so `RuleRunner` indexes the rule by raw syntax or token class rather than evaluating `applies()` on every visited node
- declare `target_token_kinds` (a named set from `src/pkg/parser/token_rule_kinds.py`) when the rule targets tokens, so the runner asks it only at tokens of those kinds; the set is the kinds the rule's own token test accepts first, and `tests/rules/dispatch/test_token_rule_kinds.py` fails when the rule says yes at a kind it does not name
- be listed in `RULES.md` in the same change
- include focused tests

### Rule folder organization

Rule files live under `src/pkg/rules/<category>/`, one folder per general RTL-lint
category (`combinational_logic`, `sequential_logic`, `clock_and_reset`, `latches`,
`conditional_and_case_statements`, `connectivity_and_hierarchy`,
`arrays_and_indexing`, `parameters_and_generate_logic`, `simulation_vs_synthesis`,
`unused_and_dead_code`, `naming_and_style`, `maintainability_and_complexity`,
`assertions_and_verification`, `declarations_and_types`, `width_and_signedness`,
`syntax_and_structure`, `operators_and_expressions`, `fsms` — plus
`race_conditions` and `security_and_safety` (currently deferred beyond MVP). Tests mirror this under `tests/rules/<category>/`.

This is a docs/discoverability grouping, not the implementation-shape split
described below (`Rule` vs `BaseSymbolRule`) and not the policy-metadata
`category` attribute on each rule class (see "Policy Category vs Implementation
Shape") — a rule's folder, base class, and `category` attribute are three
independent axes that happen to often correlate. The registries
(`rule_runner`/`symbol_rule_runner`/`module_rule_runner`, all at
`src/pkg/rules/`) don't care which folder a rule lives in; placement is purely
for humans browsing the tree. Pick the category folder whose name most closely matches what the rule actually catches.

Tests live under `tests/rules/<category>/`, mirroring the rule's own location
under `src/pkg/rules/<category>/`.

For syntax rules (subclassing `Rule`, registered with `rule_runner`), "focused
tests" usually means:

- unit coverage in `tests/rules/<category>/...`
- at least one lint-path test in `tests/cli/run_lint/test_run_lint.py`
- an overlap/regression test in `tests/rules/overlap/test_rule_overlap_*.py` when the rule
  could plausibly collide with another rule

For symbol or module rules (subclassing `BaseSymbolRule`, registered with
`symbol_rule_runner` or `module_rule_runner`), focused tests usually means:

- a dedicated rule test under `tests/rules/<category>/...`
- a lint-path or multi-file test when file attribution or cross-file behavior matters
- an overlap/regression test in `tests/rules/overlap/test_rule_overlap_*.py` when the rule
  could plausibly co-fire (or should suppress/be suppressed) alongside another rule
  on the same symbol or construct

`symbol_rule_runner`/`module_rule_runner` do no dedup or precedence resolution of
their own -- they just concatenate every selected rule's diagnostics (see
`src/pkg/rules/symbol_rule_runner.py`). Any "don't fire if a more specific rule
already covers this" behavior lives entirely in each rule's own conditions, so it
is only ever verified by a test that actually runs both rules together. When
adding a symbol/module rule, check whether an existing rule could match the same
symbol under some condition, and if so add a case to
`tests/rules/overlap/test_rule_overlap_*.py` pinning which rule should fire (see e.g.
`test_read_but_undriven_output_port_uses_output_specific_rule_not_unused_variable`
for the expected pattern).

When you add such a case, also record the relationship on both rule classes via
the `overlaps_with: tuple[str, ...]` class attribute (`BaseDiagnostic`, purely
declarative -- no runtime effect). `tests/rules/overlap/test_rule_overlap_metadata.py` checks
every declared pair against a real registered code and against
`tests/rules/overlap/test_rule_overlap_*.py`, so a declared overlap can't silently lose
its regression test later. See `UnusedVariableRule`/`NoUndrivenOutputPortRule`/
`ReadBeforeWriteRule`/`NoWriteOnlyVariableRule`/`NoWriteOnlyInputPortRule`/
`NoInputPortWriteRule` for the existing worked example.

### Parser helper file organization

Syntax queries live in `src/pkg/parser/`, and `src/pkg/parser/syntax.py` is the one public import surface for them:
rules, handlers and classifiers import from it. It defines nothing; it re-exports the helpers from
`src/pkg/parser/_syntax_queries/` (and the node-kind constants from `syntax_kinds.py`), one import line and one
`__all__` line per name. The submodules, by theme:

- `shared.py`, `node_chain.py`, `call_context.py`: token, location and source-text plumbing; a fact kept per node; the call a node sits in
- `node_kind_checks.py`: predicates that ask only the kind of a node (declarations, types, statements, expressions)
- `keywords_and_tokens.py`: predicates that ask only the kind of a token (loop, case, net-type and assignment keywords)
- `enclosing_constructs.py`: the nearest enclosing construct of the walk context (`enclosing_X(ctx)`)
- `syntax_ancestry.py`: what a syntax node sits inside (nearest procedural block, nearest module, for-loop header side), kept per node with `chain_value`
- `access.py`: how an identifier is used (read, write, both) and the parts of an assignment
- `shapes.py`, `assignment_expression_position.py`: resolving the target and right-hand side of an assignment, and where an assignment written as an expression sits
- `case_shapes.py`, `statement_qualifiers.py`, `unique_priority_chain.py`: case statements (items, pragmas) and the `unique`/`priority`/`unique0` qualifiers
- `conditional_shapes.py`: `if`/`else` and block shape predicates (wrapping, constant conditions, the `full_case`/`parallel_case` pragma)
- `procedural/`: `blocks.py` and `syntax_walks.py` (walking a block and its nodes), `branches.py`, `sensitivity_and_reset.py`
- `generate/`: generate-block shapes (`blocks.py`)
- `expressions/`: `operand_shapes.py`, `comparisons.py`
- `literals.py`: literal and value facts (unsized, X/Z, overflow)
- `declarators.py`, `body_port_declarations.py`, `module_ports.py`, `port_direction.py`, `storage_kind.py`, `implicit_net_positions.py`: declarations, ports and what kind of signal a name is
- `instantiation.py`, `module_file.py`, `package_scoping.py`: instances and port connections, file-scoped module identity, packages and scoped names
- `system_tasks.py`: system-task name sets
- `structural_name_predicates.py`: identifier-exclusion predicates (a module, type, callee or label name rather than a variable read)

A question that needs a scope, a symbol or a constant value does not live in `parser/`. Semantic, expression-width and
control-flow analysis lives in `src/pkg/analysis/`, and callers import each module directly (the package has no
re-export facade):

- `analysis/assignments/`: `assignment_records.py` (the assignment record and its target and right-hand side), `write_regions.py` (the regions a write covers), `latch.py`, `temporaries.py`, `real_number_conversions.py`
- `analysis/expressions/`: `constant_evaluation.py`, `literal_folding.py`, `symbol_resolution.py`, `declarator_constants.py`
- `analysis/case_coverage/`: `case_statement_parts.py` (the pragmas, keyword and selector of a case statement), `case_wildcard_items.py` (the wildcard items of `casex` and `casez`), `case_bit_patterns.py`, `case_items.py`, `case_items_judgment.py`
- `analysis/generate/`: `branches.py` (which branch of an `if` or `case` generate the default parameters select), `loops.py` (the values of the enclosing generate loops), `chain.py` (the loops and branches above a node, read by both), `affine.py` (the indices a loop writes, from the selector and the loop header), `arms.py` (the arms of generate constructs above a node, named as the compilation names them)
- `analysis/structures/`: `loops.py`, `loop_variables.py`, `subroutines.py`, `fsm.py` (the structural state-machine model)

Slang compilation (elaborated widths, recursion checks) lives in `src/pkg/elaboration/`.

Adding a new helper: put it in the folder of its theme (syntax alone in `parser/`, a scope or a value in
`analysis/`), in the submodule matching its theme or a new one, import what it needs from the modules that define
it, at the top of the file and from a level beneath it. For a syntax query, import the helper into `syntax.py` and
add it to `syntax.py`'s `__all__`. A submodule never imports `syntax.py`, and an import is never written inside a
function body to get around a cycle: a cycle means a function sits at the wrong level, and
`tests/meta/test_layering_boundary.py` fails a new one.

### Parser helper coding standards & style guidelines

All parser query helpers in `src/pkg/parser/_syntax_queries/` must adhere to the style and safety conventions defined in [CONTRIBUTING.md](CONTRIBUTING.md#code-style-for-parser-helpers--syntax-queries):

1. **Defensive Typing**:
   - The primary AST node parameter must be typed as `raw: object` (or `tree: object`) so that it can safely accept real CST nodes, test doubles (`FakeNode`), mock nodes, or `None`.
   - Predicates return `bool`.
   - Name/identifier extractors return `str | None` (empty strings normalize to `None`).
   - Single-node extractors return `SyntaxNode | None`.
   - Collections return `list[...]` or `set[...]` and **must return `[]` or `set()` (never `None`)** when missing or empty.

2. **Attribute Access via `getattr`**:
   - Read the kind of a node or token with `kind_of(node)` (`parser/node_access.py`). Inside `_syntax_queries/`, use `getattr(raw, "field", None)` for any other attribute rather than raw dot-attribute access (`raw.field`) to guard against missing attributes on tokens or mismatched node kinds.
   - Never let an unhandled `AttributeError` escape from a query helper.

3. **Strict Isolation of `syntax_kinds`**:
   - Check CST kinds against constants imported from `..syntax_kinds` (e.g. `PACKAGE_DECLARATION_KIND`, `NAMED_PORT_CONNECTION_KIND`).
   - Never inspect kinds using string representations (`str(node.kind) == "..."` is banned).
   - Never import `syntax_kinds` or inspect `node.kind` outside `src/pkg/parser/`. External consumers (handlers, rules, engine) must always invoke a clean query helper predicate (enforced statically by `tests/meta/test_parser_boundary.py`).

4. **Consistent Naming Conventions**:
   - `is_*` / `has_*`: Boolean predicates (`is_empty_port_connection`, `has_default_case_item`).
   - `*_name`: String identifiers (`hierarchical_instance_name`, `instantiation_type_name`).
   - `*_list` / `*_items`: Node lists (`port_connection_list`, `case_statement_items`).
   - `iter_*`: Generators yielding nodes/pairs (`iter_identifier_reads`, `iter_assignment_nodes`).
   - `enclosing_*`: Ancestor-climbing context queries (`enclosing_procedural_block`, `enclosing_case_statement`).

5. **Cycles & Recursion (`src/pkg/parser/traversal/`)**:
   - A recursive query is a generator marked `@iterative` that asks for each inner call with `yield query.descend(...)`, a search down a tree is `preorder`, and a walk up a chain keeps a `VisitedOnce` record. Each ends because its structure ends, so depth never changes an answer. See [ARCHITECTURE.md](ARCHITECTURE.md#9-recursion-cycles-and-termination).
   - A record of visited nodes holds the nodes themselves. A record of bare `id()` values is wrong because PyBind11 reuses the addresses of wrappers that were freed.

### Layering standard

Put logic in the narrowest layer that can own it cleanly:

- parser helper:
  reusable syntax normalization or awkward `pyslang` shape access
- handler:
  traversal-time fact gathering that may be useful to more than one rule
- rule:
  the diagnostic decision itself

Do not put parser-shape knowledge directly into multiple rules if a shared parser
helper can express it once.

For complete system diagrams, AST query interactions, and dedicated expression/assignment
subsystem design, see [ARCHITECTURE.md](ARCHITECTURE.md).

If multiple rules or wrappers need the same raw node family, keep the family
definition in `src/pkg/parser/types.py` and expose any "is this one of those
nodes?" question through a parser helper such as `is_identifier_name_node(raw)`
instead of repeating `isinstance(..., (...))` tuples across non-parser files.

Do not add handler state for a fact that is only needed by one syntax rule if the
same fact can be derived statelessly from `vnode.raw` and `ctx.stack`.

Use a field of a context frame (`ProceduralBlockFrame`, `CaseStatementFrame`, `ModuleFrame`) for cheap traversal-scoped memoization when a syntax fact
is still local to the current block/ancestor chain but would be too expensive to
recompute from scratch at every matching descendant node.

### Analysis standard: AST Dispatch over Regular Expressions

Do not use regular expressions over raw source text as the default mechanism for static analysis, expression evaluation, or shape matching. `pyslang` already parses Verilog and SystemVerilog into structured CST/AST nodes with precise `SyntaxKind` tags, tokens, and spans. String-based regexes break on comments, whitespace variations, line breaks, and nested syntax (such as parenthesized operations or slices within concatenations). Always inspect `vnode.raw` / `vnode.kind` or use query helpers in `src/pkg/parser/_syntax_queries/`. Regular expressions are reserved exclusively for simple lexical token checks (e.g. identifier naming conventions).

### Matching standard

Each rule should have a deliberate match shape:

- `token` when the policy is really about a specific keyword/operator
- `node` when the policy is about a whole construct
- `block` when the diagnostic should attach to a whole procedural/structural region

Choose the smallest anchor that still produces the right diagnostic location and
avoids accidental overlap.

If a rule is intentionally specific, prefer that over a broad umbrella rule.
Only add broad umbrella rules when overlapping diagnostics are an explicit policy
choice.

### Diagnostic standard

Diagnostics should be:

- stable in code
- understandable without reading the implementation
- anchored as close as practical to the construct being banned or diagnosed

If a rule needs a per-instance message, override `report()` or build the
diagnostic in `run()` with `self.report_at(location, message)` rather than weakening the whole rule shape. Do
not write the line and column of a finding by hand: `report_at()` also carries the file and the macro `expansion`.

### Metadata standard

Policy-oriented rules should set:

- `category`
- `default_profiles`

Use the existing vocabulary unless there is a strong reason to extend it.
Current categories in use include:

- `classic_rtl_exclusion`
- `sv_subset`
- `rtl_subset`
- `rtl_correctness`
- `semantic_correctness`
- `module_correctness`
- `module_style`

Profile metadata is descriptive first. Do not add per-rule self-disabling logic;
selection should stay centralized in runner/config code.

A rule that reads the widths of the port connections of every elaborated instance sets, on its class,
`needs_connection_widths = True` (it reads them through the connection records' `width_views`). A rule judged from the
elaborated instances (the assignment, comparison, shift, case and array index rules) sets `needs_assignment_judgments = True`:
its sites are collected from the syntax of each file and judged once the whole set is compiled. Both default to `False`.
The engine builds a record only when an enabled rule declares it, so a run that selects only naming or style rules compiles
nothing with slang. A rule that reads a record
without declaring it stops the analysis with `UndeclaredRecordRead` when it is enabled alone; the slow test
`tests/meta/test_width_need_declarations.py` runs every rule alone on its breadth cases and compares with the run of every
rule, so a new rule that reads widths is found before it is committed.

Rules that can plausibly collide with another rule on the same symbol or
construct should also set:

- `overlaps_with`

Unlike `category`/`default_profiles`, this is conditional -- only set it when a
collision is actually plausible, not on every rule. It is a `tuple[str, ...]` of
other rule codes (declared on `BaseDiagnostic`), purely declarative with no
runtime effect: `symbol_rule_runner`/`module_rule_runner`/`rule_runner` still
just concatenate every rule's diagnostics, so any actual suppression or
co-firing behavior still lives in each rule's own `run()`/`applies()` logic.
Its only job is to be checked by `tests/rules/overlap/test_rule_overlap_metadata.py` against
`tests/rules/overlap/test_rule_overlap_*.py`, so a known overlap can't silently lose its
regression test. See `UnusedVariableRule`/`NoUndrivenOutputPortRule`/
`ReadBeforeWriteRule`/`NoWriteOnlyVariableRule`/`NoWriteOnlyInputPortRule`/
`NoInputPortWriteRule` for the worked example, and the Testing standard section
above for when to add a case.

The internal named-profile mapping lives in `src/pkg/rules/profiles.py`. Use it
from code/tests that need a stable built-in profile name instead of hardcoding
those names in multiple places.

### Testing standard

New tests should try to protect against both false negatives and false positives.

That usually means checking:

- the intended construct does fire
- a nearby-but-different construct does not fire
- related rules still behave correctly when this one is present

If the rule fixes a subtle bug or architectural pitfall, add a regression test for
that exact shape.

### Documentation standard

When adding a rule, update the docs that answer these questions:

- `RULES.md`:
  what does the rule cover?
- `RULE_IMPLEMENTATION.md`:
  did this rule require a non-obvious implementation choice?

If the implementation was shaped by a pitfall, write down *why* it was built that
way, not just what files changed.

## Write Down *Why*, Not Just *What*

When a rule's design was shaped by a non-obvious pitfall, write that reasoning
down in one of the two places contributors will actually look:

- the rule's row in the Rule Shape Map below
- the rule's `Known Limitations` entry in `RULES.md`

The goal is to preserve implementation rationale, not project history.

## What a Rule Can Assume: Stage and Data

A rule runs at one of three stages, set by the runner it is registered with (`rule_runner`, `symbol_rule_runner`, `module_rule_runner`). The stage decides what exists when it runs. The order of the passes is in [ARCHITECTURE.md](ARCHITECTURE.md#passes-order-and-dependencies).

| Data | Node rule | Symbol rule | Module rule |
|---|---|---|---|
| The syntax node and its ancestors | yes | no | no |
| Symbols of the file declared before this node | yes | yes | no |
| Every symbol of the file, with all its uses and use events | no | yes | no |
| Nested scopes of the file (generate blocks, functions, tasks) | those already opened | yes | no |
| Instances of the file | those already walked | yes | yes |
| Symbols of other files | no | no | module-level symbols only |
| Packages from other files | yes (seeded before the walk) | yes | no |
| Ports and directions of the modules the file instantiates, wherever declared | no | yes (symbols marked as instance-driven) | yes |
| Nested scopes of other files | no | no | no |
| Every file's instances | no | no | yes |

Consequences for a new rule:
- A fact about another file's module (its ports, its parameters) reaches a symbol rule only if a pre-scan puts it in a registry that is part of the file's cache key; otherwise the rule belongs at the module stage.
- A module rule cannot look inside generate blocks or functions of any file; it sees module-level symbols.
- A symbol rule that needs both its own nested scopes and another file's signals cannot be written today.
- Per-file results are cached, and module rules are not; a rule at the module stage re-runs on every analysis.

## Mental Model

Most rules in this repo fall into one of two buckets:

1. Simple syntax rules
2. Shared-analysis / semantic rules

Simple syntax rules usually do **not** need handler changes.
They work because `pyslang` already exposes a distinct token or syntax node that
the rule can match directly.

Shared-analysis / semantic rules usually **do** need handler or symbol-model
changes. They work because the walker accumulates facts during traversal, and the
rule runs later over those facts.

## Rule Shape Map

| Rule | Category | Handler Changes? | Semantic / Model Changes? | Shared Analysis Used | Notes |
|---|---|---|---|---|---|
| `NO_CASEX_CASEZ` | Simple syntax | No | No | Raw token matching | Good example of a cheap token-level rule. |
| `NO_DEFPARAM` | Simple syntax | No | No | Raw token matching | Keyword-only legacy rule. |
| `NO_FORCE_RELEASE` | Simple syntax | No | No | Raw token matching | Flags both `force` and `release`. |
| `NO_ASSIGN_DEASSIGN` | Simple syntax | No | No | Raw token matching, gated by `enclosing_continuous_assign(ctx)` | The policy is about procedural `assign` / `deassign`, not ordinary continuous `assign`. |
| `NO_WAND_WOR` | Simple syntax | No | No | Raw token matching | Flags both resolved-net keywords. |
| `NO_TRIREG` | Simple syntax | No | No | Raw token matching | Another legacy keyword rule. |
| `NO_ALWAYS_LATCH` | Simple syntax | No | No | Procedural block node matching | Cheap block-level syntax rule. |
| `NO_LATCH_IN_ALWAYS_COMB` | Syntax with helper logic | No new handler | No new semantic model | Parser-side block / conditional helpers | More logic than a keyword rule, but still syntax-driven. |
| `DEFAULT_CASE` | Simple syntax (flag-based) | No | No | `CaseGenerateHandler`'s `CASE_GENERATE` / `DEFAULT` flags | Good example of a rule built around traversal context rather than post-walk semantic facts. |
| `NO_DEFAULT_CASE_STATEMENT` | Syntax with helper logic | No new handler | No new semantic model | `enclosing_case_statement` ancestor walk, `has_default_case_item` | Uses the nearest enclosing case statement instead of a flag so nested case statements stay independent. |
| `READ_BEFORE_WRITE` | Shared-analysis / semantic | Yes | Yes | Identifier read/write access classification | Relies on traversal-time read / write recording, plus parser helpers for read+write cases like compound assignments. |
| `NO_IMPLICIT_NET` | Shared-analysis / semantic | Yes | Yes | Unresolved identifier classification | Reads `SymbolTable.unresolved_references`, which `SymbolResolver` and `UnresolvedNameRecorder` fill; a name that a handler does not declare lands there as unresolved. |
| `NO_MULTIPLE_DRIVERS` | Shared-analysis / semantic | Yes | Yes | Procedural + continuous-assign driver identity tracking | Needs write events tied to an enclosing driver site. |
| `NO_UNDRIVEN_SIGNAL` | Shared-analysis / semantic | Yes | Yes | Declaration/write/use accumulation | Needs declarations, reads, writes, and port-vs-internal distinctions to be tracked consistently. |
| `NO_UNDRIVEN_OUTPUT_PORT` | Shared-analysis / semantic | Yes | Yes | Declaration/write/use accumulation, plus port direction classification | Uses shared port-direction data rather than re-deriving it in the rule. |
| `NO_WRITE_ONLY_INPUT_PORT` | Shared-analysis / semantic | No (reused) | No (reused) | Declaration/write/use accumulation, plus `Symbol.port_direction` | Good example of a second consumer of an existing shared fact. |
| `CIRCULAR_MODULE_INSTANTIATION` | Shared-analysis / semantic, cross-file | Yes | Yes | `SymbolTable.instantiation_edges` | Needs explicit module-to-module edge tracking, not just flat reference collection. |
| `NO_INCOMPLETE_SENSITIVITY_LIST` | Syntax with helper logic and handler caching | Yes | No | `procedural_block_sensitivity_names`, `iter_identifier_reads`, kept on the block frame | The fact is syntax-local, but caching it once per procedural block avoids repeated subtree walks. |
| `NO_MIXED_ASSIGNMENT_STYLE` | Syntax with helper logic and handler caching | Yes | No | `mixed_assignment_trigger_node`, kept on the block frame | Same caching shape as `NO_INCOMPLETE_SENSITIVITY_LIST`: syntax-local fact, computed once per block. |
| `NO_GATE_PRIMITIVE` | Simple syntax (token-based, context-gated) | No | No | Token matching plus `enclosing_primitive_instantiation(ctx)` | Keyword tokens such as `or` need positive gating so non-primitive contexts are not misclassified. |
| `NO_DELAY_CONTROL` | Simple syntax | No | No | Raw node-kind matching | Covers classic `#delay` forms without broadening into unrelated timing-control constructs. |
| `NO_PRIMITIVE_DECLARATION` / `UNDEFINED_MODULE` | Shared-analysis / semantic | Yes | Yes | `SymbolTable.primitives` | UDP declarations and UDP instances need shared tracking so they are not misread as undefined modules. |
| `NO_DISPLAY_SYSTEM_TASK` / `NO_SIMULATION_CONTROL_TASK` | Simple syntax (text-based) | No | No | System-task name text matching | These match by system-task name text because the AST kind is too generic on its own. |
| `NO_BIND_DIRECTIVE` / `IdentifierNameHandler` | Shared-analysis / semantic | No new handler | No new model, targeted predicate | `is_bind_directive_target` | Structural names inside syntax that looks like an identifier reference may need to be excluded before implicit-net creation. |
| Structural-name exclusions in `IdentifierNameHandler` | Shared-analysis / semantic | No new handler | No new model, targeted predicates | `is_bind_directive_target`, `is_subroutine_prototype_name`, `is_defparam_target`, `is_disable_statement_target`, `is_named_type_reference`, `is_invocation_callee`, `is_cover_cross_item`, `is_extends_clause_base_name` | Keep this pattern centralized so parser-shape exceptions do not sprawl across many rules. |
| `NO_DISABLE_STATEMENT` / `NO_EVENT_TRIGGER` | Simple syntax (token-based, context-gated) | No | No | Ancestor-based gating in parser helpers | Good examples of a token rule that still needs context to distinguish nearby grammar forms. |
| `NO_UNSIZED_LITERAL` | Simple syntax | No | No | `.parent`/`.right` check against `SIMPLE_ASSIGNMENT_KINDS`, plus a `ForLoopStatement` parent exclusion | No ancestor-stack walk needed at all -- a direct one-level-up `.parent` check on `vnode.raw` is enough, since pyslang parents an assignment's RHS literal directly. |
| `NO_IF_WITHOUT_BEGIN_END` / `NO_ELSE_WITHOUT_BEGIN_END` | Syntax with helper logic | No | No | `is_unwrapped_if_body`/`is_unwrapped_else_body` in `src/pkg/parser/syntax.py` | One user-facing policy ("wrap every if/else branch") is split into two codes, following the repo's precedent of precise, separate codes (e.g. `DEFAULT_CASE`/`NO_DEFAULT_CASE_STATEMENT`) over one code shared across two `Rule` classes. |
| `MISSING_TIMESCALE_DIRECTIVE` | Syntax with helper logic (file-scoped, text-scan) | No | No | `is_first_module_declaration_in_file`/`has_timescale_directive_before` in `src/pkg/parser/syntax.py`, same text-scan precedent as `has_full_parallel_case_pragma` | The only rule anchored on absence rather than presence. `SyntaxTree.root` is the bare `ModuleDeclarationSyntax` itself (no wrapper) for a single-top-level-construct file, and only becomes `CompilationUnitSyntax` with a `.members` list once there are two or more; handling only one shape would silently miss every single-module file. |
| `NO_MIXED_RESET_STYLE` | Shared-analysis / semantic | Yes | Yes | `SymbolTable.reset_style_events`, `classify_reset` in `src/pkg/classifiers/reset.py` | `ProceduralBlockHandler` needs `enclosing_module_scope`, a shared function on `src/pkg/semantic/scope.py` (the same "second consumer of an existing shared fact" shape documented for `NO_WRITE_ONLY_INPUT_PORT`). `is_posedge_event`/`is_negedge_event` strip token text before comparing, because the second signal in an `or`-joined sensitivity list carries leading trivia and would otherwise be misclassified, which this rule's exact per-signal edge count depends on. |
| `COMBINATIONAL_LOOP` | Shared-analysis / semantic | Yes | Yes | `DriverResolver.combinational_events` (the reads and writes of drivers whose `DriverKind.is_combinational_logic` is true), DFS cycle detection mirroring `CIRCULAR_MODULE_INSTANTIATION` one level down (signals instead of modules) | `IdentifierNameHandler` computes `driver_id` for every access, reads included, not only writes. `NO_MULTIPLE_DRIVERS`, the only other `driver_id` consumer, filters to write events before reading it, and a dedicated regression test (`tests/rules/combinational_logic/test_no_multiple_drivers.py`) covers this because `IdentifierNameHandler` is the most heavily depended-on handler in the codebase. |
| `INSTANCE_OUTPUT_DRIVER_CONFLICT` | Symbol rule over write events | No new handler | Instance-owned write events on `Symbol.use_events` (driver id `instance:...`) | `apply_instance_port_effects` in `src/pkg/resolvers/instance_effects.py` adds the event after the file is walked; the rule compares it with the signal other write events | A port-connection expression is never walked by the identifier handler, so the connection leaves no write on the signal by itself; the instance effect adds one, found from the scope the instance sits in. Branch exclusivity and generate-loop slices decide whether two writes can be live together. |
| `MULTIPLE_INSTANCE_DRIVER_CONFLICT` | Symbol rule over write events | No new handler | Instance-owned write events, as for `INSTANCE_OUTPUT_DRIVER_CONFLICT` | Reads the same events from `src/pkg/resolvers/instance_effects.py` | Two instances driving one net each leave an event on that signal; the rule reports each additional driving instance against the earliest. One instance binding two of its own output ports to the same net is deliberately not flagged: that is a different bug shape than two instances colliding. |
| `MISSING_GENERATE_BLOCK_LABEL` | Simple syntax | No | No | `is_unlabeled_generate_block` in `src/pkg/parser/syntax.py`, matching `SyntaxKind.GenerateBlock` plus `beginName is None` | No context-gating is needed: `GenerateBlockSyntax` is a distinct node kind pyslang uses only for a generate branch's `begin...end` body, so a direct kind check is unambiguous with no ancestor-stack walk (same shape as `NO_UNSIZED_LITERAL`'s one-level-up check). `default_profiles` excludes `rtl_strict`/`sv_rtl_subset`, since `NO_IF_GENERATE`/`NO_GENERATE_FOR`/`NO_CASE_GENERATE` already ban generate constructs entirely there; only `legacy_verilog` permits generate blocks, so only there is a labeling-style rule meaningful. The `beginName` field holds the `NamedBlockClauseSyntax`; `label` is always `None` at the syntax layer and is not the field to check. |
| `ONE_MODULE_PER_FILE` | Simple syntax (file-scoped) | No | No | `is_extra_module_declaration_in_file` in `src/pkg/parser/_syntax_queries/module_file.py`, reusing `is_module_declaration_node` and the same `CompilationUnitSyntax`-or-bare-root shape `is_first_module_declaration_in_file`/`MISSING_TIMESCALE_DIRECTIVE` already established | Built as the mirror image of `is_first_module_declaration_in_file`: walks `root.members` once, skips the first `ModuleDeclaration`-kind member, then flags every later one by identity (`member is raw`). A bare (unwrapped) `SyntaxTree.root` means the file has exactly one top-level construct, so it can never contain a second module and short-circuits to `False` (the same pyslang quirk documented on the `MISSING_TIMESCALE_DIRECTIVE` row). Counts `ModuleDeclaration`-kind members only, so a `package`/`interface`/etc. sharing a file with exactly one module does not trigger a false positive. |
| `EXPLICIT_XZ_LITERAL` | Simple syntax | No | No | Kind check on `UnbasedUnsizedLiteralExpression`/`IntegerVectorExpression`, reading `.literal`/`.value` directly | Reads the same two `SyntaxKind`s as `LITERAL_WIDTH_OVERFLOW`; the two rules never double-fire since `sized_literal_overflow` already excludes any value containing `x`/`z`/`?`. The attribute name differs by kind: `.literal` on the unbased-unsized form, `.value` on the sized form. |
| `XZ_EQUALITY_COMPARISON` | Simple syntax | No | No | Kind check on `EqualityExpression`/`InequalityExpression`, reusing `is_explicit_xz_literal` | Lives in the `operators_and_expressions` folder. `===`/`!==`/`==?`/`!=?` are separate `SyntaxKind`s (`CaseEqualityExpression`/`CaseInequalityExpression`/`WildcardEqualityExpression`/`WildcardInequalityExpression`) from plain `==`/`!=`, so no operator-token text matching is needed, just the node kind. |
| `CASEX_CASEZ_WILDCARD_CASE_ITEM` | Syntax with helper logic | No | No | `case_statement_items`/`case_item_expressions` (existing), `CaseStatementSyntax.caseKeyword` | Anchors at the `CaseStatement` node itself, the same shape as `NO_DUPLICATE_CASE_ITEM` in the same folder, rather than at individual case-item nodes. `x` is a wildcard character in `casex` but not in `casez` (only `z`/`?` are), so an all-`x` `casez` item (which does not match everything) is deliberately not classified like an all-`x` `casex` item (which does). `default_profiles` is `("legacy_verilog",)` only, since `NO_CASEX_CASEZ` already excludes both keywords under `rtl_strict`/`sv_rtl_subset` (the same reasoning as `MISSING_GENERATE_BLOCK_LABEL`). |
| `ASYNC_RESET_XZ_VALUE` | Syntax with helper logic | No new handler | No new semantic model | `is_within_async_reset_conditional` (`classifiers/reset_uses.py`), `enclosing_procedural_block`, `is_conditional_statement`, `is_explicit_xz_literal` | Async-reset only: a sync-reset block's reset signal never appears in the sensitivity list, so it has no structural marker distinguishing it from any other identifier, and guessing would risk false positives and negatives on ordinary data-path `if`s. It does not disambiguate the reset-asserted branch from the other one (avoiding assumptions about `if(rst)` vs `if(!rst_n)` vs `if(rst_n==0)` polarity); one visible consequence is that an `else if` chain's inner conditional is still "inside" the outer reset-testing conditional, so a data-path branch reached via `else if` after `if (rst) ...` can still fire -- only a fully separate sibling `if` is guaranteed excluded. Declares `overlaps_with = ("EXPLICIT_XZ_LITERAL",)` since it always co-fires with that rule (the literal is flagged everywhere already), and a regression test pins this per the Testing standard above. |
| `UNDRIVEN_TRISTATE_SIGNAL` | Shared-analysis / semantic | Yes | Yes | `is_tristate_continuous_assign` (new, `syntax.py`), `DriverKind.TRISTATE_CONTINUOUS` (recorded when the walk first gives the assign a driver id, read through `DriverResolver.kind_of`), `signal_names_connected_to_instances` (new, `connection_analysis.py`) | `IdentifierNameHandler` already computes `driver_id` for every write to a continuous-assign target, so the kind of the assign is recorded where that id is registered (`register_driver_block`). Because this is the most heavily depended-on handler in the codebase the full suite should be run after changing it (same caution as `COMBINATIONAL_LOOP`). "Purely internal" cannot be derived from `Symbol` state: a signal wired to an instance's port connection carries no `UseEvent` from that connection (`IdentifierNameHandler` never walks `.connections`, as documented on `INSTANCE_OUTPUT_DRIVER_CONFLICT`), so `signal_names_connected_to_instances` reads `symbol_table.instantiations`' `expr_name` fields directly, the same fields `multiple_instance_driver_conflicts` reads for its by-signal-name grouping. Requires exactly one driver (`NO_MULTIPLE_DRIVERS` owns the 2+-driver case regardless of tri-state intent) and a fully-`z` ternary branch (reusing `_is_all_wildcard_text` from `CASEX_CASEZ_WILDCARD_CASE_ITEM`, restricted to `"z"`; an `x`-else branch is `EXPLICIT_XZ_LITERAL`'s concern). No `overlaps_with` is declared: the rule is mutually exclusive by construction with `NO_UNDRIVEN_SIGNAL` (requires `is_written`) and `NO_MULTIPLE_DRIVERS` (requires exactly one driver), so ordinary "does not fire on a nearby case" unit tests in the rule's own file cover it. |
| `MODULE_FILENAME_MISMATCH` | Simple syntax (file-scoped), reads existing semantic state | No new handler | No new model | `is_module_filename_mismatch` in `src/pkg/parser/_syntax_queries/module_file.py` (composed from `module_declaration_names_in_file` and `module_declaration_file_stem`), fed by `enclosing_module_scope(ctx.scope()).file` in `src/pkg/semantic/scope.py` | Anchored on `is_first_module_declaration_in_file` (fires at most once per file, the same shape as `MISSING_TIMESCALE_DIRECTIVE`) and gathers every module name in the file via a second pass over `root.members` before deciding, since a multi-module file needs only one module to match the filename; this cannot be a single-node check like `ONE_MODULE_PER_FILE`. The file path comes from `enclosing_module_scope(ctx.scope()).file`, not from `tree.sourceManager.getFileName(...)`: pyslang reports the fixed placeholder `"source"` for every `SyntaxTree.fromText(...)` tree regardless of the logical filename the multi-file inline harness assigns via `symbol_table.set_current_file(file_name)`. `ModuleDeclarationHandler.update_context` calls `symbol_table.new_scope(...)`, which stamps `scope.file = symbol_table.current_file`, and the walker pushes that module scope onto `ctx` before `on_node`/`rule_runner.check` fires for the module-declaration vnode (`Walker._walk`: `update_context`, then `on_node`). So `ctx.scope()` inside `applies()` is the module's own scope and returns the correct file in both production and the test harness, with no handler changes. Inline-harness fixtures whose module name does not match their filename (e.g. `module top;` inside `"case_generate.sv"` in `tests/rules/overlap/test_rule_overlap_case_and_generate.py`) also report this code and list it in their `expect_codes`. |

## Where To Change Things

When adding a rule, the common touchpoints are:

- `src/pkg/rules/...`
  Add the rule itself.
- `src/pkg/rules/register_rules.py`
  Add the rule class to the matching table (`SYNTAX_RULE_CLASSES`, `SYMBOL_RULE_CLASSES`, or `MODULE_RULE_CLASSES`) so it actually runs.
- `RULES.md`
  Add the catalog entry in the same change.
- `tests/...`
  Add focused unit tests and at least one lint-path test when appropriate.

Then, depending on the rule type:

### If it is a simple syntax rule

Usually you only need:

- a parser helper in `src/pkg/parser/syntax.py` or a token-kind set in `src/pkg/parser/syntax_kinds.py`
- the rule file
- registration
- tests

You usually do **not** need to touch handlers.

### If it is a shared-analysis / semantic rule

You may also need:

- a handler update under `src/pkg/handlers/`
- a symbol / scope / symbol-table update under `src/pkg/semantic/`
- a parser helper if access classification or parser-shape normalization is shared

The key question is:

"Does this rule only need to recognize syntax, or does it need facts accumulated during traversal?"

If it needs accumulated facts, it probably belongs in the shared-analysis bucket.

## Handler vs Parser Helper vs Rule

Use this split:

- Parser helper:
  Normalize awkward `pyslang` shape or expose reusable syntax facts.
- Handler:
  Observe traversal events and record shared semantic facts.
- Rule:
  Decide whether to emit a diagnostic from already-available syntax or semantic facts.

If rule logic starts duplicating parser-shape digging, move that shape knowledge into a parser helper.
If multiple rules need the same traversal-time fact, move that fact gathering into a handler or semantic model.
If generic vnode behavior needs parser-specific child, snippet, or location access,
prefer a small parser helper over embedding those raw field paths directly in
`vnodes/`.

## Good Contributor Heuristic

Before editing a handler, ask:

"Could this rule be implemented cleanly by matching an existing token or syntax node?"

If yes, prefer the simpler syntax-rule route.

Before adding rule-specific state to a handler, ask:

"Is this really a shared fact that more than one rule may want?"

If yes, it is probably a semantic-model or shared-analysis addition, not just a one-off rule hack.

If the fact is still syntax-local but expensive to recompute repeatedly inside one
block, prefer parser helpers plus a context frame field over pushing it into the semantic
model.

## Policy Category vs Implementation Shape

Implementation shape and policy category are different axes.

- Implementation shape answers "how does this rule work technically?"
- Policy category answers "what kind of restriction is this rule expressing?"

Example:

- `NO_PACKAGE_DECLARATION` is a simple syntax rule and an `sv_subset` policy rule.
- `NO_DEFPARAM` is a simple syntax rule and a `classic_rtl_exclusion` policy rule.

That distinction matters because rule selection should key off policy metadata
without forcing a file or folder reorganization first.

Two more optional attributes say what a finding asserts and how the problem arises:

- `claim`, a member of `Claim` (`claim = Claim.RISK`; import it from `vocabulary/findings/claim.py`): `DEFECT` (the language rules the code out or it cannot work), `RISK` (legal code that can go wrong
  and that the code does not show to be safe), `CONVENTION` (a project choice that claims no behavior) or
  `ANALYSIS_LIMIT` (the finding reports that the tool could not decide and asserts nothing about the code).
- `mechanism`: how the problem arises. Only `omission` (a piece the construct normally has is absent, such as
  an empty branch, a missing `default` arm or an omitted port) is defined; another value is added when a rule needs one.

A rule whose findings are partly rejected by the language and partly accepted is split into two rules along the one property that separates them: a `defect` rule for the code the language rejects, and a `risk` or `convention` rule for the code it accepts. Both rules call one query or fact for the property (for example whether a signal is a net or a variable, `Symbol.storage_kind`), a case the code does not settle goes to the weaker claim, and each rule's breadth file has a `reports` case and a `clean` case that differ only in that property, tied with `// pair:`. `tests/meta/test_rule_claims.py` checks the values and requires a `claim` on every new rule. Rules that were
registered before the attribute existed and have no claim yet are listed in `tests/meta/unclaimed_rules.txt`;
delete a rule's line when you give it a claim.

## Assignment, Driver, and Branch Coverage Matrices

For a rule that consumes value transfers, audit every applicable syntax form.
Use the shared assignment target/RHS resolver and expression queries; do not
reimplement source-text parsing inside the rule.

| Vehicle | Width/sign/truncation | Literal policy | Self-assignment |
|---|---|---|---|
| Continuous `assign` | Check | Check | Check simple identifiers |
| Blocking `=` | Check | Check | Check simple identifiers |
| Nonblocking `<=` | Check | Check | Check simple identifiers |
| Variable/net initializer | Check | Check | Excluded: initialization differs from redundant assignment |
| Port default | Check | Check | Excluded |
| Compound assignment | Excluded from plain transfer rules; needs operation semantics | Literal overflow still applies; unsized policy excluded | Excluded |

Parameter initializers are excluded from ordinary assignment width and unsized
assignment-literal policy. Literal overflow is lexical and applies wherever
an unsigned sized literal occurs. Test sliced/indexed and concatenated targets,
known and unknown operands, both HDL dialects, and explicit cast boundaries.

| Driver source | Audit requirement |
|---|---|
| Continuous / procedural / initializer | Preserve driver identity and read/write distinctions |
| Instance output / subroutine output, inout, ref | Preserve direction and actual-target selectors |
| Generate alternatives | Preserve branch exclusivity across serialization |

| Branch shape | Audit requirement |
|---|---|
| If/else and case | Check asymmetric assignments to multiple variables |
| Nested conditional ladders | Check omitted intermediate branches and empty statements |
| Pre-assignment and loops | Preserve statement order within a block; avoid imposing order across concurrent blocks |

FSM rules should consume `state_machine_model` instead of independently
guessing a state/next-state relationship. `ModuleDeclarationHandler` attaches a
per-module `module_cache` on the context (`node_cache`; read and written only through `node_cache_get`/`node_cache_put`; see `CONTRIBUTING.md`, "Memoizing Results Per Syntax Node"), and `CaseStatementHandler`
computes `FsmModel` once per `CaseStatementNode` (attaching it to
`ctx.case_frame.fsm_model` and `module_scope.fsm_models`) so all FSM rules share a
single evaluation without re-walking `module.members`. Its transitions are
structural: unknown destinations and conditional guards require further
analysis before issuing reachability or trap-state diagnostics.
