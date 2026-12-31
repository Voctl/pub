Hosting the repository
======================

The repository is a static directory tree. Nginx does not need to execute
anything; it only serves package files, the signed index and the public key.

Create a document root writable by the account that runs publish.sh:

    doas mkdir -p /srv/apk
    doas chown -R "$USER":"$(id -gn)" /srv/apk
    chmod 755 /srv/apk

Install the Nginx server block:

    doas cp nginx/apk.conf /etc/nginx/http.d/apk.conf
    doas nginx -t
    doas nginx -s reload

The example listens on TCP port 8080 and serves /srv/apk. Check that no
other server block already owns the same listen address.

Publish packages and the index:

    export PACKAGER_PRIVKEY="$HOME/.abuild/your-key-name.rsa"
    ./scripts/publish.sh

The default document tree is:

    /srv/apk/
      keys/
        your-key-name.rsa.pub
      alpine/
        v3.25/
          main/
            aarch64/
              APKINDEX.tar.gz
              voctl-stat-0.1.0-r0.apk

Set REPO_ROOT, REPO_DIR or PUBLIC_KEY_DIR to use a different layout.

For a LAN-only test, visit:

    http://SERVER_ADDRESS:8080/

For a public repository, use HTTPS. A common arrangement is to terminate
TLS at a reverse proxy and keep this Nginx instance reachable only from that
proxy. Android battery optimisation and network changes can also interrupt
a phone-hosted service, so treat the phone as a small homelab node rather
than a highly available mirror.
