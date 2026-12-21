#!/bin/bash
# Usage: public-address.sh [service] [path ...]   default: studio-link /studio/mcp /ro/mcp
# Public HTTPS address (*.run.app) in front of the named MCP endpoints only. Run in Cloud Shell.
# X-API-Key passes through untouched and is checked by the existing server. No keys here; the proxy writes no logs.
set -e
PR=""; if [ "${1:-}" = "--print" ]; then PR=1; shift; fi
SVC=${1:-studio-link}; shift || true; PATHS=${*:-/studio/mcp /ro/mcp}
P=project-4155f8ab-7f6f-4a8a-a43; UP=136-65-9-238.sslip.io; R=us-central1
CF=$(cat <<C
{
	admin off
	auto_https off
	log {
		output discard
	}
}
:8080 {
	@mcp path $PATHS
	handle @mcp {
		reverse_proxy https://$UP {
			header_up Host $UP
			flush_interval -1
		}
	}
	handle {
		respond 404
	}
}
C
)
if [ -n "$PR" ]; then echo "$CF"; exit; fi
gcloud services enable run.googleapis.com --project "$P"
gcloud run deploy $SVC --project "$P" --region $R --image docker.io/library/caddy:2 --port 8080 \
  --allow-unauthenticated --min-instances 0 --max-instances 2 --memory 256Mi --timeout 300 \
  --set-env-vars "^@@^CF=$CF" --command sh --args='^@@^-c@@printf "%s" "$CF" > /tmp/C && exec caddy run --config /tmp/C --adapter caddyfile'
gcloud run services describe $SVC --project "$P" --region $R --format 'value(status.url)'
