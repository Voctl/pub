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

In Termux/PRoot, the process supplementary groups may not include the
abuild group even after changing the primary group. In that environment,
use doas for abuild's dependency helper:

    export SUDO_APK="doas apk --no-interactive"

Then build:

    abuild -r

The package should appear under:

    ~/packages/main/aarch64/

If you do not set REPODEST, current abuild defaults normally use the
XDG data directory at ~/.local/share/abuild. Existing installations with
an older ~/packages directory may continue to use that path. The publish
script follows the same default selection; set REPODEST or PACKAGE_DIR
explicitly when your configuration differs.

The APKBUILD installs the manual page as a gzip-compressed file, which is
required by Alpine's package post-checks.

When changing a package's local source files, refresh and review its source
checksums:

    abuild checksum

Then build again with abuild -r. Increment pkgrel for a packaging-only
change; increment pkgver for a new upstream version.

The package recipe declares aarch64 explicitly. Do not publish a binary
built for another architecture under the aarch64 repository path.
