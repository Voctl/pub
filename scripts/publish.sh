#!/bin/sh
set -eu

ARCH=${ARCH:-aarch64}
ALPINE_BRANCH=${ALPINE_BRANCH:-v3.25}
REPO_NAME=${REPO_NAME:-main}
REPO_ROOT=${REPO_ROOT:-/srv/apk}
XDG_ABUILD_REPODEST=${XDG_DATA_HOME:-$HOME/.local/share}/abuild

if [ -n "${REPODEST:-}" ]; then
    :
elif [ ! -d "$XDG_ABUILD_REPODEST" ] && [ -d "$HOME/packages" ]; then
    REPODEST="$HOME/packages"
else
    REPODEST="$XDG_ABUILD_REPODEST"
fi

PACKAGE_DIR=${PACKAGE_DIR:-"$REPODEST/$REPO_NAME/$ARCH"}
REPO_DIR=${REPO_DIR:-"$REPO_ROOT/alpine/$ALPINE_BRANCH/$REPO_NAME/$ARCH"}
PUBLIC_KEY_DIR=${PUBLIC_KEY_DIR:-"$REPO_ROOT/keys"}
LOG_DIR=${LOG_DIR:-"$REPO_ROOT/logs"}
PUBLISH_LOG=${PUBLISH_LOG:-"$LOG_DIR/publish.log"}
DESCRIPTION=${DESCRIPTION:-"voctl packages for $ALPINE_BRANCH/$REPO_NAME ($ARCH)"}
RETIRED_PACKAGES=${RETIRED_PACKAGES:-}
PACKAGER_PUBKEY=${PACKAGER_PUBKEY:-"${PACKAGER_PRIVKEY:-}.pub"}

is_retired_package() {
    filename=$1
    for name in $RETIRED_PACKAGES; do
        case "$filename" in
            "$name"-*.apk) return 0 ;;
        esac
    done
    return 1
}

: "${PACKAGER_PRIVKEY:?set PACKAGER_PRIVKEY to the abuild private key path}"

for command in apk abuild-sign install mktemp date; do
    command -v "$command" >/dev/null 2>&1 || {
        echo "publish: required command not found: $command" >&2
        exit 1
    }
done

[ -d "$PACKAGE_DIR" ] || {
    echo "publish: package directory not found: $PACKAGE_DIR" >&2
    exit 1
}
[ -r "$PACKAGER_PRIVKEY" ] || {
    echo "publish: cannot read private key: $PACKAGER_PRIVKEY" >&2
    exit 1
}
[ -r "$PACKAGER_PUBKEY" ] || {
    echo "publish: cannot read public key: $PACKAGER_PUBKEY" >&2
    exit 1
}

mkdir -p "$REPO_DIR" "$PUBLIC_KEY_DIR" "$LOG_DIR"
tmpdir=$(mktemp -d "${TMPDIR:-/tmp}/voctl-apk.XXXXXX")
trap 'rm -rf "$tmpdir"' EXIT HUP INT TERM
: > "$tmpdir/new-packages.list"

# Retain old APK versions except packages explicitly retired from this repository.
for package in "$REPO_DIR"/*.apk; do
    [ -f "$package" ] || continue
    filename=$(basename "$package")
    if is_retired_package "$filename"; then
        continue
    fi
    cp -p "$package" "$tmpdir/"
done

new_count=0
for package in "$PACKAGE_DIR"/*.apk; do
    [ -f "$package" ] || continue
    filename=$(basename "$package")
    if is_retired_package "$filename"; then
        continue
    fi
    cp -p "$package" "$tmpdir/"
    printf '%s\n' "$(basename "$package")" >> "$tmpdir/new-packages.list"
    new_count=$((new_count + 1))
done

[ "$new_count" -gt 0 ] || {
    echo "publish: no APK files found in $PACKAGE_DIR" >&2
    exit 1
}

set -- "$tmpdir"/*.apk
apk index \
    --description "$DESCRIPTION" \
    --rewrite-arch "$ARCH" \
    --output "$tmpdir/APKINDEX.tar.gz" \
    "$@"

abuild-sign -k "$PACKAGER_PRIVKEY" "$tmpdir/APKINDEX.tar.gz"

for package in "$tmpdir"/*.apk; do
    [ -f "$package" ] || continue
    install -m 0644 "$package" "$REPO_DIR/$(basename "$package")"
done

install -m 0644 "$PACKAGER_PUBKEY" "$PUBLIC_KEY_DIR/$(basename "$PACKAGER_PUBKEY")"

# Replace the index only after all package files are in place.
install -m 0644 "$tmpdir/APKINDEX.tar.gz" "$REPO_DIR/.APKINDEX.tar.gz.new"
mv -f "$REPO_DIR/.APKINDEX.tar.gz.new" "$REPO_DIR/APKINDEX.tar.gz"

# Remove retired APK files from both the repository and local build cache.
for name in $RETIRED_PACKAGES; do
    for package in "$REPO_DIR/$name"-*.apk "$PACKAGE_DIR/$name"-*.apk; do
        [ -f "$package" ] || continue
        rm -f "$package"
    done
done

{
    printf '=== %s ===\n' "$(date -u '+%Y-%m-%dT%H:%M:%SZ')"
    printf 'repository: %s/%s/%s\n' "$ALPINE_BRANCH" "$REPO_NAME" "$ARCH"
    printf 'published: %s package(s)\n' "$new_count"
    while IFS= read -r package; do
        [ -n "$package" ] && printf '  %s\n' "$package"
    done < "$tmpdir/new-packages.list"
    printf '\n'
} >> "$PUBLISH_LOG"

printf 'published %s package(s)\n' "$new_count"
printf 'repository: %s\n' "$REPO_DIR"
printf 'public key: %s\n' "$PUBLIC_KEY_DIR/$(basename "$PACKAGER_PUBKEY")"
printf 'log: %s\n' "$PUBLISH_LOG"
