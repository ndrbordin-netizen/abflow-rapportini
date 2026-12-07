#!/usr/bin/env bash
# Prima installazione della demo su un VPS Aruba (Ubuntu 22.04/24.04 o Debian 12).
# Uso, dalla cartella del progetto già scaricata sul server:
#   sudo ./deploy/aruba/installa.sh rapportini.abflow.it
set -euo pipefail

DOMINIO="${1:-}"
CARTELLA="$(cd "$(dirname "$0")" && pwd)"

if [ "$(id -u)" -ne 0 ]; then
  echo "Esegui lo script come root (con sudo)." >&2; exit 1
fi
if [ -z "$DOMINIO" ]; then
  echo "Indica il dominio, per esempio: sudo $0 rapportini.abflow.it" >&2; exit 1
fi

echo "==> Pacchetti di base"
export DEBIAN_FRONTEND=noninteractive
apt-get update -q
apt-get install -y -q ca-certificates curl git openssl ufw dnsutils

if ! command -v docker >/dev/null 2>&1; then
  echo "==> Installo Docker"
  curl -fsSL https://get.docker.com | sh
fi
systemctl enable --now docker

# Con 1-2 GB di RAM la costruzione dell'immagine può esaurire la memoria: aggiungo 2 GB di swap.
if [ -z "$(swapon --show)" ] && [ "$(awk '/MemTotal/ {print int($2/1024)}' /proc/meminfo)" -lt 3000 ]; then
  echo "==> Aggiungo 2 GB di swap"
  fallocate -l 2G /swapfile && chmod 600 /swapfile && mkswap /swapfile >/dev/null && swapon /swapfile
  grep -q '^/swapfile' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

echo "==> Firewall: aperte solo le porte SSH, 80 e 443"
ufw allow OpenSSH >/dev/null
ufw allow 80/tcp >/dev/null
ufw allow 443/tcp >/dev/null
ufw allow 443/udp >/dev/null
ufw --force enable >/dev/null

if [ ! -f "$CARTELLA/.env" ]; then
  echo "==> Creo il file .env con chiavi segrete nuove"
  sed -e "s|^DOMINIO=.*|DOMINIO=$DOMINIO|" \
      -e "s|^SECRET_KEY=.*|SECRET_KEY=$(openssl rand -base64 48 | tr -d '\n/+=')|" \
      -e "s|^POSTGRES_PASSWORD=.*|POSTGRES_PASSWORD=$(openssl rand -hex 24)|" \
      "$CARTELLA/env.esempio" > "$CARTELLA/.env"
  chmod 600 "$CARTELLA/.env"
else
  echo "==> Il file .env esiste già: lo lascio com'è"
fi

IP_SERVER="$(curl -fsS4 https://ifconfig.me || true)"
IP_DNS="$(dig +short A "$DOMINIO" | tail -n1)"
if [ -n "$IP_SERVER" ] && [ "$IP_SERVER" != "$IP_DNS" ]; then
  echo
  echo "ATTENZIONE: $DOMINIO punta a '${IP_DNS:-nessun indirizzo}', ma questo server è $IP_SERVER."
  echo "Finché il record A nel DNS non è corretto il certificato HTTPS non può essere rilasciato."
  echo "Caddy riproverà da solo appena il DNS sarà aggiornato."
  echo
fi

echo "==> Costruisco e avvio (la prima volta servono alcuni minuti)"
cd "$CARTELLA"
docker compose up -d --build

echo "==> Attendo che l'app sia pronta"
for _ in $(seq 1 60); do
  if docker compose exec -T web python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/salute/', timeout=5)" 2>/dev/null; then
    echo
    echo "Fatto. La demo è su https://$DOMINIO/accedi/"
    echo "Utenti di prova: ufficio@demo.abflow.it e operatore@demo.abflow.it, password: demo"
    exit 0
  fi
  sleep 5
done
echo "L'app non risponde ancora. Controlla con: cd $CARTELLA && docker compose logs web" >&2
exit 1
