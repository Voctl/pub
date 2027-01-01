pub
===

Static source cross-reference site. HTML and CSS only.

Setup
-----

    doas apk add python3 py3-pygments git ctags nginx

GNU GLOBAL is optional. If `global` and `gtags` are installed, they are used
for C/C++ references. Otherwise a built-in lexical pass is used.

Data lives in /srv/pub-data and the generated site in /srv/pub:

    mkdir -p /srv/pub-data /srv/pub
    doas cp nginx/pub.conf /etc/nginx/http.d/pub.conf
    doas nginx -t && doas nginx

Usage
-----

    ./scripts/pub add myproject https://example.com/repo.git
    ./scripts/pub deploy myproject
    ./scripts/pub list
    ./scripts/pub status

Or step by step:

    ./scripts/pub update myproject
    ./scripts/pub index myproject
    ./scripts/pub render

Files
-----

    scripts/pub          command line entry point
    scripts/pub-config   config file handling
    scripts/pub-index    index one repository
    scripts/pub-render   generate the static site
    nginx/pub.conf       nginx site config
