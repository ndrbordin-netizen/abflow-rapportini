/* App operatori: service worker, indicatore "Da inviare: N", invio automatico al ritorno della rete. */
(function () {
  "use strict";

  var $ = function (s) { return document.querySelector(s); };

  // ---------------------------------------------------------------- messaggio lasciato dalla pagina precedente
  document.addEventListener("DOMContentLoaded", function () {
    var testo = sessionStorage.getItem("messaggio-home");
    var main = document.querySelector("main");
    if (testo && main) {
      sessionStorage.removeItem("messaggio-home");
      var box = document.createElement("div");
      box.className = "messaggio messaggio-ok";
      box.setAttribute("role", "status");
      box.textContent = testo;
      main.insertBefore(box, main.firstChild);
    }
  });

  // ---------------------------------------------------------------- service worker (solo dopo l'accesso)
  if ("serviceWorker" in navigator && window.Coda) {
    window.addEventListener("load", function () {
      navigator.serviceWorker.register("/sw.js", { scope: "/" }).then(function () {
        return navigator.serviceWorker.ready;
      }).then(function (reg) {
        // Dalla home: aggiorna la copia delle pagine usate senza rete (modulo con le anagrafiche).
        if (location.pathname === "/app/" && navigator.onLine && reg.active) {
          reg.active.postMessage({ tipo: "precarica" });
        }
      }).catch(function () {});
    });
    navigator.serviceWorker.addEventListener("message", function (e) {
      if (e.data && e.data.tipo === "coda-aggiornata" && window.Coda) aggiorna();
    });
  }

  // ---------------------------------------------------------------- rete
  function aggiornaRete() {
    var avviso = $("#avviso-rete");
    if (avviso) avviso.classList.toggle("visibile", !navigator.onLine);
  }
  window.addEventListener("offline", aggiornaRete);
  window.addEventListener("online", function () { aggiornaRete(); provaInvio(); });
  document.addEventListener("DOMContentLoaded", aggiornaRete);

  if (!window.Coda) return; // pagina senza utente collegato

  // ---------------------------------------------------------------- indicatore e elenco della coda
  function testoStato(p) {
    if (p.stato === "errore") return "Rifiutato";
    if (p.stato === "accedi") return "Accedi di nuovo";
    return p.dati && p.dati.azione === "bozza" ? "Bozza da inviare" : "Da inviare";
  }

  function disegnaElenco(lista) {
    var box = $("#elenco-coda"), ul = $("#lista-coda");
    if (!box || !ul) return;
    box.hidden = !lista.length;
    ul.innerHTML = "";
    lista.forEach(function (p) {
      var li = document.createElement("li");
      var div = document.createElement("div");
      div.className = "scheda";
      div.style.marginBottom = "8px";
      var titolo = document.createElement("strong");
      titolo.textContent = p.descrizione || "Rapportino";
      var stato = document.createElement("span");
      stato.className = "stato stato-in_coda";
      stato.style.marginLeft = "8px";
      stato.textContent = testoStato(p);
      div.appendChild(titolo); div.appendChild(stato);
      if (p.errori && p.errori.length) {
        var err = document.createElement("p");
        err.className = "aiuto";
        err.style.color = "var(--errore)";
        err.textContent = p.errori.join(" ");
        div.appendChild(err);
      }
      if (p.stato === "errore") {
        var b = document.createElement("button");
        b.type = "button"; b.className = "btn btn-piccolo btn-elimina"; b.textContent = "Elimina dal telefono";
        b.addEventListener("click", function () {
          if (confirm("Eliminare questo rapportino dal telefono? Non sarà inviato.")) Coda.elimina(p.uuid);
        });
        div.appendChild(b);
      }
      li.appendChild(div);
      ul.appendChild(li);
    });
  }

  var timer = null;
  function aggiorna() {
    return Coda.elenco().then(function (lista) {
      var ind = $("#indicatore-coda");
      if (ind) {
        ind.textContent = "Da inviare: " + lista.length;
        ind.classList.toggle("visibile", lista.length > 0);
      }
      disegnaElenco(lista);
      var attivi = lista.filter(function (p) { return p.stato !== "errore"; }).length;
      if (attivi && !timer) timer = setInterval(provaInvio, 30000);
      if (!attivi && timer) { clearInterval(timer); timer = null; }
      return lista;
    }).catch(function () {});
  }

  function provaInvio() {
    if (!navigator.onLine) return;
    Coda.inviaTutti().then(function (r) {
      if (r && r.inviati) {
        // La home mostra l'elenco aggiornato dal server.
        if (location.pathname === "/app/") {
          sessionStorage.setItem("messaggio-home", (r.inviati === 1 ? "1 rapportino inviato" : r.inviati + " rapportini inviati") + " dal telefono.");
          location.reload();
        }
      }
    }).catch(function () {});
  }

  window.addEventListener("coda-aggiornata", aggiorna);
  document.addEventListener("visibilitychange", function () { if (!document.hidden) provaInvio(); });
  document.addEventListener("DOMContentLoaded", function () {
    aggiorna().then(provaInvio);

    // All'uscita: avviso se ci sono rapportini non inviati, e si svuota la copia delle pagine.
    var esci = $("#form-esci");
    if (esci) {
      esci.addEventListener("submit", function (e) {
        e.preventDefault();
        Coda.conta().then(function (n) {
          if (n && !confirm("Hai " + n + " rapportini ancora da inviare. Restano sul telefono e partiranno al tuo prossimo accesso. Vuoi uscire?")) return;
          var fatto = function () { esci.submit(); };
          if (window.caches) caches.delete("rapportini-pagine").then(fatto, fatto); else fatto();
        }).catch(function () { esci.submit(); });
      });
    }
  });
})();
