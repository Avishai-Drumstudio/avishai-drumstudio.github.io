#!/bin/bash
# Public HTTPS address (*.run.app) "studio-link" in front of the three MCP endpoints only. Run in Cloud Shell.
#   /studio/mcp -> Studio Manager   /ro/mcp -> WhatsApp read-only   /send/mcp -> WhatsApp send-only (server path /wasend/mcp)
# X-API-Key passes through untouched and is checked by the server behind it. No keys here; the proxy writes no logs.
set -e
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
	@mcp path /studio/mcp /ro/mcp
	handle @mcp {
		reverse_proxy https://$UP {
			header_up Host $UP
			flush_interval -1
		}
	}
	@send path /send/mcp
	handle @send {
		rewrite * /wasend/mcp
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
if [ "${1:-}" = "--print" ]; then echo "$CF"; exit; fi
gcloud services enable run.googleapis.com --project "$P"
gcloud run deploy studio-link --project "$P" --region $R --image docker.io/library/caddy:2 --port 8080 \
  --allow-unauthenticated --min-instances 0 --max-instances 2 --memory 256Mi --timeout 300 \
  --set-env-vars "^@@^CF=$CF" --command sh --args='^@@^-c@@printf "%s" "$CF" > /tmp/C && exec caddy run --config /tmp/C --adapter caddyfile'
gcloud run services delete send-link --project "$P" --region $R --quiet >/dev/null 2>&1 || true
gcloud run services describe studio-link --project "$P" --region $R --format 'value(status.url)'
