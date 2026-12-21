#!/bin/bash
# Runs ON the server (next to GOWA), as root. $1 = folder with server.py, Dockerfile, sa.json and (first time) owner.env. Safe to run again.
set -euo pipefail
SRC=$1; D=/opt/wa; cd "$D"; S=$(date +%Y%m%d%H%M%S)
[ -f docker-compose.yml ] && [ -f Caddyfile ] || { echo "❌ לא נמצאה התקנת הוואטסאפ ב-$D"; exit 1; }
cp docker-compose.yml "docker-compose.yml.bak-$S"; cp Caddyfile "Caddyfile.bak-$S"
back() { trap - ERR; echo "❌ תקלה, מחזיר את המצב הקודם"; cp "docker-compose.yml.bak-$S" docker-compose.yml; cp "Caddyfile.bak-$S" Caddyfile; docker compose -p wa up -d --remove-orphans; docker compose -p wa restart caddy; exit 1; }
trap back ERR
mkdir -p studio; install -m 644 "$SRC/server.py" "$SRC/Dockerfile" studio/
if [ -f "$SRC/sa.json" ]; then install -m 400 -o 65534 -g 65534 "$SRC/sa.json" studio/sa.json; shred -u "$SRC/sa.json"; fi
[ -f studio/sa.json ]
KEY=""
if [ ! -f studio.env ]; then
  [ -s "$SRC/owner.env" ]
  KEY=$(openssl rand -hex 32); umask 077
  { cat "$SRC/owner.env"; echo "FIREBASE_PROJECT=studio-manager-7eb85"; echo "ORIGINS=https://avishai-drumstudio.github.io"
    echo "SHEET_ID=17kzVTPQ9-XUDaNyMEeFrpB0UEYv66DFhmF-h1fhsz7o"; echo "API_KEY_SHA256=$(printf %s "$KEY" | sha256sum | cut -d' ' -f1)"; } > studio.env
fi
python3 - <<'PY'
p='docker-compose.yml'; s=open(p).read()
if '\n  studio:' not in s:
    svc='''  studio:
    build: ./studio
    restart: always
    env_file: [./studio.env]
    volumes: ["./studio/sa.json:/run/sa.json:ro"]
    read_only: true
    cap_drop: [ALL]
    security_opt: ["no-new-privileges:true"]
    mem_limit: 160m
    logging: {driver: json-file, options: {max-size: "5m", max-file: "2"}}
'''
    i=s.find('\nvolumes:'); s=s[:i+1]+svc+s[i+1:] if i>=0 else s.rstrip()+'\n'+svc
    open(p,'w').write(s)
p='Caddyfile'; s=open(p).read()
if 'studio:8791' not in s:
    assert 'encode gzip' in s
    open(p,'w').write(s.replace('encode gzip','encode gzip\n  handle_path /studio/* {\n    reverse_proxy studio:8791\n  }',1))
PY
docker compose -p wa config -q
docker compose -p wa up -d --build studio
docker compose -p wa restart caddy
HOST=$(grep -m1 -oE '[0-9a-z.-]+sslip\.io' Caddyfile); OK=""
for i in $(seq 1 20); do sleep 3; if curl -fsS -m 8 "https://$HOST/studio/health" 2>/dev/null | grep -q '"ok": true'; then OK=1; break; fi; done
[ -n "$OK" ]
C=$(curl -s -o /dev/null -w '%{http_code}' "https://$HOST/studio/inbox"); [ "$C" = 401 ]
trap - ERR
echo "✅ השרת של Studio Manager עובד"
if [ -n "$KEY" ]; then echo "כתובת למיוז: https://$HOST/studio/mcp"; echo "מפתח למיוז (מוצג פעם אחת): $KEY"; fi
