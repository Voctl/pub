voctl/apk
=========

A small, self-hosted package repository for Alpine Linux.

The first target is Alpine Linux 3.25 on aarch64. The repository is built on
a small Alpine host, including an Android device running Alpine in
Termux/PRoot. Nginx serves both the package repository and a plain HTML site.

The site has no JavaScript, framework, external font, tracker or build step.
It contains a package catalogue, package pages, repository instructions and
plain-text build and publish logs.

Build
-----

Install the build tools:

    doas apk add alpine-sdk nginx

The first package is voctl-stat, a small C11 system summary utility.

Create an abuild signing key once:

    abuild-keygen -a -i

Keep the private key under ~/.config/abuild. Never copy it into the web root
or commit it to Git.

Build all packages from the project root:

    export REPODEST="$HOME/packages"
    ./scripts/build.sh

Build one package:

    PACKAGE_DIR="$PWD/main/voctl-stat" ./scripts/build.sh

The script runs abuild -r and records the complete build output in
/srv/apk/logs/build.log. In Termux/PRoot it uses `doas apk` for dependency
operations by default.

Publish
-------

Set the private key path to the real key created above:

    export PACKAGER_PRIVKEY="$HOME/.config/abuild/your-key-name.rsa"
    ./scripts/publish.sh

The script keeps old APK versions, creates and signs APKINDEX.tar.gz,
publishes the public key and appends a release record to
/srv/apk/logs/publish.log. The private key is never copied to the web root.

Website
-------

Deploy the static website:

    doas ./scripts/deploy-site.sh

The default site root is /srv/pub. The Nginx configuration in
nginx/apk.conf serves the site, package files, public keys and logs on port
8080. Replace the active server block with it, then test and reload Nginx:

    doas cp nginx/apk.conf /etc/nginx/http.d/pub.conf
    doas nginx -t
    doas nginx -s reload

The package repository URL is:

    http://<server>:8080/alpine/v3.25/main

The website is:

    http://<server>:8080/

Pages
-----

    /                  home
    /packages/         package catalogue
    /logs/             build and publish log links
    /raw-logs/         plain-text log files
    /repository/       client setup instructions

The first package is listed at /packages/voctl-stat/.

Design
------

- Plain HTML and CSS. No JavaScript or frontend framework.
- Nginx serves static files only.
- Native aarch64 builds for Alpine 3.25.
- Signed APK index; private signing key stays outside the document root.
- Build and publish events are kept as plain-text logs.
- Generated APK files, indexes and private keys stay out of source control.

Public deployments should use HTTPS, typically through a TLS-terminating
reverse proxy. The phone is a small homelab node, not a highly available
mirror.

See docs/ for build, hosting, signing and client setup notes.
