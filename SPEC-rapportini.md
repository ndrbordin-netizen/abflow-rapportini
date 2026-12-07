# AB Flow Rapportini – Specifica di progetto

Web app per compilare rapportini di lavoro dal telefono (cantiere o appezzamento, attività, ore, mezzi, foto, firma) e gestirli in ufficio, con riepiloghi mensili ed esportazione in Excel e PDF.

Serve a due scopi:

1. **Demo pubblica** per il sito abflow.it, con dati finti, accesso di prova e azzeramento automatico ogni notte.
2. **Prodotto** da adattare e installare per i clienti di AB Flow (aziende agricole, imprese di servizi e manutenzione del verde, piccole imprese di cantiere). Per questo deve essere **multi-azienda** fin dall'inizio.

---

## 1. Stack tecnico

Lo stesso della App Servizi, per riusare competenze e codice:

- **Backend**: Python 3.12, Django 5
- **Database**: PostgreSQL (Render)
- **Pannello ufficio**: admin Django personalizzato con i colori del cliente, più alcune pagine su misura (riepiloghi, approvazione)
- **App operatori**: PWA installabile su smartphone (HTML, CSS e JS leggero, senza framework pesanti), servita da Django
- **File (foto e firme)**: storage compatibile S3 (per esempio Cloudflare R2 o Backblaze B2) tramite `django-storages`. In locale, cartella `media/`
- **Esportazioni**: `openpyxl` per Excel, `weasyprint` per PDF
- **Hosting**: Render (web service, PostgreSQL e cron job per l'azzeramento della demo)
- **Lingua**: interfaccia in italiano. Date in formato gg/mm/aaaa, fuso Europe/Rome

---

## 2. Ruoli

| Ruolo | Cosa può fare |
| --- | --- |
| **Titolare / Ufficio** (admin dell'azienda) | Gestisce anagrafiche (clienti, cantieri, attività, mezzi, operatori), vede e approva tutti i rapportini, esporta riepiloghi |
| **Caposquadra** | Compila rapportini per sé e per la sua squadra, vede quelli della squadra |
| **Operatore** | Compila e vede solo i propri rapportini |
| **Superadmin AB Flow** | Crea le aziende (tenant), gestisce piani e impostazioni. Non visibile ai clienti |

Ogni utente appartiene a **una sola azienda**. Tutti i dati sono filtrati per azienda: un'azienda non deve mai vedere i dati di un'altra.

---

## 3. Funzioni della prima versione (MVP)

### 3.1 App operatori (PWA, da telefono)

1. **Accesso** con email (o nome utente) e password. Resta connesso sul dispositivo.
2. **Home**: pulsante grande "Nuovo rapportino" ed elenco dei miei rapportini degli ultimi 30 giorni, con lo stato.
3. **Nuovo rapportino**, in un'unica schermata a scorrimento:
   - Data (preimpostata a oggi)
   - Cliente → Cantiere / Appezzamento (menu a tendina filtrati; i cantieri dipendono dal cliente)
   - Attività svolte: una o più righe, ognuna con **attività** (da elenco), **ore** (passi di 0,25), **quantità** facoltativa con unità di misura (ettari, metri quadri, metri lineari, pezzi, quintali)
   - Operatori presenti (per il caposquadra: selezione multipla della squadra, con ore per persona)
   - Mezzi e attrezzature usati, con ore di utilizzo
   - Materiali usati (facoltativo): descrizione, quantità, unità
   - Note libere
   - **Foto**: fino a 10, scattate dalla fotocamera o scelte dalla galleria, compresse sul telefono prima dell'invio (lato lungo massimo 1600 px)
   - **Posizione GPS** facoltativa, rilevata al salvataggio
   - **Firma** del cliente o del referente su un riquadro di disegno, con nome di chi firma
   - Pulsanti "Salva bozza" e "Invia"
4. **Funzionamento senza rete**: se manca la connessione, il rapportino si salva sul telefono (IndexedDB) e si invia da solo quando la rete torna. In alto c'è un indicatore "Da inviare: N".
5. **Dettaglio rapportino**: sola lettura dopo l'invio. Si può modificare solo se l'ufficio lo rimanda indietro.

### 3.2 Pannello ufficio

1. **Anagrafiche**: clienti, cantieri o appezzamenti (con indirizzo, superficie, note), attività (con unità predefinita e tariffa oraria facoltativa), mezzi (targa o sigla, tipo), operatori e squadre.
2. **Elenco rapportini** con filtri per periodo, cliente, cantiere, operatore e stato, e ricerca libera.
3. **Stati del rapportino**: Bozza → Inviato → Approvato oppure Da correggere (con nota per l'operatore). L'ufficio può approvare più rapportini in blocco.
4. **Riepilogo mensile** per cliente e per cantiere: ore per attività, ore dei mezzi, quantità e importo stimato, se ci sono tariffe.
5. **Esportazioni**:
   - Excel del riepilogo e dell'elenco filtrato
   - PDF del singolo rapportino (logo dell'azienda, dati, foto in miniatura, firma), da inviare al cliente
6. **Impostazioni azienda**: ragione sociale, logo, colori, unità di misura usate, campi obbligatori (per esempio la firma).

---

## 4. Modello dei dati

```text
Azienda (tenant)
  id, ragione_sociale, piva, logo, colore_primario, attiva, creata_il

Utente (estende AbstractUser)
  azienda → Azienda, ruolo [titolare|caposquadra|operatore], squadra → Squadra (facoltativa)

Squadra
  azienda, nome, caposquadra → Utente

Cliente
  azienda, nome, piva_cf, indirizzo, email, telefono, note, attivo

Cantiere  (cantiere o appezzamento)
  azienda, cliente → Cliente, nome, indirizzo, comune, superficie, unita_superficie [ha|mq], lat, lng, note, attivo

Attivita
  azienda, nome, unita_predefinita [ore|ha|mq|ml|pz|q], tariffa_oraria (facoltativa), attiva

Mezzo
  azienda, sigla, descrizione, tipo, targa, attivo

Rapportino
  azienda, numero (progressivo per azienda e anno, es. 2027/0001), data,
  cliente, cantiere, compilato_da → Utente,
  stato [bozza|inviato|approvato|da_correggere], nota_ufficio,
  note, lat, lng, firma_immagine, firma_nome, firmato_il,
  creato_il, inviato_il, approvato_il, approvato_da, uuid_client (per l'invio offline senza duplicati)

RigaAttivita
  rapportino, attivita, ore, quantita, unita

RigaOperatore
  rapportino, operatore → Utente, ore

RigaMezzo
  rapportino, mezzo, ore

RigaMateriale
  rapportino, descrizione, quantita, unita

Foto
  rapportino, file, didascalia, scattata_il
```

**Regole**

- Ogni query filtra per `azienda` dell'utente: middleware o manager di default più test automatici che lo verificano.
- Il numero progressivo si assegna all'invio, non alla bozza.
- `uuid_client` è generato sul telefono: se lo stesso rapportino arriva due volte, il server non crea un doppione.
- Le ore devono essere maggiori di 0 e al massimo 24 per riga; il totale delle ore di una persona in un giorno al massimo 24, con avviso ma senza blocco.

---

## 5. Modalità demo

- Variabile d'ambiente `DEMO_MODE=true`.
- Comando `python manage.py seed_demo` che crea l'azienda **"Cascina Esempio – Servizi Agricoli"** con:
  - 6 clienti, 15 cantieri e appezzamenti (nomi inventati, comuni del Vercellese e del Torinese)
  - 10 attività (trinciatura, aratura, semina, raccolta, taglio erba, potatura, trattamenti, trasporto, manutenzione verde, sgombero neve)
  - 6 mezzi, 1 titolare, 1 caposquadra, 3 operatori
  - circa 60 rapportini negli ultimi 2 mesi, in stati diversi, con foto di esempio
- Utenti di prova mostrati nella pagina di accesso:
  - **ufficio@demo.abflow.it** / **demo** (titolare)
  - **operatore@demo.abflow.it** / **demo** (operatore)
- **Cron job su Render ogni notte alle 03:00**: `python manage.py reset_demo` cancella i dati dell'azienda demo e rilancia `seed_demo`.
- In demo: niente invio di email, foto caricate al massimo 3 per rapportino, banner fisso "Versione dimostrativa – i dati vengono azzerati ogni notte".

---

## 6. Grafica

- Colori AB Flow per la demo: blu notte `#1B2A41`, arancio `#C2571A`, sfondo `#F4F6F8`. In produzione si usano logo e colori del cliente (da Impostazioni azienda).
- Caratteri: Space Grotesk per i titoli, Inter per i testi.
- App operatori pensata per l'uso **all'aperto e con i guanti**: pulsanti alti almeno 48 px, testo almeno 16 px, contrasto alto, pochi tocchi per completare un rapportino.
- Il pulsante "Invia" resta sempre visibile in fondo allo schermo.

---

## 7. Sicurezza e privacy

- Password con hash standard di Django, blocco dopo 10 tentativi falliti, HTTPS obbligatorio.
- Foto e firme accessibili solo agli utenti dell'azienda (URL firmati e a scadenza dello storage).
- Esportazione e cancellazione dei dati di un'azienda su richiesta (GDPR).
- Log delle modifiche ai rapportini approvati (chi, quando, cosa).

---

## 8. Fasi di sviluppo

1. **Base**: progetto Django, modelli, multi-azienda, accesso, admin con anagrafiche, test sull'isolamento dei dati tra aziende.
2. **App operatori**: PWA con compilazione, foto, firma e invio online.
3. **Offline**: salvataggio locale e invio automatico al ritorno della rete.
4. **Ufficio**: elenco con filtri, approvazione, riepilogo mensile, Excel e PDF.
5. **Demo**: `seed_demo`, `reset_demo`, cron su Render, banner, utenti di prova.
6. **Pubblicazione**: deploy su Render, dominio `rapportini.abflow.it` (o `demo.abflow.it/rapportini`), pulsante "Prova la demo" sul sito.

Ogni fase si chiude con l'app funzionante e i test che passano.

---

## 9. Fuori dalla prima versione

- Fatturazione e collegamento a software di contabilità
- Pianificazione dei lavori (calendario delle squadre)
- Quaderno di campagna e registro dei trattamenti fitosanitari con i campi di legge
- App nativa sugli store (la PWA basta)
- Integrazione con le previsioni meteo

---

## 10. Prompt iniziale per Claude Code

Copia questo testo in Claude Code, nella cartella del nuovo progetto, insieme a questo file:

> Leggi `SPEC-rapportini.md`: è la specifica completa del progetto. Costruisci l'app seguendo le fasi del capitolo 8, una alla volta. Usa lo stack del capitolo 1 (Django 5, PostgreSQL, PWA, deploy su Render). Prima di scrivere codice, mostrami la struttura delle cartelle e dei modelli e aspetta la mia conferma. Alla fine di ogni fase fermati, fammi un riepilogo di cosa funziona e di come provarlo in locale, e aspetta il mio ok prima di passare alla fase successiva. Interfaccia e messaggi in italiano. Scrivi test automatici per l'isolamento dei dati tra aziende.
