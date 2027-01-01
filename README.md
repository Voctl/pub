pub
===

A lightweight, self-hosted source code cross-reference browser.

pub lets you explore public source repositories through a web interface. You
can browse directory trees, read syntax-highlighted source files, navigate
from a symbol to its definition, find all references to a symbol, and search
across the indexed codebase.

The generated site is static HTML served by nginx. No application server or
database is required at runtime.

What it is
----------

- A source cross-reference system similar to LXR, OpenGrok, and cgit
- Definitions and declarations from Universal Ctags
- References precomputed once into a reusable `xref.tsv` index using GNU
  GLOBAL (when installed) plus a comment/string-aware lexical pass
- Symbol pages, dedicated reference pages, and inline definition links in
  source view; lookups read the index and never rescan the repository
- Syntax highlighting via Pygments
- Static HTML output served by nginx
- Designed for a small ARM64 Alpine Linux server

What it is not

- Not a Git hosting platform
- Not a code review tool
- Not a pastebin
- Not a package repository

Requirements
------------

**Runtime (site serving):**

    nginx

**Indexing:**

    python3 (3.6 or later)
    python3-pygments (py3-pygments on Alpine)
    git
    ctags (Universal Ctags strongly recommended)

**Optional reference engine:**

    GNU GLOBAL (gtags + global) for verified C/C++ references.
    Without it, pub uses its built-in single-pass lexical index.

**On Alpine Linux:**

    apk add python3 py3-pygments git grep ctags

GNU GLOBAL is not currently packaged for Alpine; see `docs/install.md` for a
user-prefix source build. On Debian/Ubuntu: `apt install universal-ctags global`.

Universal Ctags gives full C/C++ symbol support (functions, structs,
typedefs, macros, enums). Without ctags the system still generates a
browsable site with syntax highlighting, but symbol pages and the symbol
search index are empty.

The system runs correctly without ctags; it logs a warning and continues.

Supported languages
-------------------

Symbol cross-reference (definitions + references) requires ctags. Universal
Ctags supports:

    C, C++, Python, Go, Java, Ruby, Perl, PHP, JavaScript, TypeScript,
    Rust, Swift, Kotlin, C#, Haskell, OCaml, Lua, Vim script, Make,
    Assembly, SQL, Fortran, Ada, D, Nim, Zig, Erlang, Elixir, and more.

For every language, file browsing and syntax highlighting work regardless of
ctags support. Pygments handles the highlighting.

Symbol cross-reference is most complete for C and C++. For other languages,
the quality depends on the ctags parser for that language.

Installation
------------

Clone the repository:

    git clone https://github.com/Voctl/pub.git
    cd pub

Install dependencies (Alpine Linux):

    doas apk add python3 py3-pygments git grep ctags

Verify:

    make check-deps

Configuration
-------------

pub reads a JSON config file. By default it is `/srv/pub-data/config.json`.
Override with the `PUB_CONFIG` environment variable.

Format:

    {
      "projects": [
        {
          "slug": "kilo",
          "name": "kilo",
          "url": "https://github.com/antirez/kilo.git",
          "branch": "master",
          "description": "A small text editor in C",
          "languages": "C"
        }
      ]
    }

Fields:

| field       | required | description                              |
|-------------|----------|------------------------------------------|
| slug        | yes      | URL identifier (a-z, 0-9, hyphen, _)     |
| url         | yes      | Public HTTPS git URL                     |
| name        | no       | Display name (defaults to slug)          |
| branch      | no       | Branch to index (defaults to main)       |
| description | no       | Short description shown on the homepage  |
| languages   | no       | Language list shown on the homepage      |

Adding a repository
-------------------

    ./scripts/pub add <slug> <git-url> [options]

Options:

    --name    display name
    --desc    short description
    --branch  branch to track (default: main)
    --langs   language list for display

Example:

    ./scripts/pub add kilo https://github.com/antirez/kilo.git \
        --name kilo --desc "A small text editor in C" \
        --branch master --langs C

Management commands
-------------------

    ./scripts/pub add <slug> <url>   Add a repository
    ./scripts/pub remove <slug>      Remove a repository
    ./scripts/pub list               List configured repositories
    ./scripts/pub update [<slug>]    Clone or fetch repository
    ./scripts/pub index [<slug>]     Build symbol index
    ./scripts/pub render             Generate HTML site
    ./scripts/pub deploy [<slug>]    update + index + render
    ./scripts/pub status             Show configuration and index state

Building indexes
----------------

Clone all configured repositories and build their indexes:

    ./scripts/pub update
    ./scripts/pub index

Or do both steps plus site generation in one command:

    ./scripts/pub deploy

Index data is stored in `/srv/pub-data/index/<slug>/` by default.

Generated site
--------------

After indexing, generate the static site:

    ./scripts/pub render

The site is written to `/srv/pub/` by default.

If rendering fails, the previous site is preserved.

URL structure:

    /                                   project list
    /project/<slug>/                    project overview
    /project/<slug>/tree/               root directory
    /project/<slug>/tree/<path>/        subdirectory
    /project/<slug>/source/<path>       source file (pre-rendered HTML)
    /project/<slug>/symbol/<name>.html  definition, declaration, ref preview
    /project/<slug>/references/<name>.html  full reference list
    /project/<slug>/symbols/            full symbol index (no-JS fallback)
    /project/<slug>/search/             symbol, reference, file, content search

Source file line anchors use `#L<n>`:

    /project/kilo/source/kilo.c#L120

Deploying with nginx
--------------------

Install the nginx configuration:

    doas cp nginx/pub.conf /etc/nginx/http.d/pub.conf
    doas nginx -t
    doas nginx -s reload

The default configuration listens on port 8080 and serves from `/srv/pub`.

To start nginx manually (no systemd):

    nginx

To reload after a configuration change:

    nginx -s reload

To stop:

    nginx -s stop

Running in Termux/PRoot (Alpine aarch64)
-----------------------------------------

pub is designed for this environment. The constraints it respects:

- One indexing process at a time (no parallel jobs)
- Sequential HTML generation
- Configurable resource limits
- No systemd required
- nginx static serving only

Start nginx after boot:

    nginx

Deploy or update the site:

    PUB_CTAGS=/usr/bin/ctags ./scripts/pub deploy

If the ctags binary is not in `PATH`, set `PUB_CTAGS`:

    export PUB_CTAGS=/path/to/ctags
    ./scripts/pub index

Environment variables
---------------------

| variable   | default             | description                |
|------------|---------------------|----------------------------|
| PUB_DATA   | /srv/pub-data       | Data root (repos + indexes)|
| PUB_SITE   | /srv/pub            | Generated site root        |
| PUB_CONFIG | $PUB_DATA/config.json | Configuration file       |
| PUB_CTAGS  | ctags               | Path to Universal Ctags    |
| PUB_GLOBAL | global              | Path to GNU GLOBAL `global` (optional) |
| PUB_GTAGS  | gtags               | Path to GNU GLOBAL `gtags` (optional) |

Resource limits
---------------

pub is conservative by default:

- Skips binary files (detected by null byte scan)
- Skips `.git`, `node_modules`, `vendor`, `dist`, `target`, `__pycache__`,
  `_build`, `.build`, `CMakeFiles`, `.cache`, `coverage`
- Skips files larger than 2 MiB
- Handles broken symlinks safely and skips symlinks that resolve outside the
  repository root
- Validates repository-relative paths read from the index (no absolute paths
  or `..` traversal)
- Builds the reference index once per repository with sequential, bounded
  work (no parallel indexing jobs, no per-symbol subprocess/grep)
- Indexes one repository at a time
- Preserves the previous site if rendering fails
- Preserves the previous index if indexing fails

Search
------

The search page at `/project/<slug>/search/` provides:

- Symbol name search (contains, prefix, exact)
- Reference search (find symbols and open their full reference list)
- File name search
- Source content search (over precomputed line index)

Search loads static JSON indexes in the browser. No server-side search
endpoint and no per-query repository scan are needed.

The JSON indexes are at:

    /project/<slug>/search/symbols.json   -- definitions (symbol/kind/file/line)
    /project/<slug>/search/files.json     -- file paths and languages
    /project/<slug>/search/refs.json      -- symbol -> reference count
    /project/<slug>/search/content.json   -- source lines for content search

`content.json` is the largest of the four (one truncated record per source
line). It is only fetched when "source content" search is selected.

Symbol pages at `/project/<slug>/symbol/<name>.html` list definitions,
declarations, and a preview of references without JavaScript; the dedicated
`/project/<slug>/references/<name>.html` pages list every reference. The
symbols listing at `/project/<slug>/symbols/` provides a no-JS table of all
indexed symbols with reference counts.

Security
--------

- Repository slugs are restricted to `[A-Za-z0-9_-]`
- Repository URLs must start with `https://`
- Repository addition requires administrative access to the server
- Cloned repositories and index data are stored outside the web root
- nginx denies access to hidden files and `.git`
- All user-visible output is HTML-escaped
- Reference search patterns are validated before passing to grep

See `docs/security.md` for full details.

Build system
------------

    make                # check syntax
    make check          # run full test suite
    make check-syntax   # syntax check only
    make check-deps     # verify runtime dependencies
    make deploy         # update + index + render
    make apk-deps       # install Alpine packages

Tests
-----

The test suite requires no network access. It creates small fixture
repositories locally and verifies:

- File collection, binary/large-file skipping, and out-of-root symlink skip
- ctags definition and prototype/declaration extraction
- Real multi-file C references with exact file/line navigation
  (definition, declaration, call sites, nested directories)
- Reference classification (the definition/declaration line is not listed
  as an ordinary reference) and de-duplication
- Index-only repeated lookups that open zero source files
- GNU GLOBAL + lexical and lexical-only engine paths
- Configuration management and CLI exit behaviour
- HTML generation correctness, HTML escaping, and URL encoding
- Path traversal protection (slugs and index file paths)
- Missing repository handling and failed-index/site preservation
- Atomic index staging and absence of temp-directory leftovers
- Line anchors and the nginx configuration directives
- A fast benchmark smoke test

    PUB_CTAGS=/path/to/ctags make check

To exercise the GNU GLOBAL backend in tests, also export
`PUB_GLOBAL=/path/to/global` and `PUB_GTAGS=/path/to/gtags` (otherwise the
built-in lexical backend is tested). The standalone benchmark lives at
`tests/bench_xref.py`.

Troubleshooting
---------------

**ctags not found:**

    apk add ctags
    # or build Universal Ctags from source

**Symbol index empty:**

Check `PUB_CTAGS` points to Universal Ctags, not BSD ctags. BSD ctags only
supports basic function and variable tagging without line numbers.

**Render fails:**

Check that `PUB_DATA` and `PUB_SITE` directories are writable. The previous
site is preserved on failure.

**Large repository is slow:**

Indexing is linear and reads each file once. References are computed during
indexing into `xref.tsv`; rendering and symbol lookups only read that index,
so viewing a symbol never rescans the tree. The old design ran one `grep`
per symbol over every file (O(symbols × files) subprocesses and scans) and
was removed.

Measure the current implementation on your own hardware with the
deterministic benchmark (no downloads):

    python3 tests/bench_xref.py                 # tiny + medium + large
    python3 tests/bench_xref.py --sizes medium  # one size
    python3 tests/bench_xref.py --json bench.json

On an x86_64 development host, the "large" synthetic C fixture (123 files,
1,804 symbols, 13,562 references) indexed in about 0.6 s, served 20,000
in-memory reference lookups in about 0.04 s with zero source files opened,
and generated the full site in about 2.5 s. Treat those as development-host
numbers, not ARM64/PRoot measurements; run the benchmark on the phone.

**References are missing or incomplete:**

- Confirm `ctags` is Universal Ctags and the symbol appears in `tags.tsv`.
- Check `meta.json`: `xref_engine` is `gnu-global+lex` or `builtin-lex`, and
  `reference_count` is non-zero.
- If you rely on GNU GLOBAL, confirm both `global` and `gtags` are the same
  version and set `PUB_GLOBAL`/`PUB_GTAGS`. Without them the lexical index is
  used; it is identifier-based and may be less precise for complex macros.
- Re-index after changing sources: `./scripts/pub index <slug>`.

License
-------

See LICENSE.
