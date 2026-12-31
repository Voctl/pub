Hosting the site and repository
===============================

The site and package repository share one Nginx server block.

The website is copied to /srv/pub. Package files, public keys and logs live
under /srv/apk and are exposed through separate URL prefixes.

Deploy the site:

    doas ./scripts/deploy-site.sh

Install the Nginx server block. This replaces the previous pub.conf; it
preserves the same port and site root while adding package, key and log
locations:

    doas cp nginx/apk.conf /etc/nginx/http.d/pub.conf
    doas nginx -t
    doas nginx -s reload

The default URLs are:

    /                         static website
    /packages/                package catalogue
    /logs/                    log links page
    /raw-logs/build.log       full abuild output from scripts/build.sh
    /raw-logs/publish.log     package publish events
    /alpine/v3.25/main/       APK repository
    /keys/                    public signing keys

The Nginx aliases map those URLs to:

    /srv/pub/                 website files
    /srv/apk/logs/             build and publish logs
    /srv/apk/alpine/           APK files and indexes
    /srv/apk/keys/             public keys

The raw log directory is not listed. The two named log files are served as
text/plain. The build and publish scripts create the files when they run.

For a local test, use:

    curl -I http://127.0.0.1:8080/
    curl -I http://127.0.0.1:8080/logs/
    curl -I http://127.0.0.1:8080/raw-logs/publish.log
    curl -I http://127.0.0.1:8080/alpine/v3.25/main/aarch64/APKINDEX.tar.gz

For public hosting, use HTTPS through a TLS-terminating reverse proxy.
