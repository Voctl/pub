#!/bin/sh
set -eu

SITE_ROOT=${SITE_ROOT:-/srv/pub}
REPO_ROOT=${REPO_ROOT:-/srv/apk}
ALPINE_BRANCH=${ALPINE_BRANCH:-v3.25}
REPO_NAME=${REPO_NAME:-main}
ARCH=${ARCH:-aarch64}
INDEX="$REPO_ROOT/alpine/$ALPINE_BRANCH/$REPO_NAME/$ARCH/APKINDEX.tar.gz"

[ -f "$INDEX" ] || {
    echo "generate-site: index not found: $INDEX" >&2
    exit 1
}

tmpdir=$(mktemp -d "${TMPDIR:-/tmp}/voctl-site.XXXXXX")
trap 'rm -rf "$tmpdir"' EXIT HUP INT TERM

tar -xOzf "$INDEX" APKINDEX > "$tmpdir/APKINDEX" 2>/dev/null || \
    tar -xOzf "$INDEX" > "$tmpdir/APKINDEX"

awk '
BEGIN { RS=""; FS="\n" }
{
    name=""; ver=""; arch=""; desc=""; lic=""
    for (i=1; i<=NF; i++) {
        line=$i
        key=substr(line,1,2)
        val=substr(line,3)
        if (key=="P:") name=val
        else if (key=="V:") ver=val
        else if (key=="A:") arch=val
        else if (key=="T:") desc=val
        else if (key=="L:") lic=val
    }
    if (name != "") printf "%s\t%s\t%s\t%s\t%s\n", name, ver, arch, desc, lic
}
' "$tmpdir/APKINDEX" > "$tmpdir/packages.tsv"

rm -rf "$SITE_ROOT/packages"
mkdir -p "$SITE_ROOT/packages"

# Catalogue index
{
    printf '%s\n' '<!doctype html>'
    printf '%s\n' '<html lang="en">'
    printf '%s\n' '<head>'
    printf '%s\n' '<meta charset="utf-8">'
    printf '%s\n' '<meta name="viewport" content="width=device-width, initial-scale=1">'
    printf '%s\n' '<title>Packages | voctl / apk</title>'
    printf '%s\n' '</head>'
    printf '%s\n' '<body>'
    printf '%s\n' '<center><h2>'
    printf '%s\n' 'Packages'
    printf '%s\n' '</h2></center>'
    printf '%s\n' '<center><h3>'
    printf 'Alpine Linux %s\n' "$ALPINE_BRANCH"
    printf '%s\n' '</h3></center>'
    printf '%s\n' '<center><h3>'
    printf '(%s / %s)\n' "$REPO_NAME" "$ARCH"
    printf '%s\n' '</h3></center>'
    printf '\n'
    printf '%s\n' '<center><table><tr><td><table><tr><td>'
    printf '%s\n' '<b>Packages</b>'
    printf '%s\n' '<br>'
    while IFS="$(printf '\t')" read -r name ver arch desc lic; do
        [ -n "$name" ] || continue
        printf '&nbsp;&nbsp;&nbsp;&nbsp;<a href="/packages/%s/">%s</a> %s\n' "$name" "$name" "$ver"
        printf '%s\n' '<br>'
    done < "$tmpdir/packages.tsv"
    printf '%s\n' '<br>'
    printf '%s\n' '<a href="/">voctl / apk</a>'
    printf '%s\n' '</td></tr></table></td></tr></table></center>'
    printf '\n'
    printf '%s\n' '<center><font>'
    printf '%s\n' 'Copyright © 2026 voctl. All Rights Reserved.'
    printf '%s\n' '<br>'
    printf '%s\n' 'Comments to <a href="mailto:denisgulmd@proton.me">denisgulmd@proton.me</a>.'
    printf '%s\n' '</font></center>'
    printf '%s\n' '</body>'
    printf '%s\n' '</html>'
} > "$SITE_ROOT/packages/index.html"

# Per-package pages
while IFS="$(printf '\t')" read -r name ver arch desc lic; do
    [ -n "$name" ] || continue
    [ -n "$arch" ] || arch="$ARCH"
    [ -n "$lic" ] || lic="-"
    pkgdir="$SITE_ROOT/packages/$name"
    mkdir -p "$pkgdir"
    {
        printf '%s\n' '<!doctype html>'
        printf '%s\n' '<html lang="en">'
        printf '%s\n' '<head>'
        printf '%s\n' '<meta charset="utf-8">'
        printf '%s\n' '<meta name="viewport" content="width=device-width, initial-scale=1">'
        printf '<title>%s | voctl / apk</title>\n' "$name"
        printf '%s\n' '</head>'
        printf '%s\n' '<body>'
        printf '%s\n' '<center><h2>'
        printf '%s\n' "$name"
        printf '%s\n' '</h2></center>'
        printf '%s\n' '<center><h3>'
        printf '%s\n' "$ver"
        printf '%s\n' '</h3></center>'
        printf '%s\n' '<center><h3>'
        printf '(%s / %s)\n' "$arch" "$lic"
        printf '%s\n' '</h3></center>'
        printf '\n'
        printf '%s\n' '<center><table><tr><td><table><tr><td>'
        printf '%s\n' "$desc"
        printf '%s\n' '<br><br>'
        printf '%s\n' '<b>Install</b>'
        printf '%s\n' '<br>'
        printf '&nbsp;&nbsp;&nbsp;&nbsp;<tt>doas apk add %s</tt>\n' "$name"
        printf '%s\n' '<br><br>'
        printf '%s\n' '<b>Package</b>'
        printf '%s\n' '<br>'
        printf '&nbsp;&nbsp;&nbsp;&nbsp;<a href="/alpine/%s/%s/%s/%s-%s.apk">%s-%s.apk</a>\n' \
            "$ALPINE_BRANCH" "$REPO_NAME" "$arch" "$name" "$ver" "$name" "$ver"
        printf '%s\n' '<br><br>'
        printf '%s\n' '<b>Source</b>'
        printf '%s\n' '<br>'
        printf '&nbsp;&nbsp;&nbsp;&nbsp;<a href="https://github.com/Voctl/pub/tree/main/main/%s">APKBUILD and source</a>\n' "$name"
        printf '%s\n' '<br><br>'
        printf '%s\n' '<a href="/packages/">packages</a>,'
        printf '%s\n' '<a href="/">voctl / apk</a>'
        printf '%s\n' '</td></tr></table></td></tr></table></center>'
        printf '\n'
        printf '%s\n' '<center><font>'
        printf '%s\n' 'Copyright © 2026 voctl. All Rights Reserved.'
        printf '%s\n' '<br>'
        printf '%s\n' 'Comments to <a href="mailto:denisgulmd@proton.me">denisgulmd@proton.me</a>.'
        printf '%s\n' '</font></center>'
        printf '%s\n' '</body>'
        printf '%s\n' '</html>'
    } > "$pkgdir/index.html"
done < "$tmpdir/packages.tsv"

printf 'generated site catalogue in %s\n' "$SITE_ROOT/packages"
