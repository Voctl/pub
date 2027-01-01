Hosting
========

nginx configuration
--------------------

The nginx configuration is in `nginx/pub.conf`. It serves the static site
from `/srv/pub` on port 8080.

Install:

    doas cp nginx/pub.conf /etc/nginx/http.d/pub.conf
    doas nginx -t
    doas nginx -s reload

The configuration:

- Serves the static site with `try_files`
- Forces `text/html` for pre-rendered `/project/<slug>/source/...` pages,
  which keep their `.c`/`.h` filename on disk but contain HTML
- Denies access to hidden files (`.git`, `.gitignore`, etc.)
- Denies access to `GTAGS`/`GRTAGS`/`GPATH` databases, any `gtags/`
  directory, and raw `.tsv`/`.raw` index tables
- Denies directory listing (`autoindex off`)
- Sets `X-Content-Type-Options: nosniff`
- Sets JSON `Content-Type` correctly for search indexes
- Returns the custom 404 page for missing pages

No CGI, FastCGI, application server, or proxy configuration is needed. The
entire site is static. Reference and symbol pages are pre-generated HTML;
there is no per-request indexing or search backend.

Changing the port
-----------------

Edit `nginx/pub.conf` and change `listen 8080` to the desired port. Then
reload nginx:

    nginx -s reload

Changing the document root
---------------------------

Set `PUB_SITE` to the new path:

    export PUB_SITE=/home/user/pub-site
    ./scripts/pub render

Then update `nginx/pub.conf` to match:

    root /home/user/pub-site;

Manual start, stop, reload (no systemd)
-----------------------------------------

Start:

    nginx

Stop:

    nginx -s stop

Reload configuration:

    nginx -s reload

Reopen log files:

    nginx -s reopen

Check configuration syntax:

    nginx -t

nginx configuration file location:

    /etc/nginx/nginx.conf      -- main config
    /etc/nginx/http.d/pub.conf -- pub server block

Logs:

    /var/log/nginx/access.log
    /var/log/nginx/error.log

HTTPS
-----

For public deployment, use a TLS-terminating reverse proxy in front of nginx.
On a typical Alpine setup with a public IP:

    apk add certbot certbot-nginx
    certbot --nginx -d your-domain.example.com

For a homelab behind a tunnel (e.g. Cloudflare Tunnel, ngrok, tailscale):
configure the tunnel to forward HTTPS to `localhost:8080`.

The pub application itself does not require HTTPS. The nginx configuration
serves HTTP. TLS is handled at the proxy layer.

Updating the site
-----------------

After adding or updating repositories:

    ./scripts/pub deploy

Or individual steps:

    ./scripts/pub update
    ./scripts/pub index
    ./scripts/pub render

The rendered site replaces the old one atomically. nginx does not need to be
reloaded after a site update because it reads files from disk on each request.

Multiple sites
--------------

Run separate instances with different `PUB_DATA` and `PUB_SITE` values. Each
instance has its own configuration file and nginx server block.

Storage
-------

Generated HTML is verbose. A rough estimate:

- 1,000 source files × 500 lines average → ~500 MiB HTML
- 10,000 symbols × 2 KiB per symbol page → ~20 MiB HTML
- CSS: ~20 KiB

For a small repository (100 files), expect ~50 MiB of generated HTML.

The source clone and index data are smaller (the clone is shallow by default).
