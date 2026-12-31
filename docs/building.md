Building packages
=================

Build on Alpine Linux aarch64.

Install the tools:

    doas apk add alpine-sdk

Generate an abuild signing key once:

    abuild-keygen -a -i

The default key location on this setup is ~/.config/abuild. Keep the private
key private and back it up offline.

From the project root, run:

    export REPODEST="$HOME/packages"
    ./scripts/build.sh

The build script sets SUDO_APK to "doas apk --no-interactive" if it is not
already set. This works around the supplementary-group behaviour of
Termux/PRoot while keeping abuild's normal dependency handling.

The script saves the complete build output to /srv/apk/logs/build.log.
Its exit status is the exit status returned by abuild.

The APKBUILD lives under main/voctl-stat. Alpine uses the parent directory
as the repository name, so the package is written to:

    $REPODEST/main/aarch64/

When changing local package source files, refresh and review source checksums:

    cd main/voctl-stat
    abuild checksum

Increment pkgrel for packaging-only changes and pkgver for a new upstream
version. The current package targets aarch64 only.
