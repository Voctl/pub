Configuration
=============

Configuration file
-------------------

pub reads a JSON file at `$PUB_DATA/config.json` (default:
`/srv/pub-data/config.json`). Override the path with `PUB_CONFIG`.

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

Project fields
--------------

slug (required)
    Unique identifier. Used in URLs and directory names.
    Allowed characters: A-Z, a-z, 0-9, hyphen, underscore.
    Must not be empty, `.`, or `..`.

url (required)
    Public HTTPS Git URL. Must start with `https://`.
    HTTP URLs are rejected to avoid accidental unencrypted clones.

name
    Human-readable display name. Defaults to the slug.

branch
    Branch or ref to clone and index. Defaults to `main`.

description
    Short description shown on the homepage and project page.

languages
    Language list for display only (e.g. `"C, Python"`).
    Does not affect which files are indexed.

Managing the configuration
--------------------------

Use the `pub` script rather than editing the JSON directly:

    ./scripts/pub add <slug> <url> [options]
    ./scripts/pub remove <slug>
    ./scripts/pub list

Options for `add`:

    --name    display name
    --desc    description
    --branch  branch (default: main)
    --langs   languages

The config file is updated atomically (write to temp, then rename).

Environment variables
---------------------

PUB_DATA
    Data root directory. Contains `repos/`, `index/`, and `config.json`.
    Default: `/srv/pub-data`

PUB_SITE
    Generated site directory. Served by nginx.
    Default: `/srv/pub`

PUB_CONFIG
    Path to the JSON configuration file.
    Default: `$PUB_DATA/config.json`

PUB_CTAGS
    Path to the Universal Ctags binary.
    Default: `ctags` (looked up in `$PATH`)

PUB_GLOBAL
    Path to the GNU GLOBAL `global` binary. When unset, pub looks for
    `global` on `$PATH`. If neither is available, references are produced by
    the built-in lexical index. Optional.

PUB_GTAGS
    Path to the GNU GLOBAL `gtags` binary. Default: `gtags` on `$PATH`.
    Must belong to the same GNU GLOBAL installation as `PUB_GLOBAL`. Optional.

Directory layout
----------------

    $PUB_DATA/
        config.json         -- project configuration
        repos/
            <slug>/         -- git clone (shallow)
        index/
            <slug>/
                files.tsv   -- file list with sizes and languages
                tags.tsv    -- symbol definitions and declarations
                xref.tsv    -- precomputed references (symbol/file/line/text)
                meta.json   -- counts, engine, commit, timestamps
                gtags/      -- optional GNU GLOBAL database (internal)

    $PUB_SITE/
        index.html          -- homepage
        pub.css             -- stylesheet
        project/
            <slug>/
                index.html
                tree/...
                source/...          -- pre-rendered HTML at the source path
                symbol/<sym>.html
                references/<sym>.html
                symbols/index.html
                search/
                    index.html
                    symbols.json
                    files.json
                    refs.json
                    content.json

Excluded directories
--------------------

The following directories are never indexed, regardless of configuration:

    .git
    node_modules
    vendor
    .vendor
    dist
    build
    __pycache__
    .tox
    venv
    .venv
    env
    .env
    target
    _build
    .build
    CMakeFiles
    .cache
    coverage
    .nyc_output

Hidden directories (names starting with `.`) are also excluded, except that
`.git` is listed explicitly above for clarity.

File size limit
---------------

Files larger than 2 MiB are skipped. This is a hard limit to prevent memory
exhaustion when generating syntax-highlighted HTML for extremely large
generated files.

Binary file detection
---------------------

Files containing a null byte (`\x00`) in the first 8 KiB are treated as
binary and skipped. Source files, Makefiles, and configuration files are
never binary in practice.
