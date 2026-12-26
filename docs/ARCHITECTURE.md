# Verilinter Architecture & Expression/Assignment Analysis

This document details the system architecture of Verilinter, the decoupled AST query engine, and the dedicated architectural subsystems for evaluating expressions and assignments in Verilog and SystemVerilog.

---

## 1. High-Level System Pipeline

```mermaid
flowchart TD
    subgraph Input ["1. Input & Discovery"]
        CLI["CLI / Config (verilinter.toml)"] --> Discover["File Discovery"]
        Discover --> DepTracker["Dependency & Header Tracking"]
    end

    subgraph CacheLayer ["2. Storage & Analysis Cache (analysis_store.py, store/)"]
        DepTracker --> PreScans["Pre-scans, sequential, whole corpus<br/>package registry; module ports and instantiated modules"]
        PreScans --> CacheCheck{"Cache Hit in SQLite?<br/>(Path + Hash + Rules + CacheVersion<br/>+ package and module-port fingerprints)"}
        CacheCheck -- Yes --> LoadCache["Load Cached Worker Result JSON<br/>(Diagnostics, Modules, Instantiations)"]
        CacheCheck -- No --> FreshParse["Dispatch Worker for Fresh AST Parse"]
    end

    subgraph ParseWalk ["3. Parse & Semantic Extraction"]
        FreshParse --> PySlang["pyslang Parser (SystemVerilog CST/AST)"]
        PySlang --> ASTWalk["Visitor AST Walk"]
        ASTWalk --> Handlers["Declarator & Structure Handlers"]
        Handlers --> ScopeBuild["Build Hierarchical Scope Tree<br/>(Module, Generate, Loops, Functions)"]
        ScopeBuild --> Symbols["Define Symbols with MSB/LSB Ranges"]
    end

    subgraph QueryEngine ["4. Decoupled Query Engine (parser/ queries, analysis/)"]
        Symbols --> RuleDispatch["Rule Walker Dispatch"]
        RuleDispatch --> Shapes["analysis/assignments/assignment_records.py<br/>assignment_target_and_rhs()"]
        RuleDispatch --> ExprEngine["analysis/transfers/transfer_verdicts.py<br/>elaborated widths, capacity_verdict()"]
        RuleDispatch --> ScopeQuery["scope.py<br/>lookup_hierarchical()"]
    end

    subgraph RulesEngine ["5. Lint Rules Execution"]
        Shapes --> WidthRules["Width & Signedness Rules<br/>ASSIGNMENT_WIDTH_MISMATCH<br/>ASSIGNMENT_TRUNCATION<br/>ARITHMETIC_RESULT_TRUNCATION<br/>SHIFT_AMOUNT_OUT_OF_RANGE"]
        ExprEngine --> WidthRules
        ScopeQuery --> WidthRules
        ScopeQuery --> IndexRules["Array & Indexing Rules<br/>CONSTANT_INDEX_OUT_OF_RANGE"]
        ExprEngine --> IndexRules
    end

    subgraph CrossFile ["6. Cross-File & Output Layer"]
        WidthRules --> PerFileDiags["Per-File Diagnostics"]
        IndexRules --> PerFileDiags
        LoadCache --> HybridMerge["Hybrid SymbolTable & Module Merge"]
        PerFileDiags --> HybridMerge
        HybridMerge --> CrossRules["Cross-File Rule Checks<br/>(Port Mismatch, Undriven, Duplicates)"]
        CrossRules --> Reporter["Diagnostics Aggregator & Formatter<br/>(Terminal, JSON, GitHub, SARIF)"]
    end
```


### Passes, order and dependencies

The order below is fixed (`tests/meta/test_pipeline_order.py` fails when it changes). A rule or pass can use only what the passes before it produced.

| # | Pass | Reads | Produces | Runs | Cached |
|---|---|---|---|---|---|
| 1 | Package pre-scan | every file that contains the word `package` (parsed and walked) | package registry: each package's symbols, values, widths and subroutine formals | one file after another, before any worker | no; package files are parsed on every run |
| 2 | Module-port pre-scan | every file (parsed; reads module headers and descends only into structural containers for instantiations, skipping procedural bodies and expressions) | for each module: its ports with directions; for each file: the modules it instantiates | one file after another, before any worker | yes, per file, keyed by the file hash, `-I`, `-D` and the headers it includes |
| 3 | Worker, one per file | the file; both registries, read-only | the file's diagnostics, module-level symbols and instances | independent of every other worker, so all files can run at once with `--jobs N` (a process pool); a file with a valid cache row skips this pass | yes, keyed as in the cache model (`STORAGE.md`) |
| 3a | Walk with node rules | the file as it is built | the file's symbol table; node-rule diagnostics | inside a worker | with its worker |
| 3b | Instance effects | the walked table, the module-port registry, the scope each instance sits in | a write event owned by the instance on each signal, or selected part of a signal, that an output or inout port drives, and symbols whose connections all have a known direction | inside a worker, after the walk | with its worker |
| 3c | Symbol rules (including the two instance driver-conflict rules) | the file's complete table | symbol-rule diagnostics | inside a worker, after 3b | with its worker |
| 3e | Elaboration | every file, compiled together by slang | the width of each expression as instantiated, with the parameter overrides of each instance | once per run, after the last worker | yes, one slice per file (`cached_elaboration_sets`, `cached_elaboration_files`) |
| 3f | Second walk | what the default parameter values say of each generate arm of a file (kept in each worker's result; the arms above each instance are kept in its record) and the arms pass 3e elaborated | a new result for each file with a generate arm that the default parameter values judge the other way from the compilation; pass 3b is given the compilation's answer for those arms, and leaves out an instance or a write in an arm the compilation does not elaborate | only when a symbol rule is enabled, elaborated widths are on and some file has a generate construct; walks only the files with such an arm | yes, keyed as pass 3 with the answer for each arm added (`pipeline/arm_pass.py`); a file with nothing to change keeps its first key |
| 3g | Module walks under each combination | each module's lines, type parameters and defaults (kept in each worker's result) and the combinations of each module that pass 3e listed | a walk of the file for each (module, combination) whose integer parameter values differ from the defaults; only that module takes the values, and only the findings inside its lines are merged into the file's result; a finding already there is kept once; the default-walk findings of a module no combination has the defaults of are dropped | only when a symbol rule is enabled, elaborated widths are on and some module has a parameter; a module with more than 16 combinations, a combination with a value that is not an integer, or a compilation that stopped at its cap keeps the default walk and is named in the limits report | yes, keyed as pass 3 with the module and its values added (`pipeline/shape_pass.py`); a file with nothing to walk keeps its key |
| 4 | Merge | the results of every worker, cached or fresh | one table of module-level symbols and instances (no generate blocks, functions or packages), and a `ConnectionRecord` for every port of every instance | after the last worker has finished | no |
| 5 | Module rules | the merged table | cross-file diagnostics (connections, parameter overrides, duplicate and undefined modules, circular instantiation) | after the merge | no |
| 6 | Output | all diagnostics | severity overrides, sort, baseline filter, store record, report | after pass 5 | the run is recorded in the store |

What follows from the order:
- A **node rule** sees only the part of the file's table built so far, and no other file's modules.
- A **symbol rule** sees its own file's complete table. Other files contribute only packages and the ports of modules the file instantiates, through the registries, so it cannot see another file's signals or a module's body.
- A **module rule** sees every file's module-level symbols and every instance, and cannot see nested scopes.
- Symbol rules and module rules are the same kind of object (a `BaseSymbolRule` run by a `SymbolRuleRunner`). They sit in two runner instances built from `SYMBOL_RULE_CLASSES` and `MODULE_RULE_CLASSES`: the per-file instance runs inside each worker on that file's table, and the cross-file instance runs once after the merge on the merged table. A rule belongs to the cross-file instance when it needs another file's modules or ports (instance connections, parameter overrides, duplicate, undefined and circular modules).
- Workers do not wait for each other, because everything they need from other files is in the registries that passes 1 and 2 finish first. Pass 4 is the only point that waits for all of them.
- A fact about another file has to be added to a pre-scan (and to its cache-key part) to be usable in pass 3, or computed in pass 5 from the merged table. Adding it to the merge does not help a symbol rule, which has already run.
- The in-memory path (`analyze_trees`, used by tests) runs the same passes in the same order, sequentially, without the store, severity overrides or baseline. It raises on a tree with parse errors unless told to allow them, walks every tree in the package pre-scan, and round-trips each worker result through its stored form before the merge.

---

## 2. Decoupled Expression & Shape Resolution Architecture

```mermaid
graph TD
    subgraph ASTNodes ["pyslang Syntax Nodes"]
        CA["ContinuousAssignSyntax"]
        PA["BinaryExpressionSyntax (Assignment)"]
        VD["VariableDeclaratorSyntax (with Initializer)"]
        EXPR["Expression Nodes (Binary, Concat, Select, Literal)"]
    end

    subgraph ShapeResolution ["analysis/assignments/assignment_records.py"]
        CA --> R_ASSIGN["assignment_target_and_rhs()"]
        PA --> R_ASSIGN
        VD --> R_ASSIGN
        R_ASSIGN --> OUT_TGT["Target Node (LHS)"]
        R_ASSIGN --> OUT_RHS["Value Node (RHS)"]
        
        VD --> R_RANGE["declarator_packed_range()"]
        R_RANGE --> OUT_BOUNDS["(msb, lsb)"]
    end

    subgraph ScopeLayer ["scope.py & symbol.py"]
        OUT_BOUNDS --> SYM_DEF["Scope.define(name, msb, lsb)"]
        SYM_DEF --> SYM_OBJ["Symbol(name, msb, lsb)"]
        LOOKUP["Scope.lookup_hierarchical(name)"] --> SYM_OBJ
    end

    subgraph ExpressionEngine ["analysis/transfers/transfer_verdicts.py"]
        OUT_RHS --> EXPR_ENGINE{"AST Dispatch Evaluator"}
        EXPR --> EXPR_ENGINE
        
        EXPR_ENGINE -- "Parentheses" --> UNWRAP["unwrap_parentheses()"]
        EXPR_ENGINE -- "Identifier" --> LOOKUP
        EXPR_ENGINE -- "Concatenation" --> SUM_CONCAT["Sum Element Widths"]
        EXPR_ENGINE -- "Select / Slice" --> CALC_SLICE["Slice Width (M - L + 1)"]
        EXPR_ENGINE -- "Vector / Literal" --> LIT_WIDTH["Literal Bit Width"]
        EXPR_ENGINE -- "Shift (<<, >>)" --> SHIFT_WIDTH["Left Operand Width"]
        EXPR_ENGINE -- "Arithmetic (+, -, *)" --> NAT_WIDTH["capacity_verdict()"]
    end

    subgraph RuleConsumers ["Rule Implementations"]
        OUT_TGT --> NO_MISMATCH["assignment_stage2_rules.py"]
        OUT_RHS --> NO_MISMATCH
        SUM_CONCAT --> NO_MISMATCH
        LIT_WIDTH --> NO_MISMATCH

        OUT_TGT --> ARITH_TRUNC["assignment_stage2_rules.py"]
        NAT_WIDTH --> ARITH_TRUNC

        EXPR_ENGINE --> SHIFT_RANGE["shift_stage2_rules.py"]

        SYM_OBJ --> CONST_INDEX["constant_index_out_of_range.py"]
        CALC_SLICE --> CONST_INDEX
    end
```

---

## 3. Assignment Width & Truncation Evaluation Flow

```mermaid
flowchart TD
    Start(["Assignment Encountered"]) --> Resolve["assignment_target_and_rhs(ctx, node)"]
    
    Resolve --> CheckTarget{"Target has identifiable symbol?"}
    CheckTarget -- No --> Skip(["Skip Evaluation"])
    CheckTarget -- Yes --> TargetWidth["Get Target Width from Symbol (or Slice)"]

    TargetWidth --> CheckRHS{"Is RHS a direct arithmetic op (+, -, *)?"}
    
    CheckRHS -- Yes --> ArithFlow["assignment_stage2_rules.py"]
    ArithFlow --> NatWidth["evaluate_capacity(rhs shape)"]
    NatWidth --> CheckNat{"Target Width < Natural Width?"}
    CheckNat -- Yes --> ReportArith["Flag ARITHMETIC_RESULT_TRUNCATION<br/>(e.g., 8-bit wire = 8-bit * 8-bit)"]
    CheckNat -- No --> ArithOk(["No Truncation"])

    CheckRHS -- No --> SimpleFlow["assignment_stage2_rules.py"]
    SimpleFlow --> SimpleWidth["elaborated width of rhs"]
    SimpleWidth --> FoundWidth{"RHS width resolvable?"}
    FoundWidth -- No --> Skip
    FoundWidth -- Yes --> CompareWidths{"Target Width == RHS Width?"}
    CompareWidths -- Equal --> MatchOk(["Assignment Widths Match"])
    CompareWidths -- Different --> ReportMismatch["Flag ASSIGNMENT_WIDTH_MISMATCH"]
    ReportMismatch --> CheckLossy{"RHS Width > Target Width?"}
    CheckLossy -- Yes --> ReportTrunc["Also Flag ASSIGNMENT_TRUNCATION<br/>(Lossy Narrowing)"]
    CheckLossy -- No --> SafeExtension(["Safe Zero/Sign Extension Only"])
```

---

## 4. Constant Index Out of Range Verification Flow

`CONSTANT_INDEX_OUT_OF_RANGE` is judged by Stage 2. A constant bit-select, part-select or indexed part-select is checked against the width and range the compiler gives the selected vector in each elaborated instance, so a vector whose bounds come from a parameter is judged with the value each instance gives it. The check reads no declared width or bound from the `Symbol`.

- A select on an unpacked array element index is not part of this check.
- A select the compiler gives no width for is not judged and is reported as unjudged where the rule says so.
- `Symbol.msb` and `Symbol.lsb` remain for the walk-time analysis of which bits of a vector no write reaches (`resolvers/partial_drive.py`).

---

## 5. Why Assignments and Expressions Require Dedicated Subsystem Architecture

In Verilog and SystemVerilog (IEEE 1800-2023), expressions and assignments are not simple localized syntactic tokens; they obey complex semantic typing and context-dependent width rules. Treating them as ad-hoc logic inside individual rule classes creates subtle defects and maintenance bottlenecks:

### A. Context-Determined vs. Self-Determined Widths
- For shifts (`<<`, `>>`, `<<<`, `>>>`), the shift amount is self-determined; the result width follows the left operand after applicable context sizing. The query reports the independently recoverable left-operand width, not a fully elaborated assignment-context type.
- Conversely, binary arithmetic operations (`+`, `-`, `*`) are **context-determined**: when assigned to an LHS target or used in larger expressions, their bit width expands to match the largest operand or the target width.
- When an individual rule attempts to evaluate an expression width on its own, it easily conflates self-determined width with natural/contextual width, causing either false positives (e.g. flagging a valid sign-extension) or false negatives (e.g. missing product overflow).
- **Architecture Solution**: The elaborated design gives the language width of each expression, and `capacity_verdict` (`analysis/transfers/transfer_verdicts.py`) models the operation-specific bit-growth separately, so a rule never mixes the two.

### B. Multiple Value-Transfer Shapes (LHS & RHS)
Value transfer occurs across three fundamentally different syntax nodes:
1. Continuous assignments: `ContinuousAssignSyntax` (`assign a = b;`)
2. Procedural assignments: `BinaryExpressionSyntax` (`a <= b;`, `a = b;`)
3. Variable declarator initializers: `VariableDeclaratorSyntax` (`wire [7:0] p = a * b;`)

Furthermore, the target (LHS) can take multiple structural shapes:
- Simple identifier: `a = ...`
- Bit-select / part-select: `a[3:0] = ...`
- Indexed part-select: `a[idx +: 4] = ...`
- Concatenation / destructuring assignment: `{a, b} = ...`
- Struct / interface member select: `bundle.valid = ...`

When each lint rule parses these syntax patterns independently, coverage gaps inevitably occur (e.g. a width rule that checks continuous and procedural assignments but misses declarator initializers).
- **Architecture Solution**: `assignment_record` (`analysis/assignments/assignment_records.py`) standardizes the extraction of the targets and the right-hand side across all syntactic constructs, providing a single point of enforcement.
- **Assignment record**: one `AssignmentRecord` per assignment holds the kind, the written references with their write regions, the right-hand side, the driver and the statement; see section 7.

### C. Non-Zero and Descending Vector Bounds
RTL designs frequently declare buses with non-zero or ascending ranges:
```systemverilog
wire [10:5] x;
wire [0:7]  y;
```
If the semantic model only records a width of 6, an analysis of constant indexing (`x[6]`) will incorrectly treat valid indices as out of bounds (assuming `[5:0]`).
- **Architecture Solution**: `Symbol` carries explicit `msb` and `lsb`, populated during AST declarator walking and serialized through the SQLite store. A rule that judges a width or an index asks the elaborated design instead.

### D. Lexical Scope vs. Upward Resolution
Complex RTL constructs (such as `generate for` loops, unrolled procedural loops, and automatic functions) nest scopes. When rules evaluate expressions inside a child scope, looking only at the immediate scope fails to find module-level nets.
- **Architecture Solution**: `Scope.lookup_hierarchical` traverses the parent pointer chain, resolving outer declarations while preserving inner shadowing. It is the one name lookup: when the chain finds nothing it walks the chain again for `import pkg::*;` and `import pkg::name;` and looks in the package's own scope (`Scope.lookup_package_member`, which also serves `pkg::name`). `SymbolTable.lookup_from_scope` calls it, so the identifier resolver, the constant evaluator, the width estimators and the write regions all resolve an imported package constant or enum member the same way. Each scope shares the symbol table's package registry by reference.

---

## 6. Expression Typing, Arithmetic Capacity & Associative Spine Architecture

### A. Expression Query Taxonomy

The widths and signedness of expressions come from the elaborated design (stage 3e), not from an estimate over the syntax.
Each width site is judged against them in stage 2:

1. The language width and signedness of an operand and of a target are the ones the compiler gives, per combination of
   the parameter values of the instances that use the module.
2. The capacity of an arithmetic value (add and subtract use the maximum operand capacity, multiply sums operand
   capacities) is computed by `capacity_verdict` in `analysis/transfers/transfer_verdicts.py` from the shape of the
   expression and the elaborated widths of its leaves. Full-product capacity is a truncation policy, not the IEEE
   expression type. Addition carry-out is not estimated.

Unknown widths or signedness remain unknown. Assignment context must not be
used to fabricate an independently known operand width. Signedness casts
form self-determined boundaries; capacity is not propagated through them.
Compound assignments are excluded from plain value-transfer resolution. Explicit signedness casts, including the shifted operand, preserve intentional widening and signedness choices; narrowing remains diagnosable.
Queries over nested syntax walk iteratively, so a result does not depend on nesting depth, and use structural syntax kinds.

Parameter folding and concatenated targets are supported. General type casts,
subroutine return types, and wider operator coverage are not; they require
explicit context and type semantics, not token parsing.

### B. Architectural Decision: In-Place Iterative Unrolling vs. Dedicated Spine Subsystem

A primary design consideration is whether associative RTL structures (cascaded ternary multiplexers, multi-operand arithmetic spines, and wide bitwise/parity reduction trees) warrant an independent intermediate representation (IR) subsystem (such as an $N$-ary expression graph, flattened spine DAG, or lowered three-address intermediate format).

Verilinter adopts **in-place iterative unrolling directly within the syntax query layer** as its core architectural pattern. This design choice is governed by four principles:

1. **Zero Allocation and Traversal Overhead**:
   In-place unrolling traverses native `pyslang.syntax.SyntaxNode` pointers using iterative loops that end when the chain ends. Introducing a separate spine subsystem or intermediate lowering pass would require allocating intermediate AST wrapper nodes and managing secondary translation lifetimes across thousands of source files, adding runtime memory and garbage-collection overhead without diagnostic benefit.

2. **Preservation of Concrete Syntax Locality**:
   Lint rules and diagnostic reporters depend on exact CST node references, byte offsets, trivia tokens, and source manager locations to emit actionable diagnostics with precise line/column highlights and proposed auto-fixes. Transforming expressions into a detached intermediate spine representation strips away CST context, requiring complex back-mapping tables to trace an unrolled tap at index 48 back to its exact token span in source text.

3. **IEEE 1800 Semantic Conformance**:
   SystemVerilog specifies strict associativity rules (right-associativity for ternary `? :` and left-associativity for binary arithmetic and bitwise operators). In-place iterative unrolling evaluates nodes strictly in language-defined associativity order, preventing subtle semantic distortions, sign-extension discrepancies, or operand reordering bugs that can occur in generalized $N$-ary AST rewriters.

4. **Complexity Elimination ($O(1)$ Recursion Depth)**:
   By unrolling associative branches iteratively, call-stack recursion depth is reduced from $O(N)$ to $O(1)$. A 64-stage ternary multiplexer or 64-tap adder chain evaluates in a single stack frame with zero recursion risk, completely eliminating call-stack exhaustion and depth-bound truncation without architectural bloat.

#### Criteria for a Future Dedicated Expression Subsystem
A standalone Expression IR / Spine Subsystem would only be justified if Verilinter's scope expands into:
- **Symbolic Equivalence & Global Normalization**: e.g., re-associating non-adjacent constants across sub-expressions (`(a + 2) + 3` $\to$ `a + 5`), applying algebraic distributive laws, or canonical commutativity sorting.
- **Whole-Program SSA / Dataflow Modeling**: Inter-procedural value numbering, common subexpression elimination (CSE), or boolean satisfiability (SAT/SMT) bit-vector modeling.

For static linting, structural width checking, constant folding, and rule verification, in-place iterative unrolling is the strictly optimal, lowest-overhead, and highest-fidelity design.

---

## 7. Records: One Resolved Answer per Construct

A **record** is the single, resolved description of one construct (an assignment, an instantiation, a port connection), built once and read by every rule that needs it. Records are an official part of the architecture: when several rules need the same facts about a construct, the facts live in a record, not in each rule.

### A. Why records exist

A rule that takes a construct apart for itself reads whatever it needs and drops the rest. Two rules reading the same assignment through different helpers disagreed about its selectors, its concatenation members and its kind, and each disagreement was a family of false findings. A record fixes the answer in one place, so a correction reaches every rule at once.

### B. The records

| Record | Construct | Built by | Read by |
|---|---|---|---|
| `AssignmentRecord` (`semantic/models/assignment_record.py`) with `AssignmentTarget` | an assignment expression or a declarator initializer | `assignment_record(ctx, vnode)` in `analysis/assignments/assignment_records.py`, kept in the module cache | the width and signedness rules; the use-event extractor takes its driver and statement ids from the same builder |
| `AssignmentView` | the same construct, from syntax alone | `assignment_view(raw)` | the block-level rules, the FSM scan, the latch rule |
| `InstanceRecord` (`semantic/models/instance_record.py`) | a module instantiation, with the generate arms it sits in (`generate_arms`, named as the compilation names them) | `HierarchyInstantiationHandler` | the connection, parameter-override and driver-conflict rules |
| `PortConnection`, `ParameterOverride` | one connection or override of an instance | the extractors in `handlers/hierarchy_instantiation/` | through the `InstanceRecord` |
| `ConnectionRecord` (`semantic/models/connection_record.py`) | one port of an instance and what is connected to it | `resolve_connections` (`resolvers/connection_records.py`), after the merge | the width, signedness, unconnected-port, unknown-port and extra-positional rules; the unread-output, driver-conflict and style rules still pair ports themselves |

### C. What a record is

- **One builder.** A single function builds the record from the syntax and its context. No consumer builds a partial copy.
- **Read-only to consumers.** A rule reads the record and never edits it. Fields hold resolved facts: symbols found through the shared name lookup (`Scope.lookup_hierarchical`), widths, the write region of a target, the driver and statement it belongs to.
- **Two layers when the cache needs it.** A record that holds syntax nodes is rebuilt on every run and read by node rules. Symbol rules run on cached, cross-file data, so the facts they need (driver id, statement id, write region, branch signature) are copied into the use events by the same builder, and the two layers cannot disagree. A record that needs facts from more than one file is derived after the files are merged and is not stored in the cache.
- **A scope-free view where a rule has only a node.** The view and the record are built from the same code, so they cannot differ in kind, sides or written references.
- **Guarded.** Builders that descend a tree use the traversal guard and a depth ceiling (section 9).

### D. When to add a record

Add one when two or more rules need the same facts about a construct and each currently derives them, or when a family of false findings traces to rules deriving them differently. Do not add one for a fact a single rule uses.

The instance records (`InstanceRecord`, `PortConnection`, `ParameterOverride`) also read like a read-only mapping over their stored fields, through the base class `FieldsMapping` (`semantic/models/fields_mapping.py`). A subclass lists its stored fields in `_FIELDS`; an attribute that is not listed (the syntax node or the scope kept while a file is walked) is not part of the mapping. `get` returns the default for an unknown key and for a stored `None` when a default is passed.

### E. Adding or changing a record

1. Put the dataclass in `semantic/models/` and the builder next to the syntax queries it uses (or after the merge in `semantic/` if it needs several files).
2. Resolve names through the shared lookup only, and keep the builder the only place that does so for this construct.
3. Add a meta test, like `tests/meta/test_assignment_access_boundary.py`, that keeps the name-only accessors for the construct inside the builder's modules, so no consumer can read it around the record.
4. Move consumers onto the record one rule at a time, running the full precision workflow for each rule that moves.
5. If the record or its serialised form is stored, bump `ANALYZER_CACHE_VERSION` and update `STORAGE.md`.
6. Add a row to the table in B.

### F. The assignment record

`assignment_record(ctx, vnode)` (`analysis/assignments/assignment_records.py`) builds one `AssignmentRecord` per assignment expression or declarator initializer. It holds the kind (blocking, non-blocking, continuous, initializer, compound), one `AssignmentTarget` per written reference (a concatenation gives several, each with its `write_region`, the part of the symbol written), the right-hand side node, the enclosing driver and the statement id. `assignment_view(raw)` gives the same kind, sides and written references from the syntax alone; the record is built from the view. A meta test keeps `assignment_left`, `assignment_right` and `assignment_target_identifier_name` inside `access.py` and `assignment_records.py`.

---

## 8. Dependency Injection & Modular Subcomponent Architecture

Verilinter employs dependency injection (DI) across its analysis pipeline, walker, and AST handlers to enable isolated testing, mock backends, and decoupled extension:

### A. Pipeline & Storage Dependency Injection (`pipeline/engine.py`, with `pipeline/plan.py`, `pipeline/cache.py`, `pipeline/merge.py`, `pipeline/prescans.py`, and `pipeline/workers.py`)
`LintPipeline` accepts optional dependency injection in its constructor:
- `rule_runner`: Custom or filtered `RuleRunner` instance for syntax AST rules.
- `symbol_rule_runner`: Custom `SymbolRuleRunner` instance for per-file symbol table rules.
- `module_rule_runner`: Custom `SymbolRuleRunner` instance for cross-file module rules.
- `store`: Custom `AnalysisStore` or mock storage backend, decoupling analysis runs from physical SQLite database creation during unit tests.

Injected runners are executed identically across in-memory syntax trees (`analyze_trees`) and on-disk files (`analyze_paths`).

### A2. The command line (`cli/`)
`cli/` is the top layer: nothing in the package imports it, and it imports the pipeline, the configuration, the output formatters, the profiles and the limits report. `src/run_lint.py` is the entry point and hands `cli/run.py` its own `analyze` function, so a caller that replaces `run_lint.analyze` changes what the command runs. The pieces:
- `cli/arguments.py` builds the parsers of the lint command and of the `store` subcommand. The choices and help text of `--report` come from the registered reports.
- `cli/reports.py` holds the `Report` type and `build_reports()`, the explicit list of reports. A report names itself, renders an analysis, lists the `AnalysisNeed` values it asks the analysis to record (`vocabulary/runs/analysis_need.py`, passed through `analyze` to `pipeline_plan.plan_width_records`) and may supply the note a normal run writes.
- `cli/notes.py` holds the two kinds of `stderr` line: the ones written as soon as the analysis ends (traversal depth limits) and the ones a normal run writes after its output (the summary, the report notes).
- `cli/run.py` is the sequence: arguments, configuration, analysis, output, notes, exit code. `cli/config_args.py` merges the configuration file with the flags, and `cli/store_commands.py` runs the store maintenance commands.

### B. AST Walker Decoupling (`walker.py`)
`Walker` accepts injectable:
- `dispatch`: Custom `Dispatch` registry for routing AST nodes to handlers without modifying the global dispatch table.
- `vnode_factory`: Custom node factory/wrapper, allowing mock vnode generation in unit tests without module monkeypatching.

### C. Handler Subcomponent Decomposition (`handlers/`)
Complex AST handlers decompose disparate concerns into injectable strategy subcomponents:
- **`IdentifierNameHandler`**:
  - `StructuralReferenceFilter`: Configurable predicates to filter non-referential identifier tokens.
  - `SymbolResolver`: Looks a name up across lexical/package scopes, with injectable `qualifier_fn`, and returns a `Resolution` (resolved, unresolved as an implicit net, unresolved as undeclared, or unresolvable from this file). It does not change the symbol table.
  - `UnresolvedNameRecorder`: For a name with no declaration, creates the placeholder symbol that collects its uses in the enclosing module, package or subroutine scope and records an `UnresolvedReference` on `SymbolTable.unresolved_references`. `NO_IMPLICIT_NET` and `UNDECLARED_VARIABLE` read those references.
  - `UseEventContextExtractor`: Extracts access modes, driver blocks, and branch exclusivity signatures.
  - Hierarchical paths: a member reached through a path (`b.req`, `g.x`, `g[0].x`, `u.v.inner`, `top.p`, `$root.top.p`) is recorded against the member's symbol by `HierarchicalNameResolver` (`resolvers/hierarchical_resolver.py`). The identifier handler queues the path and the use on the `SymbolTable`, which applies the queue when the walk of the file ends, so a block, instance or module declared after its first use resolves. The first segment is a name visible from the scope (an instance or interface port), then a generate or procedural block label in the scope or around it, then a module name; each later segment is a block label or an instance; the member is looked up in that one scope, never in an enclosing one. Generate and named procedural blocks carry their label as the scope name. A path through a module declared in another file, or a struct variable's member select, is not followed.
- **`HierarchyInstantiationHandler`**:
  - `ParameterOverrideExtractor`: Extracts parameter overrides and computes style, accepting an injectable constant `evaluator`.
### D. Typed Context Frames & Ancestor Traversal (`walk/context.py`)
`Context` encapsulates immutable traversal state and provides typed context frames to eliminate untyped string-keyed dictionary communication between handlers and rules:
- **`ModuleFrame`**: Captures the enclosing module's raw AST, its asynchronous reset signals, and the registration of each driver block (`driver_registrations`: the id, location and kind a use event records for a block, worked out once for the block and read by its other identifier uses).
- **`ProceduralBlockFrame`**: Captures enclosing procedural block AST, precomputed sensitivity violations (`missing_sensitivity`), mixed-assignment triggers (`mix_trigger`), non-blocking write triggers, combinational classification (`is_comb`), and block-level asynchronous reset names (`async_reset_names`).
- **`CaseStatementFrame`**: Captures enclosing case statement AST and precomputed FSM transition models (`fsm_model`).
- **`iter_ancestors(include_self=True)`**: Traverses parent pointers directly from innermost to outermost, eliminating $O(D)$ list allocations and reversals while enforcing cycle immunity and `< 256` depth bounds.
- **`nearest(key, predicate)`, `collect(key, value_of)`, `collect_above(key, value_of)` and `fold(key, step, initial, include_self)`**: Ancestor questions answered once per context. A context keeps its answer for each `key`, so an identifier under a long chain of `if`/`else if` branches reads the answer of the context above it and does not walk to the root; the `enclosing_*` queries, the access-mode lookup and the nesting depth of a statement use them (`fold` builds a value from the root down, a depth for example, each context taking one step from the value above it). A `key` names the question and the predicate or value function depends on the vnode alone. The same walks stop on a cycle of contexts. A fact about a syntax node that is its own step up in front of the same fact about the node above it (the branch signature, the place in an else-if chain, the generate constructs above a node, the call a node is an argument of, whether a generate branch above it is switched off, kept for each scope the conditions are evaluated in) is kept per node by `chain_value` (`parser/_syntax_queries/node_chain.py`), one helper for all five. The nearest argument and the nearest invocation above a node are found once by `call_context` (`parser/_syntax_queries/call_context.py`), for the user-subroutine formal direction, the system-task output argument and the type-query argument, which take the module cache or a context as their cache argument.

### D. Resolvers: One Lookup Class per Area

A resolver is to a lookup what a record is to a construct (section 7): the one place that answers a question about names, so every rule that asks gets the same answer and a correction reaches all of them.

- **One question per resolver.** A resolver answers one kind of lookup: a name visible from a scope, a hierarchical name (`g.x`, `u.sig`), a module and its ports, a package member, the drivers and readers of a symbol. It returns a typed result, including the cases "not found" and "cannot be known from this file", and never changes the symbol table.
- **Injected, not reached for.** It takes the scope, the symbol table or a qualifier function through its constructor, and is created at the entry point of its area and passed down. Rules and helpers do not build their own, and do not call the scope's lookup methods directly where a resolver exists for the question.
- **Local to its area.** The resolver sits in the folder of the area that owns the question (`handlers/identifier_name/` for identifier occurrences, `analysis/expressions/` for the width and constant code). Code in another area uses the resolver through its public method, not the helpers behind it.
- **Pinned by a meta test.** `tests/meta/test_name_lookup_boundary.py` lists which files may call a lookup and, per area, which resolver they must use.

`SymbolResolver` is the resolver for identifier occurrences. The lookups that are still free functions or `Scope` and `SymbolTable` methods called from several places become resolvers area by area, each in its own change with the boundary and breadth tests first.

### E. Classifiers: One Result Shape for "What Does the Code State?"

A resolver answers "which declaration does this name mean?". A classifier answers the matching question about a property of a construct: "does the code state it, and what does it say?" The reset a clocked block applies, the clock it uses and the assignment style it follows are such properties. Without a shared shape, one query returns `"sync"`, another a tuple, another `None`, and `None` means both "the code says nothing" and "not applicable". A rule then compares a stated property with a silent one: a clocked block with no reset was once counted as a synchronous-reset block and reported as mixing reset styles with an asynchronous one.

- **One result type.** A classifier returns a `Classification` (`classifiers/classification.py`): a `Statedness` (`STATED`: the code says it here; `EXPANDED`: it says it in a macro body written elsewhere; `IMPLIED`: it does not say it, and what it does write, such as a sensitivity list, fixes it; `SILENT`: it says nothing; `UNSEEN`: something the analysis cannot see, such as an unresolved import or an unknown macro, may state it), the value for the stated cases, and the names the value rests on (`evidence`). `is_stated` is true for `STATED` and `EXPANDED`; `has_value` is also true for `IMPLIED`, for a caller that accepts a conclusion drawn from the code (a driver's kind), while a rule that compares what the author wrote reads `is_stated`. The type holds no syntax-library objects, so a rule can import it. `EXPANDED` and `UNSEEN` have no producer yet; the first classifier that can tell them apart fills them in.
- **One class of question per classifier.** Each classifier owns its own definition of "stated", written next to it: `classify_reset` (`classifiers/reset.py`: an edge signal other than the clock tested in the top-level condition, or a top-level test the module decides on) `classify_clock` (`classifiers/clock.py`: exactly one edge-qualified signal) `classify_block_kind` (`classifiers/block_kind.py`: a keyword states the kind of a driver block, a plain `always` implies it from its sensitivity list, and an `always` with only a delay has none) and `classify_assignment_style` (`classifiers/assignment_style.py`: the operator of a procedural assignment; a loop-header assignment counts iterations and a continuous `assign` is not procedural, so both are silent). A block with no edge, or with several edges that do not say which is the clock, is silent: a classifier never guesses.
- **Silent is an answer.** A rule compares stated values only. A silent block is not a member of any class, and it is kept (the symbol table holds the classification of every procedural block), so the absence stays visible to a later rule.
- **Evidence travels with the value.** The reset signals or the clock name come with the classification, so the rule that reports names what the report rests on.
- **Counting is not classifying.** A query that counts something (`edge_count_class` counts edge-qualified signals and returns `"sync"`, `"async"` or `None`) is named for what it counts and is not used to decide a property the code has to state. Only functions that return a `Classification` are named `classify_*`.
- **Pinned by a meta test and a breadth pair.** `tests/meta/test_classifier_boundary.py` lists which files may call each classifier and fails when a rule reads a bare count itself. Each classifier has breadth pairs that differ only in whether the property is stated.

### F. Reusing Traversals, Passes, and Derived Facts (and When to Separate)

Verilinter separates **discovering structure** (climbing parents, walking a subtree, scanning a container, resolving a scope, running a pipeline pass) from **deciding policy** (whether a construct violates a rule or plays a particular semantic role).

#### 1. Reuse the traversal; keep decisions on top of it
Before writing a new climb, scan, lookup, or pass, check whether the underlying walk or fact already exists and reuse the mechanism that matches the shape of the work:

| Traversal or computation shape | Preferred shared mechanism | Avoid |
|---|---|---|
| Upward climb during the AST walk (`Context` available) | `Context.nearest`, `collect`, `collect_above`, `fold`, or an existing frame (`ModuleFrame`, `ProceduralBlockFrame`, `CaseStatementFrame`) | Writing a raw `.parent` loop or `ctx.iter_ancestors()` per identifier or statement use |
| Upward climb over raw syntax nodes (pure syntax fact) | `chain_value` (`parser/_syntax_queries/node_chain.py`) backed by the module/file cache (e.g. `call_context`, `branch_exclusivity_signature`, `_generate_chain`, `_chain_info`) | Independent `while` loops that climb to the root for each sibling query |
| Downward subtree or container scan (`preorder`, module/block/table iteration) | Build a per-container index once in the module cache (e.g. `SubtreeAssignmentTargets`, `_module_identifier_index`, port/instantiation maps) and pass `cache`/`ctx` to callers | `for item in container: scan(container)` rescans or rebuilding the same subtree index per rule |
| Scope and name resolution | `Scope.lookup_hierarchical` / the area's resolver (`SymbolResolver`, `HierarchicalNameResolver`, `analysis/expressions/symbol_resolution.py`) | Hand-rolled `scope.parent` / `scope.imports` loops or per-rule duck-typed lookup wrappers |
| Multi-rule construct facts and properties | Records (`AssignmentRecord`, `InstanceRecord`, `ConnectionRecord`), classifiers (`classify_*`), or cached resolvers (`ExpressionTypeResolver`) | Re-extracting LHS/RHS, dimensions, reset/clock style, or types in each rule |
| Pipeline and elaboration passes | Attach a recorder to an existing pass with one shared visited set; gate costly passes on rule declarations | A second walk over the same trees or hierarchy with a fresh `seen` set |
| Repeated text parsing or buffer encoding | Bounded in-process memo keyed on the immutable input text/buffer | Calling `parse_text` or re-encoding whole source buffers inside per-node loops |

#### 2. Keep caching sound and wired through
- **Container-scoped `NodeCache` lifecycle:** Every top-level design container (`module`, `interface`, `program`, and `package`) owns a `NodeCache` (`caching/node_cache.py`) attached to `Context.node_cache`, the only place a context carries it. Always extract it via `extract_module_cache(ctx)` and read/write via `node_cache_get`/`node_cache_put` so node-identity pinning stays encapsulated. In streaming walks (`Walker.walk(..., on_node=...)`), `Walker` calls `NodeCache.close()` on container exit (and on exception unwind), dropping all entries and pinned syntax wrappers immediately and rejecting late writes.
- **Thread the cache through callers:** A memoized helper loses its benefit if a caller omits `cache`/`ctx` (for example on a report path or inside a helper that drops to uncached mode).
- **Key on every input the answer depends on:** Pure syntax facts may be cached per syntax node; scope-, parameter-, or genvar-binding-dependent answers must include their scope/binding in the key or stay separate from node-only memos.
- **Cache tags have one owner:** A tag names the question a cache entry answers. Create it with `cache_tag(name, __name__)` (`caching/tags.py`): the registry refuses a name that another module already owns, so two modules cannot read each other's answers. A tag a module builds from its own (for a scope or a mode) starts with the registered name and a colon. A bare string passed as a tag fails `tests/meta/test_cache_tags_registered.py`.
- **Keep cached values acyclic:** Never store a strong back-reference to the container cache or `Context` inside an object placed in the cache; a `cache -> value -> cache` cycle prevents reference counting from freeing the cache on container exit and pins syntax trees and width records across files until cyclic GC runs.
- **Avoid hidden quadratic work inside a cached step:** Caching a per-node step still scales quadratically if each step linearly scans a sibling list (`enumerate(items)` per `case` branch), copies an `O(depth)` tuple on every link, or re-evaluates all `n` enclosing conditions per candidate.

#### 3. When to keep things separate
Sharing is for **common discovery and identical facts**, not for collapsing distinct concepts into one tangled helper:

- **Distinct semantics or stop boundaries:** Two walks that inspect similar syntax kinds with different stop rules or meanings must remain separate decisions—even if they share a low-level structural descriptor underneath. Examples: structural branch exclusivity vs. parameter-evaluated branch activity; a direct-parent loop-header check vs. any enclosing loop header; searching only the enclosing module vs. searching module and package scopes.
- **Pure syntax vs. semantic interpretation:** Keep syntax-only discovery decoupled from scope resolution, constant evaluation, or rule policy so syntax facts stay reusable, testable in isolation, and safe to memoize per node.
- **Single-consumer or fixed-step checks:** Do not introduce a shared record, cache, or new traversal abstraction for a fact used by only one rule or for a bounded, constant-step parent check where indirection adds complexity without preventing duplication or growth.
- **Pipeline stage and cache-key boundaries:** Do not merge work across stages if doing so breaks worker independence, forces a whole-set dependency into per-file cache keys, or makes an optional pass run when no enabled rule needs it.
- **Rule ownership:** Rules consume shared records, resolvers, classifiers, and queries, but each rule retains its own policy decision and diagnostic wording.

#### 4. Verification practice
- **Equivalence:** Test that a memoized or shared query returns the exact same answer as an uncached traversal across a matrix of constructs (including nested, malformed, and boundary cases).
- **Growth and counts:** Pin linear scaling with shape tests (depth/size doubling checks) and update pipeline call-count tests when pass counts change.
- **Boundaries:** Keep the boundary meta tests (`test_ancestor_walk_boundary.py`, `test_name_lookup_boundary.py`, `test_classifier_boundary.py`, `test_recursion_source_boundary.py`) synchronized whenever a walk, lookup, or classifier site is added or consolidated.


### G. Layering: Imports Point Down

A module imports only from modules beneath it, so a lower level can be read, tested and changed without the levels above it. The folders read from the bottom up roughly as `vocabulary` (the value types that several levels name; it imports nothing else of the package, see below) and `caching` (the node-identity memo and its lifecycle; it imports nothing else of the package), `parser` (syntax kinds, types, pure queries; imports only `caching` and `vocabulary`) and `elaboration` (slang compilation, elaborated widths and recursion checks; imports only `vocabulary` and `pyslang`), `semantic` (scopes, symbols, records), `analysis` (semantic, expression-width and control-flow analysis built on `parser` and `semantic`: `assignments/`, `expressions/` and `structures/`), `constructs` (views of language constructs, built on the parser's queries), `classifiers` and `resolvers`, `walk` and `handlers`, `rules`, then `engine`, `workers` and `store`.

Where a module sits is decided by what it is about, and the layering follows from that: `parser/` holds syntax and questions of syntax only, infrastructure used by several folders has its own folder (the node cache in `caching/`, the keys that name source text in `source_keys/`, which imports nothing else of the package), and a module is not placed in `parser/` only because it takes a syntax node.

Some imports do not follow that direction; `tests/meta/test_layering_boundary.py` guards against them and fails on any new one:

- a dependency between two top-level folders that is not already listed (no folder cycle remains),
- an import of a private package (a segment starting with `_`) from outside the package that owns it (none remain),
- an import of a package module inside a function body to avoid a cycle (none remain),
- a star import (none remain),
- `walk` importing a handler module (none remain; `walk/dispatch.py` defines a `Handler` protocol and `handlers/register_handlers.py` injects `DefaultHandler`).

`tests/meta/test_import_cycles.py` also finds modules that import each other, directly or through others, inside a folder or across folders. A cycle through imports that run fails; a cycle that exists only through `TYPE_CHECKING` imports is allowed only where the test lists it, and the list only shrinks.

A value type that two or more folders name goes in `vocabulary/`, the lowest level: enums, frozen records, named tuples, `TypedDict`s and constants, with no function and no import from the package, at runtime or for an annotation (`tests/meta/test_vocabulary_admission.py`). `Location` and `Expansion` (where a record or a finding points) live there, so `semantic/` names nothing above it (`tests/meta/test_semantic_names_no_classifier.py`). A type that one folder alone uses stays in that folder with its logic, and a type with behavior (a `@classmethod` constructor, a method that computes) stays with the behavior. Import a type from the module that defines it; the package re-exports nothing. Its modules sit in two subfolders: `findings/` (severity, confidence, claim, category, profile, location) and `symbols/` (symbol, scope, storage kinds, port direction and binding style).

A view of a construct (`constructs/`, for example `CaseStatementView`) takes one syntax node and answers the questions about it in one place. It holds only the node, reads each fact when asked, and gets it from the query function, so the logic and its caching stay in the query modules; it returns `None` for any other node. A rule that reads several facts of one construct uses the view; a rule that asks one fact keeps calling the function.

A view is distinct from a **handler** (`handlers/`):

- **View (`constructs/`):** A passive, read-only reader constructed on demand for one raw `SyntaxNode`. It inspects what is inside that construct (`CaseStatementView` exposes `selector`, `items`, `has_default`, `qualifier`, `has_overlapping_items`, `pragmas`), holds no traversal state, and never touches `Context`, scopes, or `SymbolTable`. It sits directly above `parser/`.
- **Handler (`handlers/`):** An active AST-walk hook (`BaseHandler` subclasses listed in `HANDLER_MAPPINGS`) invoked automatically by `Walker` as it enters and exits nodes. It controls child traversal (`children`), pushes scopes or typed frames onto `Context` (`update_context`), and mutates `SymbolTable` (`on_exit` / symbol recording)—for example, `CaseStatementHandler` pushes `CaseStatementFrame` (carrying the `FsmModel`) onto `Context` and appends the model to `module_scope.fsm_models`. A handler or rule may call a view, but a view never runs the walk or updates shared state.

Code that needs something from a higher level moves the thing down to a level both can import, or receives it as an argument or a protocol. The lists in the test only shrink: a change that removes an import lowers its entry.

---

## 9. Recursion, Cycles and Termination

Verilinter runs on any legal input without reaching a bound: the same logic gives the same findings at any nesting depth. A walk over a structure ends because the structure ends or because each item is visited once, not because of a counter. A counter that changes a result would show up as "nothing there", which a rule reads as a fact about the design, so such a bound is a defect. Only a walk fed by a design that can have no end stops at a limit (section C), and it says so.

### A. The Hazard: Wrapper Address Recycling

The Python wrappers around `pyslang` syntax nodes and tokens are created on the fly at the C++/Python boundary.

```
       [Parent Node]
       /           \
[Child 1: PyObject 0x1000]   [Child 2: PyObject 0x1000]
(enters, exits, garbage collected) -> (allocated at recycled address 0x1000!)
```

A walk that remembers nodes by `id(node)` and does not keep the node itself can mistake a new wrapper for one it has met:

- Child 1 is processed and goes out of scope, so Python frees its address.
- The allocator hands the same address to Child 2's wrapper.
- The walk finds the address in its record, reports a cycle that does not exist, and skips Child 2. The result is a finding that is missing for no visible reason.

Every record of visited nodes therefore holds the nodes themselves, so an address cannot be reused while the record lives (`VisitedOnce`, the active map of `run_descent`, the `seen` map of `ast_descendants_iter`). A record that holds only ids is wrong.

### B. The Mechanisms

All of them live in `src/pkg/parser/traversal/`. Each costs heap memory and not call stack, so nesting depth never needs a larger Python stack.

| Need | Mechanism | How it ends |
|---|---|---|
| A recursive query that returns a value (a width, a constant, a type) | A generator function marked `@iterative(node_arg, default)`. Where it would call itself it writes `result = yield query.descend(arguments)`. `run_descent` keeps the pending calls on a list. | Each call ends when its generator returns. A node that the same query is already working on higher in the same descent answers the query's default and records a `cycle_detected` event. |
| A search down a tree | `preorder(root, children)`: parents before children, children in source order. `children(node)` is also where a walk is told not to enter a subtree. | The tree ends. A node reached twice is yielded once. |
| All descendants of a node | `ast_descendants_iter(root, stop_at, max_depth)`: an explicit stack. | The tree ends. A depth limit applies only when a caller passes `max_depth`, and the walk then records a `max_depth` event where it cuts. |
| A walk up parents or along a chain (a qualified name, an import chain, a scope chain) | A loop with a `VisitedOnce` record, or `chain_value` for a pure-syntax fact kept per node. | The root, or the first node seen twice. |
| A graph of modules or signals | Visited and in-progress marks per node (`CIRCULAR_MODULE_INSTANTIATION`, `COMBINATIONAL_LOOP`). | Every node is visited once. A cycle is a result of the rule, not a truncation. |

`traversal_guard.py` also defines `ActivePath`, `@guarded_traversal` and `@guarded_generator`: decorators that track the path of nodes being worked on, answer a default past a depth limit, and answer a default on a cycle. No query in `src/pkg/` uses the decorators. They are a safety net for code that cannot use a mechanism above, and new code does not rely on `max_depth` to be correct.

### C. Sources Fed by the Design

A design can be written so that a walk over it never ends. Each of these stops at a limit that comes from the source of the problem and shows the user a result.

| Source | Where | How it stops |
|---|---|---|
| The instance hierarchy under a real top, as slang elaborates it | `elaboration/width_walker.py`, `elaboration/recursion_check.py` | One instance body is visited at a time (a single `visit` of the whole root overflows the native stack on an endless design, which no `try` catches). The walk stops at slang's own instance depth limit. One body is walked per module and distinct set of parameter values, and parameters that cannot change a width are left out of that key (`combos/parameter_invariance.py`). A module with more than 10,000 distinct bodies is listed in the analysis limits report, never dropped silently, and so are a module with sites to judge but no elaborated instance (every instantiation of it sits in a generate branch the design does not select; `elaboration/limits/not_elaborated_modules.py`) a place in an elaborated module that no instance holds, and a place outside every module (`elaboration/limits/skipped_places.py`); the report is written by `cli/limits_text.py` from `elaboration/limits/analysis_limits.py`, kept apart from the diagnostics, and the widths that depend on its skipped bodies are marked limited (`elaboration/limits/effects.py`, `ParameterFlow.limit_reach`) and resolve to `WidthSource.LIMITED`, with no estimate in their place, whether the record of its file or the record of the whole file set reaches the cap. |
| Elaboration that slang runs to answer a question | `elaboration/recursion_check.py` | slang's own limits (instance depth, generate steps, constant-evaluation steps and depth). Verilinter reads slang's error. |
| Generate loops and parameter expressions that never converge | `analysis/generate/loops.py`, `analysis/expressions/constant_evaluation.py` | A loop that runs past 256 iterations, or more than 1,024 combined genvar bindings, gives `None`, which callers read as "cannot be known" and not as a value. A write index that is a straight line in the loop variable is read from the loop header (`analysis/generate/affine.py`) and does not need the loop listed. |
| Import and package chains that loop | `semantic/scope.py`, the package resolver | A visited set per lookup. The name is unresolved. |
| Include and macro expansion that never ends | slang's preprocessor | slang's include and macro depth limits. The error is shown as a `PARSER_ERROR`. |

### D. Sources Fed by the Structure

Nested expressions, blocks, generate blocks, scopes and ternary or arithmetic chains of any length are legal input. A query over them gives the same answer at 10 levels and at 900 levels, and records no truncation event. Wide chains that real designs contain (a 64-way priority ternary, a 17-term address sum, a 66-input parity XOR, 20 levels of nested protocol `if` blocks) are ordinary cases of this, not limit cases.

### E. Truncation Telemetry

An event is recorded when a walk stops on something other than the end of its structure. `TruncationEvent` (`traversal_guard.py`) holds `query_name`, `file`, `line`, `col`, `depth`, `limit` and `reason` (`max_depth` or `cycle_detected`), and serializes with `.to_dict()`.

1. **Collection.** `collect_truncations` stores events in context-local variables, so there is no lock and no cost when no collector is active. A collector keeps at most 1,000 events.
2. **Location.** The location of an event comes from the node's own location, or from the source manager of the tree being analyzed.
3. **Pipeline.** `lint_single_tree` collects the events of one file in its worker. They travel in `WorkerResult.truncations` and the merge step concatenates them in input order into `AnalysisResult.truncations`.
4. **Output.** Events go to `stderr`, so JSON and SARIF on `stdout` stay machine-readable. Without `-v` a run prints one line:
   ```text
   warning: analysis depth limit reached for N AST traversal(s); rerun with -v/--verbose for details
   ```
   With `-v` it prints one line per event:
   ```text
   warning: [TRUNCATION] cycle_detected reached during query 'evaluate_constant_expression' at top.sv:45:12 (depth=3, limit=0)
   ```

A truncation event on a legal design is a defect to fix, not a limit to raise. An event with reason `cycle_detected` comes from a structure that loops back, which a parsed design does not produce.

### F. How This Is Enforced

- `tests/meta/test_recursion_and_depth_hygiene.py`: every direct self-recursive function (including a query that recurses through `descend`) carries a guard decorator or a depth check.
- `tests/meta/test_indirect_recursion.py`: the same guard rule for a call cycle that runs through several modules, an instance method, a function used as a value, a table of functions or a constructor call, found in a call graph over the whole package.
- `tests/meta/test_loop_reasons.py`: lists every `while` loop and every `for ... in range(...)` loop of `src/pkg` (per file, by header, with its count) with the reason it ends: a chain or stream with an end, a visited set, a worklist that empties, rounds bounded by a quantity of the input, or a scalar loop over text or numbers. A loop that is not listed fails, whatever its test says, so a test with `<`, `>` or `len(` is not taken for a bound.
- `tests/meta/test_recursion_source_boundary.py`: lists every file that walks slang's elaborated hierarchy. A new one fails until it is listed, so each new source gets a stated way to end and a test that reaches it. It also checks that the connection walk stops at slang's instance depth limit.
- `tests/meta/test_decorator_allowlist.py`: lists the decorators in use and the file and count of every `@iterative` query, so a new recursive query is added on purpose.
- `tests/meta/test_ancestor_walk_boundary.py`: lists every walk up from a node.
- `tests/stress/test_*_depth_findings.py`: the same logic at 10 to 900 levels gives the same findings, with no truncation event.
- `tests/stress/test_endless_inputs.py`, `test_endless_parameter_trees.py` and `test_ast_cyclical_stress.py`: a design that never ends finishes within a time budget with a result the user can see.

---

## 10. MVP Supported RTL Subset, Semantic Capabilities & Known Limitations

Verilinter focuses on everyday synthesizable RTL correctness across Verilog-2001 and SystemVerilog (IEEE 1364-2001 and IEEE 1800-2023). This section defines the supported constructs, semantic analysis boundaries, and explicitly deferred post-MVP capabilities.

### A. Supported RTL Subset
1. **Modules & Hierarchy**:
   - ANSI and non-ANSI port declarations (`input`, `output`, `inout`, `ref`).
   - Sized, packed, and unpacked port lists with direction, packed dimension, scalar type width, and signedness inheritance across comma-separated ANSI ports; explicit direction/type declarations start new groups.
   - Positional and named module instantiations (`.port(net)`, `.*`).
   - Parameterized instantiations with named (`#(.WIDTH(16))`) and ordered (`#(16)`) overrides.
   - Circular instantiation graph analysis (`CIRCULAR_MODULE_INSTANTIATION`).
2. **Declarations & Types**:
   - Synthesizable 4-state and 2-state nets and variables: `wire`, `tri`, `reg`, `logic`, `bit`, `int`, `integer`.
   - Packages (`package ... endpackage`), package imports (`import pkg::*;`, `import pkg::item;`), and explicit scope qualifiers (`pkg::item`).
   - Subroutines: tasks and functions with formal port direction tracking (`input`, `output`, `inout`, `ref`) propagating write semantics to actual call arguments.
   - Distinct child scopes for functions, tasks, `for` loops, generate blocks, and aggregate typedefs (`typedef struct/union`).
3. **Procedural Logic**:
   - Synthesizable procedural blocks: `always`, `always_comb`, `always_ff`, `always_latch`.
   - Continuous assignments (`assign`) and procedural blocking (`=`) vs. non-blocking (`<=`) assignments.
   - Generate constructs: `if generate`, `case generate`, and `for generate` with named blocks and label checking.

### B. Expression & Width Inference Boundaries ("Known vs. Known")
To prevent false alarms without requiring a full SystemVerilog elaboration simulator, Verilinter's expression engine operates under a strict "known vs. known" philosophy:
- **Evaluated Shapes**:
  - Direct identifiers, sized vector literals (`4'b1010`, `8'hFF`), unsized integer literals (`0`, `15`), and unbased unsized literals (`'0`, `'1`).
  - Bit-selects (`vec[idx]`), constant part-selects (`vec[7:0]`), and indexed part-selects (`vec[i*4 +: 4]`, `vec[i*4 -: 4]`).
  - Replications (`{4{a}}`) and multi-member concatenations (`{a, b, 4'd0}`).
  - Binary arithmetic expressions (`+`, `-`, `*`) with arithmetic-capacity estimation (see section 6); addition carry-out is not estimated.
  - Sliced and multidimensional packed/unpacked array targets (`AssignmentTarget`).
  - Relational and equality comparisons (`==`, `!=`, `<`, `<=`, `>`, `>=`, `===`, `!==`, `==?`, `!=?`).
- **Safe Skips**:
  - Complex runtime subroutine return expressions, dynamic user-defined type conversions, and deeply nested unsupported operators are safely skipped when widths cannot be statically established, rather than guessing or fabricating widths.

#### Two constant folders
- `analysis/expressions/literal_folding.py` folds an expression made of literals alone, with no scope. `CONDITIONAL_CONSTANT_EXPRESSION` uses it, and a name is never folded.
- `analysis/expressions/constant_evaluation.py` folds against the default value of each parameter. It is a structural helper for the default design (write regions, generate branches and loops, loop bounds, parameter overrides). A rule about a width, a sign, a constant value or a case item asks the elaborated design of each instance and never imports it. `tests/meta/test_constant_evaluation_boundary.py` lists the modules that may import it; the list of modules still to be deleted only shrinks. The declared bound fields of a symbol (`msb`, `lsb`) are values at the default parameters; `tests/meta/test_declared_width_boundary.py` lists the modules under `rules/` and `resolvers/` that read them, split into registered Stage 1 structural analyses and modules still to be migrated to the elaborated design, and the second list only shrinks.

### C. FSM & Sequential Analysis Boundaries
1. **One- and Bounded Two-Process Synthesizable FSMs**:
   - Verilinter recognizes one-process state cases and direct module-sibling two-process machines with an unambiguous `state <= next_state` link. `CaseStatementHandler` and `ModuleDeclarationHandler` pre-index module procedural writers once per module and attach each resolved `FsmModel` to the context's case frame (`ctx.case_frame.fsm_model`) and to `module_scope.fsm_models`, recording the linked sequential block, next-state variable, legal case values, structural transitions with conditional guards, and async reset coverage. Unsupported or ambiguous two-process correlations are skipped.
   - Validates missing defaults (`MISSING_DEFAULT_ON_STATE_CASE`), and async reset coverage (`MISSING_STATE_REGISTER_RESET`).
2. **Clock & Reset Safety**:
   - Edge-qualified sensitivity list analysis (`MULTI_CLOCK_PROCEDURAL_BLOCK` flags multiple clocks or duplicate edges).
   - Datapath vs. reset isolation (`ASYNC_RESET_AS_DATA` flags async resets sampled in datapath logic).
   - Reset style consistency (`NO_MIXED_RESET_STYLE` flags mixed async/sync resets across a module).
   - Async reset value deterministic safety (`ASYNC_RESET_XZ_VALUE` flags X/Z values in reset branches).

### D. Explicitly Deferred Capabilities (Post-MVP Scope)
The following capabilities require deeper semantic modeling or additional policy and remain deferred beyond the MVP:
1. **Clock Domain Crossing (CDC)**:
   - Synchronizer flop chain depth analysis, domain propagation across hierarchy, and metastability settling logic.
2. **FSM Transition Proofs**:
   - The structural FSM model supports bounded two-process correlation, but does not establish complete guarded transition feasibility, reset-rooted reachability, or intentional terminal-state policy. Unreachable and trap-state diagnostics remain deferred.
3. **General Active-Low Polarity Inference**:
   - Inferring intended active-low polarity purely from datapath boolean usage outside edge-qualified sensitivity lists.
4. **Dynamic Verification & Simulation Scheduling**:
   - Evaluating concurrent assertions (`assert property`), randomize calls, covergroups, and simulation event scheduling races (these constructs are flagged or banned by RTL-subset rules rather than evaluated).




