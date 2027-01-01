Architecture
============

pub generates a static HTML source cross-reference site from one or more
public Git repositories.

Components
----------

**scripts/pub**

The management shell script. Provides `add`, `remove`, `list`, `update`,
`index`, `render`, `deploy`, and `status` commands. Delegates configuration
work to `pub-config` and indexing work to `pub-index` and `pub-render`.

**scripts/pub-config**

Python helper for reading and writing the JSON configuration file. Called by
`pub` to avoid embedding Python heredocs in a shell script.

**scripts/pub-index**

Walks a source repository once, skipping binary files, known junk
directories, out-of-root symlinks, and oversized files. Calls Universal
Ctags to extract symbol definitions and declarations with line numbers.
Builds the reference index with GNU GLOBAL (when available) plus a single
lexical pass. Writes to the index directory:

    files.tsv    -- relpath TAB size TAB lang
    tags.tsv     -- symbol TAB kind TAB file TAB line
    xref.tsv     -- symbol TAB file TAB line TAB excerpt (references only)
    meta.json    -- counts, engine, commit, indexed_at, ctags_ok
    gtags/       -- optional GNU GLOBAL database (internal; never published)

**scripts/pub-render**

Reads the config and all indexes. Generates the static HTML tree:

    /index.html                          -- homepage
    /pub.css                             -- stylesheet
    /project/<slug>/index.html           -- project overview
    /project/<slug>/tree/...             -- directory listings
    /project/<slug>/source/...           -- syntax-highlighted source
    /project/<slug>/symbol/<name>.html   -- definition + references
    /project/<slug>/symbols/index.html   -- full symbol table (no-JS)
    /project/<slug>/search/index.html    -- search page
    /project/<slug>/search/symbols.json  -- symbol search index
    /project/<slug>/search/files.json    -- file search index

**nginx/pub.conf**

A minimal nginx server block. Serves the static site from `/srv/pub` on
port 8080. Denies access to hidden files and returns 404 for non-existent
paths.

Data flow
---------

    git clone/fetch
         |
         v
    source repo  ---->  pub-index  ---->  tags.tsv   (definitions/declarations)
    (data/repos/)                         files.tsv
                                          xref.tsv   (references, built once)
                                          meta.json  (+ commit, engine)
                                          gtags/     (optional engine DB)
                 \
                  \--->  pub-render  ---->  static HTML tree
                  reads tags,files,xref     (data/site/)
                              |
                              v
                           nginx
                           (serves site/)

Indexing pipeline
-----------------

1. `pub update` clones or shallow-fetches the repository.
2. `pub index` stages into a temporary directory and calls `pub-index`:
   - Walks the repository once with `os.walk`, pruning hidden/skip dirs,
     enforcing realpath containment, and skipping binary/oversized files.
   - Writes the authoritative file list (`filelist.txt`).
   - Runs `ctags -L <filelist> --fields=+n+K --kinds-C=+p+x ...` for
     definitions and declarations; parses output into `tags.tsv`.
   - Builds `xref.tsv` once: a comment/string-aware lexical pass over the
     same file set, merged with a bulk GNU GLOBAL query when `gtags`/`global`
     are installed. Definition/declaration lines are classified and excluded
     from the reference rows.
   - Records the git commit, engine, and counts in `meta.json`.
   - Writes `files.tsv`. On success the wrapper atomically replaces the old
     index; on failure the previous index is preserved.

Rendering pipeline
------------------

1. `pub render` calls `pub-render`:
   - Renders the site to a temporary directory.
   - On success, atomically replaces the live site directory.
   - On failure, the previous site is preserved.

For each project:
   - Reads `tags.tsv`, `files.tsv`, `xref.tsv`, `meta.json` once.
   - Generates directory tree pages from `files.tsv`.
   - Reads each source file once; runs Pygments for syntax highlighting,
     splits highlighted HTML into per-line spans, and links identifier tokens
     to their unique definition (or the symbol page when ambiguous).
   - Builds the client-side `content.json` search index during that same read.
   - Renders symbol pages (definition, declaration, reference preview) and one
     full `references/<symbol>.html` page per symbol from `xref.tsv`.
   - Writes one HTML page per source file, one per symbol, one references page
     per symbol, and one per directory.
   - Writes `symbols.json`, `files.json`, `refs.json`, and `content.json` for
     client-side search. No repository scan or `grep` happens during render.

Symbol cross-reference
----------------------

Definitions and declarations come from Universal Ctags (`tags.tsv`, with
prototypes enabled). References come from the precomputed `xref.tsv`, which is
built once at index time by two cooperating backends:

- **GNU GLOBAL** (`gtags`/`global`) is the verified C/C++ cross-reference
  engine when installed. pub builds a constrained out-of-tree database and
  bulk-queries it; it never runs one `global` process per symbol.
- A **single-pass lexical index** is always built. It is comment/string-aware,
  records only known symbols, classifies definition/declaration/reference by
  ctags location, de-duplicates `(file, line)`, and covers kinds GLOBAL may
  omit (notably struct/union members). It also serves as the zero-dependency
  fallback.

Definition and declaration lines are not listed as ordinary references; they
appear in their own sections. A line defining one symbol may still reference
another and is recorded for the referenced symbol.

The website and the `find_references(symbol, refs_index)` lookup read the
in-memory `xref.tsv` table. A visitor opening a symbol page therefore causes no
repository scan and no subprocess. The old design ran `grep` once per symbol
over every file (O(symbols × files) subprocesses and scans); it was removed.

The lexical backend is identifier-based rather than a full compiler, so it is
intentionally described as a lexical cross-reference. GNU GLOBAL improves
accuracy for C/C++; neither backend resolves every macro expansion or
overloaded name perfectly.

Measured example (deterministic synthetic C fixture, dev x86_64 host)
---------------------------------------------------------------------

`tests/bench_xref.py` generates the fixture and reports timings. For the
"large" case (123 files, 1,804 symbols, 13,562 references):

- indexing (ctags + gtags + lexical pass): ~0.6 s
- 20,000 reference lookups from the loaded index: ~0.04 s, opening 0 source files
- full HTML generation: ~2.5 s

The important property is asymptotic: lookup cost is proportional to the
returned rows, not to repository size, and indexing reads each file once.
Re-run the benchmark on the target hardware for device-specific numbers; do
not extrapolate these x86 figures to the ARM64 phone.

Memory and resource use
-----------------------

For a typical small C project (1,000 files, 10,000 symbols):

- `pub-index` peak memory: ~50 MiB (ctags subprocess, Python overhead)
- `pub-render` peak memory: ~100 MiB (Pygments, HTML string building)
- Generated site size: ~200 MiB (HTML files are verbose)

For a large project (50,000 files), expect proportionally more. The indexer
processes files sequentially and does not hold the whole repository in memory
(the lexical pass keeps one occurrence map keyed by symbol, which is roughly
proportional to the number of indexed identifier occurrences).

Reference computation is part of indexing, runs sequentially with no parallel
jobs, and writes `xref.tsv` once. Rendering and repeated symbol lookups reuse
that file; they never recompute references or rescan the tree.

Static site
-----------

The generated site has no server-side dynamic components. All pages are HTML
files. Search works via a small JSON index loaded in the browser by a
~100-line inline script.

This means:

- No CGI, WSGI, or application server needed at runtime
- nginx serves files directly from disk
- The site can be copied to any web host that serves static files
- The site works without JavaScript for all functionality except the
  interactive search box (a full symbol table is available as a plain HTML
  page)
