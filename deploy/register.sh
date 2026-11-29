#!/usr/bin/env bash
# Registers the WhatsApp number with the Cloud API using a 6-digit PIN you choose.
# The PIN becomes the number's two-step verification PIN. It is saved as WA_PIN in .env and never printed.
set -u
ENV="$HOME/nba-bot/.env"
set -a; . "$ENV"; set +a

while true; do
  read -r -s -p "Choose a 6-digit PIN (digits only, hidden while typing): " PIN; echo
  PIN="$(printf '%s' "$PIN" | tr -d '[:space:]')"
  [[ "$PIN" =~ ^[0-9]{6}$ ]] || { echo "Must be exactly 6 digits. Try again."; continue; }
  read -r -s -p "Type it again: " PIN2; echo
  PIN2="$(printf '%s' "$PIN2" | tr -d '[:space:]')"
  [[ "$PIN" == "$PIN2" ]] && break
  echo "The two PINs differ. Try again."
done

if grep -q '^WA_PIN=' "$ENV"; then
  awk -v v="$PIN" 'BEGIN{FS=OFS="="} /^WA_PIN=/{print "WA_PIN=" v; next} {print}' "$ENV" > "$ENV.tmp" && mv "$ENV.tmp" "$ENV"
else
  echo "WA_PIN=$PIN" >> "$ENV"
fi
chmod 600 "$ENV"
echo "PIN saved in .env (WA_PIN)."

echo "Registering the number with Meta..."
curl -s -X POST "https://graph.facebook.com/v23.0/${WA_PHONE_NUMBER_ID}/register" \
  -H "Authorization: Bearer ${WA_TOKEN}" -H "Content-Type: application/json" \
  -d "{\"messaging_product\":\"whatsapp\",\"pin\":\"${PIN}\"}"
echo
echo "If you see {\"success\":true} above, it worked. Tell Claude."
