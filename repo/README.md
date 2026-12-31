This directory documents the repository deployment location.

Generated APK files, APKINDEX.tar.gz and signature data belong on the
repository host, not in Git. The default publish script writes to:

    /srv/apk/alpine/v3.25/main/aarch64/

The matching public signing key is served from:

    /srv/apk/keys/

See docs/hosting.md and docs/signing.md.
