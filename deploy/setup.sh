#!/usr/bin/env bash
# One-time setup on a fresh Google Cloud e2-micro VM (Debian/Ubuntu). Run from the project folder:
#   bash deploy/setup.sh
# Safe to run again (e.g. after uploading a new version of the code).
set -euo pipefail
cd "$(dirname "$0")/.."
APP_DIR="$(pwd)"
RUN_USER="$(whoami)"

echo "== 1/6 swap (the free VM has only 1GB RAM)"
if ! swapon --show | grep -q /swapfile; then
  sudo fallocate -l 1G /swapfile && sudo chmod 600 /swapfile
  sudo mkswap /swapfile && sudo swapon /swapfile
  echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab >/dev/null
fi

echo "== 2/6 system packages"
sudo apt-get update -qq
sudo apt-get install -y -qq python3-venv python3-pip curl caddy unzip >/dev/null

echo "== 3/6 Claude Code CLI (uses your Claude subscription)"
if ! command -v claude >/dev/null && [ ! -x "$HOME/.local/bin/claude" ]; then
  curl -fsSL https://claude.ai/install.sh | bash
fi

echo "== 4/6 Python environment"
python3 -m venv .venv
.venv/bin/pip install -q -r requirements.txt
[ -f .env ] || { cp .env.example .env; echo "   created .env: fill it in (nano .env)"; }

echo "== 5/6 bot service (starts on boot, restarts on crash)"
sudo tee /etc/systemd/system/nba-bot.service >/dev/null <<UNIT
[Unit]
Description=NBA WhatsApp bot
After=network-online.target

[Service]
User=$RUN_USER
WorkingDirectory=$APP_DIR
EnvironmentFile=$APP_DIR/.env
Environment=PATH=$HOME/.local/bin:/usr/local/bin:/usr/bin:/bin
ExecStart=$APP_DIR/.venv/bin/uvicorn app:app --host 127.0.0.1 --port 8000 --workers 1
Restart=always

[Install]
WantedBy=multi-user.target
UNIT
sudo systemctl daemon-reload
sudo systemctl enable -q nba-bot
sudo systemctl restart nba-bot

echo "== 6/6 HTTPS (Caddy + free sslip.io address, certificate is automatic)"
IP="$(curl -fs -H 'Metadata-Flavor: Google' \
  http://metadata.google.internal/computeMetadata/v1/instance/network-interfaces/0/access-configs/0/external-ip \
  || curl -fs https://api.ipify.org)"
DOMAIN="${IP//./-}.sslip.io"
sudo tee /etc/caddy/Caddyfile >/dev/null <<CADDY
$DOMAIN {
    reverse_proxy 127.0.0.1:8000
}
CADDY
sudo systemctl restart caddy

echo
echo "Done. Webhook URL for Meta:  https://$DOMAIN/webhook"
echo "Logs:  journalctl -u nba-bot -f"
