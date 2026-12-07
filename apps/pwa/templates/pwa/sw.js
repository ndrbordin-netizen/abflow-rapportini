/* Service worker AB Flow Rapportini – versione {{ versione }} */
"use strict";
const VERSIONE = "{{ versione }}";
const CACHE_STATICA = "rapportini-statica-" + VERSIONE;
const CACHE_PAGINE = "rapportini-pagine";
const RISORSE = {{ risorse|safe }};
const PAGINE_APP = ["/app/", "/app/nuovo/", "/app/offline/"];

// Scarica le pagine principali dell'app (con i dati dell'utente collegato) per usarle senza rete.
async function precaricaPagine() {
  const pagine = await caches.open(CACHE_PAGINE);
  await Promise.all(PAGINE_APP.map((url) =>
    fetch(url, { credentials: "same-origin", cache: "no-store" })
      .then((r) => { if (r.ok && !r.redirected) return pagine.put(url, r); })
      .catch(() => {})
  ));
}

self.addEventListener("install", (evento) => {
  evento.waitUntil((async () => {
    const cache = await caches.open(CACHE_STATICA);
    await cache.addAll(RISORSE);
    await precaricaPagine();
    await self.skipWaiting();
  })());
});

self.addEventListener("activate", (evento) => {
  evento.waitUntil((async () => {
    const nomi = await caches.keys();
    await Promise.all(nomi.filter((n) => n.startsWith("rapportini-statica-") && n !== CACHE_STATICA).map((n) => caches.delete(n)));
    await self.clients.claim();
  })());
});

function eDaNonToccare(url) {
  return url.origin !== self.location.origin ||
    url.pathname.startsWith("/api/") || url.pathname.startsWith("/ufficio/") ||
    url.pathname.startsWith("/superadmin/") || url.pathname.startsWith("/accedi/") ||
    url.pathname.startsWith("/esci/") || url.pathname === "/sw.js";
}

self.addEventListener("fetch", (evento) => {
  const richiesta = evento.request;
  if (richiesta.method !== "GET") return;
  const url = new URL(richiesta.url);
  if (eDaNonToccare(url)) return;

  // File statici: prima la cache.
  if (url.pathname.startsWith("/static/")) {
    evento.respondWith(caches.match(richiesta).then((r) => r || fetch(richiesta)));
    return;
  }

  // Pagine dell'app: prima la rete (dati aggiornati), poi la copia salvata.
  if (richiesta.mode === "navigate" && url.pathname.startsWith("/app/")) {
    evento.respondWith((async () => {
      try {
        const risposta = await fetch(richiesta);
        if (risposta.ok && !risposta.redirected) {
          const copia = risposta.clone();
          caches.open(CACHE_PAGINE).then((c) => c.put(url.pathname, copia));
        }
        return risposta;
      } catch (e) {
        const salvata = await caches.match(url.pathname, { cacheName: CACHE_PAGINE });
        return salvata || (await caches.match("/app/offline/", { cacheName: CACHE_PAGINE })) ||
          new Response("Senza rete", { status: 503, headers: { "Content-Type": "text/plain; charset=utf-8" } });
      }
    })());
  }
});
// ------------------------------------------------------------------ invio offline
importScripts("{{ url_coda }}");

// Background Sync (Chrome/Android): il sistema risveglia il service worker quando torna la rete.
self.addEventListener("sync", (evento) => {
  if (evento.tag === "invia-rapportini") {
    evento.waitUntil(self.Coda.inviaTutti().then((r) => {
      if (r && r.rimasti && r.inviati === 0) throw new Error("Ancora senza rete");
    }));
  }
});

self.addEventListener("message", (evento) => {
  if (evento.data && evento.data.tipo === "invia") evento.waitUntil(self.Coda.inviaTutti());
  if (evento.data && evento.data.tipo === "precarica") evento.waitUntil(precaricaPagine());
});
