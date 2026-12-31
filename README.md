pub
=========

A small, self-hosted package repository for Alpine Linux.

The first target is Alpine Linux 3.25 on aarch64. The repository is designed
to be built and published from a small Alpine host, including an Android
device running Alpine in Termux/PRoot. Nginx serves the finished repository
as static files.

This project contains package recipes, source code, repository tooling and
deployment configuration. Built APK files and the generated package index
are deployment artifacts; they are not committed to Git.

The first package is `voctl-stat`, a small C11 utility that reports the
visible Linux environment, kernel, Alpine release, uptime and memory use.

Repository layout
-----------------

    main/
      voctl-stat/
        APKBUILD
        voctl-stat.c
        voctl-stat.1
    scripts/
      publish.sh
    nginx/
      apk.conf
    docs/
      building.md
      hosting.md
      signing.md
      clients.md
    repo/
      README.md

Build
-----

Install the Alpine packaging toolchain on the aarch64 Alpine host:

    doas apk add alpine-sdk nginx

Add the build user to the abuild group, then start a new login session:

    doas addgroup "$USER" abuild

Create a signing key:

    abuild-keygen -a -i

The key is normally stored under `~/.config/abuild/` on systems using the
default XDG configuration directory. Keep the private key private and back
it up somewhere offline.

Build the example package. Set REPODEST explicitly so the package location
is predictable:

    export REPODEST="$HOME/packages"
    cd main/voctl-stat
    abuild -r

Because the APKBUILD lives under the `main` directory, abuild places the
package under `$REPODEST/main/aarch64`.

Publish
-------

Return to the repository root, prepare a writable document root and configure
Nginx as described in [docs/hosting.md](docs/hosting.md). Then set the path
to the private signing key created by abuild-keygen. Use the actual filename
printed by abuild-keygen:

    cd ../..
    export PACKAGER_PRIVKEY="$HOME/.config/abuild/your-key-name.rsa"
    ./scripts/publish.sh

The script keeps previously published APK versions, copies new packages,
generates the aarch64 APKINDEX, signs it and installs the public key under
the repository document root. It never copies the private key into that root.

The default repository URL path is:

    http://<server>:8080/alpine/v3.25/main

Configure a client using [docs/clients.md](docs/clients.md).

Design
------

- Plain APK packages and the standard Alpine repository layout.
- Native aarch64 builds for the first target.
- Signed package index; private key stays out of the web root.
- Nginx serves files only. No database, application server or JavaScript.
- C11 utilities with strict compiler warnings.
- Generated APKs and indexes stay out of source control.

The repository currently targets Alpine 3.25/aarch64 only. A client should use
the matching Alpine branch and architecture. Public deployments should use
HTTPS, typically through a TLS-terminating reverse proxy.

See [docs/](docs/) for the build, signing, hosting and client setup notes.
