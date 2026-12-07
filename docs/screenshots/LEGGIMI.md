# Schermate per il sito abflow.it

| File | Dispositivo | Cosa mostra |
|------|-------------|-------------|
| `mobile-elenco.png` | telefono 390×844, scala 2 | Elenco dei rapportini dell'operatore, con quello di oggi appena inviato |
| `mobile-nuovo.png` | telefono, pagina intera | Nuovo rapportino compilato: cliente, attività, mezzo, materiali, note, foto e firma |
| `mobile-foto-firma.png` | telefono 390×844, scala 2 | Il modulo all'altezza di foto e firma, con i pulsanti «Salva bozza» e «Invia» |
| `desktop-dashboard.png` | computer 1440×900 | Pannello ufficio: elenco dei rapportini con filtri, ricerca e azioni |
| `desktop-dettaglio.png` | computer 1440×900 | Revisione di un rapportino: approva, rimanda, PDF |
| `desktop-dettaglio-completo.png` | computer, pagina intera | La stessa revisione con attività, mezzi, materiali, foto e firma |

I dati sono quelli della demo (`seed_demo`); il banner della demo è nascosto.

## Rigenerarle

Avvia l'app con la demo appena azzerata:

```bash
DEMO_MODE=true python manage.py reset_demo
```
```bash
DEMO_MODE=true python manage.py runserver
```

In un altro terminale genera le foto del vigneto e scatta le schermate (serve Playwright):

```bash
mkdir -p /tmp/foto /tmp/schermate && python e2e/foto_vigneto.py /tmp/foto
```
```bash
node e2e/schermate.js /tmp/schermate /tmp/foto
```

Poi comprimi i PNG (256 colori) prima di copiarli qui: ognuno deve restare sotto i 400 KB.
