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

The key pair is normally stored under ~/.config/abuild on systems using the
default XDG configuration directory. Keep the private key private and back
it up somewhere offline. Do not put it in this Git repository.

The APKBUILD lives under main/voctl-stat. The parent directory name is
intentional: abuild uses it as the repository name, so the built package is
written under $REPODEST/main/aarch64.

For a predictable location, set REPODEST before building:

    export REPODEST="$HOME/packages"
    cd main/voctl-stat
    abuild -r

The package should appear under:

    ~/packages/main/aarch64/

If you do not set REPODEST, current abuild defaults normally use the
XDG data directory at ~/.local/share/abuild. Existing installations with
an older ~/packages directory may continue to use that path. The publish
script follows the same default selection; set REPODEST or PACKAGE_DIR
explicitly when your configuration differs.

When changing a package's local source files, refresh and review its source
checksums:

    abuild checksum

Then build again with abuild -r. Increment pkgrel for a packaging-only
change; increment pkgver for a new upstream version.

The package recipe declares aarch64 explicitly. Do not publish a binary
built for another architecture under the aarch64 repository path.
