#!/bin/sh
set -eu

PROJECT_ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
SITE_ROOT=${SITE_ROOT:-/srv/pub}

[ -d "$PROJECT_ROOT/www" ] || {
    echo "deploy-site: www directory not found" >&2
    exit 1
}

mkdir -p "$SITE_ROOT"

# Remove the known sections from the old pub documentation index.
for path in books bsd linux man plan9 rfc source wikipedia; do
    rm -rf "$SITE_ROOT/$path"
done
rm -f "$SITE_ROOT/favicon-16.png" "$SITE_ROOT/favicon-32.png" \
    "$SITE_ROOT/favicon.svg" "$SITE_ROOT/logo.svg" "$SITE_ROOT/pub.css"

cp -R "$PROJECT_ROOT/www/." "$SITE_ROOT/"

"$PROJECT_ROOT/scripts/generate-site.sh"
printf 'site deployed to %s\n' "$SITE_ROOT"
