# Demo sul server Aruba

Tutto gira con Docker su un unico server. Ci sono quattro servizi:

| Servizio | Cosa fa |
|----------|---------|
| `caddy` | Riceve le visite su 80/443, ottiene e rinnova da solo il certificato HTTPS (Let's Encrypt) |
| `web` | L'app Django (gunicorn). Al primo avvio applica le migrazioni e crea la demo |
| `cron` | Azzera e ricrea la demo ogni notte alle 03:00 ora italiana, anche con l'ora legale |
| `db` | PostgreSQL 16 |

Foto e firme stanno in un volume Docker sul server, quindi non serve uno storage S3. Non sono mai
pubbliche: passano sempre dalle viste che controllano l'azienda.

## Cosa serve

- Un **VPS o Cloud Server Aruba con Linux**: Ubuntu 22.04/24.04 o Debian 12. Bastano 1 vCPU e 1 GB di RAM;
  lo stack ne usa circa 250 MB. Un hosting condiviso non va bene, perché non fa girare Python né Docker.
- L'accesso SSH come root (o un utente con `sudo`).
- Un nome di dominio per la demo, per esempio `rapportini.abflow.it`.

## 1. Puntare il dominio al server

Nel pannello DNS del dominio (se `abflow.it` è su Aruba: *Pannello di controllo → Gestione DNS*)
aggiungi un record:

| Tipo | Nome | Valore |
|------|------|--------|
| A | `rapportini` | l'IP pubblico del server |

Il DNS può impiegare da pochi minuti a qualche ora per aggiornarsi.

## 2. Scaricare il progetto sul server

```bash
ssh root@IP-DEL-SERVER
```
```bash
apt-get update && apt-get install -y git
```
```bash
git clone -b demo-aruba https://github.com/ndrbordin-netizen/abflow-rapportini.git /opt/abflow-rapportini
```

Se la repository è privata, GitHub chiede utente e password: come password usa un *personal access
token* con permesso di sola lettura su questa repository (GitHub → Settings → Developer settings →
Fine-grained tokens).

## 3. Installare e avviare

```bash
cd /opt/abflow-rapportini && sudo ./deploy/aruba/installa.sh rapportini.abflow.it
```

Lo script:

1. installa Docker;
2. aggiunge 2 GB di swap se la RAM è poca;
3. apre nel firewall solo SSH, 80 e 443;
4. crea `deploy/aruba/.env` con chiavi segrete generate a caso;
5. controlla che il dominio punti davvero al server;
6. costruisce e avvia tutto.

La prima volta servono alcuni minuti. Alla fine stampa l'indirizzo della demo:
`https://rapportini.abflow.it/accedi/`, con gli utenti `ufficio@demo.abflow.it` e
`operatore@demo.abflow.it` (password `demo`).

Se nel pannello Aruba è attivo anche un firewall del Cloud Server, apri lì le porte 80 e 443 (TCP)
oltre alla 22.

## Aggiornare dopo una modifica al codice

```bash
cd /opt/abflow-rapportini && sudo ./deploy/aruba/aggiorna.sh
```

Lo script scarica l'ultima versione del branch, ricostruisce e riavvia; i dati restano. Se il nuovo
codice cambia la struttura dei dati, conviene anche azzerare la demo (vedi sotto).

## Comandi utili

Tutti si lanciano dalla cartella `/opt/abflow-rapportini/deploy/aruba`.

Stato dei servizi:
```bash
docker compose ps
```

Log dell'app (Ctrl+C per uscire):
```bash
docker compose logs -f web
```

Azzerare subito la demo, senza aspettare la notte:
```bash
docker compose exec web python manage.py reset_demo
```

Riavviare tutto:
```bash
docker compose restart
```

Spegnere tutto (i dati restano nei volumi):
```bash
docker compose down
```

## Problemi frequenti

- **Il sito non si apre in HTTPS.** Quasi sempre il DNS non punta ancora al server, oppure le porte 80/443
  sono chiuse nel firewall del pannello Aruba. Guarda `docker compose logs caddy`: Caddy riprova da solo.
- **Errore 400 "Bad Request".** Il dominio con cui apri il sito è diverso da `DOMINIO` in `.env`. Correggi
  il file e lancia `docker compose up -d`.
- **La costruzione si ferma per memoria.** Lancia `free -h`: se non c'è swap, rilancia `installa.sh`.
