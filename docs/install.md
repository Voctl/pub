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

    ./scripts/pub import /path/to/manuals --name local --title "Local Manuals"
    ./scripts/pub build

To populate the site with the licensed Linux man-pages and POSIX section 3p
collections in one step:

    ./scripts/fetch-man-pages

The helper downloads pinned releases from kernel.org, verifies SHA-256
checksums, imports them, and builds the site.  Subsequent runs reuse the
cached tarballs under `PUB_DATA/sources`.  `make man-pages` runs the same
helper with the Makefile's `PUB_DATA`/`PUB_SITE` values.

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

    ./scripts/pub import ./my-manuals --name mymanuals
    ./scripts/pub list
    ./scripts/pub build
    ./scripts/pub status

See [hosting.md](hosting.md) for publishing behind Cloudflare Tunnel and
[collections.md](collections.md) for directory and compression rules.
