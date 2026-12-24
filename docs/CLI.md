# Verilinter CLI Reference

This file is the command-line reference for `verilinter`.

## Synopsis

```bash
verilinter [options] <path> [<path> ...]
```

`<path>` can be:
- a `.v` file
- a `.sv` file
- a directory, in which case Verilinter recursively collects `*.v` and `*.sv`

## Basic Usage

Lint one file:

```bash
verilinter tests/data/simple.v
```

Lint several files:

```bash
verilinter tests/data/dup_module_a.v tests/data/dup_module_b.v
```

Lint a directory:

```bash
verilinter tests/data
```

Ordinary lint runs automatically include:
- syntax rules
- symbol / semantic rules
- cross-file module / connection rules
- module-instantiation style rules such as wildcard, ordered-port, and ordered-parameter checks

## Options

### `-j`, `--jobs N`

Use up to `N` worker processes.

```bash
verilinter -j 4 tests/data
```

Notes:
- `N` must be at least `1`
- `1` means sequential execution
- on some environments, process creation can be blocked; in that case Verilinter falls back to sequential execution

### `--profile {all,rtl_strict,sv_rtl_subset,legacy_verilog}`

Enable a built-in rule profile.

```bash
verilinter --profile rtl_strict tests/data
```

### `--rule RULE_CODE`

Enable only the listed rule code or codes.
Repeat the flag to allow multiple rules.

```bash
verilinter --rule NO_SELF_ASSIGNMENT --rule NO_DUPLICATE_CASE_ITEM tests/data
```

A few rules are opt-in: they run only when a rule list names their code, and no run without `--rule` (or the `rules` configuration field) includes them, whatever the profile or category. Today they are `ARITHMETIC_OVERFLOW_CARRY` (a sum that can be larger than its target holds) and `ARITHMETIC_UNDERFLOW_BORROW` (a difference that can be smaller than its target holds): a counter wraps by design, so the two ask for the wrap to be looked at, and each is switched on by itself.

```bash
verilinter --rule ARITHMETIC_OVERFLOW_CARRY --rule ARITHMETIC_UNDERFLOW_BORROW rtl
```

### `--category CATEGORY`

Enable only the listed rule category or categories.
Repeat the flag to allow multiple categories.
A name that is not a category is an error that lists the valid names. The same applies to the `categories` config field.

```bash
verilinter --category rtl_correctness tests/data
```

### `--format {text,json,sarif}`

Choose the diagnostics output format.

```bash
verilinter --format text tests/data
verilinter --format json tests/data
verilinter --format sarif tests/data
```

`text` is the default.

#### Findings inside a macro

A construct written in the body of a macro (`` `define INIT_CHECK(name, expr) initial begin : name assert (expr); end ``) is reported at the place where the macro is used. A name written in a macro argument is reported where it is written at the use. When the code came from a macro body, the output also names the macro and the place in its body:

- `text` appends ``(in the expansion of macro `NAME`, body at FILE:LINE:COL)`` to the line.
- `json` adds an `expansion` object to the finding with `macro`, `file`, `line` and `col`. A finding on code written at the place reported has no `expansion` key.
- `sarif` adds a `relatedLocations` entry that points at the macro body.

The `message` of the finding is the rule's own text in every format.

#### Findings that name instances

A width rule that judges a construct in each instance of its module (`ASSIGNMENT_WIDTH_MISMATCH`, `ASSIGNMENT_TRUNCATION`, `ASSIGNMENT_SIGNEDNESS_MISMATCH`, `ARITHMETIC_RESULT_TRUNCATION`, `SHIFT_AMOUNT_OUT_OF_RANGE`, `COMPARISON_WIDTH_MISMATCH`, `COMPARISON_SIGNEDNESS_MISMATCH`, `COMPARISON_ALWAYS_CONSTANT`, and the coverage half of `FULL_PARALLEL_CASE_NOT_HELD`) gives one finding for the construct. The instances where it fails are in a separate field, so the `message` stays the rule's own text:

- `text` appends `(N=8 in top.u1, top.u2; N=4 in top.u3)` to the line: the parameter values that differ between instances, and the instances that have them. It names at most 3 combinations of values, and at most 3 instances for each, and then says how many more there are. A module with no parameter that changes a width is written as `(in top.u1)`.
- `json` adds an `instances` list to the finding. Each entry has `parameters` (name to value) and `instances` (the hierarchical paths).
- `sarif` puts the same list in `properties.instances`.

### `-o`, `--output PATH`

Write output directly to a file in UTF-8 encoding instead of printing to standard output.
Parent directories are created automatically if they do not exist.

```bash
verilinter -o reports/lint.sarif --format sarif tests/data
verilinter -o reports/summary.txt --report connections tests/data
```

### `--fail-on-error`

Exit with failure code (`1`) if any unsuppressed diagnostics have `error` severity (or if syntax `PARSER_ERROR`s are present).
Ideal for CI/CD check suites to fail pipelines on severe lint infractions.

```bash
verilinter --fail-on-error tests/data
```

### `--fail-on-warning`

Exit with failure code (`1`) if any unsuppressed diagnostics have `warning` or `error` severity.

```bash
verilinter --fail-on-warning tests/data
```

### `-D`, `--define NAME[=VALUE]`

Define a preprocessor macro for conditional compilation (` `ifdef `, ` `ifndef `, ` `elsif `).
Repeat the flag to supply multiple defines.

```bash
verilinter -D SYNTHESIS -D WIDTH=32 tests/data
```

### `-I`, `--include-dir DIR`

Add an include directory to search when resolving ` `include ` directives outside the source files' immediate directory.
Repeat the flag to add multiple directories.

```bash
verilinter -I include/ -I common/headers/ tests/data
```

### `--exclude PATTERN`

Skip files matching the given glob pattern (matched against the file path from the right, e.g. `*_tb.v` or `vendor/*`).
Repeat the flag to exclude multiple patterns.

```bash
verilinter --exclude "*_tb.v" --exclude "testbench/*" tests/data
```

### Response Files (`@file`)

Pass a file containing arguments prefixed with `@`. Arguments in the file are expanded as if typed directly on the command line:

```bash
verilinter @run_args.rsp
```

### `--exit-zero`

Always exit with status code `0`, even when rule errors, rule warnings, or parser errors are detected.
Useful in reporting pipelines that archive findings without halting pipeline steps.

```bash
verilinter --exit-zero tests/data
```

### `-v`, `--verbose`

Enable verbose diagnostic output, including detailed AST analysis truncation and depth ceiling logs.
When recursive expression evaluation, constant folding, or tree walks reach internal recursion bounds (`max_depth`) or encounter cycles, detailed event records (`query_name`, source file, line number, column, depth, and limit) are printed to standard error (`stderr`).

```bash
verilinter -v tests/data
```

When run without `-v`/`--verbose`, Verilinter automatically emits a concise summary warning to `stderr` if any traversals hit depth limits, alerting developers that analysis bounds were reached without perturbing standard diagnostics output (or JSON formatting).

### `--config PATH`

Load configuration from a specific TOML file.

```bash
verilinter --config .verilinter.toml tests/data
```

If `--config` is not passed, Verilinter automatically looks for:
- `.verilinter.toml`
- `verilinter.toml`

starting in the current directory and then walking upward through parent directories.

Design note:
- CLI flags always take precedence over config-file values, even when the CLI value matches a built-in default such as `--format text` or `--jobs 1`

### `--severity RULE_CODE=LEVEL`

Override the severity of a rule.
Repeat the flag to apply multiple overrides.

Without an override, a rule that reports a defect, a risk or an analysis limit reports at `warning`, a rule that enforces a convention (naming, layout, a restricted subset) reports at `info`, and a syntax error (`PARSER_ERROR`) is `error`. A convention finding therefore does not fail `--fail-on-warning` unless it is raised with `--severity` or `[verilinter.severity]`.

Allowed levels:
- `error`
- `warning`
- `info`

```bash
verilinter --severity NO_SELF_ASSIGNMENT=error tests/data
verilinter --severity NO_DUPLICATE_CASE_ITEM=warning --severity NO_SELF_ASSIGNMENT=error tests/data
```

### `--baseline PATH`

Suppress diagnostics that already exist in a JSON baseline file.

```bash
verilinter --baseline .verilinter-baseline.json tests/data
```

### `--write-baseline PATH`

Write the current diagnostics to a JSON baseline file and exit.

```bash
verilinter --write-baseline .verilinter-baseline.json tests/data
```

A baseline records each finding's file, line, column and message. A finding inside a macro body is now recorded at the column of the macro use (it was column 0), so a baseline written by an earlier version lists such findings as new once; write the baseline again.

Note: If any input file contains syntax or parser errors, Verilinter will refuse to write a baseline file, write an error message to `stderr`, and exit with code `1`. This ensures incomplete or corrupted AST findings are never recorded into a baseline.

### `--report limits`

Print what the analysis did not check instead of diagnostics: the modules with no elaborated instance, the modules at the per-module parameter limit, the modules with a generate loop past the expansion limit and the places no elaborated instance holds. See "Analysis Limits" below.

```bash
verilinter --report limits tests/data
```

### `--report connections`

Print a structural connection report instead of diagnostics.

```bash
verilinter --report connections tests/data
```

This report includes:
- parent module to child module instance relationships
- instance names
- port wiring summaries
- wildcard / ordered style notes
- unconnected ports
- duplicate named port bindings
- mixed named and ordered bindings
- unknown child port names
- unread instance-output hints

Design note:
- module / connection diagnostics already run during ordinary linting; `--report connections` is only an alternate structural report view over the same shared analysis, not a separate checker that users must remember to enable

### `--store PATH`

Use a local SQLite analysis store.

```bash
verilinter --store .verilinter.sqlite tests/data
```

When a store is enabled, Verilinter:
- caches reusable per-file worker results
- records each run's diagnostics
- records module / instantiation / connection summaries

### `--no-cache`

Disable cache reuse while still writing the current run to the local SQLite store.

```bash
verilinter --store .verilinter.sqlite --no-cache tests/data
```

### Store Maintenance Subcommands

Verilinter provides dedicated subcommands under `verilinter store` to inspect and maintain SQLite caches:

#### `verilinter store status`

Display cache metrics, recorded run counts, and database file size in JSON format.

```bash
verilinter store status --store .verilinter.sqlite
```

#### `verilinter store prune --days N`

Delete cached per-file analysis results older than `N` days.

```bash
verilinter store prune --days 30 --store .verilinter.sqlite
```

#### `verilinter store prune-runs --keep N`

Keep only the `N` most recently recorded analysis runs and delete older historical runs.

```bash
verilinter store prune-runs --keep 100 --store .verilinter.sqlite
```

#### `verilinter store vacuum`

Reclaim unused SQLite disk space after pruning without removing remaining records.

```bash
verilinter store vacuum --store .verilinter.sqlite
```

#### Legacy Maintenance Flags

For backward compatibility, the following top-level flags remain supported on `verilinter`:
- `--prune-cache-days N`
- `--prune-runs-keep N`
- `--vacuum-store`

## Output Modes

### Text Output

Default diagnostic format:

```text
path/to/file.sv:12:7 - [RULE_CODE] [WARNING] Message text
```

After the findings, a one-line run summary is written to `stderr`, so `stdout` carries only the findings:

```text
Verilinter 0.1.0: 14 findings in 3 of 5 files (0 error, 9 warning, 5 info); 2 suppressed by baseline; 1 file failed to parse.
```

The summary gives the tool version, the finding count by severity, how many of the analyzed files have findings, the number of findings removed by `--baseline`, and the number of files that failed to parse. The last two parts appear only when they are not zero. A run with no findings prints `Verilinter 0.1.0: no findings in 5 files.` The summary appears only for `--format text`.

### JSON Output

Useful for scripts and tooling:

```bash
verilinter --format json tests/data
```

Each diagnostic has `code`, `category`, `severity`, `confidence`, `file`, `line`, `col` and `message`.

`confidence` says how much the tool trusts the finding:

- `definite`: the rule matched the exact pattern it checks.
- `heuristic`: the result depends on an estimate that can be wrong, such as an inferred width or signedness.
- `analysis_limit`: the tool could not decide, so the finding reports its own uncertainty and says nothing about the code.
- `unreviewed`: the rule has not been classified yet.

### SARIF Output

Useful for CI systems, code scanning, or editor integrations:

```bash
verilinter --format sarif tests/data
```

SARIF results carry `category`, `severity` and `confidence` under `properties`, and each rule entry lists its `category`, `defaultSeverity` and `confidence`.

### Parser and Syntax Errors

When an input file contains syntax errors or invalid Verilog/SystemVerilog constructs that prevent pyslang from forming a valid AST:
- Verilinter emits `PARSER_ERROR` diagnostics with severity `error` and category `syntax_and_structure`.
- AST walking is immediately suppressed for the affected file, preventing spurious downstream lint warnings caused by partial recovery.
- `PARSER_ERROR` diagnostics include the exact file path, line number, column, and the parser's descriptive error message.
- The CLI exits with non-zero failure status (`1`).

### Analysis Limits

Some of the rules judge each instance of a module: the assignment, comparison, shift, case, array index, select and port connection rules. They read the elaborated design, which is walked once for each distinct parameter assignment of every module. Six kinds of gap can leave part of the design unchecked. None of them is a finding: they say what was skipped, not that the code is wrong. They are not in the diagnostics, in the JSON or SARIF output, in the run summary or in the exit code. They are listed by `--report limits`.

- **A module with no elaborated instance.** A module that no instantiation reaches is a top module and is elaborated by itself, unless a parameter has no default: nothing gives the parameter a value, so the module is never built. A module that is instantiated only where the design does not elaborate the instantiation (inside a generate branch the parameter values switch off, or inside a module that is itself not elaborated) is not a top module and has no instance. The rules above have nothing to say about either. The report gives the cause beside each module: `instantiated only in places no instance elaborates`, or `a parameter has no default and nothing instantiates the module`. The places inside a module that was never built are not listed again under the places not checked. The module is legal, and a different parameter value or top module may elaborate it. A module with no site for these rules to judge is not listed, because nothing was skipped.
- **A module at the per-module parameter limit.** A module that has more than 10000 distinct parameter assignments (for example a module that instantiates itself twice per level with different parameters on every path, which has no end) is walked for its first 10000 assignments only, and the widths recorded inside it may be incomplete. A width that depends on the assignments the walk skipped is reported as unresolved, not replaced by an estimate from the declared parameter values. This covers an expression inside the capped module, an expression inside a module that takes a width-affecting parameter value from it (directly or through other modules), and a port connection inside such a module that no walked assignment recorded. The width rules do not make a comparison that needs such a width: a width mismatch, an always-constant comparison, a result truncation, a shift amount and a case coverage claim are skipped for it. Findings that do not need the width stay: an expression whose width cannot depend on a parameter (literals, and variables declared with fixed bounds) is still checked, and so is the sign of an operand. Modules that take no parameter value from the capped module are not affected. The run ends.
- **A module with a generate loop past the expansion limit.** A generate loop that runs more than 256 times, or loops around one statement that together take more than 1024 values, are not expanded, so the values of the loop variable are not listed. A write whose index uses that variable in a way that is not a straight line (`assign o[i % 8] = x;`, `assign o[3 * i] = x;`) is then not compared with other writes to the same array, and a conflict between them is not reported. An index that is a straight line in the variable and moves by no more than its own width (`assign o[i] = x;`, `assign o[4 * i +: 4] = x;`) is read from the loop header and is compared. A loop past the limit that no index reads is not listed, because it hides nothing. The report names the module.
- **A module checked with its default parameter values only.** When a symbol rule is enabled, a module is also walked under the parameter values of each combination the design gives it (a signal width, a loop count or a branch that depends on a parameter then follows that combination), and only that module takes the values. A module has up to 16 such combinations that differ from its defaults. A module with more than 16, or with a combination that gives a value parameter a value that is not an integer, keeps the findings of its default walk and is not walked under the combinations it skipped, so a finding that needs those values is not reported there. The report gives the cause beside each module. A type parameter beside integer ones is not a gap: only the integer values are given to the walk.
- **A place no instance holds.** A module that the design elaborates can still hold a statement or expression in a generate branch that the parameter values switch off. The language does not elaborate such a branch, so the rules report nothing inside it. A defect in it appears only when a different parameter value switches the branch on. Two sites on one line count as one place. A module with no elaborated instance, and a module at the parameter limit, are not counted here.
- **A place outside every module.** A statement or expression inside a package, an interface or a class belongs to no module, so no instance of a module can judge it, and the rules above do not check it. Two sites on one line count as one place. A place in a module is never counted here.

The gaps are known whenever the walk of the elaborated design runs: for a rule judged from the elaborated instances, and for `--report limits`. A selection of rules that read no width runs no walk, and the report is empty unless it asks for one: `--report limits` always runs the walk.

A normal run writes one note to `stderr`, after the run summary, when there is at least one gap. The note counts modules and files, not places, so that it stays short on a large design. It is wrapped at 120 columns: a longer note continues on a second line indented under its text, and a count is never separated from its noun; `--report limits` lists every place. No line is written when there is none, and none with `--report`:

```text
note: checks skipped for 2 unelaborated modules, inactive branches in 3 modules, and code outside modules in 2 files;
      run --report limits for details
```

`--report limits` prints the list instead of the findings and the run summary. The output goes to standard output or to `-o`, in text, whatever `--format` says.

```text
Analysis limits: what the rules that judge each instance did not check. These are not findings and say nothing about the code.

Modules with no elaborated instance (2): the design elaborates no instance of them, so the rules that judge each instance did not check them. A different parameter value or top module may elaborate them.
  rtl/dead.sv:1:8 module 'dead' (instantiated only in places no instance elaborates)
  rtl/old_tree.sv:39:1 module 'old_tree' (a parameter has no default and nothing instantiates the module)

Modules checked with their default parameter values only (1): the checks that follow parameter values (signal widths, loop counts, branch conditions) ran for the defaults and not for the values other instances give, so a finding that needs those values is not reported there.
  rtl/arb.sv:12 module 'arb' (20 parameter combinations, more than 16 are not walked)

Places not checked (3 in 1 module): no elaborated instance holds them, usually because they sit in a generate branch the parameter values switch off. The language does not elaborate such a branch, so no finding is made inside it.
  rtl/fifo.sv:88 module 'fifo'

Places outside any module (2 in 1 file): they sit in a package, an interface or a class, so no instance of a module can judge them. The rules that judge each instance do not check them.
  rtl/fifo_pkg.sv:14
  rtl/fifo_pkg.sv:21
```

A design with no gap prints `No analysis limits: every module and place the rules judge per instance was elaborated.` The `ELABORATION_LIMIT` and `MODULE_NOT_ELABORATED` diagnostics of earlier versions no longer exist: `--rule`, `--severity` and `--baseline` do not name them.

## Configuration File

Verilinter supports TOML configuration.

Example:

```toml
[verilinter]
profile = "rtl_strict"
format = "json"
jobs = 4
rules = ["NO_SELF_ASSIGNMENT", "NO_MULTIPLE_NONBLOCKING_WRITES"]
categories = ["rtl_correctness"]
baseline = ".verilinter-baseline.json"

[verilinter.severity]
NO_SELF_ASSIGNMENT = "error"
NO_DUPLICATE_CASE_ITEM = "warning"
```

Supported config fields:
- `profile`
- `format`
- `output`
- `jobs`
- `rules`
- `categories`
- `defines`
- `baseline`
- `severity`
- `store`
- `cache`
- `fail_on_error`
- `fail_on_warning`
- `exit_zero`
- `verbose`

CLI options override config-file values.

## Baseline Workflow

Create a baseline:

```bash
verilinter --write-baseline .verilinter-baseline.json tests/data
```

Use the baseline to suppress known findings:

```bash
verilinter --baseline .verilinter-baseline.json tests/data
```

## Connection Report Workflow

Generate a module/port wiring summary:

```bash
verilinter --report connections tests/data
```

This is useful when you want to inspect:
- which modules instantiate which other modules
- how ports are connected
- where ports are left open
- whether named bindings target real child-module ports
- whether the connection style (wildcard, ordered) leaves a port unchecked by name

## Rule Selection Notes

Rule filtering supports three common patterns:

Filter by built-in profile:

```bash
verilinter --profile sv_rtl_subset tests/data
```

Filter by explicit rule codes:

```bash
verilinter --rule NO_UNCONNECTED_INSTANCE_PORTS --rule PORT_CONNECTION_WIDTH_MISMATCH tests/data
```

Filter by category:

```bash
verilinter --category module_correctness tests/data
verilinter --category module_style tests/data
```

## Exit Behavior

- **Default:** returns `0` on successful execution when only lint warnings or errors are found; returns `1` when syntax or parser errors are detected in input files (`PARSER_ERROR` diagnostics are emitted, corrupt AST traversal is suppressed)
- **`--fail-on-error`:** returns `1` if any unsuppressed diagnostics have `error` severity or if parser errors occur
- **`--fail-on-warning`:** returns `1` if any unsuppressed diagnostics have `warning` or `error` severity or if parser errors occur
- **`--exit-zero`:** forces return code `0` even if rule violations or parser errors exist
- returns `1` on CLI/config/input errors such as:
  - missing files or invalid paths
  - invalid config values
  - invalid `--severity` values
  - no `.v` or `.sv` files found
  - attempting to `--write-baseline` when any input file has syntax errors

## Related Docs

- [README.md](../README.md)
- [RULES.md](RULES.md)
- [RULE_IMPLEMENTATION.md](RULE_IMPLEMENTATION.md)
- [STORAGE.md](STORAGE.md)
