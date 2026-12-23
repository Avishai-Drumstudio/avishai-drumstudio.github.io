#!/bin/bash
# Cloud Shell. Usage: cloudshell.sh install <self number> | update | live | self | off
# update = new code only; the key, the mode and the list of sent messages stay as they are.
# install = test mode (only his own number). live = people he already has a private chat with. off = stop the sender.
# The key is created here, kept in ~/wasend-key.txt and never printed; the server gets only its hash.
set -euo pipefail
VM=instance-20261112-112611; ZONE=us-central1-c; P=project-4155f8ab-7f6f-4a8a-a43
on() { gcloud compute ssh $VM --zone $ZONE --project $P --quiet --command "$1"; }
case "${1:-}" in
install) [[ "$2" =~ ^[0-9]{10,15}$ ]]; umask 077; K=~/wasend-key.txt; [ -s $K ] || openssl rand -hex 32 | tr -d '\n' > $K
  H=$(sha256sum < $K | cut -d' ' -f1); on 'rm -rf ~/ws-in && mkdir -m 700 ~/ws-in'
  gcloud compute scp "$(dirname "$0")"/{send_gate.py,install.sh} $VM:ws-in/ --zone $ZONE --project $P --quiet
  on "sudo KEY_SHA256=$H SELF_NUMBER=$2 bash ~/ws-in/install.sh ~/ws-in; r=\$?; rm -rf ~/ws-in; exit \$r" ;;
update) on 'test -f /opt/wa/wasend.env && rm -rf ~/ws-in && mkdir -m 700 ~/ws-in'
  gcloud compute scp "$(dirname "$0")"/{send_gate.py,install.sh} $VM:ws-in/ --zone $ZONE --project $P --quiet
  on "sudo bash ~/ws-in/install.sh ~/ws-in; r=\$?; rm -rf ~/ws-in; exit \$r" ;;
live|self) M=self; [ "$1" = live ] && M=chats
  on "cd /opt/wa && sudo sed -i 's/^RECIPIENTS=.*/RECIPIENTS=$M/' wasend.env && sudo docker compose -p wa up -d --force-recreate wasend && sudo grep RECIPIENTS wasend.env" ;;
off) on "cd /opt/wa && sudo docker compose -p wa stop wasend" ;;
*) echo "install <number> | update | live | self | off"; exit 1 ;;
esac
echo DONE
