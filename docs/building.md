Building packages
=================

Build the first packages on Alpine Linux aarch64. Native builds keep the
initial workflow straightforward and avoid an extra cross-compilation
toolchain on the phone.

Install the build tools:

    doas apk add alpine-sdk

Allow the build account to use abuild. Replace USER with the account that
will run the build, then start a new login session:

    doas addgroup USER abuild

Generate a signing key:

    abuild-keygen -a -i

The private key is normally stored under ~/.abuild. Keep it private and
back it up somewhere offline. Do not put it in this Git repository.

Build the example package:

    cd packages/voctl-stat
    abuild -r

The package should appear under:

    ~/packages/main/aarch64/

When changing a package's local source files, refresh and review its source
checksums:

    abuild checksum

Then build again with abuild -r. Increment pkgrel for a packaging-only
change; increment pkgver for a new upstream version.

The package recipe declares aarch64 explicitly. Do not publish a binary
built for another architecture under the aarch64 repository path.
