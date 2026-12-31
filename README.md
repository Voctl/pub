pub
===

A small index of systems documentation, manual pages, RFCs and source trees.

The site is plain HTML and CSS. There is no build step, JavaScript, external
font, analytics or client-side dependency.

Install on Alpine:

    doas mkdir -p /srv/pub
    doas cp -R www/. /srv/pub/
    doas cp nginx/pub.conf /etc/nginx/http.d/pub.conf
    doas nginx -t
    doas nginx -s reload

The server configuration listens on port 8080 and serves files from /srv/pub.
