Security
========

pub is designed to be safe to run on a small public server.

Input validation
----------------

**Repository slugs** are restricted to `[A-Za-z0-9_-]`. Slugs containing
path separators (`/`, `\`), dots used as path components (`.`, `..`), or
any other character are rejected. This prevents directory traversal when
constructing file paths from slugs.

**Repository URLs** must start with `https://`. HTTP URLs are rejected.
This is a minimal validation; it does not verify that the URL points to a
real repository or that the repository is safe to clone.

Repository management (adding, removing) is an administrative operation
performed via the CLI. Public visitors have no mechanism to submit URLs.

Untrusted repository content
-----------------------------

Cloned repositories are treated as untrusted data.

pub never executes anything from a cloned repository:

- No `Makefile`, `configure`, or build script is run
- No `package.json` scripts are run
- No `.git/hooks` are run (shallow clones do not run hooks)
- ctags is run on source files only; it does not execute code

Symbol names from ctags output are validated before use in filenames:
non-alphanumeric characters (other than `_`) are replaced with `_` when
constructing HTML filenames. The reference index only records identifiers
matching `[A-Za-z_][A-Za-z0-9_]*`.

File paths taken from `files.tsv` are treated as untrusted on read: absolute
paths and any `..` component are rejected, and the resolved path is checked
with `realpath` to remain inside the repository root before the renderer opens
it. During indexing, symlinks whose target resolves outside the repository
root are skipped, so a malicious clone cannot cause pub to read or index
`/etc` or a sibling directory.

No shell is used for indexing or lookups: ctags and GNU GLOBAL are invoked
with argument lists (never `shell=True`), and the reference lookup is an
in-process dictionary read. There is no per-symbol `grep`/subprocess call to
inject into.

HTML output
-----------

All text from repository content — file names, symbol names, source code,
descriptions — is passed through `html.escape()` before being written to
HTML output. This prevents stored XSS from repository content.

Data stored outside the web root
----------------------------------

The following are stored outside the nginx document root:

    $PUB_DATA/repos/     -- git clones
    $PUB_DATA/index/     -- tags.tsv, xref.tsv, meta.json, gtags/ database
    $PUB_CONFIG          -- JSON configuration

The nginx configuration denies access to hidden files, to the internal
`GTAGS`/`GRTAGS`/`GPATH` database files and any `gtags/` directory, and to
raw `.tsv`/`.raw` index tables. It also keeps the legacy
`index`/`repos`/`config` first-component deny rules. This provides defence in
depth in case `PUB_DATA` and `PUB_SITE` are accidentally set to the same
directory. The generated site itself contains only HTML, CSS, and the four
search JSON files; no `GTAGS*` or `.tsv` file is copied into it.

nginx security headers
-----------------------

The nginx configuration sets:

    X-Content-Type-Options: nosniff
    X-Frame-Options: SAMEORIGIN
    X-XSS-Protection: 1; mode=block
    Referrer-Policy: no-referrer

No Content-Security-Policy is set by default because source code may contain
inline examples that look like HTML or JavaScript. Set a CSP if your use
case allows it.

No external dependencies
-------------------------

The generated site loads no external resources:

- No external fonts
- No external CSS
- No external JavaScript
- No tracking or analytics scripts
- No third-party CDN content

All CSS and JavaScript is inline or served from the same origin.

The search JavaScript is minimal (~100 lines), loads the JSON index from the
same origin, and performs all matching client-side. It makes no requests to
external services.

Access control
--------------

pub provides no authentication. The generated site is public by design.

If you want to restrict access, configure nginx to require HTTP basic
authentication or IP-based access control:

    location / {
        auth_basic "restricted";
        auth_basic_user_file /etc/nginx/.htpasswd;
        try_files $uri $uri/ =404;
    }

pub itself has no access control concept.

Git exposure
------------

The `.git` directory in cloned repositories is never served. It is stored in
`$PUB_DATA/repos/<slug>/.git`, which is outside the web root. The nginx
configuration additionally denies any URL path starting with `.`.

Private key exposure
---------------------

pub does not use or handle private keys. All repository access is via public
HTTPS URLs. No authentication credentials are stored.
