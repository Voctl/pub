#!/bin/sh
set -u

PROJECT_ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
REPODEST=${REPODEST:-"$HOME/packages"}
REPO_ROOT=${REPO_ROOT:-/srv/apk}
BUILD_LOG=${BUILD_LOG:-"$REPO_ROOT/logs/build.log"}
SUDO_APK=${SUDO_APK:-"doas apk --no-interactive"}
export REPODEST SUDO_APK

command -v abuild >/dev/null 2>&1 || {
    echo "build: abuild not found" >&2
    exit 1
}
command -v date >/dev/null 2>&1 || {
    echo "build: date not found" >&2
    exit 1
}

mkdir -p "$(dirname "$BUILD_LOG")"

# Collect package directories.
pkg_dirs=""
if [ -n "${PACKAGE_DIR:-}" ]; then
    [ -f "$PACKAGE_DIR/APKBUILD" ] || {
        echo "build: APKBUILD not found in $PACKAGE_DIR" >&2
        exit 1
    }
    pkg_dirs="$PACKAGE_DIR"
else
    for dir in "$PROJECT_ROOT"/main/*/; do
        [ -f "$dir/APKBUILD" ] && pkg_dirs="$pkg_dirs $dir"
    done
fi

[ -n "$pkg_dirs" ] || {
    echo "build: no packages found" >&2
    exit 1
}

failed=0
for dir in $pkg_dirs; do
    dir=${dir%/}
    [ -f "$dir/APKBUILD" ] || continue
    name=$(sed -n 's/^pkgname=//p' "$dir/APKBUILD" | head -n 1 | tr -d '"'"'"'')
    [ -n "$name" ] || name=$(basename "$dir")

    tmpfile=$(mktemp "${TMPDIR:-/tmp}/voctl-build.XXXXXX")
    trap 'rm -f "$tmpfile"' EXIT HUP INT TERM

    (
        cd "$dir" || exit 1
        abuild -r
    ) > "$tmpfile" 2>&1
    status=$?

    cat "$tmpfile"
    {
        printf '=== %s | package=%s | status=%s ===\n' \
            "$(date -u '+%Y-%m-%dT%H:%M:%SZ')" "$name" "$status"
        cat "$tmpfile"
        printf '\n'
    } >> "$BUILD_LOG"

    rm -f "$tmpfile"
    trap - EXIT HUP INT TERM

    if [ "$status" -ne 0 ]; then
        failed=1
        echo "build: FAILED $name (exit $status)" >&2
    else
        echo "build: ok $name"
    fi
done

printf 'build log: %s\n' "$BUILD_LOG"
exit "$failed"
