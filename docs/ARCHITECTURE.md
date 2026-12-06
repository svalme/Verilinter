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

    subgraph QueryEngine ["4. Decoupled Query Engine (_syntax_queries/)"]
        Symbols --> RuleDispatch["Rule Walker Dispatch"]
        RuleDispatch --> Shapes["assignment_records.py<br/>assignment_target_and_rhs()"]
        RuleDispatch --> ExprEngine["width_estimators.py<br/>simple_expression_width_and_signed()<br/>natural_expression_width_and_signed()"]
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
| 3w | File width record | the file and the package files, compiled together by slang | the width and signedness slang gives each expression of the file at the module's default parameters (enum members, casts, typedef-typed names, package constants and functions); the record also notes how the type of a named constant came about (written, supplied by the language, or taken from its value); the walk rules ask one expression type resolver (`resolvers/expression_type_resolver.py`), which checks the record before running the estimator for a self-determined expression (a name, select, concatenation, cast or call), keeps the estimator for an operator expression and an unsized literal, gives a constant whose type came from its value no width, and caches resolved types per expression in the module cache so sibling rules share one result | inside a worker, before the walk, for a file with no valid cache row; the walk rules read it through the global scope | not stored; a file's cached result already reflects it, and its cache key includes the package files' contents |
| 3a | Walk with node rules | the file as it is built | the file's symbol table; node-rule diagnostics | inside a worker | with its worker |
| 3b | Instance effects | the walked table, the module-port registry, the scope each instance sits in | a write event owned by the instance on each signal, or selected part of a signal, that an output or inout port drives, and symbols whose connections all have a known direction | inside a worker, after the walk | with its worker |
| 3c | Symbol rules (including the two instance driver-conflict rules) | the file's complete table | symbol-rule diagnostics | inside a worker, after 3b | with its worker |
| 3e | Elaboration | every file, compiled together by slang | the width of each expression and of each instance port connection as instantiated, with the parameter overrides of each instance | once per run, after the last worker | yes, one record per file set (`cached_elaboration`) |
| 4 | Merge | the results of every worker, cached or fresh | one table of module-level symbols and instances (no generate blocks, functions or packages), and a `ConnectionRecord` for every port of every instance | after the last worker has finished | no |
| 5 | Module rules | the merged table | cross-file diagnostics (connections, parameter overrides, duplicate and undefined modules, circular instantiation) | after the merge | no |
| 6 | Output | all diagnostics | severity overrides, sort, baseline filter, store record, report | after pass 5 | the run is recorded in the store |

What follows from the order:
- A **node rule** sees only the part of the file's table built so far, and no other file's modules.
- A **symbol rule** sees its own file's complete table. Other files contribute only packages and the ports of modules the file instantiates, through the registries, so it cannot see another file's signals or a module's body.
- A **module rule** sees every file's module-level symbols and every instance, and cannot see nested scopes.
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

    subgraph ShapeResolution ["shapes.py"]
        CA --> R_ASSIGN["assignment_target_and_rhs()"]
        PA --> R_ASSIGN
        VD --> R_ASSIGN
        R_ASSIGN --> OUT_TGT["Target Node (LHS)"]
        R_ASSIGN --> OUT_RHS["Value Node (RHS)"]
        
        VD --> R_RANGE["declarator_packed_range()"]
        R_RANGE --> OUT_BOUNDS["(msb, lsb)"]
    end

    subgraph ScopeLayer ["scope.py & symbol.py"]
        OUT_BOUNDS --> SYM_DEF["Scope.define(name, bit_width, msb, lsb)"]
        SYM_DEF --> SYM_OBJ["Symbol(name, width, signed, msb, lsb)"]
        LOOKUP["Scope.lookup_hierarchical(name)"] --> SYM_OBJ
    end

    subgraph ExpressionEngine ["width_estimators.py"]
        OUT_RHS --> EXPR_ENGINE{"AST Dispatch Evaluator"}
        EXPR --> EXPR_ENGINE
        
        EXPR_ENGINE -- "Parentheses" --> UNWRAP["unwrap_parentheses()"]
        EXPR_ENGINE -- "Identifier" --> LOOKUP
        EXPR_ENGINE -- "Concatenation" --> SUM_CONCAT["Sum Element Widths"]
        EXPR_ENGINE -- "Select / Slice" --> CALC_SLICE["Slice Width (M - L + 1)"]
        EXPR_ENGINE -- "Vector / Literal" --> LIT_WIDTH["Literal Bit Width"]
        EXPR_ENGINE -- "Shift (<<, >>)" --> SHIFT_WIDTH["Left Operand Width"]
        EXPR_ENGINE -- "Arithmetic (+, -, *)" --> NAT_WIDTH["natural_expression_width_and_signed()"]
    end

    subgraph RuleConsumers ["Rule Implementations"]
        OUT_TGT --> NO_MISMATCH["no_assignment_width_mismatch.py"]
        OUT_RHS --> NO_MISMATCH
        SUM_CONCAT --> NO_MISMATCH
        LIT_WIDTH --> NO_MISMATCH

        OUT_TGT --> ARITH_TRUNC["arithmetic_result_truncation.py"]
        NAT_WIDTH --> ARITH_TRUNC

        EXPR_ENGINE --> SHIFT_RANGE["shift_amount_out_of_range.py"]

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
    
    CheckRHS -- Yes --> ArithFlow["arithmetic_result_truncation.py"]
    ArithFlow --> NatWidth["natural_expression_width_and_signed(rhs)"]
    NatWidth --> CheckNat{"Target Width < Natural Width?"}
    CheckNat -- Yes --> ReportArith["Flag ARITHMETIC_RESULT_TRUNCATION<br/>(e.g., 8-bit wire = 8-bit * 8-bit)"]
    CheckNat -- No --> ArithOk(["No Truncation"])

    CheckRHS -- No --> SimpleFlow["no_assignment_width_mismatch.py"]
    SimpleFlow --> SimpleWidth["simple_expression_width_and_signed(rhs)"]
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

```mermaid
flowchart TD
    IdxStart(["Select Expression Encountered: a[...]"]) --> ScopeLookup["Scope.lookup_hierarchical(a)"]
    ScopeLookup --> SymFound{"Symbol 'a' Found?"}
    SymFound -- No --> IdxSkip(["Skip Check"])
    SymFound -- Yes --> CheckRange{"Symbol has msb and lsb?"}

    CheckRange -- "Yes (e.g. [10:5])" --> NonZeroBounds["Min = min(msb, lsb)<br/>Max = max(msb, lsb)"]
    CheckRange -- "No (bit_width only)" --> ZeroBasedBounds["Min = 0<br/>Max = bit_width - 1"]

    NonZeroBounds --> CheckSelectType{"Select Type"}
    ZeroBasedBounds --> CheckSelectType

    CheckSelectType -- "Bit-Select a[N]" --> CheckBit{"Constant index N in [Min, Max]?"}
    CheckBit -- In Bounds --> BitOk(["Valid Bit Index"])
    CheckBit -- Out of Bounds --> FlagBit["Flag CONSTANT_INDEX_OUT_OF_RANGE<br/>(Index N outside [Min:Max])"]

    CheckSelectType -- "Part-Select a[M:L]" --> CheckSlice{"Constant M and L both in [Min, Max]?"}
    CheckSlice -- In Bounds --> SliceOk(["Valid Part-Select Slice"])
    CheckSlice -- Out of Bounds --> FlagSlice["Flag CONSTANT_INDEX_OUT_OF_RANGE<br/>(Slice [M:L] outside bounds)"]

    CheckSelectType -- "Indexed a[base +: W]" --> CheckWidth{"Constant width W <= bit_width?"}
    CheckWidth -- Valid Width --> IdxPartOk(["Valid Width"])
    CheckWidth -- Width Exceeds --> FlagWidth["Flag CONSTANT_INDEX_OUT_OF_RANGE<br/>(Width W exceeds signal width)"]
```

---

## 5. Why Assignments and Expressions Require Dedicated Subsystem Architecture

In Verilog and SystemVerilog (IEEE 1800-2023), expressions and assignments are not simple localized syntactic tokens; they obey complex semantic typing and context-dependent width rules. Treating them as ad-hoc logic inside individual rule classes creates subtle defects and maintenance bottlenecks:

### A. Context-Determined vs. Self-Determined Widths
- For shifts (`<<`, `>>`, `<<<`, `>>>`), the shift amount is self-determined; the result width follows the left operand after applicable context sizing. The query reports the independently recoverable left-operand width, not a fully elaborated assignment-context type.
- Conversely, binary arithmetic operations (`+`, `-`, `*`) are **context-determined**: when assigned to an LHS target or used in larger expressions, their bit width expands to match the largest operand or the target width.
- When an individual rule attempts to evaluate an expression width on its own, it easily conflates self-determined width with natural/contextual width, causing either false positives (e.g. flagging a valid sign-extension) or false negatives (e.g. missing product overflow).
- **Architecture Solution**: A single query layer (`width_estimators.py`) explicitly distinguishes `simple_expression_width_and_signed` (which only resolves self-determined, invariant widths) from `natural_expression_width_and_signed` (which models operation-specific bit-growth).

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
- **Architecture Solution**: `assignment_records.assignment_target_and_rhs` standardizes the extraction of target and RHS across all syntactic constructs from the assignment record, providing a single point of enforcement.
- **Assignment record**: one `AssignmentRecord` per assignment holds the kind, the written references with their write regions, the right-hand side, the driver and the statement; see section 7.

### C. Non-Zero and Descending Vector Bounds
RTL designs frequently declare buses with non-zero or ascending ranges:
```systemverilog
wire [10:5] x;
wire [0:7]  y;
```
If the semantic model only records scalar `bit_width = 6`, rules checking constant indexing (`x[6]`) will incorrectly flag valid indices as out-of-bounds (assuming `[5:0]`).
- **Architecture Solution**: `Symbol` carries explicit `msb` and `lsb` alongside `bit_width`, populated during AST declarator walking and serialized through the SQLite store.

### D. Lexical Scope vs. Upward Resolution
Complex RTL constructs (such as `generate for` loops, unrolled procedural loops, and automatic functions) nest scopes. When rules evaluate expressions inside a child scope, looking only at the immediate scope fails to find module-level nets.
- **Architecture Solution**: `Scope.lookup_hierarchical` traverses the parent pointer chain, resolving outer declarations while preserving inner shadowing. It is the one name lookup: when the chain finds nothing it walks the chain again for `import pkg::*;` and `import pkg::name;` and looks in the package's own scope (`Scope.lookup_package_member`, which also serves `pkg::name`). `SymbolTable.lookup_from_scope` calls it, so the identifier resolver, the constant evaluator, the width estimators and the write regions all resolve an imported package constant or enum member the same way. Each scope shares the symbol table's package registry by reference.

---

## 6. Expression Typing, Arithmetic Capacity & Associative Spine Architecture

### A. Expression Query Taxonomy

The expression query layer separates three questions:

1. `simple_expression_width_and_signed` resolves value-transfer widths for
   identifiers, literals, selects, concatenations, shifts, ternaries, and
   width-preserving `$signed`/`$unsigned` casts. Direct arithmetic stays out
   of this query to preserve assignment-rule diagnostic ownership.
2. `expression_width_and_signed` resolves arithmetic operand width before
   assignment context: `+`, `-`, and `*` use the maximum operand width.
   This is also used at cast boundaries and for ternary branches.
3. `natural_expression_width_and_signed` estimates arithmetic capacity
   recursively: add/subtract use the maximum operand capacity and multiply
   sums operand capacities. Full-product capacity is a truncation policy,
   not the IEEE expression type. Addition carry-out is not estimated.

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
| `InstanceRecord` (`semantic/models/instance_record.py`) | a module instantiation | `HierarchyInstantiationHandler` | the connection, parameter-override and driver-conflict rules |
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

### E. Adding or changing a record

1. Put the dataclass in `semantic/models/` and the builder next to the syntax queries it uses (or after the merge in `semantic/` if it needs several files).
2. Resolve names through the shared lookup only, and keep the builder the only place that does so for this construct.
3. Add a meta test, like `tests/meta/test_assignment_access_boundary.py`, that keeps the name-only accessors for the construct inside the builder's modules, so no consumer can read it around the record.
4. Move consumers onto the record one rule at a time, running the full precision workflow for each rule that moves.
5. If the record or its serialised form is stored, bump `ANALYZER_CACHE_VERSION` and update `STORAGE.md`.
6. Add a row to the table in B.

### F. The assignment record

`assignment_record(ctx, vnode)` (`assignment_records.py`) builds one `AssignmentRecord` per assignment expression or declarator initializer. It holds the kind (blocking, non-blocking, continuous, initializer, compound), one `AssignmentTarget` per written reference (a concatenation gives several, each with its `write_region`, the part of the symbol written), the right-hand side node, the enclosing driver and the statement id. `assignment_view(raw)` gives the same kind, sides and written references from the syntax alone; the record is built from the view. A meta test keeps `assignment_left`, `assignment_right` and `assignment_target_identifier_name` inside `access.py` and `assignment_records.py`.

---

## 8. Dependency Injection & Modular Subcomponent Architecture

Verilinter employs dependency injection (DI) across its analysis pipeline, walker, and AST handlers to enable isolated testing, mock backends, and decoupled extension:

### A. Pipeline & Storage Dependency Injection (`engine.py`, with `pipeline_plan.py`, `pipeline_cache.py`, `pipeline_merge.py`, `prescans.py`, and `workers.py`)
`LintPipeline` accepts optional dependency injection in its constructor:
- `rule_runner`: Custom or filtered `RuleRunner` instance for syntax AST rules.
- `symbol_rule_runner`: Custom `SymbolRuleRunner` instance for per-file symbol table rules.
- `module_rule_runner`: Custom `ModuleRuleRunner` instance for cross-file module rules.
- `store`: Custom `AnalysisStore` or mock storage backend, decoupling analysis runs from physical SQLite database creation during unit tests.

Injected runners are executed identically across in-memory syntax trees (`analyze_trees`) and on-disk files (`analyze_paths`).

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
- **`ModuleFrame`**: Captures enclosing module raw AST, asynchronous reset signals, and module-level AST query caches (`cache: dict[object, object]`).
- **`ProceduralBlockFrame`**: Captures enclosing procedural block AST, precomputed sensitivity violations (`missing_sensitivity`), mixed-assignment triggers (`mix_trigger`), non-blocking write triggers, combinational classification (`is_comb`), and block-level asynchronous reset names (`async_reset_names`).
- **`CaseStatementFrame`**: Captures enclosing case statement AST and precomputed FSM transition models (`fsm_model`).
- **`iter_ancestors(include_self=True)`**: Traverses parent pointers directly from innermost to outermost, eliminating $O(D)$ list allocations and reversals while enforcing cycle immunity and `< 256` depth bounds.
- **`nearest(key, predicate)`, `collect(key, value_of)`, `collect_above(key, value_of)` and `fold(key, step, initial, include_self)`**: Ancestor questions answered once per context. A context keeps its answer for each `key`, so an identifier under a long chain of `if`/`else if` branches reads the answer of the context above it and does not walk to the root; the `enclosing_*` queries, the access-mode lookup and the nesting depth of a statement use them (`fold` builds a value from the root down, a depth for example, each context taking one step from the value above it). A `key` names the question and the predicate or value function depends on the vnode alone. The same walks stop on a cycle of contexts. A fact about a syntax node that is its own step up in front of the same fact about the node above it (the branch signature, the place in an else-if chain, the generate constructs above a node, the call a node is an argument of, whether a generate branch above it is switched off, kept for each scope the conditions are evaluated in) is kept per node by `chain_value` (`parser/_syntax_queries/node_chain.py`), one helper for all five. The nearest argument and the nearest invocation above a node are found once by `call_context` (`parser/_syntax_queries/call_context.py`), for the user-subroutine formal direction, the system-task output argument and the type-query argument, which take the module cache or a context as their cache argument.

### D. Resolvers: One Lookup Class per Area

A resolver is to a lookup what a record is to a construct (section 7): the one place that answers a question about names, so every rule that asks gets the same answer and a correction reaches all of them.

- **One question per resolver.** A resolver answers one kind of lookup: a name visible from a scope, a hierarchical name (`g.x`, `u.sig`), a module and its ports, a package member, the drivers and readers of a symbol. It returns a typed result, including the cases "not found" and "cannot be known from this file", and never changes the symbol table.
- **Injected, not reached for.** It takes the scope, the symbol table or a qualifier function through its constructor, and is created at the entry point of its area and passed down. Rules and helpers do not build their own, and do not call the scope's lookup methods directly where a resolver exists for the question.
- **Local to its area.** The resolver sits in the folder of the area that owns the question (`handlers/identifier_name/` for identifier occurrences, `parser/_syntax_queries/expressions/` for the width and constant code). Code in another area uses the resolver through its public method, not the helpers behind it.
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
| Scope and name resolution | `Scope.lookup_hierarchical` / the area's resolver (`SymbolResolver`, `HierarchicalNameResolver`, `symbol_resolution.py`) | Hand-rolled `scope.parent` / `scope.imports` loops or per-rule duck-typed lookup wrappers |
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

Where a module sits is decided by what it is about, and the layering follows from that: `parser/` holds syntax and questions of syntax only, infrastructure used by several folders (the node cache) has its own folder, and a module is not placed in `parser/` only because it takes a syntax node.

Some imports do not follow that direction; `tests/meta/test_layering_boundary.py` guards against them and fails on any new one:

- a dependency between two top-level folders that is not already listed (no folder cycle remains),
- an import of a private package (a segment starting with `_`) from outside the package that owns it (none remain),
- an import of a package module inside a function body to avoid a cycle (none remain),
- a star import (none remain),
- `walk` importing a handler module (none remain; `walk/dispatch.py` defines a `Handler` protocol and `handlers/register_handlers.py` injects `DefaultHandler`).

A value type that two or more folders name goes in `vocabulary/`, the lowest level: enums, frozen records, named tuples, `TypedDict`s and constants, with no function and no import from the package, at runtime or for an annotation (`tests/meta/test_vocabulary_admission.py`). `Location` and `Expansion` (where a record or a finding points) live there, so `semantic/` names nothing above it (`tests/meta/test_semantic_names_no_classifier.py`). A type that one folder alone uses stays in that folder with its logic, and a type with behavior (a `@classmethod` constructor, a method that computes) stays with the behavior. Import a type from the module that defines it; the package re-exports nothing. Its modules sit in two subfolders: `findings/` (severity, confidence, claim, category, profile, location) and `symbols/` (symbol, scope, storage kinds, port direction and binding style).

A view of a construct (`constructs/`, for example `CaseStatementView`) takes one syntax node and answers the questions about it in one place. It holds only the node, reads each fact when asked, and gets it from the query function, so the logic and its caching stay in the query modules; it returns `None` for any other node. A rule that reads several facts of one construct uses the view; a rule that asks one fact keeps calling the function.

A view is distinct from a **handler** (`handlers/`):

- **View (`constructs/`):** A passive, read-only reader constructed on demand for one raw `SyntaxNode`. It inspects what is inside that construct (`CaseStatementView` exposes `selector`, `items`, `has_default`, `qualifier`, `has_overlapping_items`, `pragmas`), holds no traversal state, and never touches `Context`, scopes, or `SymbolTable`. It sits directly above `parser/`.
- **Handler (`handlers/`):** An active AST-walk hook (`BaseHandler` subclasses registered with `@dispatch.register(...)`) invoked automatically by `Walker` as it enters and exits nodes. It controls child traversal (`children`), pushes scopes or typed frames onto `Context` (`update_context`), and mutates `SymbolTable` (`on_exit` / symbol recording)—for example, `CaseStatementHandler` pushes `CaseStatementFrame` (carrying the `FsmModel`) onto `Context` and appends the model to `module_scope.fsm_models`. A handler or rule may call a view, but a view never runs the walk or updates shared state.

Code that needs something from a higher level moves the thing down to a level both can import, or receives it as an argument or a protocol. The lists in the test only shrink: a change that removes an import lowers its entry.

---

## 9. AST Traversal Guard & Active-Path Cycle Immunity Subsystem

To guarantee complete loop immunity, bound recursion depths, and eliminate manual boilerplate across AST query functions, Verilinter introduces the `TraversalGuard` subsystem (`traversal_guard.py`).

### A. The Challenge: PyBind11 Wrapper Address Recycling vs. Cycle Detection

When analyzing syntax trees with `pyslang`, the Python wrapper `pyslang.SyntaxNode` and token objects are created dynamically on the fly across PyBind11 C++/Python boundaries.

```
       [Parent Node]
       /           \
[Child 1: PyObject 0x1000]   [Child 2: PyObject 0x1000]
(enters, exits, garbage collected) -> (allocated at recycled address 0x1000!)
```

1. **Address Recycling Hazard**:
   - If a traversal keeps a flat set of visited integer IDs (`visited: set[int] = set()`) and leaves IDs in the set across sibling iterations, a critical failure occurs.
   - Child 1 is processed; when it goes out of scope, Python frees its memory address (e.g. `0x1000`).
   - CPython's `pymalloc` memory pool immediately allocates the exact same address `0x1000` to Child 2's Python wrapper.
   - If Child 1's ID was retained in a flat set, Child 2 is spuriously identified as a "cycle" and skipped, leading to false negatives and broken lint analyses.
2. **Active-Path Invariance**:
   - Instead of a flat persistent visited set, the traversal must track only the **active path** (nodes currently living on the active call stack frames).
   - An active parent or ancestor node wrapper is guaranteed alive and anchored on the stack, meaning its memory address can *never* be recycled for any of its children or descendants during its descent.
   - When a stack frame unwinds, its ID is discarded immediately. Subsequent siblings may reuse that address safely without false-positive collision.

### B. Core Architecture: `ActivePath`, `@guarded_traversal`, and `@guarded_generator`

The `traversal_guard.py` module encapsulates active-path tracking into reusable primitives:

```mermaid
flowchart TD
    Call["Function Call: @guarded_traversal / @guarded_generator"] --> ExtractNode["Extract AST Node (positional or keyword)"]
    ExtractNode --> CheckNull{"Node is None?"}
    CheckNull -- Yes --> RetDef["Return default / empty"]
    CheckNull -- No --> CheckPath{"Active Path initialized in ContextVar?"}
    CheckPath -- No --> InitPath["Initialize active set & set ContextVar token"]
    CheckPath -- Yes --> CheckDepth{"len(path) >= max_depth?"}
    InitPath --> CheckDepth
    CheckDepth -- Yes --> RetDef
    CheckDepth -- No --> CheckCycle{"id(node) in active path?"}
    CheckCycle -- Yes --> RetDef
    CheckCycle -- No --> EnterPath["path.add(id(node))"]
    EnterPath --> Exec["Execute Wrapped Function"]
    Exec --> ExitPath["finally: path.discard(id(node))"]
    ExitPath --> RootCheck{"Is Root Frame?"}
    RootCheck -- Yes --> ResetCV["Reset ContextVar token"]
    RootCheck -- No --> ReturnResult["Return Function Result"]
    ResetCV --> ReturnResult
```

1. **`ActivePath` & `ActivePathScope`**:
   - RAII context manager for explicit scoping:
     ```python
     path = ActivePath(max_depth=64)
     with path.enter(node) as scope:
         if not scope:
             return None
         # Traverse children with path.next_level()
     ```
2. **`@guarded_traversal(max_depth=64, default=None, node_arg=0)`**:
   - Decorator for recursive AST value functions.
   - Uses `ContextVar` to keep independent active paths per traversal entry point.
   - Pre-computes parameter extraction at decoration time for near-zero runtime overhead.
   - Supports custom `node_arg` names (`node_arg="expr"`) or parameter indices (`node_arg=1`).
3. **`@guarded_generator(max_depth=128, node_arg=0)`**:
   - Decorator for recursive generator traversals (`yield` and `yield from`).
   - Guarantees unwinding via `try...finally: path.discard(nid)` even on early generator termination (e.g. `break` in consumer loop).
4. **`ast_descendants_iter(root, stop_at=None, max_depth=128)`**:
   - Iterative DFS walker using an explicit stack, eliminating call-stack recursion entirely while enforcing active-path cycle protection and depth bounds.

### C. Standardized Integration Across Query Modules

All syntax query modules in `src/pkg/parser/_syntax_queries/` use the `TraversalGuard` subsystem:

| Query Function | Subsystem Primitive | Max Depth | Default Return |
| :--- | :--- | :--- | :--- |
| `contains_descendant` (`access.py`) | `@guarded_traversal` | 64 | `False` |
| `_selectors_containing_identifier` (`access.py`) | `@guarded_traversal` | 32 | `[]` |
| `statement_assigns_register` (`access.py`) | `@guarded_traversal` | 64 | `False` |
| `is_state_register_reset_covered` (`classifiers/reset_uses.py`) | `@guarded_traversal` | 64 | `False` |
| `_iter_ansi_ports` (`declarators.py`) | `@guarded_generator` | 32 | `Iterator[object]` |
| `iter_identifier_reads` (`procedural.py`) | `@guarded_generator` | 128 | `Iterator[tuple[str, SyntaxNode]]` |
| `_iter_identifier_nodes` (`procedural.py`) | `@guarded_generator` | 128 | `Iterator[tuple[str, SyntaxNode]]` |
| `iter_assignment_nodes` (`procedural.py`) | `@guarded_generator` | 128 | `Iterator[SyntaxNode]` |
| `_collect_sensitivity_events` (`procedural.py`) | `@guarded_traversal` | 64 | `None` |
| `_inspect_edge_events` (`procedural.py`) | `@guarded_traversal` | 32 | `None` |
| `extract_assignment_target_and_selectors` (`shapes.py`) | `@guarded_traversal` | 64 | `(None, [])` |
| `target_leaves` (`assignment_records.py`) | `@guarded_traversal` | 64 | `()` |
| `write_region_of_identifier` (`write_regions.py`) | `@guarded_traversal` | 64 | `()` |
| `evaluate_constant_expression` (`constant_evaluation.py`) | `@guarded_traversal` | 16 | `None` |
| `simple_expression_width_and_signed` (`width_estimators.py`) | `@guarded_traversal` (`node_arg="expr"`) | 32 | `(None, None)` |
| `_unconditional_assignment_targets` (`parser/_syntax_queries/procedural/latch.py`) | `@guarded_traversal` | 64 | `set()` |
| `_analyze_statement_latch` (`parser/_syntax_queries/procedural/latch.py`) | `@guarded_traversal` | 64 | `(False, set())` |
| `_check_selects` (`no_assignment_width_mismatch.py`) | `@guarded_traversal` | 64 | `None` |

### D. System-Wide Depth Bounding & Cycle Detection

Beyond CST/AST query functions, all graph algorithms and context traversals across the codebase enforce strict depth ceilings and cycle immunity:

1. **Context Stack & Ancestor Traversal (`walk/context.py`)**:
   - `Context.iter_ancestors` and `Context.stack` traverse parent pointers on demand, track `seen: set[int]` to break on cyclic parent references, and bound depth to `depth < 256` (matching the `Walker` depth ceiling).
2. **Combinational Feedback Loop Graph DFS (`rules/combinational_logic/combinational_loop.py`)**:
   - Tarjan DFS cycle search traverses signal dependencies with `depth: int = 0`, enforcing an explicit ceiling `if depth >= 256: return` to prevent call-stack overflows on deep pipeline chains.
3. **Circular Module Instantiation DFS (`rules/connectivity_and_hierarchy/circular_module_instantiation.py`)**:
   - DFS cycle detector on the module instantiation graph bounds recursion to `depth < 256`.
4. **Branch Exclusivity Collapse (`rules/combinational_logic/read_before_write_rule.py`)**:
   - `_collapse_exhaustive_branches` while loop includes an explicit iteration cap `while changed and iteration < 64:` to prevent runaway iteration on malformed signatures.
5. **Instance Record Deserialization (`semantic/models/instance_record.py`)**:
   - `_to_tuple` recursive list-to-tuple converter enforces `depth < 32` against self-referential or deeply nested signature structures.

### E. Analysis Truncation Telemetry & Observability Subsystem

When internal depth bounds (`max_depth`) or cycle detection ceilings fire during expression evaluation, constant folding, or tree walks, execution must abort early to prevent call-stack overflows (`RecursionError`) and infinite loops. Historically, silently returning defaults (`None`, `False`, `(None, None)`) protected the runtime but created a risk of silent false negatives—where an infraction was missed not because the RTL was correct, but because analysis halted early.

To ensure total transparency, Verilinter provides an integrated **Analysis Truncation Telemetry & Logging Subsystem** in `src/pkg/parser/traversal/traversal_guard.py`:

1. **Structured Telemetry Events (`TruncationEvent`)**:
   - Encapsulates every aborted descent: `query_name`, `file`, `line`, `col`, `depth`, `limit`, and `reason` (`"max_depth"` or `"cycle_detected"`).
   - Provides JSON-safe serialization via `.to_dict()`.

2. **Zero-Overhead Context-Local Collection (`collect_truncations`)**:
   - Uses Python's `contextvars.ContextVar` (`_truncation_sink`, `_active_file`, `_active_tree`) to collect events with zero lock contention across threads and async tasks.
   - When no collector is active, overhead is virtually zero (a single dictionary lookup returning `None`).
   - Hard cap of 1,000 events per session prevents runaway memory growth on pathological inputs.

3. **Defensive Source Location Recovery**:
   - Recursively resolves coordinates without creating circular module dependencies:
     - Directly queries `.location` on `BaseVNode` and `SyntaxVNode`.
     - Defensively queries `tree.sourceManager` on raw `pyslang.syntax.SyntaxNode` using the active file context.

4. **Multi-Process Pipeline Integration**:
   - `lint_single_tree` collects truncation records during worker analysis.
   - Records are serialized across worker process boundaries in `WorkerResult.truncations` and aggregated into `AnalysisResult.truncations`.
   - SQLite cache stores and retrieves truncation records seamlessly alongside file diagnostics.

5. **CLI Observability & Stderr Routing**:
   - **Concise Stderr Notice**: When any traversals hit depth limits, Verilinter writes a summary notice to `stderr`:
     ```text
     warning: analysis depth limit reached for N AST traversal(s); rerun with -v/--verbose for details
     ```
   - **Verbose Detail (`-v` / `--verbose`)**: Emits granular diagnostic records per truncation event to `stderr`:
     ```text
     warning: [TRUNCATION] max_depth reached during query 'infer_expression_width' at top.sv:45:12 (depth=32, limit=32)
     ```
   - Writing telemetry to `stderr` preserves standard stdout formatting, ensuring machine-readable JSON (`--format json`) and SARIF outputs remain compliant with automated consumers and tooling.

### F. Practical RTL Patterns Where Depth Limits Are Exceeded

In commercial and open-source SystemVerilog codebases, recursion limits are not abstract safeguards; they interact directly with real-world synthesis patterns. When an AST traversal hits a depth bound, the analysis truncates, returning default fallback values. Below are concrete RTL designs where depth limits can be exceeded, the specific query functions affected, and why telemetry is indispensable to prevent silent false negatives:

#### 1. Cascaded Ternary Multiplexers & Priority Encoders (`infer_expression_width`, `limit=64`)
- **RTL Pattern**:
  A common design style for 32-to-1 or 64-to-1 priority selectors, barrel shifters, and interrupt arbitration trees is a chained ternary expression:
  ```systemverilog
  assign data_out = (req[0])  ? din[0]  :
                    (req[1])  ? din[1]  :
                    (req[2])  ? din[2]  :
                    // ...
                    (req[31]) ? din[31] :
                    (req[32]) ? din[32] : 32'd0;
  ```
- **AST Shape & Depth Impact**:
  In SystemVerilog syntax trees, each `cond ? expr_true : expr_false` is a `ConditionalExpressionSyntax` node. Chaining 32 conditional branches places each subsequent branch inside the `expr_false` subtree, forming a right-heavy AST of depth 32. At branch 33, AST descent reaches depth 33.
- **Architectural Resolution & Truncation Safeguard**:
  `infer_expression_width` (with ceiling recalibrated to `max_depth=64`), `simple_expression_width_and_signed`, and `evaluate_constant_expression` iteratively unroll the right-associative false branches of ternary expressions. Rather than consuming $O(N)$ stack frames for an $N$-stage multiplexer, the chain evaluates in $O(1)$ recursion depth. If an unresolvable or non-associative sub-tree exceeds `max_depth=64`, telemetry records the exact truncated expression to alert engineers without silent failure.

#### 2. Multi-Operand Arithmetic & DSP Pipelines (`eval_constant_int`, `limit=64`)
- **RTL Pattern**:
  In digital signal processing (DSP), filter taps, address stride calculations, and memory mapping offsets frequently accumulate wide parameter expressions:
  ```systemverilog
  localparam MEM_OFFSET = OFFSET_BASE + STRIDE_0 + STRIDE_1 + STRIDE_2 +
                          STRIDE_3    + STRIDE_4 + STRIDE_5 + STRIDE_6 +
                          STRIDE_7    + STRIDE_8 + STRIDE_9 + STRIDE_10 +
                          STRIDE_11   + STRIDE_12 + STRIDE_13 + STRIDE_14 + STRIDE_15;
  ```
- **AST Shape & Depth Impact**:
  Arithmetic expressions associate as nested binary trees (`BinaryExpressionSyntax`). Summing 17 terms builds a binary tree 16 levels deep.
- **Architectural Resolution & Truncation Safeguard**:
  `evaluate_constant_expression` (recalibrated from 16 to `max_depth=64`), `expression_width_and_signed` (`max_depth=64`), and `natural_expression_width_and_signed` (`max_depth=128`) iteratively flatten left-associative binary arithmetic (`+`, `-`, `*`) and bitwise spines. Multi-tap DSP filters evaluate in $O(1)$ recursion frames, allowing 32-tap or 64-tap unrolled arithmetic to compute completely without truncation. If an expression surpasses the expanded ceiling, telemetry logs the boundary event with precise file:line:col coordinates.

#### 3. Wide Bitwise Reduction & Parity Trees (`_involves_symbol`, `_expr_reads_symbol`, `limit=64`)
- **RTL Pattern**:
  Error-correcting code (ECC) generators, CRC checksums, and wide parity calculations across 64-bit or 128-bit data buses:
  ```systemverilog
  assign parity_bit = payload[0]  ^ payload[1]  ^ payload[2]  ^ // ...
                      payload[63] ^ payload[64] ^ payload[65];
  ```
- **AST Shape & Depth Impact**:
  Chaining 66 XOR operands creates a binary syntax tree 65 levels deep.
- **Truncation Consequence**:
  Syntax queries that check whether an expression involves or reads a particular signal (such as `_involves_symbol` or `_expr_reads_symbol`, `max_depth=64`) will abort when inspecting operands beyond the 64th level, returning `False`. If this check drives combinational sensitivity list verification (`NO_INCOMPLETE_SENSITIVITY_LIST`) or read-before-write analysis, missing signals can lead to missing warnings. Telemetry informs the engineer that signals beyond the depth boundary could not be inspected.

#### 4. Deeply Nested Protocol Decoders & Hierarchical Conditionals (`_collect_body`, `limit=128`)
- **RTL Pattern**:
  Complex packet framing decoders (e.g. PCIe, Ethernet, AXI bus arbiters) or auto-generated RTL with nested `if-else` blocks and state-dependent field extractions:
  ```systemverilog
  always_comb begin
    if (state == HDR) begin
      if (pkt_valid) begin
        if (protocol == ETH) begin
          if (vlan_tagged) begin
            // 20+ levels of nested protocol encapsulation...
          end
        end
      end
    end
  end
  ```
- **AST Shape & Depth Impact**:
  Each conditional statement introduces new AST statement nodes, blocks, and child bodies.
- **Truncation Consequence**:
  Iterating procedural events (`_walk_procedural_events`, `max_depth=128`) or gathering statement bodies (`_collect_body`) can hit bounds in heavily generated RTL, resulting in incomplete statement lists for latch checks (`NO_LATCH_IN_ALWAYS_COMB`) or assignment tracking (`NO_MULTIPLE_NONBLOCKING_WRITES`). Telemetry ensures that when statement bodies are truncated, the linter does not silently claim the block is latch-free without notifying the user.

#### 5. Cyclic References in Faulty Code & Self-Referential Graph Dependencies (`ActivePath`, reason=`cycle_detected`)
- **RTL Pattern**:
  Circular hierarchy definitions, mutual module instantiations (`modA` instantiating `modB`, which instantiates `modA`), or cyclic symbol dependencies:
  ```systemverilog
  module modA (input a, output b);
    modB instB (.x(b), .y(a));
  endmodule

  module modB (input x, output y);
    modA instA (.a(y), .b(x));
  endmodule
  ```
- **AST Shape & Depth Impact**:
  Graph traversals tracing structural hierarchy or driver chains encounter previously visited nodes along the active descent path.
- **Truncation Consequence**:
  Rather than hanging indefinitely or overflowing the Python call stack with a `RecursionError`, `ActivePath.enter` intercepts the cycle and records a `reason="cycle_detected"` telemetry event. The linter safely aborts the infinite loop while accurately reporting the cyclic dependency.

### G. Comprehensive System-Wide Depth Bound Audit

Below is the complete audit of every recursion limit, traversal depth ceiling, and iteration bound across all subsystems of Verilinter:

| Subsystem Layer | Target Operation / Function | Source Location | Ceiling Limit | Boundary Mechanism | Fallback / Abort Behavior | Telemetry Recorded |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Expression Evaluation** | `eval_constant_int` / `evaluate_constant_expression` | `_syntax_queries/expressions/constant_evaluation.py` | `max_depth = 64` | `@guarded_traversal` + Iterative spine flattening | Returns `None` | `max_depth` event with source line/col |
| **Expression Evaluation** | `simple_expression_width_and_signed` | `_syntax_queries/expressions/width_estimators.py` | `max_depth = 64` | `@guarded_traversal` + Iterative ternary unrolling | Returns `(None, None)` | `max_depth` event with source line/col |
| **Expression Evaluation** | `expression_width_and_signed` | `_syntax_queries/expressions/width_estimators.py` | `max_depth = 64` | `@guarded_traversal` + Iterative binary flattening | Returns `(None, None)` | `max_depth` event with source line/col |
| **Expression Evaluation** | `natural_expression_width_and_signed` | `_syntax_queries/expressions/width_estimators.py` | `max_depth = 128` | `@guarded_traversal` + Iterative arithmetic/ternary flattening | Returns `(None, None)` | `max_depth` event with source line/col |
| **Identifier Access** | `contains_descendant` / `_involves_symbol` | `_syntax_queries/access.py` | `max_depth = 64` | `@guarded_traversal` | Returns `False` | `max_depth` / `cycle_detected` |
| **Identifier Access** | `_expr_reads_symbol` | `_syntax_queries/access.py` | `max_depth = 64` | `@guarded_traversal` | Returns `False` | `max_depth` / `cycle_detected` |
| **Identifier Access** | `_is_loop_index_var` | `_syntax_queries/access.py` | `max_depth = 64` | `@guarded_traversal` | Returns `False` | `max_depth` / `cycle_detected` |
| **Identifier Access** | `_is_descendant_of` | `_syntax_queries/access.py` | `max_depth = 64` | `@guarded_traversal` | Returns `False` | `max_depth` / `cycle_detected` |
| **Declarations** | `_walk_declarations` | `_syntax_queries/declarators.py` | `max_depth = 64` | `@guarded_generator` | Halts yield iteration | `max_depth` / `cycle_detected` |
| **Shapes & Structure** | `extract_memory_dimensions` | `_syntax_queries/shapes.py` | `max_depth = 64` | `@guarded_traversal` | Returns `(None, [])` | `max_depth` / `cycle_detected` |
| **Shapes & Structure** | `find_parent_of_type` | `_syntax_queries/shapes.py` | `max_depth = 32` | `@guarded_traversal` | Returns `None` | `max_depth` / `cycle_detected` |
| **Loop Analysis** | `contains_loop` | `_syntax_queries/loops.py` | `max_depth = 64` | `@guarded_traversal` | Returns `False` | `max_depth` / `cycle_detected` |
| **Procedural Logic** | `_collect_body` | `_syntax_queries/procedural/blocks.py` | `max_depth = 128` | `@guarded_generator` | Halts yield iteration | `max_depth` / `cycle_detected` |
| **Procedural Logic** | `_walk_procedural_events` | `_syntax_queries/procedural/blocks.py` | `max_depth = 128` | `@guarded_generator` | Halts yield iteration | `max_depth` / `cycle_detected` |
| **Procedural Logic** | `_walk_procedural_blocks` | `_syntax_queries/procedural/blocks.py` | `max_depth = 128` | `@guarded_generator` | Halts yield iteration | `max_depth` / `cycle_detected` |
| **Procedural Logic** | `_first_blocking_assignment_before` | `_syntax_queries/procedural/blocks.py` | `max_depth = 64` | `@guarded_traversal` | Returns `None` | `max_depth` / `cycle_detected` |
| **Procedural Logic** | `_find_enclosing_loop` | `_syntax_queries/procedural/blocks.py` | `max_depth = 32` | `@guarded_traversal` | Returns `None` | `max_depth` / `cycle_detected` |
| **Rule Checker** | `_find_blocking_assigned_vars` | `parser/_syntax_queries/procedural/latch.py` | `max_depth = 64` | `@guarded_traversal` | Returns `set()` | `max_depth` / `cycle_detected` |
| **Rule Checker** | `_check_case_branches` | `parser/_syntax_queries/procedural/latch.py` | `max_depth = 64` | `@guarded_traversal` | Returns `(False, set())` | `max_depth` / `cycle_detected` |
| **Rule Checker** | `_infer_expr_width` | `rules/width_and_signedness/no_assignment_width_mismatch.py` | `max_depth = 64` | `@guarded_traversal` | Returns `None` | `max_depth` / `cycle_detected` |
| **Rule Checker** | `_check_target_selectors` | `rules/width_and_signedness/no_assignment_width_mismatch.py` | `depth >= 64` | Explicit parameter recursion | Returns `None` | N/A |
| **AST Walker** | `Walker._walk` | `walk/walker.py` | `depth >= 256` | Top-level recursion ceiling | Returns immediately | N/A |
| **AST Context** | `Context.iter_ancestors` | `walk/context.py` | `depth < 256` | Bounded while loop + cycle set | Terminates generator | N/A |
| **Iterative DFS** | `ast_descendants_iter` | `parser/traversal/traversal_guard.py` | `max_depth = 128` | DFS stack depth check | Skips child nodes | `max_depth` event |
| **Descent Guard** | `ActivePath.enter` | `parser/traversal/traversal_guard.py` | `max_depth = 64` | RAII active path tracker | Returns `_INACTIVE_SCOPE` | `max_depth` / `cycle_detected` |
| **Scope Resolution** | `Scope.lookup_hierarchical` | `semantic/scope.py` | `depth < 64` | Bounded parent pointer loop | Returns `None` | N/A |
| **Scope Resolution** | `Scope.enclosing_package` | `semantic/scope.py` | `depth < 64` | Bounded parent pointer loop | Returns `None` | N/A |
| **Symbol Table** | Module / Interface lookup | `semantic/symbol_table.py` | `depth < 64` | Bounded parent pointer loop | Returns `None` | N/A |
| **Symbol Table** | `_search` hierarchy DFS | `semantic/symbol_table.py` | `depth >= 64` | Explicit parameter recursion | Returns `None` | N/A |
| **Graph Analysis** | Combinational loop Tarjan DFS | `rules/combinational_logic/combinational_loop.py` | `depth >= 256` | Explicit parameter recursion | Aborts branch search | N/A |
| **Graph Analysis** | Circular instantiation DFS | `rules/connectivity_and_hierarchy/circular_module_instantiation.py` | `depth >= 256` | Explicit parameter recursion | Aborts branch search | N/A |
| **Branch Analysis** | `_collapse_exhaustive_branches` | `rules/combinational_logic/read_before_write_rule.py` | `iteration < 64` | Bounded fixed-point while loop | Halts reduction | N/A |
| **Serialization** | `_to_tuple` | `semantic/models/instance_record.py` | `depth < 32` | Explicit parameter recursion | Returns item unchanged | N/A |
| **Default Copy** | `_copy_default` | `parser/traversal/traversal_guard.py` | `depth >= 32` | Explicit parameter recursion | Returns item unchanged | N/A |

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

### C. FSM & Sequential Analysis Boundaries
1. **One- and Bounded Two-Process Synthesizable FSMs**:
   - Verilinter recognizes one-process state cases and direct module-sibling two-process machines with an unambiguous `state <= next_state` link. `CaseStatementHandler` and `ModuleDeclarationHandler` pre-index module procedural writers once per module and attach each resolved `FsmModel` to `ctx.data["fsm_model"]` and `module_scope.fsm_models`, recording the linked sequential block, next-state variable, legal case values, structural transitions with conditional guards, and async reset coverage. Unsupported or ambiguous two-process correlations are skipped.
   - Validates missing defaults (`MISSING_DEFAULT_ON_STATE_CASE`), async reset coverage (`MISSING_STATE_REGISTER_RESET`), and one-hot encoding consistency (`ONE_HOT_ENCODING_VIOLATION`).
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




