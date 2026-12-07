/* Modulo "Nuovo rapportino" / "Modifica rapportino" dell'app operatori. */
(function () {
  "use strict";

  var conf = JSON.parse(document.getElementById("conf-rapportino").textContent);
  var es = conf.esistente;
  var $ = function (sel, el) { return (el || document).querySelector(sel); };
  var $$ = function (sel, el) { return Array.prototype.slice.call((el || document).querySelectorAll(sel)); };

  function nuovoUuid() {
    if (window.crypto && crypto.randomUUID) return crypto.randomUUID();
    return "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, function (c) {
      var r = (crypto.getRandomValues(new Uint8Array(1))[0] & 15);
      return (c === "x" ? r : (r & 3) | 8).toString(16);
    });
  }

  var stato = {
    uuid: es ? es.uuid_client : nuovoUuid(),
    fotoEsistenti: es ? es.foto.slice() : [],   // [{id, url}]
    fotoNuove: [],                              // [{blob, url, scattata_il}]
    firmaEsistente: es ? es.firma_url : null,
    firmaRimossa: false,
    inCorso: false,
  };

  // ------------------------------------------------------------ utilità
  function opzioni(select, elementi, segnaposto, selezionato) {
    select.innerHTML = "";
    if (segnaposto !== null) {
      var o = document.createElement("option");
      o.value = ""; o.textContent = segnaposto;
      select.appendChild(o);
    }
    elementi.forEach(function (e) {
      var o = document.createElement("option");
      o.value = e.id; o.textContent = e.nome;
      if (String(e.id) === String(selezionato)) o.selected = true;
      select.appendChild(o);
    });
  }

  function numero(v) {
    if (v === "" || v === null || v === undefined) return null;
    var n = parseFloat(String(v).replace(",", "."));
    return isNaN(n) ? null : n;
  }

  function mostraEsito(tipo, righe) {
    var box = $("#esito");
    box.className = "messaggio messaggio-" + tipo;
    box.innerHTML = "";
    if (!Array.isArray(righe)) righe = [righe];
    if (righe.length === 1) {
      box.textContent = righe[0];
    } else {
      var ul = document.createElement("ul");
      ul.style.margin = "0"; ul.style.paddingLeft = "20px";
      righe.forEach(function (r) { var li = document.createElement("li"); li.textContent = r; ul.appendChild(li); });
      box.appendChild(ul);
    }
    box.hidden = false;
    box.scrollIntoView({ behavior: "smooth", block: "center" });
  }

  // ------------------------------------------------------------ cliente e cantiere
  var selCliente = $("#campo-cliente");
  var selCantiere = $("#campo-cantiere");

  function aggiornaCantieri(selezionato) {
    var cliente = selCliente.value;
    var elenco = conf.cantieri.filter(function (c) { return String(c.cliente) === cliente; });
    opzioni(selCantiere, elenco, cliente ? "Scegli il cantiere…" : "Prima scegli il cliente", selezionato);
    selCantiere.disabled = !cliente;
    if (elenco.length === 1 && !selezionato) selCantiere.value = elenco[0].id;
  }

  opzioni(selCliente, conf.clienti, "Scegli il cliente…", es && es.cliente);
  selCliente.addEventListener("change", function () { aggiornaCantieri(null); });
  aggiornaCantieri(es && es.cantiere);
  function oggiLocale() {
    var d = new Date();
    return d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0");
  }
  $("#campo-data").value = es ? es.data : oggiLocale();
  $("#campo-note").value = es ? es.note : "";
  $("#campo-firma-nome").value = es ? es.firma_nome : "";

  if (es && es.stato === "da_correggere" && es.nota_ufficio) {
    var nota = $("#nota-ufficio");
    nota.textContent = "Da correggere: " + es.nota_ufficio;
    nota.hidden = false;
  }

  // ------------------------------------------------------------ righe
  var contenitori = {
    attivita: $("#righe-attivita"),
    operatore: $("#righe-operatori"),
    mezzo: $("#righe-mezzo"),
    materiale: $("#righe-materiale"),
  };

  function aggiungiRiga(tipo, valori) {
    valori = valori || {};
    var nodo = document.getElementById("tpl-" + tipo).content.firstElementChild.cloneNode(true);
    if (tipo === "attivita") {
      var selA = $(".r-attivita", nodo), selU = $(".r-unita", nodo);
      opzioni(selA, conf.attivita, "Scegli l'attività…", valori.attivita);
      opzioni(selU, conf.unita.map(function (u) { return { id: u[0], nome: u[1] }; }), "—", valori.unita);
      selA.addEventListener("change", function () {
        var a = conf.attivita.find(function (x) { return String(x.id) === selA.value; });
        if (a && a.unita !== "ore" && !$(".r-quantita", nodo).value) selU.value = a.unita;
      });
      if (valori.quantita !== undefined && valori.quantita !== null) $(".r-quantita", nodo).value = valori.quantita;
    } else if (tipo === "operatore") {
      opzioni($(".r-operatore", nodo), conf.operatori, conf.operatori.length > 1 ? "Scegli…" : null, valori.operatore);
    } else if (tipo === "mezzo") {
      opzioni($(".r-mezzo", nodo), conf.mezzi, "Scegli il mezzo…", valori.mezzo);
    } else if (tipo === "materiale") {
      $(".r-descrizione", nodo).value = valori.descrizione || "";
      if (valori.quantita !== undefined && valori.quantita !== null) $(".r-quantita", nodo).value = valori.quantita;
      $(".r-unita", nodo).value = valori.unita || "";
    }
    var ore = $(".r-ore", nodo);
    if (ore && valori.ore !== undefined && valori.ore !== null) ore.value = valori.ore;
    $$("[data-passo]", nodo).forEach(function (b) {
      b.addEventListener("click", function () {
        var v = (numero(ore.value) || 0) + parseFloat(b.dataset.passo);
        ore.value = Math.min(24, Math.max(0.25, Math.round(v * 4) / 4));
      });
    });
    $(".r-rimuovi", nodo).addEventListener("click", function () { nodo.remove(); });
    contenitori[tipo].appendChild(nodo);
    return nodo;
  }

  $$("[data-aggiungi]").forEach(function (b) {
    b.addEventListener("click", function () {
      var riga = aggiungiRiga(b.dataset.aggiungi);
      var primo = $("select, input", riga);
      if (primo) primo.focus();
    });
  });

  if (es) {
    es.righe_attivita.forEach(function (r) { aggiungiRiga("attivita", r); });
    es.righe_operatori.forEach(function (r) { aggiungiRiga("operatore", r); });
    es.righe_mezzi.forEach(function (r) { aggiungiRiga("mezzo", r); });
    es.righe_materiali.forEach(function (r) { aggiungiRiga("materiale", r); });
  }
  if (!contenitori.attivita.children.length) aggiungiRiga("attivita");

  var squadra = conf.operatori.length > 1;
  $("#aiuto-operatori").textContent = squadra
    ? "Seleziona le persone della squadra presenti, con le ore di ognuno."
    : "Se lasci vuoto, vengono usate le ore delle attività.";
  if (squadra && !es) aggiungiRiga("operatore", { operatore: conf.utente.id });

  // ------------------------------------------------------------ foto
  var fotoMax = conf.foto_max;
  function totaleFoto() { return stato.fotoEsistenti.length + stato.fotoNuove.length; }

  function disegnaFoto() {
    var griglia = $("#griglia-foto");
    griglia.innerHTML = "";
    stato.fotoEsistenti.forEach(function (f, i) {
      griglia.appendChild(miniatura(f.url, function () { stato.fotoEsistenti.splice(i, 1); disegnaFoto(); }));
    });
    stato.fotoNuove.forEach(function (f, i) {
      griglia.appendChild(miniatura(f.url, function () {
        URL.revokeObjectURL(f.url); stato.fotoNuove.splice(i, 1); disegnaFoto();
      }));
    });
    $("#conteggio-foto").textContent = "(" + totaleFoto() + " di " + fotoMax + (conf.foto_obbligatoria ? ", almeno una" : "") + ")";
  }

  function miniatura(url, rimuovi) {
    var fig = document.createElement("figure");
    var img = document.createElement("img");
    img.src = url; img.alt = "Foto allegata";
    var b = document.createElement("button");
    b.type = "button"; b.textContent = "✕"; b.setAttribute("aria-label", "Rimuovi foto");
    b.addEventListener("click", rimuovi);
    fig.appendChild(img); fig.appendChild(b);
    return fig;
  }

  function aggiungiFile(input) {
    var files = Array.prototype.slice.call(input.files || []);
    input.value = "";
    var statoFoto = $("#foto-stato");
    var spazio = fotoMax - totaleFoto();
    if (files.length > spazio) {
      statoFoto.textContent = "Puoi allegare al massimo " + fotoMax + " foto.";
      files = files.slice(0, Math.max(0, spazio));
    }
    if (!files.length) return;
    statoFoto.textContent = "Preparo le foto…";
    var catena = Promise.resolve();
    files.forEach(function (file) {
      catena = catena.then(function () {
        return comprimiFoto(file, conf.foto_lato_max).then(function (blob) {
          stato.fotoNuove.push({
            blob: blob, url: URL.createObjectURL(blob),
            scattata_il: new Date(file.lastModified || Date.now()).toISOString(),
          });
          disegnaFoto();
        }).catch(function () { statoFoto.textContent = "Una foto non è leggibile ed è stata saltata."; });
      });
    });
    catena.then(function () { if (statoFoto.textContent === "Preparo le foto…") statoFoto.textContent = ""; });
  }
  $("#foto-fotocamera").addEventListener("change", function () { aggiungiFile(this); });
  $("#foto-galleria").addEventListener("change", function () { aggiungiFile(this); });
  disegnaFoto();

  // ------------------------------------------------------------ firma
  var pad = new PadFirma($("#firma-area"));
  $("#firma-cancella").addEventListener("click", function () { pad.pulisci(); });
  $("#firma-obbligo").textContent = conf.firma_obbligatoria ? "(obbligatoria)" : "(facoltativa)";
  if (stato.firmaEsistente) {
    $("#firma-esistente").hidden = false;
    $("#firma-nuova").hidden = true;
    $("#firma-esistente-img").src = stato.firmaEsistente;
  }
  $("#firma-rifai").addEventListener("click", function () {
    stato.firmaRimossa = true;
    $("#firma-esistente").hidden = true;
    $("#firma-nuova").hidden = false;
    pad.adatta();
  });

  // ------------------------------------------------------------ GPS
  function posizione() {
    if (!$("#campo-gps").checked || !navigator.geolocation) return Promise.resolve(null);
    $("#gps-stato").textContent = "Rilevo la posizione…";
    return new Promise(function (ok) {
      navigator.geolocation.getCurrentPosition(function (p) {
        $("#gps-stato").textContent = "Posizione rilevata (precisione " + Math.round(p.coords.accuracy) + " m).";
        ok({ lat: p.coords.latitude.toFixed(6), lng: p.coords.longitude.toFixed(6) });
      }, function () {
        $("#gps-stato").textContent = "Posizione non disponibile: il rapportino viene salvato lo stesso.";
        ok(null);
      }, { enableHighAccuracy: true, timeout: 8000, maximumAge: 120000 });
    });
  }

  // ------------------------------------------------------------ raccolta e controlli
  function raccogli(azione) {
    var dati = {
      uuid_client: stato.uuid,
      azione: azione,
      data: $("#campo-data").value,
      cliente: selCliente.value,
      cantiere: selCantiere.value,
      note: $("#campo-note").value,
      firma_nome: $("#campo-firma-nome").value.trim(),
      firma_rimuovi: stato.firmaRimossa && pad.vuota(),
      foto_mantieni: stato.fotoEsistenti.map(function (f) { return f.id; }),
      foto_scattate_il: stato.fotoNuove.map(function (f) { return f.scattata_il; }),
      righe_attivita: $$(".riga", contenitori.attivita).map(function (r) {
        return { attivita: $(".r-attivita", r).value, ore: numero($(".r-ore", r).value),
                 quantita: numero($(".r-quantita", r).value), unita: $(".r-unita", r).value };
      }).filter(function (r) { return r.attivita; }),
      righe_operatori: $$(".riga", contenitori.operatore).map(function (r) {
        return { operatore: $(".r-operatore", r).value, ore: numero($(".r-ore", r).value) };
      }).filter(function (r) { return r.operatore; }),
      righe_mezzi: $$(".riga", contenitori.mezzo).map(function (r) {
        return { mezzo: $(".r-mezzo", r).value, ore: numero($(".r-ore", r).value) };
      }).filter(function (r) { return r.mezzo; }),
      righe_materiali: $$(".riga", contenitori.materiale).map(function (r) {
        return { descrizione: $(".r-descrizione", r).value.trim(), quantita: numero($(".r-quantita", r).value),
                 unita: $(".r-unita", r).value.trim() };
      }).filter(function (r) { return r.descrizione; }),
    };
    return dati;
  }

  function controlla(dati, haFirma) {
    var errori = [];
    if (!dati.data) errori.push("Indica la data.");
    if (!dati.cliente) errori.push("Scegli il cliente.");
    if (!dati.cantiere) errori.push("Scegli il cantiere o l'appezzamento.");
    var oreOk = function (o) { return o !== null && o > 0 && o <= 24 && Math.abs(o * 4 - Math.round(o * 4)) < 1e-9; };
    dati.righe_attivita.concat(dati.righe_operatori, dati.righe_mezzi).forEach(function (r) {
      if (!oreOk(r.ore)) errori.push("Le ore devono essere tra 0,25 e 24, a passi di 0,25.");
    });
    if (dati.azione === "invia") {
      if (!dati.righe_attivita.length) errori.push("Indica almeno un'attività svolta.");
      if (conf.firma_obbligatoria && !haFirma) errori.push("La firma del cliente è obbligatoria.");
      if (conf.firma_obbligatoria && haFirma && !dati.firma_nome) errori.push("Indica il nome di chi firma.");
      if (conf.foto_obbligatoria && !totaleFoto()) errori.push("Aggiungi almeno una foto.");
    }
    return errori.filter(function (e, i, a) { return a.indexOf(e) === i; });
  }

  // ------------------------------------------------------------ salvataggio
  function abilita(si) {
    stato.inCorso = !si;
    $("#btn-bozza").disabled = !si;
    $("#btn-invia").disabled = !si;
  }

  function salva(azione) {
    if (stato.inCorso) return;
    var dati = raccogli(azione);
    var firmaNuova = !pad.vuota();
    var haFirma = firmaNuova || (stato.firmaEsistente && !stato.firmaRimossa);
    var errori = controlla(dati, haFirma);
    if (errori.length) { mostraEsito("errore", errori); return; }
    abilita(false);
    $("#btn-invia").textContent = azione === "invia" ? "Invio…" : "Invia";
    Promise.all([posizione(), firmaNuova ? pad.blob() : Promise.resolve(null)]).then(function (ris) {
      if (ris[0]) { dati.lat = ris[0].lat; dati.lng = ris[0].lng; }
      var pacchetto = {
        uuid: stato.uuid,
        dati: dati,
        foto: stato.fotoNuove.map(function (f, i) { return { blob: f.blob, nome: "foto-" + (i + 1) + ".jpg" }; }),
        firma: ris[1],
        utente_id: conf.utente.id,
        descrizione: (selCliente.selectedOptions[0] || {}).textContent + " – " + dati.data.split("-").reverse().join("/"),
      };
      return Coda.salvaEInvia(pacchetto);
    }).then(function (ris) {
      if (ris.esito === "inviato") {
        var j = ris.risposta.json;
        var testo = azione === "invia" ? "Rapportino n. " + j.numero + " inviato." : "Bozza salvata.";
        if (j.avvisi && j.avvisi.length) testo += " Attenzione: " + j.avvisi.join(" ");
        sessionStorage.setItem("messaggio-home", testo);
        window.location.href = conf.url_home;
        return;
      }
      if (ris.esito === "in_coda") {
        sessionStorage.setItem("messaggio-home", "Senza rete: il rapportino è salvato sul telefono e partirà da solo quando torna la connessione.");
        window.location.href = conf.url_home;
        return;
      }
      abilita(true);
      $("#btn-invia").textContent = "Invia";
      if (ris.esito === "rete") {
        mostraEsito("errore", "Connessione assente: riprova quando c'è rete.");
      } else {
        var j2 = ris.risposta && ris.risposta.json;
        if (j2 && j2.accedi) { window.location.href = "/accedi/?next=" + encodeURIComponent(location.pathname); return; }
        mostraEsito("errore", (j2 && j2.errori) || "Errore del server: riprova tra poco.");
      }
    }).catch(function () {
      abilita(true);
      $("#btn-invia").textContent = "Invia";
      mostraEsito("errore", "Qualcosa è andato storto: riprova.");
    });
  }

  $("#btn-bozza").addEventListener("click", function () { salva("bozza"); });
  $("#btn-invia").addEventListener("click", function () { salva("invia"); });
})();
