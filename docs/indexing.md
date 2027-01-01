Indexing
========

pub builds three reusable indexes for each repository: a **file** index, a
**symbol definition** index, and a **reference** index. Rendering the website
only reads these indexes; it never scans the repository or runs `grep` per
symbol.

All index data is written to `$PUB_DATA/index/<slug>/`.

File index (`files.tsv`)
------------------------

The file index lists every indexed source file:

    src/main.c    1024    c
    src/util.h     512    c
    README.md      256    markdown

Columns: relative path, size in bytes, language identifier.

Language is detected from the file extension and a small set of known file
names (`Makefile`, ...). Files without a recognised extension still appear in
the file index; they are browsable but get no syntax highlighting.

Symbol index (`tags.tsv`)
-------------------------

The symbol index contains one row per ctags tag (definitions **and**
declarations):

    main        function    src/main.c    42
    process     function    src/util.c    17
    calculate   prototype   include/calculator.h   4
    Request     struct      src/types.h   8
    MAX_SIZE    macro       src/defs.h    3

Columns: symbol name, kind, relative file path, line number.

Kind values come from Universal Ctags. Common C kinds:

    function    -- function definition
    prototype   -- function declaration (prototype); enabled explicitly
    externvar   -- external / forward variable declaration
    struct      -- struct tag
    union       -- union tag
    typedef     -- typedef
    macro       -- preprocessor macro (#define)
    enum        -- enum tag
    enumerator  -- enum value
    variable    -- variable definition
    member      -- struct/union member

`prototype` and `externvar` rows are treated as **declarations**, not
definitions, by the renderer.

The symbol index is empty if ctags is not available. File browsing, syntax
highlighting, and the lexical reference index still work, but symbol pages are
only generated for symbols ctags discovered.

Reference index (`xref.tsv`)
----------------------------

The reference index is the precomputed answer to "where is this symbol used?":

    calculate    src/main.c      5    return calculate(2, 3);
    calculate    src/worker.c    5    return calculate(10, 20);

Columns: symbol, relative file path, line number, source-line excerpt.

Properties:

- Built **once** during indexing by scanning the collected file set a single
  time (plus an optional GNU GLOBAL database query).
- One row per `(symbol, file, line)`; repeated uses of a symbol on the same
  line are de-duplicated.
- The symbol's own **definition** line and its **declaration/prototype**
  lines are excluded from references. They are shown in the Definition and
  Declaration sections instead. A line that defines one symbol but calls
  another is still kept as a reference for the called symbol.
- Comments, string literals, and character literals are blanked before
  tokenising, so mentions in prose or strings are not counted as code
  references.
- Only identifiers that appear in `tags.tsv` are recorded.

The renderer loads `xref.tsv` once and answers every symbol page and
`references/<symbol>.html` page from memory. Repeated lookups open **zero**
source files.

Reference engines
-----------------

Two backends can produce reference data; their results are merged and
de-duplicated.

### GNU GLOBAL (preferred for C/C++)

If `gtags` and `global` are available (on `PATH`, or via `PUB_GTAGS` /
`PUB_GLOBAL`), pub:

1. Builds an out-of-tree GLOBAL database in `index/<slug>/gtags/`, constrained
   to exactly the same file list as ctags (`gtags -f filelist`). The source
   tree is not modified.
2. Bulk-extracts all references and definitions with a single
   `global -a -x -r -e '.*'` query (and the `-d` variant for definitions).
   There is **no `global` process per symbol**.
3. Parses the machine-readable `-x` output, decodes encoded spaces in paths,
   and keeps only rows whose file is in the indexed file set.

GNU GLOBAL provides verified C/C++/Java-style cross-referencing for functions,
variables, macros, typedefs, enums and struct tags. It does not record
struct/union **members** in all versions; those are covered by the lexical
pass.

On Debian/Ubuntu the packages are `global` (provides `global` and `gtags`) and
`universal-ctags`. Alpine Linux does not currently package GNU GLOBAL; build it
into a user prefix if you want the engine (see `docs/install.md`).

### Built-in lexical index (zero-dependency default and supplement)

When GLOBAL is absent, or for identifier kinds GLOBAL does not cover, pub runs
a single linear pass over the source files. It is not a compiler: it performs
comment/string-aware whole-word identifier matching against the ctags symbol
set and classifies each occurrence as definition, declaration, or reference
using the ctags locations. This is the same class of analysis used by
traditional lexical source browsers, and it is fast and predictable. It is
**not** the old per-symbol `grep` loop: every file is read once total, not once
per symbol.

`meta.json` records which engine produced the index (`xref_engine`:
`gnu-global+lex` or `builtin-lex`), reference counts, the indexed commit, and
tool status.

Exactly which files are scanned
-------------------------------

There is one authoritative file walk (`collect_files` in `pub-index`). It:

- Resolves the repository root with `realpath`.
- Prunes hidden directories and the junk-directory set (`.git`,
  `node_modules`, `vendor`, `dist`, `build`, `target`, `_build`,
  `CMakeFiles`, `__pycache__`, ...).
- Skips hidden files, non-regular files, broken symlinks, files larger than
  2 MiB, and binary files (NUL byte in the first 8 KiB).
- Skips symlinks whose resolved target is outside the repository root.
- Emits repository-relative paths.

The resulting absolute-path list is written to `filelist.txt` and handed to
**both** ctags and `gtags -f`, and the same entries drive the lexical pass.
No tool is given a directory to walk on its own, so none can wander into
`node_modules`, a sibling checkout, or a path outside the root.

The renderer independently validates paths from `files.tsv`: it rejects
absolute paths and `..` components and re-checks `realpath` containment before
opening a source file.

Commit recorded
---------------

If the repository is a Git checkout, `pub-index` records `git rev-parse HEAD`
in `meta.json` (`commit`). No Git hooks or repository-provided programs are
executed; this is a single read-only `rev-parse`.

Running the indexer
-------------------

Index all configured repositories:

    ./scripts/pub index

Index one repository:

    ./scripts/pub index <slug>

The `pub` wrapper writes to a temporary staging directory
(`index/<slug>.tmp.<pid>`) and atomically renames it into place only when
`pub-index` exits successfully. If indexing fails, the temporary directory is
removed and the previous `index/<slug>` is left untouched. `pub-index` itself
also writes each TSV/JSON file via temp-file-plus-rename.

Forcing a full re-index
------------------------

Delete the index directory for the repository:

    rm -rf /srv/pub-data/index/<slug>
    ./scripts/pub index <slug>

The old `refs/` per-symbol cache from older pub versions is no longer written.
If an index has no `xref.tsv`, the renderer will read a legacy `refs/*.tsv`
cache if present, but it never runs `grep` to rebuild it; re-index to produce
`xref.tsv`.

Viewing index metadata
----------------------

    ./scripts/pub status

Shows file count, symbol count, indexing timestamp, and clone state. The
`meta.json` file additionally contains `tag_count`, `reference_count`,
`reference_symbol_count`, `files_scanned_for_refs`, `xref_engine`,
`gnu_global`, `index_format`, and `commit`.

ctags configuration
--------------------

pub invokes Universal Ctags with approximately:

    ctags --output-format=u-ctags \
          --fields=+n+K \
          --kinds-C=+p+x --kinds-C++=+p+x \
          --input-encoding=utf-8 --output-encoding=utf-8 \
          -f tags.raw -L filelist.txt

`--fields=+n` adds line numbers and `--fields=+K` adds the long kind name.
`--kinds-C=+p+x` (and the C++ equivalent) enables function prototypes and
external variable declarations, which are disabled by default. pub does **not**
pass `--extras=`, so ctags' default file-scoped tags (static functions,
typedefs, macros) are retained.

The `-L filelist.txt` option passes the pre-computed file list rather than
having ctags walk the directory, so pub's skip and containment rules apply
before ctags sees any file.

Language support
----------------

- **Definitions (ctags):** C, C++, Python, Go, Java, Ruby, Perl, PHP,
  JavaScript, TypeScript, Rust, Swift, Kotlin, C#, Haskell, OCaml, Lua, Vim,
  Make, Assembly, SQL, Fortran, Ada, D, Nim, Zig, Erlang, Elixir, and more.
- **References:** the GNU GLOBAL backend is strongest for C/C++/Java-style
  code; the lexical backend works for any language whose identifiers follow
  the `[A-Za-z_][A-Za-z0-9_]*` shape and whose comments/strings use common
  C-style syntax. For other languages the lexical results are best-effort.
- **Browsing/highlighting:** every non-binary collected file gets a page;
  Pygments supplies highlighting for hundreds of languages.

Do not infer reference support for a language merely because ctags lists
symbols for it. Definitions and references are separate indexes.
