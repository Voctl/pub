#!/bin/sh
set -u

PROJECT_ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
PACKAGE_DIR=${PACKAGE_DIR:-"$PROJECT_ROOT/main/voctl-stat"}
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
[ -f "$PACKAGE_DIR/APKBUILD" ] || {
    echo "build: APKBUILD not found in $PACKAGE_DIR" >&2
    exit 1
}

mkdir -p "$(dirname "$BUILD_LOG")"
tmpfile=$(mktemp "${TMPDIR:-/tmp}/voctl-build.XXXXXX")
trap 'rm -f "$tmpfile"' EXIT HUP INT TERM

cd "$PACKAGE_DIR"
if abuild -r > "$tmpfile" 2>&1; then
    status=0
else
    status=$?
fi

cat "$tmpfile"
{
    printf '=== %s | package=voctl-stat | status=%s ===\n' \
        "$(date -u '+%Y-%m-%dT%H:%M:%SZ')" "$status"
    cat "$tmpfile"
    printf '\n'
} >> "$BUILD_LOG"

printf 'build log: %s\n' "$BUILD_LOG"
exit "$status"
