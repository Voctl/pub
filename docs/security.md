# Security

`pub` is a local static-site builder.  It has no login, database, server-side
request handler, or external service integration.  The main protections are
input containment during import, safe rendering, output containment during
build, and read-only nginx serving.

## Import boundaries

- Only top-level files and immediate files under `man<section>` directories
  are considered.  Hidden entries, arbitrary subdirectories, and symlinked
  directories are ignored or warned about.
- Filenames must match a strict `name.section` pattern with allowed section
  names and optional `.gz`/`.bz2`/`.xz` compression.
- Symlinks are accepted only when their resolved real path is a regular file
  inside the real collection root.  Escaping, broken, and non-file symlinks
  are skipped with warnings.
- `.so` redirects are resolved inside the collection root only, with
  symlink containment checks, manual-filename checks, a depth limit, and
  cycle detection.  Absolute or relative targets escaping the root are
  rejected.
- Inputs are capped at 4 MiB decoded, NUL-containing/binary data is
  rejected, and pathologically malformed sources fail mandoc validation.
- `mandoc` is invoked as an argument array without a shell, with a timeout.
  Manual content is data only; `pub` never executes directives or commands
  from a manual page.

## Rendering and links

- Manual content is rendered by `mandoc -Thtml` and escaped by mandoc, then
  wrapped in `pub`'s own minimal HTML.  `pub` does not evaluate source HTML.
- Only local catalog targets receive `.Xr` links.  Missing targets remain
  plain text, preventing links to nonexistent or fabricated pages.
- Generated paths are derived from validated names/sections and checked for
  containment under the staging site directory.  Alias pages are emitted
  only for validated, non-shadowing aliases.
- The site loads only local `/static/pub.css` and `/search/search.js`; search
  uses a same-origin JSON file with no third-party scripts, fonts, or
  trackers.  There are no animations, gradients, or external fonts.

## Data separation

`PUB_DATA` (sources, manifests, config, internal metadata, staging) is never
written into `PUB_SITE`.  The public root contains only generated HTML,
local CSS/JS, the public search index, plain-text nroff sources for published
pages under `/source/`, and error pages.  Internal metadata, excluded pages,
and original `.so` redirect lines remain outside the web root.  Published
source files carry their copyright and license notices, are required to pass
the same license verification as rendered pages, and are served as
`text/plain` with `nosniff`.  Builds stage next to the final site and
atomically swap, preserving the previous successful site on error.

## Nginx hardening

`nginx/pub.conf` includes:

- hidden-file and hidden-directory denial;
- raw and percent-encoded dot-segment traversal rejection, in addition to
  nginx's normal path normalization;
- defense-in-depth denial of internal path names (`collections`, `pages`,
  `metadata`, `config.json`, `repos`, `staging`) and source-like extensions;
- `autoindex off` to prevent directory listings;
- `X-Content-Type-Options: nosniff` on all responses;
- `X-Frame-Options: SAMEORIGIN`, `Referrer-Policy: no-referrer`, and a
  restrictive same-origin Content Security Policy;
- explicit `text/html`, CSS, JavaScript, JSON, and `text/plain` source
  content types with UTF-8;
- internal `404.html` and `50x.html` error pages.

Nginx should run as an unprivileged user where the environment allows it and
only needs read access to `PUB_SITE`.  `PUB_DATA` should not be served or
readable by the web server.

## Trust assumptions and limitations

- Imported manual sources are untrusted text; mandoc is the parser boundary.
- Search JavaScript is optional; with JavaScript disabled, search falls back
  to CLI `pub search`/`whatis`, and core browsing remains plain HTML.
- `pub` does not provide authentication, access control, rate limiting, or
  TLS termination.  Put those at the reverse proxy/tunnel layer if needed.
- No secret material should ever be placed in manual sources or under
  `PUB_SITE`; build output and manifests are readable by the builder.
- The test suite checks the nginx configuration statically.  Run `nginx -t`
  and operational checks on the target host before exposing a deployment.
