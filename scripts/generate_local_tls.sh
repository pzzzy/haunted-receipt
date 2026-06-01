#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
mkdir -p certs

HOSTNAME="${HAUNTED_TLS_HOSTNAME:-haunt.example.local}"
IP_ADDRESS="${HAUNTED_TLS_IP:-127.0.0.1}"

if [[ ! -f certs/rootCA.key || ! -f certs/rootCA.crt ]]; then
  openssl genrsa -out certs/rootCA.key 2048
  openssl req -x509 -new -nodes -key certs/rootCA.key -sha256 -days 1825 \
    -subj "/CN=Haunted Receipt Local Root CA" \
    -out certs/rootCA.crt
fi

cat > certs/server.cnf <<EOF
[req]
default_bits = 2048
prompt = no
default_md = sha256
distinguished_name = dn
req_extensions = req_ext

[dn]
CN = ${HOSTNAME}

[req_ext]
subjectAltName = @alt_names

[alt_names]
DNS.1 = ${HOSTNAME}
DNS.2 = localhost
IP.1 = ${IP_ADDRESS}
IP.2 = 127.0.0.1
EOF

openssl genrsa -out certs/server.key 2048
openssl req -new -key certs/server.key -out certs/server.csr -config certs/server.cnf
openssl x509 -req -in certs/server.csr -CA certs/rootCA.crt -CAkey certs/rootCA.key \
  -CAcreateserial -out certs/server.crt -days 825 -sha256 \
  -extensions req_ext -extfile certs/server.cnf

chmod 600 certs/*.key
chmod 644 certs/*.crt
echo "Generated certs/server.crt for ${HOSTNAME}. Install certs/rootCA.crt as trusted on tablets."
