#!/bin/bash
# Connects the bot to Telegram: asks for the @BotFather token, saves it in .env,
# restarts the bot. The bot fetches messages itself (polling), so no webhook is needed.
# Then send /start to the bot; its chat id shows in journalctl ('ignoring Telegram chat ...') -> add to ALLOWED_TG_IDS.
ENV=~/nba-bot/.env
set_key() {
  local tmp; tmp=$(mktemp)
  awk -v k="$1" -v v="$2" 'BEGIN{FS=OFS="="} $1==k{print k"="v; done=1; next} {print} END{if(!done) print k"="v}' "$ENV" > "$tmp" && cat "$tmp" > "$ENV" && rm -f "$tmp"
}
while true; do
  read -r -p "Paste the token from BotFather (RIGHT-CLICK, then Enter): " v
  v="${v//[[:space:]]/}"
  [[ "$v" =~ ^[0-9]{6,12}:[A-Za-z0-9_-]{30,}$ ]] && break
  echo "   that doesn't look right, try again"
done
set_key TG_TOKEN "$v"
chmod 600 "$ENV"
sudo systemctl restart nba-bot && echo "Done! Now send /start to your bot in Telegram."
