Package recipes live in one directory per package.

Each package directory contains an APKBUILD and the source files referenced
by its `source` variable. Run `abuild checksum` after changing source files,
then review the resulting sha512sums before committing.

Build on the target architecture. The first repository target is
aarch64/Alpine 3.25.

Do not commit generated APK files, APKINDEX.tar.gz, signing signatures or
private signing keys.
