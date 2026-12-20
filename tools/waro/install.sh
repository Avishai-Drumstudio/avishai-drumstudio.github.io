#!/bin/bash
# Installs the read-only WhatsApp MCP gateway next to GOWA on this server.
# Run on the server:  curl -fsSL https://avishai-drumstudio.github.io/tools/waro/install.sh | sudo bash
set -euo pipefail
BASE=https://avishai-drumstudio.github.io/tools/waro
D=/opt/wa
[ -f "$D/docker-compose.yml" ] || { echo "לא נמצא $D/docker-compose.yml – עצור"; exit 1; }
[ -f "$D/Caddyfile" ] || { echo "לא נמצא $D/Caddyfile – עצור"; exit 1; }
cd "$D"
cp -n docker-compose.yml docker-compose.yml.bak-waro || true
cp -n Caddyfile Caddyfile.bak-waro || true

mkdir -p waro
curl -fsSL "$BASE/ro_proxy.py" -o waro/ro_proxy.py
chmod 644 waro/ro_proxy.py

# 1) separate, revocable upstream user in GOWA
if ! grep -q 'waro:' docker-compose.yml; then
  UP=$(openssl rand -hex 24)
  python3 - "$UP" <<'PY'
import re,sys
p='/opt/wa/docker-compose.yml';s=open(p).read();up=sys.argv[1]
s2=re.sub(r'(--basic-auth=[^",\]\s]+)',lambda m:m.group(1)+',waro:'+up,s,count=1)
if s2==s: sys.exit('basic-auth flag not found')
open(p,'w').write(s2)
PY
else
  UP=$(grep -o 'waro:[0-9a-f]*' docker-compose.yml | head -1 | cut -d: -f2)
fi

# 2) API key for Mosi – shown once here, only its hash is stored
KEY=$(openssl rand -base64 33 | tr '+/' '-_' | tr -d '=')
HASH=$(printf '%s' "$KEY" | sha256sum | cut -d' ' -f1)
umask 077
cat > waro.env <<EOF
UPSTREAM_URL=http://whatsapp:3000/mcp
UPSTREAM_USER=waro
UPSTREAM_PASS=$UP
DEVICE_ID=avishai
API_KEY_SHA256=$HASH
RATE_PER_MIN=30
RATE_BURST=10
PORT=8790
EOF
chmod 600 waro.env

# 3) gateway service
if ! grep -q '^  waro:' docker-compose.yml; then
python3 <<'PY'
p='/opt/wa/docker-compose.yml';s=open(p).read()
svc='''  waro:
    image: python:3.12-alpine
    restart: always
    env_file: [./waro.env]
    volumes: [./waro:/app:ro]
    command: [python, -u, /app/ro_proxy.py]
    read_only: true
    logging: {driver: json-file, options: {max-size: "5m", max-file: "2"}}
'''
i=s.find('\nvolumes:')
s=s[:i+1]+svc+s[i+1:] if i>=0 else s+'\n'+svc
open(p,'w').write(s)
PY
fi

# 4) public route /ro/* -> gateway
if ! grep -q 'waro:8790' Caddyfile; then
python3 <<'PY'
p='/opt/wa/Caddyfile';s=open(p).read()
s=s.replace('encode gzip','encode gzip\n  handle_path /ro/* {\n    reverse_proxy waro:8790\n  }',1)
open(p,'w').write(s)
PY
fi

docker compose -p wa up -d
docker compose -p wa restart caddy
sleep 8
HOST=$(grep -m1 -o '[0-9a-z.-]*sslip.io' Caddyfile)
URL="https://$HOST/ro/mcp"

echo "== בדיקה =="
R1=$(curl -s -X POST "$URL" -H "X-API-Key: $KEY" -H 'Content-Type: application/json' \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"whatsapp_app","arguments":{"action":"status"}}}')
echo "$R1" | grep -q '"result"' && echo "✅ קריאה עובדת" || echo "❌ קריאה נכשלה: ${R1:0:200}"
R2=$(curl -s -X POST "$URL" -H "X-API-Key: $KEY" -H 'Content-Type: application/json' \
  -d '{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"whatsapp_send","arguments":{"action":"text","phone":"0","message":"x"}}}')
echo "$R2" | grep -q 'blocked' && echo "✅ שליחה נחסמה לפני GOWA" || echo "❌ שליחה לא נחסמה: ${R2:0:200}"
R3=$(curl -s -o /dev/null -w '%{http_code}' -X POST "$URL" -H 'Content-Type: application/json' -d '{}')
[ "$R3" = 401 ] && echo "✅ בלי מפתח = 401" || echo "❌ בלי מפתח החזיר $R3"

echo
echo "כתובת:  $URL"
echo "המפתח של מוסי (מוצג רק עכשיו, תעביר לו ישירות ולא בצ'אט):"
echo "$KEY"
echo
echo "ביטול גישה: sudo bash -c 'cd /opt/wa && sed -i \"s/,waro:[0-9a-f]*//\" docker-compose.yml && docker compose -p wa up -d'"
