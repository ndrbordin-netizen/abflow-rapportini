/* Funzioni comuni dell'app operatori: invio al server e registrazione del service worker. */
(function () {
  "use strict";

  var URL_CSRF = "/api/csrf/";
  var URL_SALVA = "/api/rapportini/";

  function leggiCookie(nome) {
    var m = document.cookie.match(new RegExp("(?:^|; )" + nome + "=([^;]*)"));
    return m ? decodeURIComponent(m[1]) : null;
  }

  function token() {
    return fetch(URL_CSRF, { credentials: "same-origin", cache: "no-store" })
      .then(function (r) { return r.json(); })
      .then(function (j) { return j.csrf; })
      .catch(function () { return leggiCookie("csrftoken"); });
  }

  /* pacchetto = { dati: {...}, foto: [{blob, nome}], firma: Blob|null } */
  function formData(pacchetto) {
    var fd = new FormData();
    fd.append("dati", JSON.stringify(pacchetto.dati));
    (pacchetto.foto || []).forEach(function (f, i) {
      fd.append("foto", f.blob, f.nome || ("foto-" + (i + 1) + ".jpg"));
    });
    if (pacchetto.firma) fd.append("firma", pacchetto.firma, "firma.png");
    return fd;
  }

  /* Risolve con {status, json}; rifiuta solo se manca la rete. */
  function inviaPacchetto(pacchetto) {
    return token().then(function (csrf) {
      return fetch(URL_SALVA, {
        method: "POST",
        body: formData(pacchetto),
        headers: { "X-CSRFToken": csrf || "" },
        credentials: "same-origin",
      });
    }).then(function (r) {
      return r.json().catch(function () { return null; }).then(function (j) {
        return { status: r.status, json: j };
      });
    });
  }

  window.Rapportini = { inviaPacchetto: inviaPacchetto, formData: formData };

  // Messaggio lasciato dalla pagina precedente (es. "Rapportino inviato").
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

  if ("serviceWorker" in navigator) {
    window.addEventListener("load", function () {
      navigator.serviceWorker.register("/sw.js", { scope: "/" }).catch(function () {});
    });
  }
})();
