# AB Flow Rapportini

Web app per compilare rapportini di lavoro dal telefono e gestirli in ufficio.
Specifica completa: [SPEC-rapportini.md](SPEC-rapportini.md).

Stack: Python 3.12+, Django 5.2, PostgreSQL, PWA servita da Django, deploy su Render.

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
