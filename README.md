pub
===

Static document tree.

Install on Alpine:

    doas mkdir -p /srv/pub
    doas cp -R www/. /srv/pub/
    doas cp nginx/pub.conf /etc/nginx/http.d/pub.conf
    doas rm -f /etc/nginx/http.d/archive.conf
    doas nginx -t
    doas nginx -s reload

The site is plain HTML. No build step or JavaScript is required.
