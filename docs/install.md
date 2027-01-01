Installation
============

Alpine Linux (target platform)
--------------------------------

Install the runtime and indexing dependencies:

    doas apk add python3 py3-pygments git grep ctags nginx

Verify:

    make check-deps

The `ctags` package on Alpine provides Universal Ctags. It supplies symbol
**definitions and declarations** for C, C++, Python, Go, and many other
languages. Reference indexing is built into pub (a single-pass lexical
index), so no extra reference tool is strictly required.

GNU GLOBAL (`gtags`/`global`) is an *optional* stronger C/C++ reference
engine. Alpine does not currently package it; if you want it, build it into
your home directory (see "Building GNU GLOBAL from source" below) and set
`PUB_GLOBAL`/`PUB_GTAGS`. Without it, pub uses its built-in lexical index and
the same reference tests pass.

Directory setup
---------------

pub uses three directories:

    /srv/pub-data/   -- data root (repos, indexes, config)
    /srv/pub/        -- generated site (served by nginx)
    <project-root>/  -- the pub repository itself

Create the data root:

    doas mkdir -p /srv/pub-data /srv/pub
    doas chown $(whoami) /srv/pub-data /srv/pub

Or use a different location by setting environment variables:

    export PUB_DATA=/home/user/pub-data
    export PUB_SITE=/home/user/pub-site

nginx setup
-----------

Install the nginx configuration:

    doas cp nginx/pub.conf /etc/nginx/http.d/pub.conf
    doas nginx -t
    doas nginx -s reload

If nginx is not running, start it:

    doas nginx

The site will be available at `http://localhost:8080/`.

Verify the setup:

    curl -s http://localhost:8080/ | grep -c '<html>'

Termux/PRoot (Android)
-----------------------

This is the primary deployment environment. The setup is the same as Alpine.

Start nginx after boot (no init system required):

    nginx

pub does not require systemd, D-Bus, or any init infrastructure.

Void Linux (development)
-------------------------

The development environment runs Void Linux. The same approach works with
different package manager syntax:

    xbps-install python3 python3-pip git grep ctags nginx

Then install pygments:

    pip3 install --user pygments

Or set `PUB_CTAGS` to point to a locally-built Universal Ctags binary (see
the note in README.md about building ctags without root).

Building Universal Ctags from source
--------------------------------------

If ctags is not available from the package manager or is the old BSD ctags
(which lacks line numbers and kind information):

    git clone --depth 1 https://github.com/universal-ctags/ctags.git
    cd ctags
    ./autogen.sh
    ./configure --prefix=$HOME/.local --disable-json --disable-seccomp
    make -j4
    make install

Then set:

    export PUB_CTAGS=$HOME/.local/bin/ctags

Verify it is Universal Ctags:

    ctags --version
    # Should print: Universal Ctags ...

BSD ctags (the version in NetBSD, OpenBSD, and older macOS) does not support
`--fields=+n` and will not produce usable symbol indexes. pub detects the
failure and falls back to file browsing only.

Building GNU GLOBAL from source (optional reference engine)
------------------------------------------------------------

GNU GLOBAL is optional. On Debian/Ubuntu you can instead install it with
`sudo apt-get install global` (this provides both `global` and `gtags`).

On Alpine/PRoot or a machine without a package, build into a user-writable
prefix (no root required):

    doas apk add build-base ncurses-dev   # only if a compiler is missing
    cd /tmp
    curl -fSL https://ftp.gnu.org/gnu/global/global-6.6.14.tar.gz -o global.tgz
    tar xzf global.tgz
    cd global-6.6.14
    ./configure --prefix=$HOME/.local
    make -j2
    make install

Then point pub at the binaries (or add `$HOME/.local/bin` to `PATH`):

    export PUB_GLOBAL=$HOME/.local/bin/global
    export PUB_GTAGS=$HOME/.local/bin/gtags

Verify:

    $PUB_GLOBAL --version    # global (GNU Global) 6.6.x
    $PUB_GTAGS --version

When both binaries are present, `pub index` reports
`xref_engine: gnu-global+lex` in `meta.json`. If they are absent or fail, pub
logs the reason and uses the built-in lexical index; indexing does not fail.

A note on build parallelism: the example uses `make -j2` deliberately. The
target phone has few fast cores and slow storage, and pub itself always
indexes repositories sequentially (one at a time, no parallel indexing jobs).
