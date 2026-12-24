# Verilinter Local Storage

Verilinter can persist analysis results and reuse cached per-file work through a local SQLite database.

This storage is opt-in through:
- `--store PATH`
- the `store = "..."` config field

## Goals

The local store is designed to help with:
- reusing unchanged per-file analysis results
- recording full lint runs
- recording module / instantiation / connection summaries
- keeping the storage local and dependency-free

Ordinary lint runs and `--report connections` both use the same underlying analysis pipeline.
The store therefore helps both flows automatically; users do not need a special "module-checking mode"
to get connection diagnostics.

## Cache Model

The cache is keyed by:
- absolute file path
- file content SHA-256
- rule-selection signature
- analyzer cache version token
- a fingerprint of Verilinter's own source (a hash of every `.py` file under `src/pkg`)
- the installed pyslang version
- include directory search order (`-I`)
- preprocessor macro defines (`-D`)
- package registry fingerprint (corpus package declarations and signatures)
- the width inputs: when widths come from slang (the default), the content hash of every package file and the pyslang version
- module port fingerprint (the port names and directions of the modules the file instantiates)
- direct and transitive header dependencies (paths and SHA-256 hashes of all ` `include ` files), stored with the row and checked when it is read

That means a cached entry is reused only when:
1. the file path is the same
2. the file contents are unchanged
3. the effective rule selection is unchanged
4. the analyzer cache version, Verilinter's source and the pyslang version are unchanged
5. the include directory configuration and macro defines match
6. corpus package declarations have not shifted, the package files are byte for byte unchanged (an edit inside a package function changes a width even when no declaration moves), and the ports of the modules the file instantiates are unchanged
7. all directly and transitively included header files exist on disk with unchanged SHA-256 hashes

Each file also has a small cache row of its own (same table, keyed by the file's path, hash, `-I` and `-D` settings, and the header dependencies it was read with) holding the ports of the modules it declares and the names of the modules it instantiates. These are read from the syntax alone before any file is linted, so an unchanged file is not parsed again, and the ports of a module declared in another file are known when a file is walked. The package declarations a file exports have a cache row of their own too (same table, keyed by the file's path, hash, `-I` and `-D` settings and the header dependencies it was read with). What a file exports depends on that file alone, so an unchanged file is not parsed or walked again by the package pre-scan; a file that names no package, or does not parse, is kept as an empty result. `store status` and `prune` count analysis results only.

Within a single analysis run, source files and included headers are hashed at most once per normalized path through a per-run `FileHashCache` (`src/pkg/store/keys.py`) shared across pre-scans, cache lookups, header-dependency capture and cache writes; the memo is discarded when the run ends so edits on disk are always observed on the next run.

### Width sites

A worker collects, from the syntax of its file alone, the width sites that the whole-set judgment reads (assignments, comparisons, shifts, case statements, array index selects and bit or part selects of named vectors). The sites are part of the file's cached result, and a run that judges them keys the result by the form of the sites, so a result stored without them is not read by a run that needs them. The widths, signs, constants and array sizes that decide each site come from the elaborated record of the file set, never from the file's key: an edit of a package file changes no cached file result unless the package's exported declarations changed.

### Generate arms and the second walk

Each instance record keeps the arm of every generate loop, `if` and `case` it sits in, named by the key of the construct's text and the position of the arm in it (`generate_arms`; stored as the construct's file path, start and end offsets and macro call site, and the arm number). It depends on the file's text alone, so it is part of the file's cached result. The walk of a file skips an instance in a generate arm that the default parameter values switch off. Each file's result also keeps, for every arm of every generate construct in the file, whether the default parameter values elaborate it (`generate_arm_defaults`). When the compilation of the file set shows that it elaborates an arm the other way (a parameter another instantiation overrides), the file is walked again with the compilation's answer for the contradicted arms. An instance or a write inside an arm the compilation does not elaborate is left out of that walk; an arm the compilation elaborates and the default values do not has its instances counted, but its writes are not made, because the walk does not know the values of the loops that reach it. That result is stored under the same file hash with the answer for each arm added to the part of the key that names what the walk reads from other files. A file with no contradicted arm keeps its first result and its first key. The pass runs only when a symbol rule is enabled, elaborated widths are on, and some file has a generate construct; the keys hold paths of files, so the pass is for runs over files, not for the in-memory path.

### Walks under the parameter values of a combination

A module is also walked under the parameter values of each combination of the design that differs from its defaults (`pipeline/shape_pass.py`). Each worker result keeps, for every module of its file, the first and last line, the names of the type parameters and the integer default of each value parameter (`module_extents`). A walk is one more result of the file, stored under the same file hash, with the module and its sorted integer values added to the part of the key that names what the walk reads from other files (a fifth element, present only for such a walk, so the key of every other result is unchanged). Combinations that differ only in a type parameter share one walk. The findings of a walk inside its module's lines are merged into the file's first result at read time; the walks themselves are stored, so a warm run walks no file again. The pass runs only when a symbol rule is enabled and elaborated widths are on, and it is for runs over files, not for the in-memory path.

A run compiles the file set for the judgments only when an enabled rule declares `needs_assignment_judgments`, or the run asks for `--report limits`. The connection report compiles nothing.

The source fingerprint means any edit to Verilinter's code, and any pyslang upgrade, refreshes cached rows on the next run without a manual step. The analyzer cache version is a small internal compatibility token that remains for changes the source hash cannot see, such as a deliberate change to what a row means.
When parser behavior, symbol-building behavior, cached payload shape, or rule logic changes in a way that
could make old worker results unsafe to reuse, this token should be bumped so cached per-file rows refresh
on the next run even if the input files themselves did not change.

Severity overrides are applied after cached worker results are loaded, so they do not invalidate the per-file analysis cache.

## Schema

The current schema version is `6`.

Verilinter treats schema compatibility separately from cache compatibility:
- `ANALYZER_CACHE_VERSION` controls whether cached per-file analysis blobs are still safe to reuse (currently `2026-12-04-overridable-parameters`)
- `SCHEMA_VERSION` controls whether the SQLite table layout is still compatible with the current code

If Verilinter opens a store with an older schema version and a supported migration path exists, it upgrades the
database in place before continuing. If no migration path exists, it fails fast with a clear error telling the
user to use a fresh store path or rebuild the existing store. That protects against reading relational tables
whose layout no longer matches what the current release expects.

## Versioning Policy

Use `ANALYZER_CACHE_VERSION` when:
- parser behavior changes
- symbol-building behavior changes
- rule logic changes in a way that can alter per-file worker results
- cached JSON payload shape changes and old cache blobs should be refreshed

Use `SCHEMA_VERSION` when:
- a table is added, removed, or renamed
- a column is added, removed, renamed, or repurposed
- relational constraints or persisted row semantics change

Schema creation and every migration step run inside a single write transaction (`BEGIN IMMEDIATE`). If a
migration fails or the process is killed partway through, the transaction rolls back and the store keeps its
previous schema and data, so the next run retries the migration from the start. Several processes opening the
same store at once take turns on the write lock, and the first one performs the migration.

Current migration policy:
- durable run-history tables should be migrated forward when practical
- disposable cache rows may be invalidated instead of migrated
- unsupported schema versions should fail clearly rather than being guessed at

Current supported schema migrations:
- `0 -> 1`: Initial store layout migration
- `1 -> 2`: Cascade deletion (`ON DELETE CASCADE`) across run child tables
- `2 -> 3`: Transitive header dependency tracking (`header_dependencies_json`)
- `3 -> 4`: The elaboration cache table (`cached_elaboration`)
- `4 -> 5`: The elaboration slice tables (`cached_elaboration_sets`, `cached_elaboration_files`)
- `5 -> 6`: Dropped the whole-set width record table (`cached_elaboration`) and the `expr_width` and `expr_signed` columns of the stored connections

Rebuild guidance:
- use `--no-cache` when you want a fresh analysis pass without deleting the store
- use a fresh `--store` path or delete the old store when a schema version has no supported migration path
- bump `ANALYZER_CACHE_VERSION` instead of `SCHEMA_VERSION` when only cache compatibility changed

## Refresh Behavior

Current refresh behavior is:
- every requested file path is still discovered and hashed on each run
- unchanged files can reuse cached per-file worker results (`cache_hit: true`)
- changed files are re-parsed and re-analyzed (`cache_hit: false`)
- cross-file module rules are rerun over the reconstructed batch view each time

### Partial Refresh Semantics & Cross-File Parity
When a subset of files in a multi-file project is modified, Verilinter executes a **partial refresh** (`hits: M, misses: K`). Diagnostics produced under partial refreshes maintain 100% equivalence with fresh (`--no-cache`) runs because:
1. **Hybrid Symbol Table Reconstruction**: The cross-file `SymbolTable` seamlessly merges module scopes, symbols, and instantiation edges loaded from SQLite with those produced by fresh worker AST walks.
2. **Dynamic Interface Re-Evaluation**: If a submodule renames or adds a port variable (e.g., `din_i` $\rightarrow$ `din_val_i`), an unchanged caller module retrieved from SQLite is re-evaluated against the new submodule interface. The cross-file engine accurately surfaces `UNKNOWN_NAMED_PORT_CONNECTION` and `NO_UNCONNECTED_INSTANCE_PORTS` on the caller even though the caller file was not re-parsed.
3. **Collision & Cross-File Invariant Checking**: Cross-file rules such as `DUPLICATE_MODULE`, `PORT_CONNECTION_WIDTH_MISMATCH`, and `NO_UNDRIVEN_SIGNAL` execute across both cached and fresh module records identically to cold runs.

Verilinter avoids repeated parsing and walking for unchanged files without a VCS-aware index or a separate "changed files only" database. It does not do Git-index-aware candidate selection, file watching, or whole-repo incremental scheduling.

## Failure Handling

The store is an optimization, so lint runs keep working when it cannot be used:
- a cached row with unreadable JSON, an unexpected payload shape, or malformed header-dependency data is treated as a cache miss and re-analyzed
- a store file that is not a valid SQLite database, or a read or write that fails (for example, `database is locked`), prints a `warning:` line to stderr and the run continues without the cache; `cache_stats` is then absent from the result
- a store with an unsupported schema version still fails fast, as described under Schema

Connections wait up to 30 seconds for a competing writer before reporting a lock error.

## Retention and Maintenance

Stores are created or migrated automatically when a lint run uses `--store PATH`. Cached file results and
recorded run history are retained until you remove them (rows written by an older Verilinter or pyslang
never match again, so `--prune-cache-days` is how they are cleared); Verilinter does not apply automatic retention.

Use the maintenance flags with `--store`; source paths are not required. Each command performs its work and then exits:

```bash
# Remove cached per-file results older than 30 days.
verilinter --store .verilinter.sqlite --prune-cache-days 30

# Keep the 100 most recently recorded runs and remove older run history.
verilinter --store .verilinter.sqlite --prune-runs-keep 100

# Reclaim unused SQLite pages after pruning.
verilinter --store .verilinter.sqlite --vacuum-store
```

The maintenance flags can be combined. They run in this order: cache pruning, run-history pruning, then vacuuming.
For example, a periodic cleanup can prune both kinds of data and reclaim the resulting disk space in one command:

```bash
verilinter --store .verilinter.sqlite --prune-cache-days 30 --prune-runs-keep 100 --vacuum-store
```

`--prune-cache-days` affects only reusable per-file cache entries. `--prune-runs-keep` removes older recorded
run summaries and their associated rows. `--vacuum-store` preserves remaining data but may take longer for a
large store, so it is most useful after pruning rather than on every lint run.

## Code Layout

`AnalysisStore` (`src/pkg/analysis_store.py`) is the object the pipeline and the CLI hold. It composes five parts in `src/pkg/store/`, each with one job:

| Module | Job |
|---|---|
| `connection.py` | opens the store file: connections, transactions, the write-ahead-log switch and the busy timeout. It knows no tables. |
| `schema.py` | creates the tables and migrates an older layout (`SCHEMA_VERSION`). |
| `cache.py` | the per-file analysis cache (`cached_file_analysis`): load, store, prune by age. |
| `elaboration_slices.py` | the per-file slices of an elaborated file set (`cached_elaboration_sets`, `cached_elaboration_files`): load, store only the rows that changed, prune by age. |
| `history.py` | run history (`analysis_runs` and its child tables): record a run, prune by count. |

`keys.py` holds `ANALYZER_CACHE_VERSION`, `selection_key`, `elaboration_keys` and `file_sha256`. The cache and the history do not import each other, and a test checks it.

## Single Store Design

Separate databases for "input-file edits" versus "analyzer-version edits" are not required by the current
design. The current model keeps one store and distinguishes those cases through:

- file-content hashes for source changes
- `ANALYZER_CACHE_VERSION` for analysis-compatibility changes
- `SCHEMA_VERSION` plus migrations for relational-layout changes

That keeps the user-facing setup simpler while still letting the tool refresh the right parts at the right time.

## Tables

### `schema_meta`

Stores schema metadata.

Columns:
- `key TEXT PRIMARY KEY`
- `value TEXT NOT NULL`

### `cached_file_analysis`

Stores reusable per-file worker results.

Columns:
- `file_path TEXT NOT NULL`
- `file_hash TEXT NOT NULL`
- `selection_key TEXT NOT NULL`
- `cached_at TEXT NOT NULL`
- `worker_result_json TEXT NOT NULL`

Primary key:
- `(file_path, file_hash, selection_key)`

Purpose:
- cache syntax diagnostics
- cache single-file symbol diagnostics
- cache module summaries
- cache instantiation and connection summaries needed for later cross-file passes

### `cached_elaboration_sets`

Stores one row for each elaborated file set; its rows in `cached_elaboration_files` go with it.

Columns:
- `set_id TEXT PRIMARY KEY` (hash of the file paths, include directories and defines)
- `input_key TEXT NOT NULL` (hash of the inputs the slices were made from)
- `cached_at TEXT NOT NULL`
- `meta_json TEXT NOT NULL` (facts about the whole set: for each file its content hash, a fingerprint of the file without the bodies of its procedural blocks, continuous assignments and declarations, a second fingerprint of its module headers and non-ANSI port declarations alone (an edit that changes the first and not the second left every port and parameter default as it was), whether it holds module declarations only, the modules it declares and the module types it instantiates; and the headers the set included)

### `cached_elaboration_files`

Stores one row for each file of an elaborated set that declares modules: the widths its modules' expressions have under each distinct combination of the parameters that affect a width, and which instance uses which combination.

Columns:
- `set_id TEXT NOT NULL` (`REFERENCES cached_elaboration_sets(set_id) ON DELETE CASCADE`)
- `file_path TEXT NOT NULL`
- `file_hash TEXT NOT NULL` (content hash of the file the slice was made from)
- `slice_hash TEXT NOT NULL` (hash of the combinations; it does not cover the instances, so an instance that reuses a known combination does not change it)
- `slice_json TEXT NOT NULL` (source paths are written once in a table of the slice; a module the walk's cap left incomplete is marked `limited` and lists the expressions whose width cannot depend on a parameter; a module the walk capped itself also keeps where it is declared, which the analysis limits report is written from; the operands of a generate `if` condition, `case` selector and `for` bound are recorded from the syntax in the scope that holds the construct, because slang keeps no expression for them; the constant of an expression is the value the compiler kept, or the value worked out when it kept none, so a whole-set compilation and the replay of one file store the same constant; an entry with no constant stores why: a runtime value, a value the compiler could not reduce to an integer (an x or z digit), or two answers that differed); the entry of a bare name also stores the packed dimensions of its resolved type as (left, right) pairs, so a select can be judged against the range the vector has in each instance; each combination also lists the places where the compiler rejected the width of an indexed part select in it (a width of zero or less, a width that is not constant), so that select width can be judged on each instance; each combination also stores the ports of the instances a connection site names, by the key of the instance's name and the generate scope it is in: for each port of the child module in declaration order, its direction, width and signedness (none for a real, a string, an unpacked aggregate or an interface port), whether it is declared with a type parameter, whether it is an interface port, the module the instance is of, and, for a port the instance binds with `.*`, the entry of the connected expression with the conversion to the port type and the assignment of an output taken off, whether the port takes the default value its module declares for it, the number of instances in the instance array the instance belongs to, and whether the port type is an integral vector (an unpacked array, a real or a string has no bit width to compare); each combination also lists the arms of generate constructs the compiler made a block for, by the key of the construct's text and the position of the arm in it (0 for the block of an `if` and the body of a loop, 1 for an `else`, the position of the item for a `case`), each with whether the combination elaborates it, so a reader that finds an arm in the syntax can tell an arm no instance elaborates from one nobody has information on; each combination also stores, for each actual argument of a call of a function or task (not an argument the call leaves out), by the key of the argument's text and the generate scope it is in, the formal the compiler passed it to: the name the callee declares, its direction, and its width and signedness (none when the formal is not an integral vector); an argument of a system function or task, which declares no formal, is stored with an empty name and no width, so a call the design elaborates can be told from one it does not
- `PRIMARY KEY (set_id, file_path)`

Purpose:
- keep what an elaboration found for one file apart from the other files, so a write replaces only the rows whose slice changed and a file with no change is not rewritten (a row whose hashes are unchanged and whose instances changed is written again)
- a row that cannot be read makes the whole set count as missing
- when only files whose fingerprint is unchanged have a new content hash (a body edit), elaborate those files alone and keep every other row
- when a changed file's module headers and non-ANSI port declarations are unchanged and something else of its structure changed (a value passed to a child, an override, an instance of a module type the file already instantiated, a generate condition, a body function), elaborate the changed modules with the modules below them, replace the instances below the stored instances of the changed modules and keep every other row; the rows of the modules below that were touched are written again
- when a changed file's module headers or non-ANSI port declarations changed (a port, a parameter or a default), elaborate the callers of its topmost changed modules under their stored combinations, which gives each changed module what its caller writes and leaves to the default; the combination of each caller and everything below it is replaced under the stored instances of the caller, and a changed module that is a top module is replayed itself with no value given. A caller that has a parameter its stored combination lacks is replayed only when no name goes up into it. The replay is not made when the callers and what they instantiate are more than half of the files
- when anything else changed (a module type that the file now instantiates or no longer does, because the modules that are tops may change; a package, a header or a define; a new or removed file; a name that leaves an instance or a caller; a compile error in a changed file or a caller), elaborate the whole set
- a module that has instances below it and is also instantiated outside what an edit replaces takes the whole run: the whole run records the instances below only one instance of a module for each set of parameters, the first it walks, and the stored record does not say which

### `analysis_runs`

Stores one row per recorded analysis execution.

Columns:
- `id INTEGER PRIMARY KEY AUTOINCREMENT`
- `created_at TEXT NOT NULL`
- `cwd TEXT`
- `format TEXT`
- `report_kind TEXT`
- `jobs INTEGER NOT NULL`
- `selection_key TEXT NOT NULL`
- `baseline_path TEXT`

Purpose:
- anchor a persisted lint run or report run

### `analysis_run_files`

Stores the files that participated in a recorded run.

Columns:
- `run_id INTEGER NOT NULL`
- `ordinal INTEGER NOT NULL`
- `file_path TEXT NOT NULL`
- `file_hash TEXT NOT NULL`
- `cache_hit INTEGER NOT NULL`

Primary key:
- `(run_id, ordinal)`

Purpose:
- preserve file order
- track whether each file came from cache or fresh analysis

### `analysis_run_diagnostics`

Stores persisted diagnostics for a run.

Columns:
- `run_id INTEGER NOT NULL`
- `ordinal INTEGER NOT NULL`
- `code TEXT NOT NULL`
- `category TEXT`
- `severity TEXT`
- `file TEXT`
- `line INTEGER NOT NULL`
- `col INTEGER NOT NULL`
- `message TEXT NOT NULL`

Primary key:
- `(run_id, ordinal)`

### `analysis_run_modules`

Stores discovered modules for a run.

Columns:
- `run_id INTEGER NOT NULL`
- `ordinal INTEGER NOT NULL`
- `module_name TEXT NOT NULL`
- `file TEXT`
- `line INTEGER NOT NULL`
- `col INTEGER NOT NULL`

Primary key:
- `(run_id, ordinal)`

### `analysis_run_instantiations`

Stores module instantiations for a run.

Columns:
- `run_id INTEGER NOT NULL`
- `ordinal INTEGER NOT NULL`
- `parent_module TEXT`
- `child_module TEXT`
- `instance_name TEXT`
- `file TEXT`
- `line INTEGER NOT NULL`
- `col INTEGER NOT NULL`
- `connection_style TEXT`

Primary key:
- `(run_id, ordinal)`

### `analysis_run_connections`

Stores per-connection details nested under an instantiation.

Columns:
- `run_id INTEGER NOT NULL`
- `instantiation_ordinal INTEGER NOT NULL`
- `ordinal INTEGER NOT NULL`
- `kind TEXT NOT NULL`
- `port_name TEXT`
- `expr_text TEXT`
- `expr_name TEXT`
- `file TEXT`
- `line INTEGER NOT NULL`
- `col INTEGER NOT NULL`

Primary key:
- `(run_id, instantiation_ordinal, ordinal)`

Purpose:
- preserve the exact port-binding structure that powered lint rules and connection reports

## Example Usage

Create and use a local store:

```bash
verilinter --store .verilinter.sqlite tests/data
```

Use the store but force fresh analysis:

```bash
verilinter --store .verilinter.sqlite --no-cache tests/data
```

Persist a connection report run:

```bash
verilinter --store .verilinter.sqlite --report connections tests/data
```

## Config

Example:

```toml
[verilinter]
store = ".verilinter.sqlite"
cache = true
jobs = 4
```

Supported storage-related config fields:
- `store`
- `cache`

## Tradeoffs

Worker results are stored as JSON blobs inside the cache table, while recorded run summaries are normalized into relational tables.

That gives us:
- simple cache round-tripping
- inspectable run history
- a stable path to future SQL queries over modules, instantiations, and diagnostics
- one local SQLite file instead of separate cache and history databases
- independent handling for input-file edits versus analyzer-version edits

Cache correctness details:

- Package-export fingerprints invalidate consumers when the visible package
  names change, even if the consumer source did not change.
- Include search order is significant and is preserved in the cache key.
- Direct and transitive `include` dependencies are stored with their SHA-256
  hashes (`header_dependencies_json`), so a changed header invalidates every
  file that includes it, even when the including file did not change.
- Files are parsed with fresh source managers so repeated analyses observe
  edits within the same Python process.
- Analyzer changes invalidate old entries through `ANALYZER_CACHE_VERSION`.

It does not provide automatic cache eviction; see Retention and Maintenance.
