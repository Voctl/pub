# Hosting and nginx

`pub` writes a self-contained static site and leaves publishing to nginx.
`./scripts/pub build` and `./scripts/pub deploy` are equivalent: they build
into a temporary directory beside `PUB_SITE` and atomically replace the
previous site only on success.

## Nginx server block

`nginx/pub.conf` listens on port 8080 and is designed to be included from
Alpine's `/etc/nginx/http.d/` (or any `http {}` block).  Its default root is
`/srv/pub`; change the `root` directive to your `PUB_SITE`, for example:

    sed "s|root /srv/pub;|root $HOME/.local/share/pub-site;|" \
        nginx/pub.conf > /tmp/pub.conf

Then install according to your system:

    doas mkdir -p /var/log/nginx /run/nginx
    doas cp /tmp/pub.conf /etc/nginx/http.d/pub.conf
    doas nginx -t
    doas nginx

The config provides:

- port 8080, configurable `root`, `index index.html`, `charset utf-8`;
- explicit `text/html` default plus CSS, JavaScript, JSON, and plain-text
  nroff source content types;
- `X-Content-Type-Options: nosniff`, `X-Frame-Options`, `Referrer-Policy`,
  and a same-origin Content Security Policy with `always`;
- hidden-file denial, dot-segment traversal rejection, defense-in-depth
  denial for internal data names and source-like extensions;
- `autoindex off` everywhere;
- 404 and 50x error pages served from the generated site.

Do not copy `PUB_DATA` into the web root.  Only `PUB_SITE` is public.

## Reloading and updates

After importing or removing collections, rebuild before clients see the new
site:

    ./scripts/pub deploy
    # optionally, if nginx caches open files or you changed its config:
    doas nginx -s reload

Because builds swap directories on the same filesystem, requests during a
build continue to see either the old complete site or the new complete site,
not a partial tree.  A failed build leaves the old site live and exits
nonzero.  Run `./scripts/pub status` to confirm the site and metadata exist.

## Alpine ARM64, PRoot, and no systemd

Alpine Linux on ARM64 works with `apk add python3 mandoc nginx`.  In a PRoot
or rootless environment:

- keep `PUB_DATA` and `PUB_SITE` under your home directory;
- ensure the user owns the parent directory of `PUB_SITE` (the build creates
  a temporary sibling directory there);
- configure nginx logs and pid in a writable directory, or create the usual
  `/var/log/nginx` and `/run/nginx` directories if you have permission;
- start nginx directly (`nginx`) or using OpenRC (`rc-service nginx start`);
  systemd is not required;
- port 8080 is unprivileged, so binding does not require root.

## Cloudflare Tunnel

Expose the local nginx listener with a Cloudflare Tunnel configured to send
traffic to `http://127.0.0.1:8080`.  The tunnel handles TLS and public DNS;
nginx still enforces the same static root, content types, hidden-file denial,
and security headers locally.  No application server or external API is
involved.  Run the tunnel and nginx under whatever process supervision your
environment provides; no systemd unit is assumed.

## Error pages and testing

The generated site includes `404.html` and `50x.html` copied from `www/`.
They use the local stylesheet at `/static/pub.css`, so they render correctly
when nginx returns `error_page 404 /404.html` or `error_page 500 502 503 504
/50x.html`.

`tests/run-tests` always checks the nginx configuration statically.  If an
`nginx` executable is installed, it creates a temporary log directory and
runs a syntax test against `nginx/pub.conf`; otherwise it prints a skip
message.  Do not treat a skipped check as a passed `nginx -t`.
