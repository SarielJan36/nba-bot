#!/bin/bash
# Health checks for the bot; prints results only, never the secrets.
cd ~/nba-bot && set -a && . ./.env && set +a
G=https://graph.facebook.com/v23.0
echo "service: $(systemctl is-active nba-bot)"
echo -n "whatsapp token: "; curl -s --max-time 15 -H "Authorization: Bearer $WA_TOKEN" "$G/$WA_PHONE_NUMBER_ID?fields=display_phone_number"; echo
PROOF=$(printf %s "$WA_TOKEN" | openssl dgst -sha256 -hmac "$WA_APP_SECRET" | sed 's/.*= //')
echo -n "app secret: "; curl -s --max-time 15 -H "Authorization: Bearer $WA_TOKEN" "$G/$WA_PHONE_NUMBER_ID?fields=id&appsecret_proof=$PROOF" | grep -q '"id"' && echo OK || echo WRONG
echo -n "webhook handshake: "; curl -s --max-time 10 "https://35-254-155-225.sslip.io/webhook?hub.mode=subscribe&hub.verify_token=$WA_VERIFY_TOKEN&hub.challenge=12345"; echo
