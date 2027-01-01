# Collections

A collection is a directory of local manual sources that `pub` imports under
a collection slug.  Collections are registered in `PUB_DATA/config.json` and
described by a manifest in `PUB_DATA/collections/<slug>/manifest.json`.
`pub` does not fetch manual pages from the network and does not fabricate
pages or redistribute unlicensed documentation.

## Directory layout

`pub import <directory> [--name SLUG] [--title TITLE] [--description TEXT]
[--priority N] [--license-file FILE ...] [--notice-file FILE ...]
[--redistribution verified|unverified] [--redistribution-summary TEXT]
[--source-url URL]`

The importer scans:

- files at the top level of `<directory>`;
- files directly inside `<directory>/man<section>/` for sections `1` through
  `9` and the C/POSIX extensions `2const`, `2type`, `3p`, `3type`, `3const`,
  `3head`, and `3attr`.

Other subdirectories are ignored, including hidden directories and VCS
metadata.  Symlinked directories are skipped with a warning.  Recognized
filenames are `name.section`, optionally followed by `.gz`, `.bz2`, or `.xz`.
Names may contain letters, digits, `_`, `.`, `+`, and `-`, and must not start
with punctuation or contain path separators.

Examples of accepted paths:

    man2/read.2
    man3/memcpy.3.gz
    man3/printf.3
    man3p/fnmatch.3p
    man3type/size_t.3type
    man3const/einval.3const
    man3head/stdio.3head

The section extension is part of the page identity.  `read.2` and `read.3`
are distinct pages with distinct routes.

The sections and titles shown on the site are:

    1 General commands       6 Games
    2 System calls           7 Miscellaneous
    3 Library functions      8 System administration
    2type System call types   3attr Function attributes
    2const System call constants
    3p POSIX interfaces      9 Kernel interfaces
    3type Data types
    3const Constants
    3head Headers

Sections 2, 3, `3p`, `3type`, `3const`, and `3head` are the primary focus,
with Linux `2const`/`2type`/`3attr` extensions and the other standard
sections accepted as well.

`--license-file` records full license texts and publishes them on the local
`/licenses/` page for collections that are published.  `--notice-file`
displays a short required notice on every page in that collection.
`--source-url` records the upstream archive URL shown on `/licenses/`.
Source copyright/SPDX comment headers are preserved from each manual file
automatically and shown on the page and in the published source file.

## Licensing and publication gate

Publication is opt-in and requires two independent checks:

1. **Collection redistribution status.**  New imports default to
   `--redistribution unverified`.  A collection is public only when it is
   explicitly marked `--redistribution verified` together with a non-empty
   `--redistribution-summary` describing the audit.  Unverified collections
   remain stored under `PUB_DATA` for local record keeping but none of their
   pages, aliases, search entries, or sources appear in `PUB_SITE`.
2. **Per-page source license.**  For a verified collection, every page must
   carry one or more recognized license identifiers in its leading source
   comments, and all of them must map to a verified redistribution license.
   SPDX `SPDX-License-Identifier:` expressions and known legacy
   `%%%LICENSE_START(...)` / public-domain / explicit permission headers are
   recognized.  Pages with missing, unknown, or unverified terms are excluded
   individually from rendered pages, aliases, search, metadata output, and
   `/source/`.

POSIX.1-2017 pages are imported only as an unverified collection.  The tarball
includes `POSIX-COPYRIGHT`, which grants limited reprint permission and
requires its notice, but the exact scope for public redistribution of
reformatted HTML and nroff sources has not been established, so POSIX pages
are never published by default.

`/licenses/` reports published collections with their redistribution status
and audit summary, license names, permissions, conditions, usage counts,
complete supplied license texts, and every excluded collection with its
reason.  It also notes per-collection counts of individually excluded pages.

Each verified page's original nroff source is published as plain text at
`/source/<collection>/<name>.<section>.txt` and linked from the rendered page.
The source file preserves the copyright and license notice headers verbatim.
A `.so` redirect page links to the resolved target's nroff source under the
redirecting page's source route so the published file still carries the full
license notice; the literal redirect line is retained in
`PUB_DATA/pages/<slug>/original/`.

## Source formats

A source must be recognizable as mdoc (`.Dd`/`.Dt`) or traditional man
(`.TH`).  The importer decodes UTF-8, falls back to Latin-1 for legacy
ASCII-compatible pages, rejects empty and NUL/binary files, and applies a
4 MiB decoded size limit.  Invalid, corrupt, overly large, or unrecognized
files are skipped and recorded as warnings on the collection.

Compressed sources are decompressed in memory with Python's `gzip`, `bz2`,
or `lzma` modules and stored decoded under `PUB_DATA/pages/<slug>/`.  The
original nroff source text is also retained at
`PUB_DATA/pages/<slug>/original/<name>.<section>` with the original filename
and compression recorded in metadata.  Resolved redirect targets are stored
separately under `resolved/` when they differ from the original redirect
file.

## Symlinks and `.so` redirects

- A symlink inside the source directory is accepted only when its resolved
  target is a regular file that remains inside the collection root.
  Escaping, broken, or non-file symlinks are skipped with a warning.
- A leading `.so target` directive redirects to another manual file.  The
  target is resolved inside the collection root, may be compressed, is
  checked for symlink containment, and is followed through a chain with cycle
  and depth limits.  Missing, escaping, cyclic, or non-manual targets are
  skipped with a warning.
- A safe redirect is stored as a rendered page at the redirecting name, with
  metadata recording the original redirect target.  The source filename
  still determines the page's name and section.

## Validation

`mandoc -Tlint` is run on every source.  ERROR diagnostics, failed mandoc
conversion, and missing required structure reject the file.  Warnings and
style notes are recorded in the page metadata (bounded in size) and reported
by `pub check`, but they do not reject otherwise renderable pages.  `pub
check FILE...` validates individual compressed or uncompressed source files.

## Precedence and collisions

Within one collection:

1. uncompressed sources are preferred over compressed sources;
2. remaining ties are broken by lexical relative path;
3. skipped duplicates are reported on stderr and stored in the collection
   manifest and internal metadata.

Across collections, lower numeric `--priority` wins (default `100`).  Ties
are broken by collection slug in lexical order.  Cross-collection collisions
are reported during import and build, and recorded in metadata with both the
kept and skipped collection/path.  Re-importing the same slug replaces that
collection's managed pages and manifest deterministically.

Alias names from `NAME` sections are used for `whatis`, search, `.Xr`
resolution, and redirect routes.  An alias never replaces a canonical page,
and duplicate aliases are reported as warnings.  A missing target never
receives a fake link.

## Managing collections

    ./scripts/pub import ./manuals --name local --priority 10 \
        --redistribution verified \
        --redistribution-summary "Reviewed per-page source license headers"
    ./scripts/pub list
    ./scripts/pub check
    ./scripts/pub build
    ./scripts/pub remove netbsd-local
    ./scripts/pub build

`list` shows each collection's page count and `[verified]` or `[unverified]`
status.  Build and status report excluded collections and excluded pages on
stderr/stdout.  `remove` deletes only `PUB_DATA/collections/<slug>` and
`PUB_DATA/pages/<slug>` and unregisters the slug.  The original import
directory is never modified.  Existing unrelated data under `PUB_DATA` is
left untouched.
