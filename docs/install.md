# Installation

## Alpine Linux (including ARM64 and PRoot)

Install the runtime dependencies:

    apk add python3 mandoc nginx

`gnupg`/CA certificates are not needed by `pub`; no Python packages are
installed because the implementation uses only the standard library.  Clone
or copy the repository to a writable location, for example `$HOME/pub`.

From the repository root:

    export PUB_DATA="$HOME/.local/share/pub-data"
    export PUB_SITE="$HOME/.local/share/pub-site"
    mkdir -p "$PUB_DATA" "$PUB_SITE"

    ./scripts/pub import /path/to/manuals --name local --title "Local Manuals" \
        --redistribution verified \
        --redistribution-summary "Reviewed per-page source licenses"
    ./scripts/pub build

Imports default to `unverified` and stay out of the public site until an
audit is explicitly recorded.  Individual pages also require a recognized,
verified license header even inside a verified collection.

To populate the site with the audited Linux man-pages 6.21.1 collection:

    ./scripts/fetch-man-pages

The helper downloads the pinned release from kernel.org, verifies its SHA-256
checksum, imports it as verified with a per-page license gate, and builds the
site.  Only pages with verified source licenses are published; pages without
explicit permission remain stored locally in `PUB_DATA` and are reported as
excluded.  Subsequent runs reuse the cached tarball under `PUB_DATA/sources`.
`make man-pages` runs the same helper with the Makefile's
`PUB_DATA`/`PUB_SITE` values.

POSIX.1-2017 pages are optional and disabled by default.  To import them for
local audit:

    ./scripts/fetch-man-pages --include-posix
    ./scripts/fetch-man-pages --only posix

The POSIX collection is marked `unverified` because the exact scope of
permission to redistribute reformatted pages has not been established; its
pages are excluded from published output, search, and sources.  Add `--only
posix` when you only need that source.

Existing collections imported before redistribution metadata existed have no
verified status and are excluded from public output until they are re-imported
with an explicit `--redistribution verified` audit summary.  Their stored
files are not deleted.

The checked-in `pub` launcher at the repository root forwards to
`scripts/pub`.  Both accept environment variables:

- `PUB_DATA`: data/configuration/manifests directory (default
  `$HOME/.local/share/pub-data`)
- `PUB_SITE`: generated public site directory (default
  `$HOME/.local/share/pub-site`)
- `PUB_CONFIG`: optional config file path (default `$PUB_DATA/config.json`)
- `MANDOC`: optional mandoc binary path (default `mandoc`)

## Existing data directories

Installation does not delete or rewrite unrelated files in `PUB_DATA`.
Existing directories, repository clones, and unrelated configuration keys
are left alone; `pub` only manages its `collections/`, `pages/`, `metadata/`,
and `staging/` paths and its registered `collections` list in `config.json`.
Never point `PUB_SITE` at `PUB_DATA` or at a source directory.

## Nginx configuration

`nginx/pub.conf` is a server block for port 8080 with `root /srv/pub;`.
Set the root to your `PUB_SITE` before installing.  For example:

    mkdir -p "$HOME/.local/share/nginx"
    sed "s|root /srv/pub;|root $PUB_SITE;|" nginx/pub.conf \
        > "$HOME/.local/share/nginx/pub.conf"

On Alpine, copy the configured file to `/etc/nginx/http.d/pub.conf` and
make sure nginx's log directory exists before validating the syntax:

    doas mkdir -p /var/log/nginx /run/nginx
    doas cp nginx/pub.conf /etc/nginx/http.d/pub.conf
    doas nginx -t
    doas nginx

Alpine does not require systemd; start nginx directly or with OpenRC
(`rc-service nginx start`).  In PRoot/rootless environments, run nginx with a
writable prefix or configure `error_log`, `access_log`, and `pid` paths under
your home directory.  The port is unprivileged (8080), so no root privileges
are needed to listen on it; root may only be needed for system paths.

The test suite runs `nginx -t` against the repository config when an `nginx`
binary is present.  It creates a temporary log directory first.  If nginx is
not installed, that check reports `SKIP` rather than claiming a pass.

## Verify

    sh tests/run-tests
    make check

Then import your own collection and build:

    ./scripts/pub import ./my-manuals --name mymanuals \
        --redistribution verified \
        --redistribution-summary "Reviewed per-page source licenses"
    ./scripts/pub list
    ./scripts/pub build
    ./scripts/pub status

Check `PUB_SITE/licenses/index.html` for license terms, status, excluded
collections/pages, and source links, and `PUB_SITE/source/` for the preserved
nroff sources of published pages.

See [hosting.md](hosting.md) for publishing behind Cloudflare Tunnel and
[collections.md](collections.md) for directory and compression rules.
