pub
===

`pub` is a small, C-focused static UNIX manual page archive.  It imports
mdoc and traditional man sources from local collections, validates them with
mandoc, renders a static HTML site, and serves it with nginx on port 8080.

The implementation uses only the Python standard library, POSIX shell, and
mandoc.  There is no database, web framework, build system, or external API.
The generated site uses local CSS and a small local JavaScript search page.

Requirements
------------

- Python 3
- mandoc (`mandoc -Thtml` and `mandoc -Tlint`)
- POSIX shell
- nginx for serving the built site
- `gzip`, `bzip2`, and `xz` content is read by `pub` with Python's standard
  library; the command-line tools are not required to import compressed pages

Ready-made manual pages
-----------------------

Fetch the official Linux man-pages 6.21.1 pages from kernel.org, verify the
SHA-256 checksum, import them, and build the site in one command:

    ./scripts/fetch-man-pages

or:

    make man-pages

The Linux collection is marked `verified` after a page-by-page license audit.
Only pages whose source header carries a verified license are published; the
two pages with no legal header and the legacy BSD-on-CDROM pages whose
permission is not explicit are retained locally in `PUB_DATA` but excluded
from the site.  Every published page links to its preserved original nroff
source under `/source/<collection>/<name>.<section>.txt`, and `/licenses/`
shows redistribution status, license permissions/conditions, usage counts,
complete upstream license texts, and excluded collections and pages.

POSIX.1-2017 pages are optional and disabled by default because the scope of
permission to redistribute reformatted pages has not been established:

    ./scripts/fetch-man-pages --include-posix
    ./scripts/fetch-man-pages --only posix

POSIX pages are imported only for local audit with status `unverified` and
are excluded from all public output, including rendered pages, search, and
sources.  The same policy applies to every collection imported without
`--redistribution verified --redistribution-summary "..."`.

The download is cached under `PUB_DATA/sources`; the source tarballs include
their license texts.  No unlicensed manuals are scraped, and existing
collections/data in `PUB_DATA` are preserved.  Requires network access to
`www.kernel.org` for the first download.

Quick start
-----------

    ./scripts/pub import tests/fixtures/collection --name base --title "Base Manuals" \
        --redistribution verified \
        --redistribution-summary "Fixture pages with audited per-page licenses"
    ./scripts/pub list
    ./scripts/pub build
    ./scripts/pub whatis memcpy
    ./scripts/pub search "string.h"
    ./scripts/pub status

By default data lives in `$HOME/.local/share/pub-data` and the generated site
in `$HOME/.local/share/pub-site`.  Override them with `PUB_DATA` and
`PUB_SITE`.  Internal configuration defaults to `$PUB_DATA/config.json` and
can be overridden with `PUB_CONFIG`.

Create a starter page and validate it:

    ./scripts/pub new mycall 2 --dir ./my-pages
    ./scripts/pub check ./my-pages/mycall.2

Command line
------------

    pub import <directory> [--name SLUG] [--title TITLE]
                           [--description TEXT] [--priority N]
                           [--license-file FILE ...] [--notice-file FILE ...]
                           [--redistribution verified|unverified]
                           [--redistribution-summary TEXT] [--source-url URL]
    pub remove <collection>
    pub list
    pub build
    pub deploy
    pub search <query> [--section SECTION]
    pub whatis <name> [--section SECTION]
    pub status
    pub check [FILE ...]
    pub new <name> <section> [--dir DIRECTORY]

- `import` scans `directory` for manual files at the top level and under
  conventional `man<section>` directories, validates each source, copies the
  decoded and original nroff text into the managed data store, and records a
  manifest.  The default redistribution status is `unverified`, which keeps
  the collection out of public output.  `--redistribution verified` requires a
  non-empty `--redistribution-summary` and still excludes any individual page
  whose source header lacks a verified license.
- `remove` unregisters a collection and deletes its managed copies; it never
  touches the original source directory.
- `build` renders the complete static site into a temporary directory and
  swaps it into `PUB_SITE` only after every page succeeds.  A failed build
  leaves the previous successful site in place.
- `deploy` is the build command intended for publishing the nginx root.
- `search` performs an AND search over names, aliases, descriptions,
  sections, headers, types, constants, functions, and manual titles.
- `whatis` performs an exact case-insensitive name or alias lookup.  It exits
  nonzero when no page matches.
- `check` validates source files or the managed archive and exits nonzero on
  errors, recorded warnings, collisions, or alias collisions.
- `new` creates a starter mdoc page and never overwrites an existing file.

Collection layout
-----------------

A collection is any local directory containing manual files named
`name.section` (optionally with `.gz`, `.bz2`, or `.xz`) either at the top
level or in `man<section>` subdirectories.  Sections 2 and 3 are the focus,
along with the POSIX and C extensions `3p`, `3type`, `3const`, and `3head`.
See [docs/collections.md](docs/collections.md) for symlink, redirect,
collision, and precedence rules.

Website routes
--------------

    /                         home page
    /sections/                all populated sections
    /section/<section>/       alphabetical section index
    /man/<name>.<section>/    rendered manual page
    /source/<collection>/<name>.<section>.txt
                              preserved nroff source of a published page
    /search/                  local search page
    /licenses/                license terms, texts, status, and exclusions

The same name in different sections is a distinct page.  Local `.Xr`
references become links only when the target exists in the catalog; missing
targets remain ordinary text.  Alias names get redirect pages with a
canonical link to the primary page.  Pages, aliases, search entries, and
sources are generated only from collections marked verified and pages whose
individual source licenses are all verified.

Repository layout
-----------------

    scripts/pub          POSIX shell entry point
    scripts/pub.py       implementation, renderer, and metadata manager
    scripts/fetch-man-pages  audited Linux fetch; opt-in unverified POSIX
    pub                  repo-root launcher
    www/                 static 404 and 50x error pages
    nginx/pub.conf       nginx server block for port 8080
    tests/run-tests      deterministic test suite with small fixtures
    docs/                architecture, installation, collections, authoring,
                         hosting, and security documentation

Testing
-------

    sh tests/run-tests
    make check

Tests create isolated temporary data and site directories and do not modify
the real `PUB_DATA`, `PUB_SITE`, or source trees.  The nginx configuration is
checked statically; when an `nginx` binary is available the test creates a
temporary log directory and runs `nginx -t`, otherwise it reports the check
as skipped.

Documentation
-------------

- [Architecture](docs/architecture.md)
- [Installation](docs/install.md)
- [Collections](docs/collections.md)
- [Writing manual pages](docs/writing-manpages.md)
- [Hosting and nginx](docs/hosting.md)
- [Security](docs/security.md)
