# AB Flow Rapportini

Web app per compilare rapportini di lavoro dal telefono e gestirli in ufficio.
Specifica completa: [SPEC-rapportini.md](SPEC-rapportini.md).

Stack: Python 3.12+, Django 5.2, PostgreSQL, PWA servita da Django, deploy con Docker (Coolify, Render o server proprio).

## Avvio in locale

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env            # poi metti una SECRET_KEY qualsiasi
docker compose up -d db         # PostgreSQL; senza DATABASE_URL nel .env si usa SQLite
python manage.py migrate
python manage.py createsuperuser                 # superadmin AB Flow (lascialo senza azienda)
python manage.py crea_azienda "Azienda Prova" --email titolare@prova.it --password unapasswordlunga
python manage.py runserver
```

Indirizzi:

| Indirizzo | Chi lo usa |
| --- | --- |
| http://localhost:8000/accedi/ | Tutti: dopo l'accesso ognuno va nella sua area |
| http://localhost:8000/ufficio/ | Titolare / ufficio: anagrafiche, utenti, rapportini, impostazioni |
| http://localhost:8000/app/ | Operatori e capisquadra (PWA) |
| http://localhost:8000/superadmin/ | Superadmin AB Flow: aziende, utenti, blocchi di accesso |

## Test

```bash
DJANGO_SETTINGS_MODULE=config.settings.test python manage.py test apps
```

I test di isolamento tra aziende sono in `apps/aziende/tests/` e `apps/ufficio/tests/`.

## Come funziona il multi-azienda

- `apps/aziende/middleware.py` imposta l'azienda dell'utente per tutta la richiesta.
- `apps/aziende/managers.py`: il manager di default (`objects`) di ogni modello filtra per
  quell'azienda. Senza azienda restituisce un elenco vuoto. `tutti` è il manager senza filtro,
  solo per codice di sistema.
- `ModelloAzienda.save()` assegna l'azienda corrente ai nuovi record e rifiuta collegamenti a
  record di altre aziende (per esempio un cantiere con un cliente di un'altra azienda).
- Gli utenti fanno eccezione (servono all'accesso): per elenchi e menu usare
  `Utente.objects.nella_azienda()`.
- Foto, firme e logo non sono mai pubblici: passano da viste che controllano l'azienda
  (in produzione rimandano a URL firmati dello storage, validi 5 minuti).

## Demo

```bash
python manage.py seed_demo                 # crea «Cascina Esempio – Servizi Agricoli»
DEMO_MODE=true python manage.py runserver  # banner, utenti di prova in pagina di accesso, max 3 foto
DEMO_MODE=true python manage.py reset_demo # azzera e ricrea (lo fa il cron ogni notte)
```

Utenti di prova (password `demo`): `ufficio@demo.abflow.it` (titolare), `operatore@demo.abflow.it`
(operatore), `caposquadra@demo.abflow.it`, `luca@demo.abflow.it`, `giulia@demo.abflow.it`.
In modalità demo le loro password non si possono cambiare e gli account non si possono cancellare.
`reset_demo` rifiuta di partire se `DEMO_MODE` non è `true` (salvo `--forza`).

## Pubblicazione della demo su Coolify

Coolify costruisce l'immagine dal `Dockerfile` nella radice della repository. Al primo avvio il
container applica le migrazioni, crea la demo (solo con `DEMO_MODE=true` e database vuoto) e avvia
gunicorn sulla porta 8000.

1. **Database.** In Coolify: *+ New → Database → PostgreSQL* (versione 16), nello stesso progetto e
   server dell'app. Avvialo e copia la **Postgres URL (internal)**: sarà il valore di `DATABASE_URL`.
2. **Applicazione.** *+ New → Application → GitHub* (o *Public Repository*), repository
   `ndrbordin-netizen/abflow-rapportini`, branch `main`, **Build Pack: Dockerfile**.
3. **Generale.**
   - *Domains*: `https://rapportini.abflow.it`
   - *Ports Exposes*: `8000`
4. **Variabili d'ambiente.** Scheda *Environment Variables*: quelle elencate in `.env.example`
   (vedi sotto per i valori della demo).
5. **Volume per foto e firme.** Scheda *Persistent Storage → + Add → Volume Mount*:
   - *Name*: `rapportini-media`
   - *Destination Path*: `/app/media`

   Usa un *Volume Mount*, non un *Bind Mount*: così la cartella resta scrivibile dall'utente non root del container.
6. **Controllo di salute.** Scheda *Healthcheck*: attivo, *Path* `/health/`, *Port* `8000`, *Scheme* `http`.
   (L'immagine ha anche un `HEALTHCHECK` proprio con lo stesso indirizzo.)
7. **Azzeramento notturno.** Scheda *Scheduled Tasks → + Add*:
   - *Name*: `reset-demo`
   - *Command*: `python manage.py reset_demo`
   - *Frequency*: `0 3 * * *`

   L'ora segue il fuso del server impostato in Coolify (*Servers → il tuo server → General → Timezone*).
   Mettilo su `Europe/Rome` perché l'azzeramento sia alle 03:00 italiane; con UTC usa `0 2 * * *`.
8. **DNS.** Record `A rapportini` → IP del server Coolify. Il certificato HTTPS lo ottiene Coolify.
9. **Deploy.** Premi *Deploy*. Quando è finito, `https://rapportini.abflow.it/health/` risponde `ok`.

Ogni push su `main` può fare il deploy in automatico (opzione *Auto Deploy* dell'app su Coolify).

## Pubblicazione della demo su un server Aruba

Per un VPS Linux (Aruba Cloud o simili) c'è tutto in `deploy/aruba/`: Docker Compose con Caddy
(HTTPS automatico), PostgreSQL, l'app e un contenitore che azzera la demo ogni notte alle 03:00 ora
italiana. Foto e firme restano su un volume del server, senza S3. Istruzioni passo passo in
[deploy/aruba/LEGGIMI.md](deploy/aruba/LEGGIMI.md); in breve, sul server:

```bash
sudo ./deploy/aruba/installa.sh rapportini.abflow.it
```

## Pubblicazione su Render

Il file `render.yaml` descrive tutto: web service (Docker), PostgreSQL e il cron job notturno
che azzera la demo.

1. **Storage per foto e firme.** Su Render il disco del web service si azzera a ogni deploy e il cron
   gira su un'altra macchina: serve uno storage S3 compatibile. Con Cloudflare R2:
   crea un bucket privato (es. `rapportini`) e una chiave API con permesso di lettura e scrittura
   solo su quel bucket. Annota endpoint (`https://<account>.r2.cloudflarestorage.com`), chiave e segreto.
2. **Blueprint.** Su Render: *New → Blueprint*, scegli questa repository e il branch da pubblicare.
   Render crea il database, il web service `rapportini` e il cron `rapportini-reset-demo`.
3. **Variabili.** Nel gruppo `rapportini-comune` compila `S3_BUCKET`, `S3_ENDPOINT_URL`,
   `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY`. `SECRET_KEY` è generata da Render.
   Per un'installazione cliente (non demo) metti `DEMO_MODE=false` ed elimina il cron.
4. **Primo avvio.** `avvio.sh` applica le migrazioni e, con `DEMO_MODE=true`, crea la demo se manca.
   Per il superadmin AB Flow apri la *Shell* del web service:
   `python manage.py createsuperuser`.
5. **Dominio.** Nel web service: *Settings → Custom Domains → rapportini.abflow.it*. Nel DNS di
   abflow.it aggiungi il record `CNAME rapportini → <nome-servizio>.onrender.com` indicato da Render.
   Il certificato HTTPS arriva da solo. Se usi un altro dominio aggiorna `ALLOWED_HOSTS` e
   `CSRF_TRUSTED_ORIGINS`.
6. **Controllo.** `https://rapportini.abflow.it/salute/` deve rispondere `ok`; poi prova gli utenti demo.

Note:

- Il cron è alle 02:00 UTC, cioè alle 03:00 italiane d'inverno e alle 04:00 d'estate (Render usa UTC).
- HTTPS è obbligatorio (`config/settings/prod.py`: redirect, HSTS, cookie sicuri).
- Gli URL delle foto nello storage sono firmati e scadono dopo 5 minuti; il bucket resta privato.

## Nuova azienda cliente

```bash
python manage.py crea_azienda "Ragione sociale" --email titolare@cliente.it --password ...
```

Il titolare entra in `/ufficio/`, carica logo e colori in *Impostazioni azienda*, poi crea
anagrafiche, squadre e operatori. Esportazione e cancellazione dei dati di un'azienda (GDPR):
`/superadmin/` → Aziende → azione «Esporta tutti i dati» oppure «Elimina».
