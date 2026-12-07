# Prove end-to-end nel browser

Script Playwright che usano l'azienda demo. Servono Node.js e Playwright con Chromium.

```bash
python manage.py seed_demo          # se la demo non c'è ancora
python manage.py runserver
node e2e/offline.js                 # oppure: BASE_URL=https://... node e2e/offline.js
```

`offline.js` fa accedere l'operatore demo e controlla che:

1. il modulo si apra senza rete, dalla copia salvata dal service worker;
2. il rapportino resti sul telefono con l'indicatore «Da inviare: 1»;
3. al ritorno della rete parta da solo e compaia nell'elenco.
