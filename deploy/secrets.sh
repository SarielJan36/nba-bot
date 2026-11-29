#!/bin/bash
# Asks for the bot's secrets, writes them into ~/nba-bot/.env, restarts the bot.
# Each answer is checked; Enter on an empty line keeps the current value.
ENV=~/nba-bot/.env
set_key() {  # set_key NAME VALUE
  local tmp; tmp=$(mktemp)
  awk -v k="$1" -v v="$2" 'BEGIN{FS=OFS="="} $1==k{print k"="v; done=1; next} {print} END{if(!done) print k"="v}' "$ENV" > "$tmp" && cat "$tmp" > "$ENV" && rm -f "$tmp"
}
status() {  # show whether a key looks filled in, without printing it
  local v; v=$(grep -E "^$1=" "$ENV" | cut -d= -f2-)
  if [[ "$v" =~ $2 ]]; then echo "OK"; else echo "missing"; fi
}
ask() {  # ask NAME "question" REGEX
  local v line
  while true; do
    read -r -p "$2 [now: $(status "$1" "$3")]: " v
    # A long token may be pasted as 2 lines: keep reading lines until an empty one.
    v="${v//[[:space:]]/}"
    # A long token may arrive as 2 lines: keep reading until it is complete (or an empty line).
    while [ -n "$v" ] && ! [[ "$v" =~ $3 ]] && read -r line && [ -n "${line//[[:space:]]/}" ]; do
      v="$v${line//[[:space:]]/}"
    done
    if [ -z "$v" ]; then echo "   kept as is"; return; fi
    if [[ "$v" =~ $3 ]]; then set_key "$1" "$v"; echo "   saved"; return; fi
    echo "   that doesn't look right, try again (or just Enter to skip)"
  done
}
echo "Paste with RIGHT-CLICK, then press Enter. Empty = keep."
ask CLAUDE_CODE_OAUTH_TOKEN "1) Claude token (sk-ant-oat...)" '^sk-ant-oat[A-Za-z0-9_-]{90,}$'
ask YOUTUBE_API_KEY "2) YouTube key (AIza...)" '^AIza[A-Za-z0-9_-]{30,}$'
ask ALLOWED_NUMBERS "3) Your phone, e.g. 972541234567" '^972[0-9]{8,9}$'
ask WA_TOKEN "4) WhatsApp permanent token (EAA...)" '^EAA[A-Za-z0-9]{100,}$'
ask WA_APP_SECRET "5) Meta App secret (32 letters/digits)" '^[0-9a-f]{32}$'
chmod 600 "$ENV"
sudo systemctl restart nba-bot && echo "Bot restarted. Done!"
