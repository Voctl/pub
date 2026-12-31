This is the Alpine `main` repository tree.

Each package lives in its own child directory and contains an APKBUILD plus
the source files named in that APKBUILD. The parent directory name matters:
abuild uses `main` as the repository name and writes finished packages to
`$REPODEST/main/$CARCH`.

The first package is voctl-stat. See ../docs/building.md for the build
workflow. Do not commit built APKs or repository indexes.
