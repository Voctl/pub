# VOCTL ARCHIVE

A small static archive for Unix and Internet documentation.

The site deliberately uses plain HTML and a small stylesheet. There is no JavaScript, build system, package manager or external runtime dependency.

## Contents

- www/ - static website
- nginx/archive.conf - Nginx virtual host for port 8080

## Install

The example below assumes Nginx is already installed and the document root is /srv/archive.

    mkdir -p /srv/archive
    cp -R www/. /srv/archive/

Install the Nginx configuration:

    cp nginx/archive.conf /etc/nginx/http.d/archive.conf

Make sure the default Nginx site does not try to listen on a privileged port if your environment cannot bind ports below 1024. Then test and start Nginx:

    nginx -t
    nginx

Open http://HOST:8080/ in a browser.

## Updating

Pull the repository and copy the new site files into the document root:

    git pull
    cp -R www/. /srv/archive/

## License

The website source is available under the ISC license. Documents added to the archive may have their own licenses and terms.
