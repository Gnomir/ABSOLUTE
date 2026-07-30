#!/usr/bin/env bash
# A.B.S.O.L.U.T.E. — SSL Certificate Setup (Let's Encrypt)
# Author: Inventor Mironov Mykhailo Viktorovych
#
# Run ONCE before first production deploy:
#   bash scripts/setup_ssl.sh your-domain.com admin@your-domain.com
#
# Renew (auto via cron, or manually):
#   bash scripts/setup_ssl.sh --renew your-domain.com

set -euo pipefail

DOMAIN="${1:-}"
EMAIL="${2:-}"
CERT_DIR="./nginx/certs"

if [ "${DOMAIN}" = "--renew" ]; then
  DOMAIN="${2:-}"
  log() { echo "[$(date '+%Y-%m-%d %H:%M:%S')] $*"; }
  log "Renewing certificate for ${DOMAIN}..."
  docker run --rm \
    -v "$(pwd)/nginx/certs:/etc/letsencrypt/live/${DOMAIN}" \
    -v "$(pwd)/nginx/certbot-webroot:/var/www/certbot" \
    certbot/certbot renew --webroot \
      --webroot-path=/var/www/certbot \
      --cert-name "${DOMAIN}"
  log "Reload nginx..."
  docker exec absolute-nginx nginx -s reload
  log "Done."
  exit 0
fi

[ -n "${DOMAIN}" ] || { echo "Usage: $0 <domain> <email>"; exit 1; }
[ -n "${EMAIL}" ]  || { echo "Usage: $0 <domain> <email>"; exit 1; }

log() { echo "[$(date '+%Y-%m-%d %H:%M:%S')] $*"; }

log "=== SSL Certificate Setup for ${DOMAIN} ==="

# 1. Update nginx.conf domain placeholder
log "Patching nginx.conf: YOUR_DOMAIN → ${DOMAIN}"
sed -i "s/YOUR_DOMAIN/${DOMAIN}/g" nginx/nginx.conf

# 2. Create webroot directory for ACME challenge
mkdir -p nginx/certbot-webroot
mkdir -p "${CERT_DIR}"

# 3. Start nginx in HTTP-only mode first (for ACME challenge)
log "Starting nginx for ACME challenge (HTTP only)..."
docker compose -f docker-compose.prod.yml up -d nginx || true

# 4. Request certificate
log "Requesting Let's Encrypt certificate..."
docker run --rm \
  --network absolute-network \
  -v "${CERT_DIR}:/etc/letsencrypt/live/${DOMAIN}" \
  -v "$(pwd)/nginx/certbot-webroot:/var/www/certbot" \
  certbot/certbot certonly \
    --webroot \
    --webroot-path=/var/www/certbot \
    --email "${EMAIL}" \
    --agree-tos \
    --no-eff-email \
    --domain "${DOMAIN}" \
    --domain "www.${DOMAIN}"

# 5. Copy certs to nginx/certs/
log "Copying certificates..."
docker run --rm \
  -v "/etc/letsencrypt:/etc/letsencrypt:ro" \
  -v "$(pwd)/nginx/certs:/output" \
  alpine:latest sh -c \
    "cp /etc/letsencrypt/live/${DOMAIN}/fullchain.pem /output/ && \
     cp /etc/letsencrypt/live/${DOMAIN}/privkey.pem /output/"

# 6. Reload nginx
log "Reloading nginx with SSL..."
docker exec absolute-nginx nginx -s reload 2>/dev/null \
  || docker compose -f docker-compose.prod.yml restart nginx

log ""
log "=== SSL Setup Complete ==="
log "  Domain   : https://${DOMAIN}"
log "  Certs    : ${CERT_DIR}/"
log ""
log "Add to crontab for auto-renewal (daily at 02:30):"
log "  30 2 * * * bash $(pwd)/scripts/setup_ssl.sh --renew ${DOMAIN} >> /var/log/certbot-renew.log 2>&1"
