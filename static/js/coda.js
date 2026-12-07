/* Coda dei rapportini da inviare, salvata sul telefono (IndexedDB).
   Funziona sia nella pagina sia nel service worker (niente DOM qui dentro).

   Ogni rapportino ha un uuid generato sul telefono: se arriva due volte
   il server non crea doppioni, quindi ritentare è sempre sicuro. */
(function (globale) {
  "use strict";

  var NOME_DB = "rapportini-coda";
  var STORE = "pacchetti";
  var URL_CSRF = "/api/csrf/";
  var URL_SALVA = "/api/rapportini/";
  var invioInCorso = null;

  function apri() {
    return new Promise(function (ok, ko) {
      var req = indexedDB.open(NOME_DB, 1);
      req.onupgradeneeded = function () {
        var db = req.result;
        if (!db.objectStoreNames.contains(STORE)) db.createObjectStore(STORE, { keyPath: "uuid" });
      };
      req.onsuccess = function () { ok(req.result); };
      req.onerror = function () { ko(req.error); };
    });
  }

  function operazione(modo, fn) {
    return apri().then(function (db) {
      return new Promise(function (ok, ko) {
        var tx = db.transaction(STORE, modo);
        var risultato;
        Promise.resolve(fn(tx.objectStore(STORE))).then(function (r) { risultato = r; });
        tx.oncomplete = function () { db.close(); ok(risultato); };
        tx.onerror = function () { db.close(); ko(tx.error); };
        tx.onabort = function () { db.close(); ko(tx.error); };
      });
    });
  }

  function richiesta(req) {
    return new Promise(function (ok, ko) {
      req.onsuccess = function () { ok(req.result); };
      req.onerror = function () { ko(req.error); };
    });
  }

  function salva(p) { return operazione("readwrite", function (s) { return richiesta(s.put(p)); }); }
  function leggi(uuid) { return operazione("readonly", function (s) { return richiesta(s.get(uuid)); }); }
  function elimina(uuid) { return operazione("readwrite", function (s) { return richiesta(s.delete(uuid)); }).then(avvisa); }
  function elenco() {
    return operazione("readonly", function (s) { return richiesta(s.getAll()); }).then(function (tutti) {
      return (tutti || []).sort(function (a, b) { return (a.creato_il || "").localeCompare(b.creato_il || ""); });
    });
  }
  function conta() { return elenco().then(function (e) { return e.length; }); }

  // Avvisa la pagina (o tutte le pagine, dal service worker) che la coda è cambiata.
  function avvisa() {
    if (typeof document !== "undefined") {
      globale.dispatchEvent(new CustomEvent("coda-aggiornata"));
    } else if (globale.clients) {
      globale.clients.matchAll({ includeUncontrolled: true }).then(function (cs) {
        cs.forEach(function (c) { c.postMessage({ tipo: "coda-aggiornata" }); });
      });
    }
  }

  function sessione() {
    return fetch(URL_CSRF, { credentials: "same-origin", cache: "no-store" }).then(function (r) { return r.json(); });
  }

  function formData(p) {
    var fd = new FormData();
    fd.append("dati", JSON.stringify(p.dati));
    (p.foto || []).forEach(function (f, i) { fd.append("foto", f.blob, f.nome || ("foto-" + (i + 1) + ".jpg")); });
    if (p.firma) fd.append("firma", p.firma, "firma.png");
    return fd;
  }

  /* Invia un pacchetto. Risolve con {status, json}; rifiuta se manca la rete. */
  function spedisci(p, s) {
    return fetch(URL_SALVA, {
      method: "POST", body: formData(p), credentials: "same-origin",
      headers: { "X-CSRFToken": s.csrf || "" },
    }).then(function (r) {
      return r.json().catch(function () { return null; }).then(function (j) { return { status: r.status, json: j }; });
    });
  }

  /* Prova a inviare un pacchetto della coda e aggiorna il suo stato. */
  function inviaUno(p, s, daModulo) {
    if (p.utente_id && s.utente_id && String(p.utente_id) !== String(s.utente_id)) {
      return Promise.resolve({ esito: "altro_utente" }); // lo invierà chi l'ha compilato
    }
    return spedisci(p, s).then(function (r) {
      if (r.status >= 200 && r.status < 300) {
        return elimina(p.uuid).then(function () { return { esito: "inviato", risposta: r }; });
      }
      if (r.status === 401) {
        p.stato = "accedi"; p.errori = ["Accedi di nuovo per inviare."];
        return salva(p).then(function () { avvisa(); return { esito: "in_coda", risposta: r }; });
      }
      if (r.status >= 400 && r.status < 500 && r.status !== 408 && r.status !== 429) {
        // Dati non validi: ritentare non serve.
        if (daModulo) {
          return elimina(p.uuid).then(function () { return { esito: "errore", risposta: r }; });
        }
        p.stato = "errore"; p.errori = (r.json && r.json.errori) || ["Rapportino rifiutato dal server."];
        return salva(p).then(function () { avvisa(); return { esito: "errore", risposta: r }; });
      }
      p.tentativi = (p.tentativi || 0) + 1; p.stato = "in_coda";
      return salva(p).then(function () { return { esito: "in_coda", risposta: r }; });
    }, function () {
      p.tentativi = (p.tentativi || 0) + 1; p.stato = "in_coda";
      return salva(p).then(function () { return { esito: "in_coda" }; });
    });
  }

  /* Dal modulo: salva subito sul telefono, poi prova a inviare. */
  function salvaEInvia(pacchetto) {
    pacchetto.creato_il = pacchetto.creato_il || new Date().toISOString();
    pacchetto.stato = "in_coda";
    pacchetto.tentativi = 0;
    return salva(pacchetto).then(function () {
      avvisa();
      return sessione().then(function (s) {
        if (!s.autenticato) return { esito: "in_coda" };
        pacchetto.utente_id = pacchetto.utente_id || s.utente_id;
        return salva(pacchetto).then(function () { return inviaUno(pacchetto, s, true); });
      }, function () {
        registraSync();
        return { esito: "in_coda" };
      });
    }).then(function (ris) {
      if (ris.esito === "in_coda") registraSync();
      avvisa();
      return ris;
    });
  }

  /* Invia tutto quello che è in coda (uno alla volta). */
  function inviaTutti() {
    if (invioInCorso) return invioInCorso;
    invioInCorso = elenco().then(function (lista) {
      var daInviare = lista.filter(function (p) { return p.stato !== "errore"; });
      if (!daInviare.length) return { inviati: 0, rimasti: lista.length };
      return sessione().then(function (s) {
        if (!s.autenticato) return { inviati: 0, rimasti: lista.length };
        var inviati = 0;
        return daInviare.reduce(function (catena, p) {
          return catena.then(function () {
            return inviaUno(p, s, false).then(function (r) { if (r.esito === "inviato") inviati++; });
          });
        }, Promise.resolve()).then(function () {
          return conta().then(function (n) { return { inviati: inviati, rimasti: n }; });
        });
      }, function () { return { inviati: 0, rimasti: lista.length }; });
    }).then(function (r) {
      invioInCorso = null;
      avvisa();
      return r;
    }, function (e) {
      invioInCorso = null;
      throw e;
    });
    return invioInCorso;
  }

  function registraSync() {
    if (typeof navigator === "undefined" || !navigator.serviceWorker) return;
    navigator.serviceWorker.ready.then(function (reg) {
      if (reg.sync) return reg.sync.register("invia-rapportini");
    }).catch(function () {});
  }

  globale.Coda = {
    salvaEInvia: salvaEInvia,
    inviaTutti: inviaTutti,
    elenco: elenco,
    conta: conta,
    leggi: leggi,
    elimina: elimina,
  };
})(typeof self !== "undefined" ? self : this);
