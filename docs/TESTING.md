# Testing Guide

```bash
python -m pytest
```

This is an overview of what kind of tests exist and where new ones belong. For
what a specific rule's tests should cover, see the Rule Checklist in
`CONTRIBUTING.md`. For which tests exercise a given `tests/data/` fixture, see
`FIXTURE_USAGE.md`.

## Test taxonomy

**Rule-level tests** (`tests/rules/`) are the bulk of the suite:
- `tests/rules/<category>/test_*.py`: modular per-rule test files across 18 categories.
- `tests/rules/overlap/`: rule collision, precedence boundaries, and suppression interaction tests (`test_rule_overlap_case_and_generate.py`, `test_rule_overlap_simulation_constructs.py`, `test_rule_overlap_symbols_and_ports.py`, `test_rule_overlap_metadata.py`).
- `tests/rules/`: rule runners (`test_rule_runner.py`, `test_symbol_rule_runner.py`, `test_profiles.py`).

**Handler tests** (`tests/handlers/`):
Organized by subsystem domain, with nested `unit/`, `integration/`, and `regressions/` subdirectories:
- `identifier/`: token dispatch (`unit/`), symbol table interactions (`integration/`), and scoping edge cases (`regressions/`).
- `hierarchy/`: instantiation handler (`unit/`) and ANSI port inheritance across commas (`regressions/`).
- `procedural/`: case generate and for loop handlers (`unit/`) and task body execution ordering (`regressions/`).
- `declarations/`: function, package import, and primitive handlers (`unit/`).
- `core/`: base handler abstractions (`unit/`).

**Infrastructure unit tests**:
- `tests/walk/`: the `Walker`/`Context` mechanics, plus `print_tree_test.py`'s AST snapshot tests (see Golden files below).
- `tests/vnodes/`: `vnode_factory` registration and vnode-specific logic.
- `tests/semantic/`: the `SymbolTable` in isolation.
- `tests/resolvers/`: the resolvers (`src/pkg/resolvers/`) and the views built on them: the driver, module, hierarchical-path, expression-type and width-source resolvers, and the connection records.
- `tests/constructs/`: the views of language constructs (`src/pkg/constructs/`): each view's facts equal the query functions they read, over a design that reaches each value of every fact.
- `tests/classifiers/`: the classifiers (`src/pkg/classifiers/`): one file per classifier for the shapes it sorts, and one for its boundary shapes (`test_reset_classifier.py`, `test_reset_classifier_shapes.py`, and the same pair for the clock, the assignment style and the block kind).
- `tests/parser/`: parser-package modules and pure syntax queries.
- `tests/analysis/`: semantic, expression-width, and control-flow analysis modules (`src/pkg/analysis/`).
- `tests/elaboration/`: slang elaboration modules (`elaboration/elaborated_widths.py`, `width_walker.py`, `limits/analysis_limits.py`, `combos/parameter_invariance.py`), which compile small files in a temporary folder.
- `tests/unit/`: `test_sv_adapter.py` for SystemVerilog AST adapter extraction, and `test_traversal_guard.py` for active-path cycle immunity, recursion bounding, and PyBind11 address recycling, and `test_node_cache.py` for identity-checked per-node memoization.

**Integration tests** (`tests/integration/`):
- `test_multi_file_lint.py`: multi-file / cross-file linting.
- `test_representative_rtl_examples.py` & `test_representative_rtl_defective_variants.py`: realistic clean RTL designs and defective variants.
- `test_rule_case_harness.py`: integration tests for the shared harness.

**CLI & execution mode tests** (`tests/cli/`):
- `run_lint/test_run_lint.py` and the other files in `run_lint/`: end-to-end `run()`/`main()` entry point, diagnostics content, exit codes, stdout/stderr formatting.
- `test_cli_features.py`: CLI flags, file discovery, excludes, summary tables.
- `test_cli_execution_modes.py`: sequential vs. multiprocessing equivalence.
- `test_report_registry.py`: the report registry and the notes channel: what a report hands to the analysis, which `stderr` lines a normal run and a report run write, and when.

**Storage & caching tests** (`tests/storage/`):
- `test_analysis_store.py`: SQLite cache persistence, hash keys, warm/cold cache reads.
- `test_store_structure.py`: the cache, the run history and the connection stay separate modules, and each works without the other.
- `test_scope_execution_modes.py`: transitive header invalidation, include directory shadowing.
- `test_schema_migration.py`: an older store gains the current layout: the stored whole-set width record and the width columns of the stored connections are dropped and the other rows are kept.
- `test_file_width_record_cache.py`: the width findings follow a width a package function gives, a second run reuses every file, an edit inside a package function runs the files again, and a result is not shared with a run that turns elaborated widths off.
- `test_package_scan_cache.py`: the package pre-scan keeps what each file exports in the store: an unchanged file is not parsed again and gives the same registry, an edit of the file or of an included header is read again, a different define or include directory is a different entry, a file that names no package or does not parse is kept as an empty result, a run without the cache parses again, the pre-scan rows are not counted as analysed files, and a whole analysis gives the same findings with and without the stored scan.

**Meta & fixture-integrity tests** (`tests/meta/`):
- `test_fixture_validity.py`: every file in `tests/data/` must parse with pyslang without error-level diagnostics. A fixture that intentionally exercises parser recovery belongs in that file's `INTENTIONAL_PARSE_ERROR_FIXTURES` allowlist with an explanatory comment.
- `test_fixture_usage_doc.py`: keeps `FIXTURE_USAGE.md` in sync with actual fixture references.
- `test_rule_registration.py` & `test_registration_files.py`: rule and handler manifest registration consistency.
- `test_registration_tables.py`: every concrete rule, handler and vnode class is listed in its table (`SYNTAX_RULE_CLASSES`, `SYMBOL_RULE_CLASSES`, `MODULE_RULE_CLASSES`, `HANDLER_MAPPINGS`, `VNODE_MAPPINGS`), and no class registers itself with a decorator.
- `test_mock_traversal_safety.py`: verifies exported query functions and context stack terminate on synthetic cyclic mocks.
- `test_import_cycles.py`: finds groups of modules of `src/pkg` that import each other (a graph of the imports, strongly connected components); a cycle through runtime imports fails, and a cycle only through `TYPE_CHECKING` imports must be listed in the test, which only shrinks.
- `test_recursion_and_depth_hygiene.py`: static AST analysis verifying that every recursive function across `src/pkg/` is guarded (a guard decorator matched by exact name, `@iterative`, `@guarded_traversal` or `@guarded_generator`, or a `depth` parameter that the function compares and that every recursive call advances; a recursive query asks for its inner calls with `query.descend(...)`, which counts as a call of itself; recursion is found through direct calls, `self`, `cls`, class-name and `type(self)` references, local aliases, and cycles of several functions in one module).
- `test_indirect_recursion.py`: builds one call graph over all modules of `src/pkg` and applies the same guard rule to every cycle a one-module scan misses (a cycle across modules, or one through a method found by a name only one class defines, a function used as a value, a module-level or class-level table of functions, or a constructor call); a cycle through a function used as a value needs a guard decorator.
- `test_loop_reasons.py`: lists every `while` loop and every `for ... in range(...)` loop of `src/pkg` with the reason it ends (a chain or stream with an end, a visited set, a worklist, rounds bounded by a quantity of the input, a scalar loop); a loop that is not listed fails, whatever its test says.
- `test_recursion_source_boundary.py`: lists every file that walks slang's elaborated instance hierarchy; fails when a new one appears without being listed, so each new recursion source gets a stated bound and a test that reaches it; also checks that the connection walk stops at slang's instance depth limit.
- `test_cli_doc_flags.py`: `docs/CLI.md` names exactly the options of the parsers and a section for every registered report.
- `test_width_need_declarations.py`: the rules that read the elaborated instances declare it (`needs_assignment_judgments` for the rules judged from the width sites (the list is pinned), `needs_connection_widths` for the 2 that read the widths of the connections; the lists are pinned), `connection_records_needed` says whether a selection needs the connection record (every rule: yes; a naming rule: no; an assignment rule: no; the `legacy_verilog` profile: no; the elaboration limit and the connection report: yes), and a rule that reads the judgments without declaring it is found when it runs alone. A slow test (`-m slow`) runs every rule alone on all its breadth cases and compares its findings with the run of every rule.
- `test_ancestor_walk_boundary.py`: lists, per file with its count, every walk up from a node (a call of `iter_ancestors` or `Context.enclosing`, a loop that climbs a parent) and gives each file a status (`owner`, `memoized`, `to fix`, `unclassified`). A new walk, or a changed count, fails until the list is edited on purpose. A question asked once per use belongs to `Context.nearest`, `collect` or `collect_above`, which keep their answer per context, because a use that walks up from itself costs its depth and an else-if chain makes that quadratic.
- `test_parser_boundary.py`: static AST analysis verifying that `pyslang` is imported only inside `src/pkg/parser/`, that no code outside the parser reads `<vnode>.raw.<field>` other than `.kind`, and that `run_lint.py` imports parsing entry points only from `pkg.parser.parse`.
- `test_decorator_allowlist.py`: lists the decorators `src/pkg` and `tests` may use, so a new one is added on purpose, fails on a listed decorator that nothing uses, and pins the files and counts where `@iterative` is applied.
- `test_cache_and_scratch_hygiene.py`: static AST analysis verifying that `id()` is not used outside the allowlisted traversal and registry files (memoization uses `node_cache`), and that tests create scratch directories only through `make_scratch`.
- `test_timing_assertion_hygiene.py`: verifies that no test reads the wall clock directly; time budgets go through `terminates_within` (see below).

**Pipeline pass-count and shape tests** (`tests/pipeline/`, with growth shape tests grouped under `tests/pipeline/shapes/`):
- `test_pass_counts.py`: how many times each pass of the analysis runs on a small multi-file design (file parses, the whole-set width record, parameter analyses, body keys), pinned in a table. The counts are call counts of one cold analysis, so they do not depend on the speed of the machine: a pass or a walk that starts to repeat work changes a number and fails the test, and removing a repeat on purpose changes the table in the same commit. `test_width_gating.py` checks that a run compiles the file set only for a selection that has a rule reading it (call counts of the whole-set compilation for a naming rule, the index rule, an assignment rule, a width rule of the connections, every rule, a profile and the connection report), that a width rule alone gives the findings it gives with every rule on, that a result stored without the sites is not read by a run that needs them, and that an edit of a package file leaves the results of the other files valid. `shapes/test_chain_shapes.py` checks that the ancestor queries, the position of a link in its else-if chain, the generate constructs above a write and the nesting depth of a block each grow by one fixed step per link of a chain of 8, 16 and 32 links, for a chain of single statements and for a chain of `begin ... end` blocks. Three further tests check that the work does not grow with the wrong quantity: a module shared by several top modules is walked once for its connections, parsing does not grow with the number of instances in a module, and a binary tree of one parameterised module costs one body per level instead of one per leaf. `tests/support/pass_counting.py` counts the calls of named functions with the profiler.
- Shape tests count calls (`count_calls` in `tests/support/pass_counting.py`). A scan inside one function (a generator expression over a list) is one call whatever its length, so `count_items_scanned` counts the items that an iterable-making name of one module (`enumerate` by default) hands out; the name is replaced in that module only and put back when the run ends.

**Stress & loop immunity tests** (`tests/stress/`):
- `test_ast_cyclical_stress.py`: runs cyclical graph stress tests across all exported syntax query functions, rule-level statement latch analyzers, combinational loop DFS, and circular module instantiation DFS (single-node self-loops, multi-node cyclic rings, cyclic expressions, 500-node graph chains, and cyclic generators) to verify complete loop immunity and termination within the `terminates_within` budget without `RecursionError` or hangs.
- `test_nesting_depth_findings.py`: the same legal design nested 10, 63 and 70 levels deep (generate blocks) and 10, 63 and 300 levels deep (procedural blocks) must give the same findings; the deep cases are strict expected failures that record the known silent depth bound in the scope walks.
- `test_expression_nesting_depth_findings.py`: a self comparison wrapped in 10, 64 and 65 parentheses must be found at every depth, and a nested function call must bind each argument to its formal at 10, 41 and 70 levels; the cases above the bounds are strict expected failures.
- `test_endless_inputs.py`: input that never ends gives a run that ends with a visible result: packages that import each other, a macro that expands to itself, two macros defined by each other, a file that includes itself, two files that include each other, parameters that refer to each other, a generate loop that never ends, a struct that contains itself, instance rings and trees that never end (through the in-memory harness, the file entry point with one and two workers, and a run twice with the same store).
- `test_endless_parameter_trees.py`: a tree whose instances all differ in a parameter that decides which expressions exist (it is read in a generate condition) ends at the per-module parameter limit of the production build (the full limit; the same mechanism with a small cap is tested in `tests/elaboration/test_elaborated_widths.py`, which finishes in a second).
- `test_ast_malformed_stress.py`: malformed AST stress tests covering pathological parser error recovery trees, deep nesting beyond traversal limits, broken node attributes, cyclic scope hierarchies, cyclic context chains, and walker resilience.
- `test_harness_nesting_stress.py`: end-to-end extreme nesting and stress tests through the full `LintPipeline` under `terminates_within` covering 60 levels of nested conditionals, 50 levels of nested case statements, 100-level parenthesized expressions, 80-level concatenations, 50-level generate blocks, and 50-module instantiation hierarchy chains.

## File organization

Place every new test file in the folder or subfolder that matches the code it covers, and create the folder (with an `__init__.py`) when none fits; test folders mirror the source folders (`tests/rules/<category>/<theme>/`).

A test file stays under 700 lines (`tests/meta/test_file_size_limits.py` fails above that) and covers one concern: one rule, one subsystem, or one group of closely related rules. Do not collect many rules' tests into one module that "everything reports to".

- A file that grows past the limit is split by concern and the pieces are grouped in a folder named for the group, for example `tests/cli/run_lint/` (instance, signal, statement and net rules), `tests/semantic/symbols/`, `tests/rules/width_and_signedness/assignment/`, `tests/rules/connectivity_and_hierarchy/undriven/`.
- Node-rule tests live next to the rule's category: `tests/rules/<category>/test_<category>_node_rules.py`, one class per rule; a category with many rules is split by theme (`tests/rules/simulation_vs_synthesis/test_simulation_procedural_constructs.py`).
- Helpers or fixtures used by more than one test file go in `tests/support/`; a helper used by one file stays in that file.
- A test file that reads `tests/data/` builds the path from `Path(__file__)`, so moving it deeper needs one more `.parent` (or a higher `.parents[n]`).
- After moving or splitting test files, regenerate `docs/FIXTURE_USAGE.md` (`UPDATE_EXPECTED=1 pytest tests/meta/test_fixture_usage_doc.py`) and update the test paths in the rule's row in `docs/RULES.md`.

## Breadth catalog

Each rule has one breadth file, `tests/breadth/<folder>/<RULE_CODE>.sv`, kept apart from the unit tests. It lists, as small SystemVerilog snippets, what the rule must report, what it must not report, and the boundary between them, so a change that makes the rule too narrow or too broad fails a named breadth case. A breadth case starts with a marker line:

- `// breadth: reports | <what the rule must catch>`: a miss means the rule is too narrow.
- `// breadth: clean | <what the rule must not report>`: a finding means the rule is too broad.
- `// breadth: gap | <a known miss>`: a strict expected failure. It is a breadth case the rule should catch but does not yet; promote it to `reports` when the rule catches it. A `gap` expects at least one finding.
- `// breadth: overreport | <a known over-report>`: a strict expected failure. It is a breadth case the rule should not report but still does (too broad, a fault in the rule); promote it to `clean` when the rule stops reporting it.
- `// pair: <name>` on one `reports` and one `clean` breadth case ties a boundary: the two differ in the one detail that decides the outcome. `// pair: <name> | <category>` also names the cause the pair isolates, one of `stated/silent` (the code states a property or says nothing about it), `header/body` (an assignment is loop control or writes data), `wrapped/bare` (a branch has `begin ... end` or not), `assign/compare` (a token is an assignment or a comparison) `written/expanded` (a construct is written in the file or comes from a macro) and `implied/silent` (the code does not say a property but what it writes, such as a sensitivity list, fixes it, or it writes nothing that does). Both cases of a pair carry the same category; a pair with no tag is allowed, and a tag outside this list fails `tests/meta/test_breadth_pair_categories.py`. That test also requires each rule that reads a classifier (`NO_MIXED_RESET_STYLE`, `CLOCK_SIGNAL_NAMING`, `NO_MIXED_ASSIGNMENT_STYLE`, `COMBINATIONAL_LOOP`) to have a pair in the category that pins what the classifier states.
- `// expect: N` gives the number of findings of the rule (default 1 for `reports` and `gap`, 0 for `clean` and `overreport`).

`tests/breadth/test_rule_breadth.py` runs them; `tests/meta/test_breadth_coverage.py` requires every rule to have a file with at least one `reports` and one `clean` breadth case, in its category folder. `tests/breadth/RULE_BREADTH_STATUS.txt` lists every rule with `yes` or `no` for whether it has a breadth file, and the meta test checks each line against the files; a `no` only becomes `yes`, so a new rule is listed as `yes` together with its breadth cases. The table below gives the case counts of the rules that have a file. When a fix or a verdict shows a case the catalog lacks (a false positive, a missed defect), add it to the rule's file in the same change.

A `clean` case is quiet either because the rule judged the code fine or because the code holds no node the rule inspects. `python -m tests.support.breadth_reach RULE_CODE ...` tells them apart for a node rule: it inverts the rule's per-node decision for the run and lists how many `clean` cases then report (they reached the check). A rule none of whose `clean` cases reaches the check is not tested on its boundary with the nearest construct (a function for a task rule, an `always` block for an `initial` rule); add a `clean` case that contains that construct.

Rules with a breadth file (generated; regenerate with `UPDATE_EXPECTED=1 pytest tests/meta/test_breadth_catalog_doc.py` after adding or changing a breadth file):

<!-- BEGIN BREADTH COVERAGE (generated by tests/meta/test_breadth_catalog_doc.py) -->

192 of 192 rules have a breadth file.

| Category | Rules | With breadth cases | Without a breadth file |
|---|---|---|---|
| `arrays_and_indexing` | 7 | 7 | 0 |
| `assertions_and_verification` | 9 | 9 | 0 |
| `clock_and_reset` | 3 | 3 | 0 |
| `combinational_logic` | 15 | 15 | 0 |
| `conditional_and_case_statements` | 18 | 18 | 0 |
| `connectivity_and_hierarchy` | 25 | 25 | 0 |
| `declarations_and_types` | 11 | 11 | 0 |
| `fsms` | 2 | 2 | 0 |
| `latches` | 2 | 2 | 0 |
| `maintainability_and_complexity` | 6 | 6 | 0 |
| `naming_and_style` | 9 | 9 | 0 |
| `operators_and_expressions` | 5 | 5 | 0 |
| `parameters_and_generate_logic` | 11 | 11 | 0 |
| `sequential_logic` | 4 | 4 | 0 |
| `simulation_vs_synthesis` | 37 | 37 | 0 |
| `syntax_and_structure` | 2 | 2 | 0 |
| `unused_and_dead_code` | 4 | 4 | 0 |
| `width_and_signedness` | 22 | 22 | 0 |

| Rule | Category | `reports` | `clean` | `gap` | `overreport` | Pairs |
|---|---|---|---|---|---|---|
| `ARRAY_INDEX_WIDTH_TOO_NARROW` | `arrays_and_indexing` | 7 | 7 | 0 | 0 | 7 |
| `CONSTANT_INDEX_OUT_OF_RANGE` | `arrays_and_indexing` | 24 | 18 | 0 | 0 | 13 |
| `INDEXED_PART_SELECT_WIDTH` | `arrays_and_indexing` | 9 | 9 | 0 | 0 | 8 |
| `NO_ASSOCIATIVE_ARRAY` | `arrays_and_indexing` | 3 | 3 | 0 | 0 | 1 |
| `NO_DYNAMIC_ARRAY` | `arrays_and_indexing` | 3 | 3 | 0 | 0 | 1 |
| `NO_QUEUE` | `arrays_and_indexing` | 3 | 4 | 0 | 0 | 1 |
| `REVERSED_INDEXED_PART_SELECT` | `arrays_and_indexing` | 5 | 9 | 0 | 0 | 5 |
| `NO_ASSERTION_CONTROL_TASK` | `assertions_and_verification` | 3 | 3 | 0 | 0 | 1 |
| `NO_CHECKER_DECLARATION` | `assertions_and_verification` | 3 | 4 | 0 | 0 | 1 |
| `NO_CONCURRENT_ASSERTION` | `assertions_and_verification` | 3 | 4 | 0 | 0 | 1 |
| `NO_COVERGROUP_DECLARATION` | `assertions_and_verification` | 3 | 4 | 0 | 0 | 1 |
| `NO_EXPECT_RESTRICT_PROPERTY` | `assertions_and_verification` | 3 | 3 | 0 | 0 | 1 |
| `NO_IMMEDIATE_ASSERTION` | `assertions_and_verification` | 3 | 4 | 0 | 0 | 1 |
| `NO_PROPERTY_DECLARATION` | `assertions_and_verification` | 3 | 4 | 0 | 0 | 1 |
| `NO_RANDSEQUENCE` | `assertions_and_verification` | 3 | 4 | 0 | 0 | 1 |
| `NO_SEQUENCE_DECLARATION` | `assertions_and_verification` | 3 | 4 | 0 | 0 | 1 |
| `ASYNC_RESET_AS_DATA` | `clock_and_reset` | 8 | 8 | 0 | 0 | 6 |
| `ASYNC_RESET_XZ_VALUE` | `clock_and_reset` | 5 | 6 | 0 | 0 | 4 |
| `NO_MIXED_RESET_STYLE` | `clock_and_reset` | 8 | 13 | 3 | 0 | 7 |
| `COMBINATIONAL_LOOP` | `combinational_logic` | 4 | 4 | 0 | 0 | 3 |
| `MULTIPLE_NET_DRIVERS` | `combinational_logic` | 6 | 8 | 1 | 0 | 4 |
| `MULTIPLE_PROCEDURAL_DRIVERS` | `combinational_logic` | 5 | 5 | 0 | 0 | 5 |
| `NO_GATE_PRIMITIVE` | `combinational_logic` | 3 | 4 | 0 | 0 | 1 |
| `NO_INCOMPLETE_SENSITIVITY_LIST` | `combinational_logic` | 7 | 9 | 0 | 0 | 6 |
| `NO_LATCH_IN_ALWAYS_COMB` | `combinational_logic` | 5 | 3 | 0 | 0 | 2 |
| `NO_MIXED_ASSIGNMENT_STYLE` | `combinational_logic` | 6 | 10 | 0 | 0 | 6 |
| `NO_MULTIPLE_DRIVERS` | `combinational_logic` | 9 | 14 | 2 | 0 | 7 |
| `NO_NONBLOCKING_COMBINATIONAL` | `combinational_logic` | 7 | 7 | 0 | 0 | 5 |
| `NO_PRIMITIVE_DECLARATION` | `combinational_logic` | 3 | 4 | 0 | 0 | 1 |
| `NO_SELF_ASSIGNMENT` | `combinational_logic` | 3 | 2 | 0 | 0 | 1 |
| `NO_SWITCH_PRIMITIVE` | `combinational_logic` | 3 | 3 | 0 | 0 | 1 |
| `NO_TRANIF_RTRANIF` | `combinational_logic` | 3 | 3 | 0 | 0 | 1 |
| `NO_TRAN_RTRAN` | `combinational_logic` | 3 | 3 | 0 | 0 | 1 |
| `READ_BEFORE_WRITE` | `combinational_logic` | 2 | 5 | 0 | 0 | 1 |
| `CASEX_CASEZ_WILDCARD_CASE_ITEM` | `conditional_and_case_statements` | 5 | 6 | 0 | 0 | 4 |
| `CASE_ITEM_VALUE_UNKNOWN` | `conditional_and_case_statements` | 6 | 6 | 0 | 0 | 5 |
| `CASE_OVERLAPPING_ITEMS` | `conditional_and_case_statements` | 9 | 10 | 0 | 0 | 7 |
| `CONDITIONAL_CONSTANT_EXPRESSION` | `conditional_and_case_statements` | 7 | 7 | 0 | 0 | 5 |
| `DEFAULT_CASE` | `conditional_and_case_statements` | 4 | 7 | 0 | 0 | 4 |
| `FULL_PARALLEL_CASE_NOT_HELD` | `conditional_and_case_statements` | 7 | 10 | 0 | 0 | 6 |
| `NO_CASEX_CASEZ` | `conditional_and_case_statements` | 3 | 3 | 0 | 0 | 1 |
| `NO_CASE_INSIDE` | `conditional_and_case_statements` | 3 | 3 | 0 | 0 | 1 |
| `NO_DEFAULT_CASE_STATEMENT` | `conditional_and_case_statements` | 5 | 7 | 0 | 0 | 5 |
| `NO_DUPLICATE_CASE_ITEM` | `conditional_and_case_statements` | 11 | 7 | 0 | 0 | 6 |
| `NO_FULL_PARALLEL_CASE` | `conditional_and_case_statements` | 4 | 6 | 0 | 0 | 4 |
| `NO_INSIDE_OPERATOR` | `conditional_and_case_statements` | 3 | 4 | 0 | 0 | 1 |
| `NO_PRIORITY_IF` | `conditional_and_case_statements` | 3 | 4 | 0 | 0 | 1 |
| `NO_UNIQUE0_CASE` | `conditional_and_case_statements` | 3 | 3 | 0 | 0 | 1 |
| `NO_UNIQUE0_IF` | `conditional_and_case_statements` | 3 | 4 | 0 | 0 | 1 |
| `NO_UNIQUE_IF` | `conditional_and_case_statements` | 4 | 3 | 0 | 0 | 1 |
| `NO_UNIQUE_PRIORITY_CASE` | `conditional_and_case_statements` | 5 | 4 | 0 | 0 | 3 |
| `UNIQUE_PRIORITY_IF_WITHOUT_ELSE` | `conditional_and_case_statements` | 3 | 4 | 0 | 0 | 2 |
| `CIRCULAR_MODULE_INSTANTIATION` | `connectivity_and_hierarchy` | 8 | 11 | 0 | 0 | 8 |
| `EXTRA_ORDERED_PORT_CONNECTION` | `connectivity_and_hierarchy` | 5 | 6 | 0 | 0 | 4 |
| `INPUT_NET_PORT_WRITE` | `connectivity_and_hierarchy` | 6 | 6 | 0 | 0 | 2 |
| `INSTANCE_OUTPUT_DRIVER_CONFLICT` | `connectivity_and_hierarchy` | 8 | 8 | 0 | 0 | 6 |
| `INSTANCE_OUTPUT_NET_DRIVER_CONFLICT` | `connectivity_and_hierarchy` | 3 | 6 | 0 | 0 | 2 |
| `MULTIPLE_INSTANCE_DRIVER_CONFLICT` | `connectivity_and_hierarchy` | 6 | 9 | 0 | 0 | 6 |
| `MULTIPLE_INSTANCE_NET_DRIVERS` | `connectivity_and_hierarchy` | 4 | 3 | 0 | 0 | 2 |
| `NO_ALIAS_STATEMENT` | `connectivity_and_hierarchy` | 4 | 3 | 0 | 0 | 1 |
| `NO_BIND_DIRECTIVE` | `connectivity_and_hierarchy` | 4 | 3 | 0 | 0 | 1 |
| `NO_DUPLICATE_NAMED_PORT_CONNECTION` | `connectivity_and_hierarchy` | 5 | 6 | 0 | 0 | 4 |
| `NO_INOUT_INTERNAL` | `connectivity_and_hierarchy` | 4 | 7 | 0 | 0 | 3 |
| `NO_INPUT_PORT_WRITE` | `connectivity_and_hierarchy` | 8 | 10 | 0 | 0 | 5 |
| `NO_MIXED_PORT_CONNECTION_STYLE` | `connectivity_and_hierarchy` | 4 | 6 | 0 | 0 | 4 |
| `NO_NON_ANSI_INOUT_PORT` | `connectivity_and_hierarchy` | 4 | 4 | 0 | 0 | 1 |
| `NO_ORDERED_PORT_CONNECTIONS` | `connectivity_and_hierarchy` | 4 | 2 | 0 | 0 | 1 |
| `NO_UNCONNECTED_INSTANCE_PORTS` | `connectivity_and_hierarchy` | 13 | 11 | 2 | 0 | 8 |
| `NO_UNDRIVEN_OUTPUT_PORT` | `connectivity_and_hierarchy` | 5 | 12 | 1 | 0 | 3 |
| `NO_UNDRIVEN_SIGNAL` | `connectivity_and_hierarchy` | 3 | 3 | 0 | 0 | 0 |
| `NO_WILDCARD_PORT_CONNECTION` | `connectivity_and_hierarchy` | 4 | 2 | 0 | 0 | 1 |
| `NULLPORT` | `connectivity_and_hierarchy` | 6 | 6 | 0 | 0 | 4 |
| `UNDEFINED_MODULE` | `connectivity_and_hierarchy` | 6 | 7 | 0 | 0 | 5 |
| `UNDRIVEN_SUBROUTINE_OUTPUT` | `connectivity_and_hierarchy` | 5 | 10 | 0 | 0 | 4 |
| `UNDRIVEN_TRISTATE_SIGNAL` | `connectivity_and_hierarchy` | 5 | 6 | 0 | 0 | 4 |
| `UNKNOWN_NAMED_PORT_CONNECTION` | `connectivity_and_hierarchy` | 6 | 6 | 0 | 0 | 4 |
| `UNREAD_INSTANCE_OUTPUT` | `connectivity_and_hierarchy` | 6 | 9 | 3 | 0 | 2 |
| `NO_CHANDLE_TYPE` | `declarations_and_types` | 3 | 4 | 0 | 0 | 1 |
| `NO_IMPLICIT_NET` | `declarations_and_types` | 8 | 6 | 0 | 0 | 3 |
| `NO_IMPLICIT_REAL_CONVERSION` | `declarations_and_types` | 4 | 6 | 0 | 0 | 4 |
| `NO_REAL_TYPE` | `declarations_and_types` | 3 | 4 | 0 | 0 | 1 |
| `NO_STRING_TYPE` | `declarations_and_types` | 3 | 4 | 0 | 0 | 1 |
| `NO_SUPPLY0_SUPPLY1` | `declarations_and_types` | 3 | 3 | 0 | 0 | 1 |
| `NO_TRIREG` | `declarations_and_types` | 3 | 3 | 0 | 0 | 1 |
| `NO_UWIRE` | `declarations_and_types` | 3 | 3 | 0 | 0 | 1 |
| `NO_WAND_WOR` | `declarations_and_types` | 3 | 3 | 0 | 0 | 1 |
| `REDECLARED_VARIABLE` | `declarations_and_types` | 3 | 3 | 0 | 0 | 1 |
| `UNDECLARED_VARIABLE` | `declarations_and_types` | 8 | 8 | 1 | 0 | 4 |
| `MISSING_DEFAULT_ON_STATE_CASE` | `fsms` | 5 | 7 | 0 | 0 | 5 |
| `MISSING_STATE_REGISTER_RESET` | `fsms` | 7 | 9 | 3 | 0 | 7 |
| `NO_ALWAYS_LATCH` | `latches` | 4 | 2 | 0 | 0 | 1 |
| `NO_LATCH_IN_ALWAYS_LATCH` | `latches` | 5 | 6 | 0 | 0 | 4 |
| `DEEPLY_NESTED_BLOCK` | `maintainability_and_complexity` | 9 | 8 | 0 | 0 | 6 |
| `EMPTY_CONDITIONAL_BRANCH` | `maintainability_and_complexity` | 3 | 2 | 0 | 0 | 1 |
| `INFINITELOOP` | `maintainability_and_complexity` | 7 | 8 | 0 | 0 | 6 |
| `LONG_ELSE_IF_CHAIN` | `maintainability_and_complexity` | 4 | 3 | 0 | 0 | 3 |
| `NO_ELSE_WITHOUT_BEGIN_END` | `maintainability_and_complexity` | 6 | 8 | 0 | 0 | 6 |
| `NO_IF_WITHOUT_BEGIN_END` | `maintainability_and_complexity` | 7 | 6 | 0 | 0 | 4 |
| `CLOCK_SIGNAL_NAMING` | `naming_and_style` | 12 | 14 | 0 | 0 | 10 |
| `INSTANCE_NAME_PREFIX` | `naming_and_style` | 5 | 5 | 0 | 1 | 5 |
| `MODULE_FILENAME_MISMATCH` | `naming_and_style` | 4 | 6 | 0 | 0 | 4 |
| `MODULE_NAME_CASING` | `naming_and_style` | 4 | 6 | 0 | 0 | 4 |
| `PARAMETER_NAME_CASING` | `naming_and_style` | 4 | 6 | 0 | 0 | 4 |
| `PORT_DIRECTION_SUFFIX` | `naming_and_style` | 5 | 6 | 0 | 0 | 5 |
| `RESET_SIGNAL_NAMING` | `naming_and_style` | 5 | 6 | 0 | 0 | 4 |
| `SIGNAL_NAME_CASING` | `naming_and_style` | 6 | 7 | 0 | 0 | 5 |
| `SYSTEM_TASK_NAME_COLLISION` | `naming_and_style` | 6 | 7 | 0 | 0 | 6 |
| `ASSIGNEQEXPR` | `operators_and_expressions` | 4 | 12 | 0 | 0 | 4 |
| `DIVISION_BY_ZERO_CONSTANT` | `operators_and_expressions` | 8 | 10 | 1 | 0 | 8 |
| `PARENTHESIZED_ASSIGNMENT_EXPRESSION` | `operators_and_expressions` | 6 | 6 | 0 | 0 | 3 |
| `SELF_COMPARISON` | `operators_and_expressions` | 6 | 6 | 0 | 0 | 4 |
| `XZ_EQUALITY_COMPARISON` | `operators_and_expressions` | 5 | 9 | 0 | 0 | 5 |
| `DUPLICATE_GENERATE_BLOCK_LABEL` | `parameters_and_generate_logic` | 8 | 12 | 1 | 0 | 4 |
| `MISSING_GENERATE_BLOCK_LABEL` | `parameters_and_generate_logic` | 5 | 7 | 0 | 0 | 5 |
| `NO_CASE_GENERATE` | `parameters_and_generate_logic` | 4 | 3 | 0 | 0 | 1 |
| `NO_DEFPARAM` | `parameters_and_generate_logic` | 4 | 2 | 0 | 0 | 1 |
| `NO_DUPLICATE_CASE_GENERATE_ITEM` | `parameters_and_generate_logic` | 5 | 5 | 0 | 0 | 5 |
| `NO_DUPLICATE_NAMED_PARAMETER_OVERRIDE` | `parameters_and_generate_logic` | 4 | 6 | 0 | 0 | 4 |
| `NO_GENERATE_FOR` | `parameters_and_generate_logic` | 4 | 3 | 0 | 0 | 1 |
| `NO_IF_GENERATE` | `parameters_and_generate_logic` | 4 | 3 | 0 | 0 | 1 |
| `NO_MIXED_PARAMETER_OVERRIDE_STYLE` | `parameters_and_generate_logic` | 4 | 6 | 0 | 0 | 4 |
| `NO_ORDERED_PARAMETER_OVERRIDES` | `parameters_and_generate_logic` | 4 | 2 | 0 | 0 | 1 |
| `UNKNOWN_NAMED_PARAMETER_OVERRIDE` | `parameters_and_generate_logic` | 4 | 5 | 1 | 0 | 4 |
| `MULTI_CLOCK_PROCEDURAL_BLOCK` | `sequential_logic` | 7 | 9 | 0 | 0 | 6 |
| `NO_ALWAYS_FF` | `sequential_logic` | 4 | 2 | 0 | 0 | 1 |
| `NO_BLOCKING_SEQUENTIAL` | `sequential_logic` | 6 | 6 | 0 | 0 | 4 |
| `NO_MULTIPLE_NONBLOCKING_WRITES` | `sequential_logic` | 6 | 6 | 0 | 0 | 4 |
| `MISSING_TIMESCALE_DIRECTIVE` | `simulation_vs_synthesis` | 5 | 7 | 0 | 0 | 4 |
| `NO_ASSIGN_DEASSIGN` | `simulation_vs_synthesis` | 4 | 2 | 0 | 0 | 1 |
| `NO_CLASS_DECLARATION` | `simulation_vs_synthesis` | 4 | 3 | 0 | 0 | 1 |
| `NO_CLOCKING_DECLARATION` | `simulation_vs_synthesis` | 4 | 3 | 0 | 0 | 1 |
| `NO_CONFIG_DECLARATION` | `simulation_vs_synthesis` | 4 | 3 | 0 | 0 | 1 |
| `NO_DELAY_CONTROL` | `simulation_vs_synthesis` | 4 | 3 | 0 | 0 | 1 |
| `NO_DISABLE_STATEMENT` | `simulation_vs_synthesis` | 4 | 3 | 0 | 0 | 1 |
| `NO_DISPLAY_SYSTEM_TASK` | `simulation_vs_synthesis` | 4 | 3 | 0 | 0 | 1 |
| `NO_DO_WHILE_LOOP` | `simulation_vs_synthesis` | 4 | 2 | 0 | 0 | 1 |
| `NO_DPI_IMPORT_EXPORT` | `simulation_vs_synthesis` | 4 | 3 | 0 | 0 | 1 |
| `NO_EVENT_TRIGGER` | `simulation_vs_synthesis` | 4 | 3 | 0 | 0 | 1 |
| `NO_FILE_IO_SYSTEM_TASK` | `simulation_vs_synthesis` | 4 | 3 | 0 | 0 | 1 |
| `NO_FINAL_BLOCK` | `simulation_vs_synthesis` | 4 | 3 | 0 | 0 | 1 |
| `NO_FORCE_RELEASE` | `simulation_vs_synthesis` | 4 | 2 | 0 | 0 | 1 |
| `NO_FOREACH_LOOP` | `simulation_vs_synthesis` | 4 | 2 | 0 | 0 | 1 |
| `NO_FOREVER_LOOP` | `simulation_vs_synthesis` | 4 | 2 | 0 | 0 | 1 |
| `NO_FORK_JOIN` | `simulation_vs_synthesis` | 4 | 2 | 0 | 0 | 1 |
| `NO_FOR_LOOP` | `simulation_vs_synthesis` | 4 | 2 | 0 | 0 | 1 |
| `NO_FUNCTION_DECLARATION` | `simulation_vs_synthesis` | 5 | 3 | 0 | 0 | 1 |
| `NO_INITIAL_BLOCK` | `simulation_vs_synthesis` | 4 | 3 | 0 | 0 | 1 |
| `NO_INTERFACE_DECLARATION` | `simulation_vs_synthesis` | 4 | 2 | 0 | 0 | 1 |
| `NO_LET_DECLARATION` | `simulation_vs_synthesis` | 4 | 3 | 0 | 0 | 1 |
| `NO_MODPORT_DECLARATION` | `simulation_vs_synthesis` | 4 | 3 | 0 | 0 | 1 |
| `NO_PACKAGE_DECLARATION` | `simulation_vs_synthesis` | 4 | 2 | 0 | 0 | 1 |
| `NO_PLUSARGS_SYSTEM_FUNCTION` | `simulation_vs_synthesis` | 4 | 3 | 0 | 0 | 1 |
| `NO_PROGRAM_DECLARATION` | `simulation_vs_synthesis` | 4 | 2 | 0 | 0 | 1 |
| `NO_RANDOM_SYSTEM_FUNCTION` | `simulation_vs_synthesis` | 4 | 3 | 0 | 0 | 1 |
| `NO_REPEAT_LOOP` | `simulation_vs_synthesis` | 4 | 2 | 0 | 0 | 1 |
| `NO_SIMULATION_CONTROL_TASK` | `simulation_vs_synthesis` | 4 | 3 | 0 | 0 | 1 |
| `NO_SPECIFY_BLOCK` | `simulation_vs_synthesis` | 4 | 3 | 0 | 0 | 1 |
| `NO_TASK_DECLARATION` | `simulation_vs_synthesis` | 4 | 3 | 0 | 0 | 1 |
| `NO_TIME_SYSTEM_FUNCTION` | `simulation_vs_synthesis` | 4 | 3 | 0 | 0 | 1 |
| `NO_VCD_DUMP_TASK` | `simulation_vs_synthesis` | 4 | 3 | 0 | 0 | 1 |
| `NO_VIRTUAL_INTERFACE` | `simulation_vs_synthesis` | 4 | 3 | 0 | 0 | 1 |
| `NO_WAIT_STATEMENT` | `simulation_vs_synthesis` | 4 | 2 | 0 | 0 | 1 |
| `NO_WHILE_LOOP` | `simulation_vs_synthesis` | 4 | 3 | 0 | 0 | 1 |
| `PROCASSINIT` | `simulation_vs_synthesis` | 7 | 14 | 0 | 0 | 5 |
| `DUPLICATE_MODULE` | `syntax_and_structure` | 4 | 6 | 0 | 0 | 4 |
| `ONE_MODULE_PER_FILE` | `syntax_and_structure` | 4 | 6 | 0 | 0 | 4 |
| `NO_UNUSED_PARAMETER` | `unused_and_dead_code` | 6 | 10 | 1 | 0 | 3 |
| `NO_WRITE_ONLY_INPUT_PORT` | `unused_and_dead_code` | 5 | 10 | 0 | 0 | 3 |
| `NO_WRITE_ONLY_VARIABLE` | `unused_and_dead_code` | 9 | 22 | 0 | 0 | 5 |
| `UNUSED_VARIABLE` | `unused_and_dead_code` | 18 | 25 | 0 | 1 | 13 |
| `ARITHMETIC_OVERFLOW_CARRY` | `width_and_signedness` | 10 | 10 | 0 | 0 | 10 |
| `ARITHMETIC_RESULT_TRUNCATION` | `width_and_signedness` | 37 | 26 | 0 | 0 | 19 |
| `ARITHMETIC_UNDERFLOW_BORROW` | `width_and_signedness` | 7 | 7 | 0 | 0 | 7 |
| `ASSIGNMENT_SIGNEDNESS_MISMATCH` | `width_and_signedness` | 18 | 20 | 0 | 0 | 12 |
| `ASSIGNMENT_TRUNCATION` | `width_and_signedness` | 46 | 25 | 0 | 1 | 20 |
| `ASSIGNMENT_WIDTH_MISMATCH` | `width_and_signedness` | 18 | 17 | 0 | 0 | 13 |
| `CALL_ARGUMENT_ARITHMETIC_TRUNCATION` | `width_and_signedness` | 6 | 8 | 0 | 0 | 5 |
| `CALL_ARGUMENT_SIGNEDNESS_MISMATCH` | `width_and_signedness` | 7 | 9 | 0 | 0 | 7 |
| `CALL_ARGUMENT_TRUNCATION` | `width_and_signedness` | 7 | 9 | 0 | 0 | 7 |
| `CALL_ARGUMENT_WIDTH_MISMATCH` | `width_and_signedness` | 13 | 17 | 0 | 0 | 13 |
| `COMPARISON_ALWAYS_CONSTANT` | `width_and_signedness` | 23 | 25 | 0 | 0 | 21 |
| `COMPARISON_SIGNEDNESS_MISMATCH` | `width_and_signedness` | 31 | 30 | 0 | 0 | 24 |
| `COMPARISON_WIDTH_MISMATCH` | `width_and_signedness` | 37 | 32 | 0 | 0 | 27 |
| `EXPLICIT_XZ_LITERAL` | `width_and_signedness` | 10 | 8 | 0 | 1 | 5 |
| `IMPLICIT_PORT_TYPE_MISMATCH` | `width_and_signedness` | 9 | 12 | 1 | 0 | 9 |
| `LITERAL_WIDTH_OVERFLOW` | `width_and_signedness` | 11 | 8 | 1 | 0 | 5 |
| `NO_UNSIZED_LITERAL` | `width_and_signedness` | 4 | 9 | 3 | 0 | 4 |
| `PORT_CONNECTION_ARITHMETIC_TRUNCATION` | `width_and_signedness` | 5 | 7 | 0 | 0 | 4 |
| `PORT_CONNECTION_SIGNEDNESS_MISMATCH` | `width_and_signedness` | 11 | 6 | 0 | 0 | 4 |
| `PORT_CONNECTION_WIDTH_MISMATCH` | `width_and_signedness` | 6 | 13 | 1 | 0 | 5 |
| `PORT_CONNECTION_WIDTH_UNKNOWN` | `width_and_signedness` | 2 | 11 | 0 | 0 | 2 |
| `SHIFT_AMOUNT_OUT_OF_RANGE` | `width_and_signedness` | 27 | 22 | 1 | 2 | 19 |

| Pair category | Pairs | Rules |
|---|---|---|
| `stated/silent` | 6 | 2 |
| `header/body` | 2 | 1 |
| `wrapped/bare` | 0 | 0 |
| `assign/compare` | 0 | 0 |
| `written/expanded` | 0 | 0 |
| `implied/silent` | 1 | 1 |
| (no category tag) | 738 | 191 |

<!-- END BREADTH COVERAGE -->

## Pytest markers

Markers registered in `pyproject.toml`:
- `unit`: low-level unit tests for AST nodes, context, walker, adapter, handlers.
- `handlers`: syntax node handlers and scope resolution.
- `rules`: linter rule logic and applies checks.
- `overlap`: rule collision and precedence boundary checks.
- `cli`: command-line interface, formatting, and options.
- `storage`: caching, analysis store, and SQLite persistence.
- `integration`: multi-file, representative RTL, and end-to-end linting.
- `meta`: fixture validity, registration manifest checks, and doc sync.
- `stress`: malformed AST, cyclical graph, and loop immunity stress tests.
- `slow`: depth and scale tests that take seconds each (a deep nesting or a large count that still has to end with the same findings). The default run leaves them out (`addopts = -m 'not slow'`); run them with `python -m pytest -m slow`, and before a change to a walk, a scope or a shared query.

## Parsing patterns

Two ways to get RTL text through the walker coexist in the suite:

1. **Bespoke inline setup**: a test file builds its own `SymbolTable` +
   `Context` + `Walker(dispatch)`, parses with `sl.SyntaxTree.fromText(...)` or
   `fromFile(...)`, and calls `walker.walk(...)` directly. This is still the
   majority pattern in `tests/rules/`.
2. **Shared harness** (`tests/support/lint_harness.py`, exposed via
   `conftest.py` fixtures `lint_inline_case`, `lint_inline_case_spec`,
   `lint_temp_file_case`, `lint_paired_case`): runs text or real files through the same walker and
   all three rule runners (`rule_runner`, `symbol_rule_runner`,
   `module_rule_runner`), returning a `LintCaseResult` with assertion helpers
   (`expect_code_count`, `expect_no_code`, `expect_clean`, `expect_diagnostics`,
   `expect_files_for_code`, `expect_message_contains`, ...). See `tests/unit/test_lint_harness.py`
   and `tests/integration/test_rule_case_harness.py` for examples. The inline entry points compile the
   snippets and collect their width sites, and judge them against the whole set as a file run does, so a
   rule that reads the elaborated widths is tested on the same path users get; the whole-set elaboration that the
   port connection rules read is built only by a file run (`analyze`), and the breadth runner uses it for those two rules.

**Prefer the shared harness for new tests that check a complete diagnostic
result** (count, file, location, message content) rather than hand-rolling the
walk. It exercises more of the real pipeline (all three rule runners, not just
one), and centralizes the parser-boundary logic in one place. Bespoke setup
remains reasonable for a narrow unit test of one rule's `applies()`/`report()`
methods where a full walk isn't needed.

For those narrow tests, build syntax ancestors with `tests/support/fakes.py`
(`FakeNode`, `FakeVNode`, `fake_vnode`) or the shared builders in
`tests/support/syntax_context_builders.py`, not `Mock`. A `FakeNode` raises
`AttributeError` for a field the test did not set, so `getattr(raw, "field", None)`
in a parser helper yields `None` as it does on a real pyslang node; a bare `Mock`
returns a truthy child `Mock` there. Fakes are not `pyslang` instances, so
`raw_node_children` does not walk them; use a parsed snippet for tests that
need real children.

Neither path currently rejects parser errors before walking -- a fixture or
inline snippet with a real syntax error can still produce *some* AST via
pyslang's error recovery, and an assertion can pass for reasons unrelated to
the RTL it's supposed to demonstrate. For checked-in fixtures,
`test_fixture_validity.py` closes this gap independently of which harness a
test uses. For inline snippets (`sl.SyntaxTree.fromText(...)` written directly
in a test body), no equivalent check exists yet.

## Termination and time budgets

Stress and traversal-safety tests check that code returns on cyclic or deeply
nested input. Use `terminates_within` from `tests/support/termination.py` for
that check, not a hand-written stopwatch:

```python
with terminates_within():          # label defaults to the running test id
    assert unwrap_parentheses(cyclic) is cyclic
```

- A real non-termination bug hangs or raises `RecursionError`; an exception
  inside the block propagates unchanged and is never reported as a timing failure.
- The budget is compared after the block returns, so a block that never returns
  is stopped by a watchdog instead: once it has run 30 times its budget (and at
  least 30 seconds) the stack of every thread is printed to the standard error
  the run started with and the process ends. The whole run ends, not one test,
  because a thread stuck in native code cannot be interrupted. `hang_after_s=`
  sets another delay. A nested block keeps the outer watchdog.
- Exceeding the budget raises `TerminationBudgetExceeded`, whose message says the
  code returned (slowness, not a loop) and how to tell load from a regression:
  rerun the test alone.
- `DEFAULT_BUDGET_S` is a generous ceiling for the small synthetic inputs in
  stress tests. Pass `budget_s=` for a test that does more work.
- Set `VERILINTER_TEST_TIME_SCALE` (for example `3`) to scale every budget on a
  loaded machine or slow CI runner.

## Isolation standards

Each test must start from a known state and leave nothing behind for a later
test, run, or the code under test to pick up.

- **On-disk scratch space** (SQLite stores, CLI output files, generated HDL)
  comes from `make_scratch(root, name)` in `tests/support/scratch.py` or from
  the `tmp_path` fixture. Never `mkdir` under `tests/_tmp_*` by hand. An autouse
  fixture in `tests/conftest.py` removes every directory registered through
  `make_scratch` when the test ends, and clears the `_tmp_*` roots once at
  session start so a crashed run cannot leave data behind. A read-only flag
  that blocks the removal of an entry is cleared first.
- Nothing reads scratch directories after a test, because assertions run inside
  the test. To inspect them while debugging, run with `VERILINTER_KEEP_SCRATCH=1`;
  the next run without it removes them.
- **One store per test.** Every SQLite store lives in its own scratch directory,
  so a cache hit or miss never depends on an earlier test. A test about warm
  versus cold behavior creates both runs inside the same directory, deliberately.
- **No ambient state.** Library code reads no environment variables or home
  directory caches; the only configuration lookup is `.verilinter.toml` in the
  working directory. Tests that change the working directory use
  `monkeypatch.chdir` so it is restored.
- **No process-wide memoization.** Cached analysis results live on the
  per-module `Context` data and are keyed through `node_cache` (see
  `CONTRIBUTING.md`), so a new module or run always starts empty. Module-level
  `lru_cache` or global dicts holding analysis results are not allowed.
- **Concurrency tests do not rely on one lucky interleaving.** A test that starts
  competing processes repeats the round, each with a fresh store, and a test of a
  specific lock path holds the contended lock deterministically (see
  `test_open_waits_for_a_competing_writer_instead_of_failing`). A single round of
  contenders can pass for months and still hide a race.
- **A failure that passes on rerun is a bug,** not noise. Run the test alone and
  in the full suite, with and without `VERILINTER_TEST_TIME_SCALE`, and look for
  state shared between runs before retrying or loosening an assertion.

`tests/meta/test_cache_and_scratch_hygiene.py` enforces the `id()` key rule and
the `make_scratch` rule.

## Golden files

Two things in this suite compare generated output against a checked-in file
and support the same regenerate convention:

```bash
UPDATE_EXPECTED=1 pytest tests/walk/print_tree_test.py    # tests/expected/*.snippets.txt, *.walk.txt
UPDATE_EXPECTED=1 pytest tests/meta/test_fixture_usage_doc.py  # FIXTURE_USAGE.md
```

Regenerating overwrites the checked-in file so the diff is a deliberate,
reviewable record of what changed and why -- review it before committing
rather than trusting the regeneration blindly.

## Fixtures

`tests/data/` is a single directory shared by the whole suite; a fixture named
by one test file is frequently read by several others too (see
`FIXTURE_USAGE.md` for the current map, including any fixtures nothing
references at all). Two implications when touching a fixture:

- Check `FIXTURE_USAGE.md` first -- a change intended for one test can shift
  diagnostics in every other test that reads the same file.
- The fixture must still parse cleanly (`test_fixture_validity.py` enforces
  this). If a change makes it exercise a genuinely different construct, keep
  the file's name and purpose aligned, or add a new fixture instead of
  repurposing one that other tests already depend on.
