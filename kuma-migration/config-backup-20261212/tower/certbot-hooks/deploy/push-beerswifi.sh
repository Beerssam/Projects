#!/bin/bash
# Deploy the renewed beerswifi cert to the GL-MT3000 travel router.
# Certbot deploy hook: only act when the renewed cert is beerswifi.
# Router has no sftp-server (scp fails) -> pipe the files over ssh.
# GL nginx ignores the init-script reload -> HUP the master directly.
set -e
[ "$RENEWED_LINEAGE" = "/etc/letsencrypt/live/beerswifi" ] || exit 0
TARGET="root@192.168.1.1"
OPTS="-i /root/.ssh/id_ed25519_beerswifi -o IdentitiesOnly=yes -o StrictHostKeyChecking=accept-new -o ConnectTimeout=10"
KEY="$RENEWED_LINEAGE/privkey.pem"
ssh $OPTS $TARGET 'cat > /etc/nginx/nginx.cer' < "$RENEWED_LINEAGE/fullchain.pem"
ssh $OPTS $TARGET 'cat > /etc/nginx/nginx.key' < "$KEY"
ssh $OPTS $TARGET 'chmod 600 /etc/nginx/nginx.key; kill -HUP $(cat /var/run/nginx.pid)'
