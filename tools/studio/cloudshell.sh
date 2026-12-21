#!/bin/bash
# Runs in Google Cloud Shell. Creates a service account WITHOUT any project role and installs the server on the WhatsApp VM.
# The person sets these two before running (they are not kept in the code):  STUDIO_OWNERS (comma separated)  STUDIO_CALENDAR
set -euo pipefail
ok_mail() { [[ "$1" =~ ^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[a-z]+$ ]]; }
ask() { local v=""; until ok_mail "$v"; do read -rp "$1" v; v=$(echo "$v" | tr -d ' ' | tr 'A-Z' 'a-z'); done; echo "$v"; }
if [ -z "${STUDIO_CALENDAR:-}" ]; then STUDIO_CALENDAR=$(ask "1/2 Calendar email: "); fi
if [ -z "${STUDIO_OWNERS:-}" ]; then STUDIO_OWNERS="$(ask "2/2 Main email (login): "),$STUDIO_CALENDAR"; fi
P=studio-manager-7eb85; VM=instance-20261112-112611; ZONE=us-central1-c; SA=studio-server@$P.iam.gserviceaccount.com
VMP=""; for q in $(gcloud projects list --format='value(projectId)'); do if gcloud compute instances describe $VM --zone $ZONE --project "$q" --quiet >/dev/null 2>&1 </dev/null; then VMP=$q; break; fi; done
[ -n "$VMP" ] || { echo "❌ לא מצאתי את השרת"; exit 1; }
gcloud services enable sheets.googleapis.com calendar-json.googleapis.com iam.googleapis.com --project $P
gcloud iam service-accounts describe $SA --project $P >/dev/null 2>&1 || gcloud iam service-accounts create studio-server --display-name="Studio Manager server" --project $P
umask 077; T=$(mktemp -d); trap 'rm -rf "$T"' EXIT; cp "$(dirname "$0")"/{server.py,Dockerfile,install.sh} "$T/"
printf 'OWNERS=%s\nCALENDAR_ID=%s\n' "$STUDIO_OWNERS" "$STUDIO_CALENDAR" > "$T/owner.env"
on() { gcloud compute ssh $VM --zone $ZONE --project "$VMP" --quiet --command "$1"; }
on 'sudo test -f /opt/wa/studio/sa.json' || gcloud iam service-accounts keys create "$T/sa.json" --iam-account $SA --project $P
on 'rm -rf ~/studio-in && mkdir -m 700 ~/studio-in'
gcloud compute scp "$T"/* $VM:studio-in/ --zone $ZONE --project "$VMP" --quiet
# Muse's keys go to a private file and are never shown on the screen
K=~/muse-keys.txt; touch $K; chmod 600 $K
hide() { python3 -u -c "
import re,sys
k=open('$K','a'); nxt=False
for l in sys.stdin:
    sec=nxt or 'מפתח למיוז' in l; nxt='המפתח של' in l
    if sec or nxt or 'כתובת' in l: k.write(l); k.flush()
    print('🔑 (saved)' if sec else l.rstrip())
"; }
on 'sudo bash ~/studio-in/install.sh ~/studio-in; r=$?; rm -rf ~/studio-in; exit $r' 2>&1 | hide
echo; echo "== WhatsApp (read only) for Muse =="
if on 'sudo test -f /opt/wa/waro.env'; then echo "already installed"; else on 'curl -fsSL https://avishai-drumstudio.github.io/tools/waro/install.sh | sudo bash' 2>&1 | hide; fi
echo; echo "SHARE WITH: $SA"; echo "ALL DONE"
