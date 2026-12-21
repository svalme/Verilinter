# Contributing

This file is the coding-style reference for Verilinter.

Read alongside:

- [README.md](../README.md) — what the project is, how to run it
- [RULES.md](RULES.md) — the rule catalog
- [RULE_IMPLEMENTATION.md](RULE_IMPLEMENTATION.md) — how rules are wired (handlers, parser helpers, shared facts)

## Type Annotations

**Every function and method signature must be fully annotated: every parameter, and the return type.**
This includes `self`-only helper methods with an obvious-looking body — `-> bool`, `-> None`, `-> str | None`
cost nothing to write and are what makes the codebase's type checker (Pylance/Pyright, run by most contributors'
editors) actually useful instead of silently skipping the function.

```python
# Not this:
def applies(self, vnode, ctx) -> bool:
    return is_always_latch_block(vnode.raw)

# This:
def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
    return is_always_latch_block(vnode.raw)
```

(A bare `vnode, ctx` in a syntax rule's `applies()` is a regression, not a model to copy.)

**Prefer the precise type that already exists over `dict[str, Any]` or `Any`.** If a `TypedDict` already
describes the shape you're handling — `UseEvent` and `Location` both exist for exactly this reason — use it.
Falling back to `dict[str, Any]` when a narrower type is already defined either hides a real bug from the type
checker or invites one: annotating a collection of `UseEvent` values as `dict[str, dict[str, Any]]` is a real type error, not a style nitpick: a `TypedDict`'s fixed key set isn't assignable to an open `dict[str, Any]`. Annotate it `dict[str, UseEvent]`.

Two annotation situations that come up often in this codebase:

- **Circular-import-only types**: several modules need `Context` for type hints but importing it directly would
  create an import cycle. The existing convention is `if TYPE_CHECKING: from ...walk.context import Context`,
  then annotating with the string form `ctx: "Context"`. Follow this rather than restructuring imports to avoid
  it.
- **`TypedDict` values with `NotRequired` keys**: don't subscript a `NotRequired` key directly (`event["driver_location"]`) — the type checker can't know from a dict lookup elsewhere that the key is actually present. Either use `.get(...)` and check for `None`, or — if you've already validated presence and need to keep using the value later — carry the validated value alongside the object explicitly (a tuple, a small local variable) rather than re-deriving it from an unsafe subscript. `NoMultipleDriversRule` does this: it captures `driver_location` once, right where it validates it's not `None`, and stores `(event, driver_location)` together instead of subscripting `event["driver_location"]` again later.

## Records

When two or more rules need the same facts about a construct (an assignment, an instantiation, a port connection), those facts belong in a record that one builder creates and every rule reads. Do not derive them again in a rule. [ARCHITECTURE.md](ARCHITECTURE.md#7-records-one-resolved-answer-per-construct) says what a record is, when to add one, and the steps for adding or changing one, including the meta test that keeps rules from reading the construct around the record.

## Design Patterns

**Registries are built from explicit tables; do not register on import.** Each default registry is constructed by a `build_*` function from a table in its `register_*.py` file. A rule, handler, or vnode module has no import side effects and does not import a registry.

| Registry | Table | Builder | Default instance |
|---|---|---|---|
| `Dispatch` | `HANDLER_MAPPINGS` in `handlers/register_handlers.py` | `build_dispatch()` | `dispatch` |
| `VNodeFactory` | `VNODE_MAPPINGS` in `vnodes/register_vnodes.py` | `build_vnode_factory()` | `vnode_factory` |
| `RuleRunner` | `SYNTAX_RULE_CLASSES` in `rules/register_rules.py` | `build_rule_runners()` | `rule_runner` |
| `SymbolRuleRunner` | `SYMBOL_RULE_CLASSES` in `rules/register_rules.py` | `build_rule_runners()` | `symbol_rule_runner` |
| `SymbolRuleRunner` (cross-file instance) | `MODULE_RULE_CLASSES` in `rules/register_rules.py` | `build_rule_runners()` | `module_rule_runner` |

To add a rule, handler, or vnode, add its class to the table in the matching `register_*.py` file. The order of a table is the evaluation order. `tests/meta/test_registration_tables.py` fails when a concrete class is missing from its table or when a class registers itself with a decorator. Import a default instance from the `register_*.py` file, or call the builder for an isolated one. For new extensible collections, build them through explicit factory functions and pass dependencies through constructors, so import order is never load-bearing (`tests/meta/test_layering_boundary.py` fails on any new star import).

**Keep one responsibility per class, and separate cross-layer data from behavior.** Do not bolt unrelated registries, cache serialization, or formatting onto an existing core class (`SymbolTable`, `Symbol`, `ElaboratedWidths`, `LintPipeline`) just because callers already pass it around—give each concern its own small collaborator. When a data object is shared across layers, keep plain data separate from layer-specific methods (such as rule-matching predicates or syntax-node constructors) so lower layers do not end up importing higher ones.

**Follow the parser / vnode / handler / rule layering already documented in `RULE_IMPLEMENTATION.md`.** That
file's "Handler vs Parser Helper vs Rule" section and "Layer Responsibilities" section are the authority on
where a given piece of logic belongs — this file doesn't repeat that split, just points at it.

**Do not use regular expressions as the default analysis method.** Regex string parsing over raw source text
is brittle against inline comments, whitespace variations, line wraps, and nested expressions (e.g. nested slices
or parenthesized sub-expressions). Always prefer native `pyslang` AST node matching, token kinds, dedicated syntax
queries, and semantic models. Regexes should only be used as a targeted last resort for simple lexical token patterns
(such as identifier naming style conventions).

**Prefer an enum over a string for a closed set of values.** A value that is one of a fixed set (a connection style, a
qualifier, a driver kind, whether the language rejects or accepts a construct) is a `StrEnum`, compared with `is`
against a member or tested for membership in a named set of members. A literal compared with `==` or `in` breaks
silently when one copy is misspelled and says nowhere which values exist. A member equals, hashes and serializes as its
string, so stored data does not change; parse stored text with the enum constructor, which rejects an unknown value.
A function that gives one of several exclusive answers returns the enum, and two rules that split along one property
compare against two members of it, so they cannot overlap or leave a gap. Text that is not a closed set (a name, a
message, a path) stays a string.

When two or more folders name the enum (or any plain value type: a frozen record, a `TypedDict`, a constant), put it in `vocabulary/`, the lowest level, which imports nothing of the package; a type that one folder alone uses stays in that folder.

**`BaseDiagnostic` is the shared base for both rule kinds (`Rule` and `BaseSymbolRule`).** It provides
`report(vnode) -> dict` using `self.code`/`self.message`, and `report_at(location, message)` for a finding at a
stored location (a symbol's declaration, an instance, an event). Both copy the file and the macro `expansion` of the
location, so a rule never writes `"line"` and `"col"` itself (`tests/meta/test_rule_diagnostic_construction.py`). If a
rule needs a dynamic, per-instance message (the diagnostic needs to name a specific signal, line, etc.), a syntax
`Rule` can override `report()` rather than being forced into a static `message` string, and a symbol or module rule
passes the message to `report_at()` in `run()`; `NoIncompleteSensitivityListRule` overrides `report()`. Don't invent a second diagnostic-shaping
mechanism alongside `BaseDiagnostic` for that case.

The runner makes a syntax rule's finding with `report_in(vnode, ctx)`, which calls `report(vnode)` unless the rule overrides it.
A rule whose location needs a question that `applies()` already asked through the context (the head of an else-if chain,
for example) overrides `report_in()` and asks it through the same context, so the answer kept there is read and not
worked out a second time (`DeeplyNestedBlockRule`).

## Code Style for Parser Helpers & Syntax Queries

All CST/AST syntax node inspection, shape normalization, and attribute extraction must be implemented as clean, reusable functions in `src/pkg/parser/_syntax_queries/` and re-exported via `src/pkg/parser/syntax.py` (or exposed as a typed view in `src/pkg/constructs/`). Handlers, rules, and engine components must **never** inspect raw CST node attributes or import `pyslang` or `syntax_kinds` directly.

When writing or modifying syntax query helpers, adhere to the following coding standards:

### 1. Function Signatures & Typing Conventions

- **Parameter Typing**: The primary AST node parameter must be annotated as `raw: object` (or `tree: object` for whole-tree queries). This ensures helpers gracefully accept real `pyslang` syntax nodes, token nodes, test doubles (`FakeNode`), mock objects, or `None` without triggering type errors. When traversal context is required, annotate `ctx: "Context"` or `ctx: Context`.
- **Predicate Return Types**: Functions checking whether a node matches a condition must return `bool` (never `bool | None`).
- **Name / String Extractors**: Functions extracting identifiers, labels, or names must return `str | None`. Empty strings must normalize to `None`.
- **Syntax Node Extractors**: Functions returning a single child node must return `SyntaxNode | None` (or `object | None`).
- **Collection Extractors**: Functions returning multiple nodes or items must return `list[SyntaxNode]`, `list[str]`, or `set[str]`. **Always return an empty collection (`[]` or `set()`)** when nodes are absent or malformed; never return `None`.

```python
# Predicate: always returns bool
def is_named_port_connection(raw: object) -> bool:
    return getattr(raw, "kind", None) == NAMED_PORT_CONNECTION_KIND

# Name extractor: returns str | None
def named_port_connection_name(raw: object) -> str | None:
    name = getattr(raw, "name", None)
    value = getattr(name, "value", None)
    return value if isinstance(value, str) and value else None

# Collection extractor: always returns list (never None)
def port_connection_list(raw: object) -> list[SyntaxNode]:
    items = getattr(raw, "connections", None)
    if items is None:
        return []
    return [item for item in items if isinstance(item, SyntaxNode)]
```

### 2. Defensive Attribute Access (`getattr` Encapsulation)

- Read the kind of a node or token with `kind_of(node)` (`parser/node_access.py`), not `getattr(node, "kind", None)`. Confine raw `getattr(raw, "attr_name", None)` access to the lowest-level syntax extraction helpers inside `parser/_syntax_queries/`. Because `raw` can be an unexpected syntax node kind, a token, or `None`, direct attribute access (`raw.attr_name`) can raise `AttributeError`.
- Do not scatter raw `getattr` probes into higher layers (or repeat the same attribute probe across multiple modules); wrap repeated lookups in a narrow helper or typed construct view (`constructs/`) so callers read typed properties and attribute typos cannot silently evaluate to `None`.
- Never let an unhandled `AttributeError` escape from a query helper.
- Verify child types with `isinstance(child, SyntaxNode)` or `isinstance(value, str)` before returning them.

### 3. SyntaxKind Isolation

- Inside `src/pkg/parser/`, compare node kinds strictly using constants imported from `..syntax_kinds` (e.g., `NAMED_PORT_CONNECTION_KIND`).
- **Never compare kinds via strings** (e.g. `str(node.kind) == "NamedPortConnection"` is strictly prohibited).
- **Never export or import `syntax_kinds` outside `src/pkg/parser/` and `src/pkg/classifiers/`** (the classifiers are the layer that reads syntax so that rules do not): callers in `src/pkg/handlers/`, `src/pkg/rules/`, or `src/pkg/pipeline/engine.py` must never import `syntax_kinds` or inspect `raw.kind`. Instead, provide a clean predicate helper (e.g., `is_empty_port_connection(raw)`). This is enforced statically by `tests/meta/test_parser_boundary.py`.

### 4. Standard Naming Conventions

Follow these prefix and suffix conventions for helper functions:

| Helper Category | Naming Pattern | Return Type | Examples |
| :--- | :--- | :--- | :--- |
| **Node Predicates** | `is_<construct>(raw)` | `bool` | `is_named_port_connection`, `is_blocking_assignment`, `is_unwrapped_if_body` |
| **State / Property Predicates** | `has_<property>(raw)` | `bool` | `has_default_case_item`, `named_port_connection_has_parentheses` |
| **Identifier / Name Extractors** | `<construct>_name(raw)` | `str | None` | `module_declaration_name`, `instantiation_type_name`, `declarator_name` |
| **Child Node Extractors** | `<construct>_<part>(raw)` | `SyntaxNode | None` | `port_connection_expression`, `declarator_initializer` |
| **Collection Extractors** | `<construct>_list(raw)` or `*_items` | `list[SyntaxNode]` | `port_connection_list`, `hierarchical_instance_list`, `case_statement_items` |
| **Generators / Iterators** | `iter_<items>(raw)` | `Iterator[...]` | `iter_identifier_reads`, `iter_assignment_nodes` |
| **Context / Ancestor Walks** | `enclosing_<construct>(raw, ctx)` | `SyntaxNode | None` | `enclosing_procedural_block`, `enclosing_case_statement`, `enclosing_module_scope` |

### 5. Recursion, Depth and Termination

**Verilinter gives the same findings for a legal design at any size and any nesting depth.** No fixed limit on nesting, chain length or scope depth may change a result.

- **Walk iteratively.** A walk over nested syntax, scopes or instances uses a loop or an explicit stack, so depth costs heap memory and not call stack. A walk up a parent chain ends at the root; it carries no counter (`while depth < 64`). Python recursion is allowed only where the depth is fixed by the code and not by the input.
- **A recursive query is a generator run on a heap stack.** Write the query as a generator function decorated with `@iterative(...)` from `parser/traversal/iterative_recursion.py`, and call itself or another such query with `result = yield query.descend(arguments)`; a plain search down a tree is `parser/traversal/preorder.py`. Neither costs Python call stack, so depth never changes an answer; do not add a `max_depth`.
- **A walk that can meet a cycle ends by visiting each item once.** Imports, includes, macros, typedefs and instance hierarchies are graphs, not trees. Keep a visited collection keyed on a stable identity (a name, a source position, a module with its parameter values), never on `id()` of a pyslang wrapper: wrapper addresses are recycled (`pymalloc`), which makes sibling nodes look like cycles. Where a node itself is the key, store the node in the collection so its address cannot be reused. Do not keep one flat visited set across sibling loops or separate traversals. A loop that follows a link of a syntax node and could meet a node twice records the nodes with `VisitedOnce` (`src/pkg/parser/traversal/visited_once.py`) and ends at the first repeat; it needs no counter.
- **An input that never ends stops at the source's own limit.** slang reports an endless hierarchy, generate loop or macro; Verilinter reads that error and shows it. A walk over slang's elaborated hierarchy never uses one `visit` of the whole root: a design that never ends overflows the native stack, which no `try` catches. Visit one instance body at a time.
- **A stop is never an answer.** When a walk stops for any reason, the result is an error finding, a truncation event or an explicit "unknown", never `None`, an empty list or "not found", because the caller reads those as facts about the design. A truncation event on a legal design is a defect to fix, not a limit to raise.
- **`@guarded_traversal`, `@guarded_generator` and `ast_descendants_iter` (`traversal_guard`) are a safety net, not the design.** New code does not rely on `max_depth` to be correct. A walk that only works because a guard cuts it off is rewritten as an iterative walk.
- **Test deep input.** Every walk over nested structure has a test that compares the findings of a shallow design with the same logic nested far past any former limit (for example 10, 300 and 900 levels; slang's parser rejects nesting beyond about 1,000 levels) and asserts that no truncation event is recorded. Every walk fed by the design has a test with an input that never ends and a time budget (`terminates_within`).

### 6. Memoizing Results Per Syntax Node (`node_cache`)

- Per-container memoization in `Context.node_cache` **must** go through `node_cache_get` / `node_cache_put` in `caching/node_cache.py`. Never write `cache[(tag, id(node))]` directly. Create a tag with `cache_tag(name, __name__)` from `caching/tags.py`, which refuses a name that another module already owns; a tag built from one (a suffix after a colon) is allowed, a bare string is not (`tests/meta/test_cache_tags_registered.py`).
- The reason is the same pymalloc address recycling described above: pyslang hands out short-lived Python wrappers, so once a wrapper is collected a different node can receive the same `id`. A bare `id` key then returns another node's cached result, which shows up as an intermittent wrong or missing diagnostic that depends on allocation order and passes when rerun.
- `node_cache_put` stores the node inside the entry, which keeps its `id` from being reused for the cache's lifetime, and `node_cache_get` accepts an entry only when the stored node `is` the queried node. A cached `None` is distinguishable from a miss through the `MISSING` sentinel.
- `id()` remains acceptable for per-traversal visited sets whose entries are removed on exit, and for sets of long-lived registry objects (rules, scopes, contexts). `tests/meta/test_cache_and_scratch_hygiene.py` keeps `id()` out of every other file under `src/pkg/`; add a new file to its allowlist only with a comment saying why the entries cannot outlive their object.

### 7. Dependency & Import Hygiene

- Helpers belong in thematic submodules under `src/pkg/parser/_syntax_queries/` (`instantiation.py`, `package_scoping.py`, `shapes.py`, `access.py`, `procedural/`, etc.).
- Re-export public parser query helpers in `src/pkg/parser/syntax.py` and register them in `__all__`. Do not introduce new monolithic re-export hubs in other packages (and never re-export from `vocabulary/`): prefer focused public modules or typed views in `constructs/`.
- When a helper submodule needs a function defined in another submodule, import it from the module that defines it, at the top of the file, from a module beneath it. Do not import `syntax.py` (the facade) from inside the query package, and do not write an import inside a function body to get around a cycle: a cycle means a function sits at the wrong level. Move the function down to the module both need, or pass the value in. The function-body imports that remain are listed in `tests/meta/test_layering_boundary.py` and are being removed; do not add one.
- Layering: a module imports only from modules beneath it; the guard test also fails a new dependency between two top-level folders, a private package imported from outside its owner, a star import, and `walk` naming a handler module. Put new code in the level it belongs to.

## Module Size and Grouping

Place every new or moved file in the folder or subfolder that fits its theme, and create the folder (with an `__init__.py`) when the theme has none. Do not leave related files side by side in a crowded directory. Rule modules sit under their category and then a theme (`rules/simulation_vs_synthesis/procedural/`, `rules/connectivity_and_hierarchy/drivers/`), handlers under `handlers/statements/` or `handlers/declarations/`, and parser queries under `_syntax_queries/expressions/`, `procedural/` or `generate/`.

A Python module stays under 700 lines (`tests/meta/test_file_size_limits.py`); the only exemption is a constants table (`parser/syntax_kinds.py`). A module that holds several concerns is split by concern, and related modules are grouped in a folder with an `__init__.py`: `parser/_syntax_queries/expressions/` (operand shapes, the one symbol lookup, constant evaluation, select widths, width estimators), `parser/_syntax_queries/procedural/` (block walking, sensitivity and reset, branches), `parser/_syntax_queries/generate/`. Keep one lookup mechanism per concern in one module (`analysis/expressions/symbol_resolution.py`) so a helper cannot reach for another; `tests/meta/test_name_lookup_boundary.py` lists the files allowed to call a name lookup.

A module in `parser/` or `analysis/` opens with a docstring that says what it is for (`tests/meta/test_module_docstrings.py`). The docstring is how the next change decides whether a function belongs there.

### Predicates Live With What They Ask About

A predicate (`is_...`, `has_...`) answers one yes or no question about one kind of thing, and lives where that thing is dealt with, not where it is first needed:

- A predicate that only asks a node's kind goes in `parser/_syntax_queries/node_kind_checks.py`; one that only asks a token's kind goes in `keywords_and_tokens.py`. `tests/meta/test_predicate_placement.py` fails on a new one elsewhere.
- A predicate that asks more than the kind (a parent, a text, a count, the children) is a shape predicate and lives with the shape it describes. It imports the kind predicates it needs.
- A question about the walk context (the `enclosing_X` queries and the tests that need them) lives with those queries, not among the kind or token predicates.
- A predicate that evaluates (constants, scopes, types, widths) lives in the value-analysis modules; the shape modules do not evaluate.
- A predicate does not strip parentheses, casts or wrappers from its argument unless its name says it does. The caller prepares the argument, or uses a named operand-level wrapper that unwraps and calls the strict predicate.
- Search `parser/syntax.py` for an existing predicate before adding one. A predicate used by two or more modules sits in the lowest module of its theme, so that neither imports the other.
- A predicate returns a bool and changes nothing.
- When several predicates are about one subject and callers read more than one of them from the same node, group them in a small view object (`CaseStatementView` in `constructs/` and `AssignmentView` are the models): a constructor that returns `None` for any other node, and read-only properties for the facts. A view only inspects one syntax node on demand and never touches `Context`, scopes, or `SymbolTable`; logic that drives traversal, pushes context frames/scopes, or records semantic state belongs in a handler under `handlers/`. When predicates are mutually exclusive answers to one question (a connection is named, ordered, wildcard or empty), write one function that returns an enum. Predicates that callers use one at a time stay functions.

### `parser/` Is for Syntax

`parser/` turns text into syntax and answers questions about syntax: the parse, the syntax kinds and types, traversal, and pure syntax queries. It is not the folder for whatever receives a syntax node. Put a module where its theme is: infrastructure that several folders use (the node cache and its lifecycle) in `caching/`, facts about scopes, symbols and records in `semantic/`, questions that need a scope or a record in a resolver or an analysis folder, and what the walk decides in `walk/` and `handlers/`. A module does not belong in `parser/` because the code beside it is there. Semantic, expression-width and control-flow analysis (assignment records, write regions, constant evaluation, width estimators, declarator widths, subroutines, FSMs, generate branches and loop analysis) lives in `analysis/`, and slang compilation lives in `elaboration/`.

### Lookups and Helpers Live with Their Area

- A function lives in the module whose theme it fits, not in the module that uses it or that it relies on: a predicate about procedural blocks belongs with the node-kind predicates, not in the module about literals. A module's name and docstring state its theme, and a function that does not fit moves to the module of its theme (or a new one). Do not group functions because they call each other; an import expresses that.
- A helper that one rule or one folder uses stays in that folder, in a module beside the rule or in the folder's own helper module, and no other area imports it. A rule never imports another rule's module.
- A helper that two or more modules of one area need moves to that area's shared module (the category's common module under `rules/`, or the theme folder under `parser/_syntax_queries/`), not to a general utility file.
- A lookup (a name, a module, a port, a package member, the child of an instance, the drivers or readers of a symbol) that two or more modules need is owned by a **resolver class** for its area, not copied into each module. A resolver gets what it needs through its constructor (a scope, the symbol table, a qualifier function), answers one kind of question, returns a value and changes no state. It is built at the area's entry point and passed down, so a test can give it a stub. `SymbolResolver` (`handlers/identifier_name/symbol_resolver.py`) is the model.
- A new lookup call site is added to `tests/meta/test_name_lookup_boundary.py`. The test names the resolver an area may use, and a call that goes around it fails.
- A module that grows a second kind of lookup moves the lookup into the area's resolver in the same change, as with any module that holds several concerns.

### Classifiers

- A query that sorts a construct into a class of a property the code has to state (the reset or the clock of a block, an assignment style) returns a `Classification` (`classifiers/classification.py`), is named `classify_*` and lives in `classifiers/`, one module per property. It returns `SILENT` when the code does not say, never the nearest class, and puts the names the value rests on in `evidence`.
- A query that only counts or measures (edges, bits, depth) is named for what it returns and is not used to decide such a property; a rule never compares its result with a class string to decide one.
- A rule reads a classification through `is_stated` and `value`, and compares stated values only.
- A new call of a classifier is added to `tests/meta/test_classifier_boundary.py`; a rule that reads a bare count is an exception to move onto a classifier, and the number of those does not grow.
- A new classifier has a unit test for each way the property is stated and for the silent case beside it, and breadth pairs that differ only in whether it is stated (`TESTING.md`, breadth).

### Exceptions to the 700-line rule

An exception is for a file that is long without being several concerns, such as a table. It is allowed only when all of these are done in the same change, and the maintainer is told in the commit message or the session:

1. an entry in `EXEMPT` in `tests/meta/test_file_size_limits.py` with the reason;
2. the sentence `Exception to the 700-line rule:` and the reason in the first 30 lines of the file;
3. a line in the list below.

Current exceptions:

- `src/pkg/parser/syntax_kinds.py`: one table of pyslang syntax and token kinds; it has no logic to split.
- `src/pkg/parser/syntax.py`: the re-export facade of the parser queries, one import line and one `__all__` line per name; it has no logic to split.

## Rule Policy Metadata

`BaseDiagnostic` also exposes lightweight policy metadata:

- `category`
- `default_profiles`

Right now these are descriptive only; they do not change runtime rule selection. Use them to record policy
intent, not to build per-rule behavior:

- `category` answers "what kind of restriction is this?" such as `classic_rtl_exclusion` or `sv_subset`.
- `default_profiles` answers "if built-in profiles are added later, which ones should include this rule by default?"

If profile selection is added later, it should happen centrally in config / runner code using this shared
metadata, not inside individual rule files.

A small internal built-in mapping lives in `src/pkg/rules/profiles.py`.
Use that for code/tests that need a named profile instead of hardcoding profile
strings in multiple places. The CLI still does not expose profile selection.

## Rule Checklist

When adding a rule, use this checklist by default:

- add or update the rule's breadth file `tests/breadth/<folder>/<CODE>.sv` (at least one `reports` and one `clean` breadth case; boundary pairs with `// pair:`)
- when changing a rule or a shared helper, state when the change applies and when it must not, phrase the condition in terms of what the result depends on (not that something is merely present), and add tests for the case fixed, the nearest case that must still be reported, and a case with the same mechanism but a different cause
- choose the right rule family:
  syntax, symbol, or module
- add a stable `code`
- add a clear `message`
- add `category` and `default_profiles` when the policy bucket is clear
- register the rule
- add focused tests (see `TESTING.md` for the kinds of tests that exist and
  where a new one belongs)
- update `RULES.md`, including the `Claim` column (it must match the rule's `claim` attribute)
- document any non-obvious implementation reason in `RULE_IMPLEMENTATION.md`

Two quality checks matter especially here:

- avoid duplicating parser-shape logic across multiple rules when a helper can own it once
- add at least one "near miss" test so the rule proves what it does *not* flag, not just what it does flag

## Declarations, Scopes and Symbol Fields

Three tables keep the symbol model consistent. Each is checked by a test, so a missed edit fails the suite.

- **A construct that declares a name** needs an entry in `src/pkg/semantic/declaration_registry.py` with a sample that declares `qq_x` and uses it. `tests/semantic/test_declaration_registry.py` walks the sample under `` `default_nettype none `` and fails when the name is reported as undeclared or an implicit net. It also fails when pyslang defines a declaration-shaped `SyntaxKind` with no entry. A construct that does not resolve yet is recorded with `Coverage.GAP`; the test then fails when it starts to resolve, so the entry gets updated.
- **A construct that opens a scope** needs an entry in `src/pkg/semantic/scope_kinds.py` and uses a `ScopeKind` member (`src/pkg/vocabulary/symbols/scope_kind.py`), not a string, when it creates the scope. The sample in the entry declares the same name in two siblings; `tests/semantic/test_scope_policy.py` checks the siblings do not collide. Scope-iterating rules read the shape through `ScopeKind`.
- **A new attribute on `Symbol`** is serialized without further code: `src/pkg/semantic/symbol_serialization.py` takes its field list from the `Symbol` instance, because cross-file rules and cached runs only see serialized symbols. Scalar, list and pair-list values round-trip as they are; an attribute of another shape needs handling in that module. `tests/semantic/symbols/test_symbol_serialization.py` fails when an attribute is added without a sample value or is not preserved. Bump `ANALYZER_CACHE_VERSION` in `src/pkg/analysis_store.py` and the version named in `STORAGE.md` when the serialized shape changes.
- **A question about a symbol's kind** uses `SymbolKind` from `src/pkg/vocabulary/symbols/symbol_kind.py`, or a property that already answers it (`Symbol.is_compile_time_constant`, `SymbolKind.is_type_name`), and never a kind string. A new kind is a new `SymbolKind` member; a new yes-or-no question about kinds is a property there, so rules do not each list the kinds that count. `tests/semantic/symbols/test_symbol_kind.py` fails on a kind string in source.
- **A rule that depends on what an operand is** (a literal, a parameter, a bounded variable, a computed value) asks `classify_operand` in `src/pkg/rules/width_and_signedness/operand.py` and reads the `Operand` it returns. A new case, such as another kind of constant, is added to the classifier so every rule that asks gets it.
- **A name with no declaration** is recorded by `UnresolvedNameRecorder` on `SymbolTable.unresolved_references`; the resolver only looks names up. A rule that reports unresolved names reads the references, not the symbols.

When a name unexpectedly shows up as an implicit net or undeclared variable, check the registry first: a missing entry is the usual cause. Do not add an exemption in the rule that reported it.

## CLI Change Checklist

When adding or changing a command-line option, use this checklist by default:

- define clear argument names, defaults, help text, and metavar values in the argument parser
- validate invalid or incompatible option combinations and return a useful non-zero exit code
- preserve existing behavior for invocations that do not use the new option
- add focused tests for the intended behavior, validation failures, and output or exit status when applicable
- update `CLI.md` with the option's purpose, requirements, and an example invocation
- update the relevant domain documentation when the option changes a workflow, lifecycle, storage format, or configuration behavior
- update `README.md` when the option is part of the primary user workflow or deserves a quick-start example

To add a report, add one `Report` to `build_reports()` in `src/pkg/cli/reports.py` (its name, help text, render function, the `AnalysisNeed` values it asks for, and a note if a normal run should point to it) and a section headed `--report NAME` to `CLI.md`. The parser, the dispatch and the planning read the registry. `tests/meta/test_cli_doc_flags.py` fails when a flag or report is missing from `CLI.md` or documented without existing.

For options that perform maintenance or make destructive changes, document what data is affected, whether the
operation can be combined with other options, and any follow-up step needed to reclaim resources or restore state.
