# Pulsante «Prova la demo» per abflow.it

Da aggiungere in `index.html` della repository `abflow-sito`, nella scheda **04 · Agricoltura**
(sezione «Aziende agricole»), subito dopo la chiusura dell'elenco puntato (`</ul>`) che termina con
«Organizzazione di squadre, mezzi e stagioni».

Pubblicalo solo quando `https://rapportini.abflow.it/salute/` risponde `ok`, altrimenti il link porta a una pagina vuota.

```html
<a href="https://rapportini.abflow.it/accedi/" style="align-self: flex-start; display: inline-flex; align-items: center; gap: 8px; min-height: 48px; padding: 0 22px; border-radius: 10px; background: #C2571A; color: #FFFFFF; font-weight: 600; font-size: 16px; text-decoration: none">Prova la demo dei rapportini <span aria-hidden="true">→</span></a>
<p style="margin: 0; font-size: 14px; color: #4A5A6E">Accesso di prova senza registrazione: dati finti, azzerati ogni notte.</p>
```

Lo stile riprende quello del sito: arancio `#C2571A`, angoli da 10 px, altezza minima 48 px.
