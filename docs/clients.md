Using the repository
====================

The first repository targets Alpine Linux 3.25/aarch64. Use it only from a
matching Alpine branch and architecture.

Copy the public key from the server to the client. Replace the example
address and filename with the values printed by publish.sh:

    doas wget -O /etc/apk/keys/your-key-name.rsa.pub \
        http://192.0.2.10:8080/keys/your-key-name.rsa.pub

Add the repository URL to /etc/apk/repositories:

    echo 'http://192.0.2.10:8080/alpine/v3.25/main' |
        doas tee -a /etc/apk/repositories

Update the indexes and install the example package:

    doas apk update
    doas apk add voctl-stat

Run it:

    voctl-stat

The repository line ends at the main directory. APK selects the client
architecture and requests the matching aarch64/APKINDEX.tar.gz below it.

For public networks, use an HTTPS URL. Repository signatures verify the
package index against the installed public key; HTTPS additionally protects
the connection and hides package requests from casual network observers.
