#!/bin/sh
set -u

PROJECT_ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
REPODEST=${REPODEST:-"$HOME/packages"}
REPO_ROOT=${REPO_ROOT:-/srv/apk}
BUILD_LOG=${BUILD_LOG:-"$REPO_ROOT/logs/build.log"}
BUILD_LOG_DIR=$(dirname "$BUILD_LOG")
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
command -v mktemp >/dev/null 2>&1 || {
    echo "build: mktemp not found" >&2
    exit 1
}

mkdir -p "$BUILD_LOG_DIR"

tmpfile=
cleanup() {
    if [ -n "$tmpfile" ]; then
        rm -f "$tmpfile"
    fi
}
trap cleanup EXIT
trap 'exit 1' HUP INT TERM

if [ -n "${PACKAGE_DIR:-}" ]; then
    [ -f "$PACKAGE_DIR/APKBUILD" ] || {
        echo "build: APKBUILD not found in $PACKAGE_DIR" >&2
        exit 1
    }
    set -- "$PACKAGE_DIR"
else
    set -- "$PROJECT_ROOT"/main/*/
fi

total=0
succeeded=0
failed=0

for dir do
    [ -f "$dir/APKBUILD" ] || continue

    total=$((total + 1))
    dir=${dir%/}
    name=$(basename "$dir")

    # Keep the capture file beside the build log. abuild cleans its own
    # temporary directories, and must not be able to remove this log.
    tmpfile=$(mktemp "$BUILD_LOG_DIR/.voctl-build.XXXXXX") || {
        echo "build: cannot create temporary log in $BUILD_LOG_DIR" >&2
        failed=$((failed + 1))
        continue
    }

    printf 'build: starting %s\n' "$name"
    (
        cd "$dir" || exit 1
        abuild -r
    ) > "$tmpfile" 2>&1
    status=$?

    if [ -f "$tmpfile" ]; then
        cat "$tmpfile"
    else
        printf 'build: captured output disappeared for %s\n' "$name" >&2
        status=1
    fi

    {
        printf '=== %s | package=%s | status=%s ===\n' \
            "$(date -u '+%Y-%m-%dT%H:%M:%SZ')" "$name" "$status"
        if [ -f "$tmpfile" ]; then
            cat "$tmpfile"
        else
            printf 'captured output file disappeared: %s\n' "$name"
        fi
        printf '\n'
    } >> "$BUILD_LOG"

    rm -f "$tmpfile"
    tmpfile=

    if [ "$status" -ne 0 ]; then
        failed=$((failed + 1))
        echo "build: FAILED $name (exit $status)" >&2
    else
        succeeded=$((succeeded + 1))
        echo "build: ok $name"
    fi
done

if [ "$total" -eq 0 ]; then
    echo "build: no packages found" >&2
    exit 1
fi

printf '\nBuild summary: %s total, %s succeeded, %s failed\n' \
    "$total" "$succeeded" "$failed"
printf 'build log: %s\n' "$BUILD_LOG"

[ "$failed" -eq 0 ]
