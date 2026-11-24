#!/usr/bin/env bash
# Sets the bot up on a fresh Ubuntu server (Oracle Cloud Always Free, any VPS, a home PC):
#   Python 3.13 (with uv), the bot's virtual environment and requirements, and a systemd service that starts the bot
#   at boot and restarts it if it stops. Run it from the bot's folder (the one with `pokebot` and `.env`):
#     bash tools/setup_server.sh
# Safe to run again (after an update, to repair the service). Needs sudo. Nothing secret is printed or stored here:
# the bot reads its tokens from .env, which you create yourself.
set -euo pipefail

BOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SERVICE=quintetmon
RUN_USER="$(id -un)"

cd "$BOT_DIR"
[ -d pokebot ] || { echo "Run this from the bot's folder (pokebot/ not found in $BOT_DIR)."; exit 1; }
[ -f .env ] || echo "Note: there is no .env yet. Create it (copy yours from the old host) before starting the bot."

echo "==> System packages"
sudo apt-get update -qq
sudo apt-get install -y -qq git curl unzip ca-certificates sqlite3 > /dev/null

echo "==> uv and Python 3.13"
if ! command -v uv > /dev/null 2>&1 && [ ! -x "$HOME/.local/bin/uv" ]; then
    curl -LsSf https://astral.sh/uv/install.sh | sh
fi
UV="$(command -v uv || echo "$HOME/.local/bin/uv")"
"$UV" python install 3.13

echo "==> Virtual environment and requirements"
[ -d .venv ] || "$UV" venv --python 3.13 .venv
"$UV" pip install --python .venv/bin/python -q -r requirements.txt

echo "==> Service ($SERVICE)"
sudo tee /etc/systemd/system/$SERVICE.service > /dev/null <<EOF
[Unit]
Description=Quintetmon Discord bot
After=network-online.target
Wants=network-online.target

[Service]
User=$RUN_USER
WorkingDirectory=$BOT_DIR
ExecStart=$BOT_DIR/.venv/bin/python -m pokebot
Restart=always
RestartSec=5
Environment=PYTHONUNBUFFERED=1

[Install]
WantedBy=multi-user.target
EOF
sudo systemctl daemon-reload
sudo systemctl enable $SERVICE > /dev/null

echo
echo "Done. Useful commands:"
echo "  sudo systemctl restart $SERVICE      # (re)start the bot"
echo "  sudo systemctl status $SERVICE       # is it running?"
echo "  journalctl -u $SERVICE -f            # its log, live (Ctrl+C to stop watching)"
