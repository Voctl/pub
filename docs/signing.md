Repository signing
==================

APK uses trusted public keys to verify repository metadata. This project
signs the generated APKINDEX with abuild-sign.

Create a key once on the build host:

    abuild-keygen -a -i

The key pair is normally stored under ~/.config/abuild on systems using the
default XDG configuration directory. The private key is used by
scripts/publish.sh. The matching public key is copied to:

    /srv/apk/keys/

The public key is safe to distribute. The private key is not. Never commit
the private key, place it in the Nginx document root, or paste it into an
issue or chat. Keep an offline backup and restrict its permissions.

Set the path printed by abuild-keygen:

    export PACKAGER_PRIVKEY="$HOME/.config/abuild/your-key-name.rsa"

The publish script expects the matching public key at the same path with
.pub appended, unless PACKAGER_PUBKEY is set explicitly. It signs the index
before publishing it and installs only the public key into the web root.

Clients must install the public key into /etc/apk/keys before adding this
repository. See clients.md.

If a signing key is rotated, distribute and trust the new public key before
switching clients to an index signed by it. Keep the old public key available
until clients have migrated.
