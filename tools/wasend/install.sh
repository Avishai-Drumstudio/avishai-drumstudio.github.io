#!/bin/bash
# Runs ON the server (next to GOWA), as root. $1 = folder with send_gate.py. env: KEY_SHA256 (first time), SELF_NUMBER.
set -euo pipefail
SRC=$1; D=/opt/wa; cd "$D"; S=$(date +%Y%m%d%H%M%S)
[ -f docker-compose.yml ] && [ -f Caddyfile ]
cp docker-compose.yml "docker-compose.yml.bak-$S"; cp Caddyfile "Caddyfile.bak-$S"
back() { trap - ERR; echo "FAILED - restoring"; cp "docker-compose.yml.bak-$S" docker-compose.yml; cp "Caddyfile.bak-$S" Caddyfile; docker compose -p wa up -d --remove-orphans; docker compose -p wa restart caddy; exit 1; }
trap back ERR
mkdir -p wasend; install -m 644 "$SRC/send_gate.py" wasend/send_gate.py
mkdir -p wasend-data; chown 65534:65534 wasend-data; chmod 700 wasend-data
if [ ! -f wasend.env ]; then
  [[ "$KEY_SHA256" =~ ^[0-9a-f]{64}$ && "$SELF_NUMBER" =~ ^[0-9]{10,15}$ ]]
  UP=$(openssl rand -hex 24)
  python3 - "$UP" <<'PY'
import re,sys
p='docker-compose.yml'; s=open(p).read(); assert 'wasend:' not in s
s,n=re.subn(r'(--basic-auth=[^"\'\]\s]+)', lambda m: m[1]+',wasend:'+sys.argv[1], s, count=1); assert n==1
open(p,'w').write(s)
PY
  ( umask 077; printf '%s\n' "UPSTREAM=http://whatsapp:3000" UPSTREAM_USER=wasend "UPSTREAM_PASS=$UP" DEVICE_ID=avishai "SELF_NUMBER=$SELF_NUMBER" RECIPIENTS=self "API_KEY_SHA256=$KEY_SHA256" "STATE_SALT=$(openssl rand -hex 32)" TZ=Asia/Jerusalem > wasend.env )
fi
python3 - <<'PY'
p='docker-compose.yml'; s=open(p).read()
if '\n  wasend:' not in s:
    svc='''  wasend:
    image: python:3.12-slim
    restart: always
    user: "65534:65534"
    env_file: [./wasend.env]
    volumes: ["./wasend:/app:ro", "./wasend-data:/data"]
    command: [python, -B, -u, /app/send_gate.py]
    read_only: true
    cap_drop: [ALL]
    security_opt: ["no-new-privileges:true"]
    mem_limit: 96m
    logging: {driver: json-file, options: {max-size: "2m", max-file: "2"}}
'''
    i=s.find('\nvolumes:'); s=s[:i+1]+svc+s[i+1:] if i>=0 else s.rstrip()+'\n'+svc
    open(p,'w').write(s)
p='Caddyfile'; s=open(p).read()
if 'wasend:8792' not in s:
    assert 'encode gzip' in s
    open(p,'w').write(s.replace('encode gzip','encode gzip\n  handle_path /wasend/* {\n    reverse_proxy wasend:8792\n  }',1))
PY
docker compose -p wa config -q
docker compose -p wa up -d
docker compose -p wa up -d --force-recreate wasend
docker compose -p wa restart caddy
HOST=$(grep -m1 -oE '[0-9a-z.-]+sslip\.io' Caddyfile); OK=""
AU=$(grep -oE -- '--basic-auth=[^"]+' docker-compose.yml | grep -oE 'wasend:[0-9a-f]+')
for i in $(seq 1 25); do sleep 3
  if curl -fsS -m 8 "https://$HOST/wasend/health" 2>/dev/null | grep -q '"ok": true' && curl -fsS -m 8 -u "$AU" "https://$HOST/devices" 2>/dev/null | grep -q logged_in; then OK=1; break; fi; done
[ -n "$OK" ]
[ "$(curl -s -o /dev/null -w '%{http_code}' -X POST -d '{}' "https://$HOST/wasend/mcp")" = 401 ]
for x in studio ro; do curl -fsS -m 8 "https://$HOST/$x/health" | grep -q '"ok": true'; done
trap - ERR
echo "INSTALLED mode=$(grep RECIPIENTS wasend.env | cut -d= -f2), whatsapp logged_in, studio + read-only still up"
