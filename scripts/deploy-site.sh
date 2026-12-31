#!/bin/sh
set -eu

PROJECT_ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
SITE_ROOT=${SITE_ROOT:-/srv/pub}

[ -d "$PROJECT_ROOT/www" ] || {
    echo "deploy-site: www directory not found" >&2
    exit 1
}

mkdir -p "$SITE_ROOT"
cp -R "$PROJECT_ROOT/www/." "$SITE_ROOT/"
printf 'site deployed to %s\n' "$SITE_ROOT"
