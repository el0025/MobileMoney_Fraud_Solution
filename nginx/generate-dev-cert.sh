#!/bin/sh
set -eu

CERT_DIR="/etc/nginx/certs"
CA_CERT="$CERT_DIR/dev-ca.crt"
CA_KEY="$CERT_DIR/dev-ca.key"
SERVER_CERT="$CERT_DIR/server.crt"
SERVER_KEY="$CERT_DIR/privkey.pem"
FULLCHAIN="$CERT_DIR/fullchain.pem"

if [ "${DEV_CERT_MODE:-external}" != "local" ]; then
  if [ -f "$FULLCHAIN" ] && [ -f "$SERVER_KEY" ]; then
    echo "Certificats TLS externes detectes, generation locale ignoree."
    exit 0
  fi
  echo "Certificat TLS externe absent: fullchain.pem et privkey.pem sont requis." >&2
  exit 1
fi

mkdir -p "$CERT_DIR"
ca_regenerated=0

if [ ! -f "$CA_CERT" ] || [ ! -f "$CA_KEY" ] \
  || ! openssl x509 -checkend 2592000 -noout -in "$CA_CERT" >/dev/null 2>&1; then
  openssl req -x509 -nodes -newkey rsa:3072 -days 3650 \
    -keyout "$CA_KEY" -out "$CA_CERT" \
    -subj "/CN=Fraud Detection Local Development CA/O=Local Development" \
    -addext "basicConstraints=critical,CA:TRUE,pathlen:0" \
    -addext "keyUsage=critical,keyCertSign,cRLSign" \
    -addext "subjectKeyIdentifier=hash"
  ca_regenerated=1
fi

server_needs_update=0
if [ ! -f "$SERVER_CERT" ] || [ ! -f "$SERVER_KEY" ] \
  || [ ! -f "$FULLCHAIN" ]; then
  server_needs_update=1
elif ! openssl verify -CAfile "$CA_CERT" "$SERVER_CERT" >/dev/null 2>&1; then
  server_needs_update=1
elif ! openssl x509 -checkend 604800 -noout -in "$SERVER_CERT" >/dev/null 2>&1; then
  server_needs_update=1
fi

if [ "$ca_regenerated" -eq 1 ]; then
  server_needs_update=1
fi

if [ "$server_needs_update" -eq 1 ]; then
  openssl req -new -newkey rsa:2048 -nodes \
    -keyout "$SERVER_KEY" -out "$CERT_DIR/server.csr" \
    -subj "/CN=localhost"

  cat > "$CERT_DIR/server.ext" <<'EOF'
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
subjectAltName=DNS:localhost,IP:127.0.0.1
authorityKeyIdentifier=keyid,issuer
subjectKeyIdentifier=hash
EOF

  openssl x509 -req -in "$CERT_DIR/server.csr" \
    -CA "$CA_CERT" -CAkey "$CA_KEY" -CAcreateserial \
    -out "$SERVER_CERT" -days 90 -sha256 \
    -extfile "$CERT_DIR/server.ext"
  cat "$SERVER_CERT" "$CA_CERT" > "$FULLCHAIN"
  rm -f "$CERT_DIR/server.csr" "$CERT_DIR/server.ext"
fi

chmod 600 "$CA_KEY" "$SERVER_KEY"
chmod 644 "$CA_CERT" "$SERVER_CERT" "$FULLCHAIN"
echo "Certificat local pret: autorite de developpement et certificat serveur 90 jours."
