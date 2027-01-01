# Architecture

`pub` is a single small Python program (`scripts/pub.py`) behind a POSIX
shell wrapper (`scripts/pub`).  It manages imported manual sources, produces
static HTML, and never exposes its data directory as a web root.

## Data layout

The data directory defaults to `$HOME/.local/share/pub-data` and is
overridden by `PUB_DATA`:

    config.json                 registered collections and priorities
    collections/<slug>/         manifest.json per collection
    pages/<slug>/<name>.<sec>   decoded managed copy of each imported source
    metadata/index.json         private catalog and import metadata
    sources/                    optional fetched Linux/POSIX source cache
    staging/                    temporary import/build work areas

The public site defaults to `$HOME/.local/share/pub-site` and is overridden
by `PUB_SITE`:

    index.html
    sections/index.html
    section/<section>/index.html
    man/<name>.<section>/index.html
    search/index.html
    search/search.js
    search/index.json
    licenses/index.html
    static/pub.css
    404.html
    50x.html

Sources, configuration, manifests, downloaded tarballs, and internal metadata
stay outside the public root.  Regular files in the public site are HTML, CSS,
one small local JavaScript file, one local search JSON index, the license
texts page, and the two error pages.

## Import pipeline

1. Resolve the source directory and derive or validate a collection slug.
2. Scan only top-level files and immediate children of `man<section>`
   directories.  Hidden entries, arbitrary directories, and symlinked
   directories are ignored or reported.
3. For each candidate `name.section[.gz|.bz2|.xz]`:
   - resolve symlinks and require the real path to remain inside the source
     directory;
   - read the file with a size limit and decompress in memory;
   - reject empty files, NUL-containing/binary data, and unsupported
     encodings;
   - resolve leading `.so` redirects with containment, cycle, and depth
     checks;
   - detect mdoc (`.Dd`/`.Dt`) or traditional man (`.TH`);
   - run `mandoc -Tlint` and reject ERROR diagnostics and failed conversion;
   - parse metadata and Xr references from the source.
4. Deduplicate within the collection: uncompressed sources win over
   compressed ones, then lexical relative path order decides.
5. Write decoded sources into a staging area, build the manifest, swap the
   managed pages into place, write the manifest, and update `config.json`.
   Failures before the swap leave the previous collection untouched.

Imported sources are stored decoded as UTF-8 text under
`pages/<slug>/<name>.<section>`.  This avoids serving or retaining compressed
blobs in the public site and gives renders a stable path.

## Metadata and catalog

Each manifest stores canonical name, section, title, description, aliases,
format, date, OS, manual title, headers, types, constants, functions, Xref
references, original filename/relative path, compression and symlink origin,
redirect target, SHA-256 of decoded text, timestamp, and lint notes.

The catalog is recomputed from the manifests and managed sources:

- Collections are ordered by integer priority (lower wins), then slug.
- The first collection supplying a `(name.lower(), section)` key wins.
- Alias lookups are built from `NAME` entries and do not shadow canonical
  pages.
- Duplicate canonical keys, intra-collection duplicates, and alias conflicts
  are reported deterministically.
- Pages are ordered within each section by case-insensitive name, then
  name, then section.  This order drives section indexes and prev/next links.

Search metadata includes aliases, description, section, title, manual name,
headers, types, constants, and functions.  CLI search uses the live catalog;
the website ships a compact local JSON index for client-side filtering.

## Rendering

`mandoc -Thtml -O fragment` renders each managed source.  `pub` wraps the
fragment in its own minimal HTML document and local stylesheet, preserving
mandoc's headings, synopsis, prototypes, types, examples, lists, tables,
Xref markup, copyright/authors/history, and head/foot metadata.  The repeated
mandoc page-header/footer tables are replaced by plain page metadata text;
leading source copyright/SPDX comments are preserved in the page footer.
Collection `--license-file` texts are published at `/licenses/`, and
`--notice-file` notices are shown on affected pages.

`<a class="Xr">name(sec)</a>` fragments are rewritten to add an `href` only
when `name(sec)` resolves to a local canonical page or alias.  Missing targets
are rewritten to a plain `<span class="Xr">` with no link.  Common man(7)
`<b>name</b>(sec)` references are handled the same way.  Man page metadata
is emitted as visible text and `<meta name="pub:...">` tags with a canonical
link.

Each canonical page includes:

- a title and description;
- section/collection/original source metadata;
- prev/next navigation within the section and a section link;
- related pages derived from resolvable Xref targets;
- links only to pages that exist in the built catalog.

Alias routes are generated only when the alias does not collide with a
canonical page; they contain a meta refresh and canonical URL pointing at the
primary page.  The search page uses only local JavaScript and JSON.

## Build and deployment atomicity

`build` creates a staging directory beside `PUB_SITE` (same filesystem so
renames are atomic), renders every page, and validates each stored source
again.  Only after all pages and assets succeed does it rename the staged
site into place, moving the previous site aside and removing it afterward.
On any error the staging directory is removed and the old site remains live.
Internal `metadata/index.json` is written atomically once staging is complete
and before the live site swap.  `deploy` runs the same atomic build.

The [nginx configuration](../nginx/pub.conf) serves the resulting directory
read-only on port 8080 with explicit content types, UTF-8, security headers,
hidden-file and traversal denial, and error pages.
