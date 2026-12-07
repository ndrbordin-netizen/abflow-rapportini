// Schermate dell'app per il sito vetrina (vedi docs/screenshots/LEGGIMI.md).
// Uso: node e2e/schermate.js <cartella-uscita> <cartella-foto>
const { chromium } = require("playwright");
const path = require("path");

const BASE = "http://localhost:8000";
const OUT = process.argv[2];
const FOTO = process.argv[3];
const NASCONDI_BANNER = ".banner-demo, .banner-demo-admin { display: none !important; }";

async function accedi(p, email) {
  await p.goto(BASE + "/accedi/");
  await p.fill("#id_username", email);
  await p.fill("#id_password", "demo");
  await Promise.all([p.waitForNavigation(), p.click("#form-accesso button[type=submit]")]);
}

async function scegli(p, selettore, testo) {
  const valore = await p.$eval(selettore, (s, t) => {
    const o = [...s.options].find((o) => o.textContent.includes(t));
    return o ? o.value : null;
  }, testo);
  if (!valore) throw new Error(`opzione «${testo}» non trovata in ${selettore}`);
  await p.selectOption(selettore, valore);
}

async function firma(p) {
  const area = p.locator("#firma-area");
  await area.scrollIntoViewIfNeeded();
  const b = await area.boundingBox();
  // Tratti corsivi: cicloidi allungate (anelli come nella scrittura a mano).
  const tratto = (x0, x1, giri, alt, r, y0) => {
    const punti = [];
    const n = giri * 24;
    for (let i = 0; i <= n; i++) {
      const s = (i / n) * giri * 2 * Math.PI;
      const x = x0 + (x1 - x0) * (s / (giri * 2 * Math.PI)) - r * Math.sin(s);
      const y = y0 - alt * Math.cos(s) * (0.85 + 0.15 * Math.sin(s / 3));
      punti.push([x, y]);
    }
    return punti;
  };
  const tratti = [
    tratto(0.10, 0.36, 3, 0.16, 0.035, 0.50),
    tratto(0.40, 0.86, 5, 0.13, 0.028, 0.52),
    [[0.14, 0.78], [0.45, 0.74], [0.80, 0.70]],
  ];
  for (const t of tratti) {
    await p.mouse.move(b.x + t[0][0] * b.width, b.y + t[0][1] * b.height);
    await p.mouse.down();
    for (const [x, y] of t.slice(1)) await p.mouse.move(b.x + x * b.width, b.y + y * b.height, { steps: 2 });
    await p.mouse.up();
  }
}

(async () => {
  const browser = await chromium.launch({ args: ["--lang=it-IT"], env: { ...process.env, LANG: "it_IT.UTF-8", LANGUAGE: "it" } });

  // ------------------------------------------------------------ telefono
  const tel = await browser.newContext({
    viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true,
    locale: "it-IT", timezoneId: "Europe/Rome",
  });
  await tel.addInitScript((css) => {
    document.addEventListener("DOMContentLoaded", () => {
      const s = document.createElement("style"); s.textContent = css; document.head.appendChild(s);
    });
  }, NASCONDI_BANNER);
  const p = await tel.newPage();
  await accedi(p, "operatore@demo.abflow.it");

  await p.goto(BASE + "/app/nuovo/");
  await p.waitForSelector("#campo-cliente option:nth-child(2)", { state: "attached" });
  await scegli(p, "#campo-cliente", "Tenuta Bricco Alto");
  await scegli(p, "#campo-cantiere", "Vigneto Bricco");
  await scegli(p, "#righe-attivita .riga:nth-child(1) .r-attivita", "Potatura");
  await p.fill("#righe-attivita .riga:nth-child(1) .r-ore", "6.5");
  await p.fill("#righe-attivita .riga:nth-child(1) .r-quantita", "420");
  await p.click("[data-aggiungi=mezzo]");
  await scegli(p, "#righe-mezzo .riga:last-child .r-mezzo", "TR02");
  await p.fill("#righe-mezzo .riga:last-child .r-ore", "2");
  await p.click("[data-aggiungi=materiale]");
  await p.fill("#righe-materiale .riga:last-child .r-descrizione", "Legacci per tralci");
  await p.fill("#righe-materiale .riga:last-child .r-quantita", "3");
  await p.fill("#righe-materiale .riga:last-child .r-unita", "pz");
  await p.fill("#campo-note", "Potati i filari 1–14 lato strada. Sarmenti lasciati tra i filari per la trinciatura.");
  await p.setInputFiles("#foto-galleria", ["vigneto-1.jpg", "vigneto-2.jpg", "vigneto-3.jpg"].map((f) => path.join(FOTO, f)));
  await p.waitForFunction(() => document.querySelectorAll("#griglia-foto img").length === 3);
  await p.uncheck("#campo-gps");
  await firma(p);
  await p.fill("#campo-firma-nome", "Elena Bricco");
  await p.evaluate(() => document.activeElement && document.activeElement.blur());
  await p.waitForTimeout(400);
  await p.evaluate(() => window.scrollTo(0, 0));
  // Nella pagina intera la barra fissa finirebbe a metà: la metto in fondo solo per lo scatto.
  await p.addStyleTag({ content: ".barra-invio { position: static !important; } main { padding-bottom: 16px !important; }" });
  await p.screenshot({ path: path.join(OUT, "mobile-nuovo.png"), fullPage: true });
  await p.evaluate(() => document.querySelectorAll("style").forEach((s) => s.textContent.includes("position: static") && s.remove()));
  // La parte con foto e firma, come la vede l'operatore sullo schermo.
  await p.locator("#griglia-foto").evaluate((el) => el.closest(".scheda").scrollIntoView({ block: "start" }));
  await p.evaluate(() => window.scrollBy(0, -12));
  await p.waitForTimeout(300);
  await p.screenshot({ path: path.join(OUT, "mobile-foto-firma.png") });

  await Promise.all([p.waitForURL("**/app/**", { timeout: 30000 }), p.click("#btn-invia")]);
  await p.goto(BASE + "/app/");
  await p.waitForTimeout(500);
  await p.evaluate(() => window.scrollTo(0, 0));
  await p.waitForTimeout(200);
  await p.screenshot({ path: path.join(OUT, "mobile-elenco.png") });
  await tel.close();

  // ------------------------------------------------------------ computer
  const pc = await browser.newContext({
    viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1, locale: "it-IT", timezoneId: "Europe/Rome",
  });
  await pc.addInitScript((css) => {
    document.addEventListener("DOMContentLoaded", () => {
      const s = document.createElement("style"); s.textContent = css; document.head.appendChild(s);
    });
  }, NASCONDI_BANNER);
  const d = await pc.newPage();
  await accedi(d, "ufficio@demo.abflow.it");
  await d.goto(BASE + "/ufficio/rapportini/rapportino/");
  await d.waitForTimeout(400);
  await d.screenshot({ path: path.join(OUT, "desktop-dashboard.png") });

  // Il rapportino appena inviato dal telefono: il primo dell'elenco.
  const href = await d.$eval("#result_list tbody tr:first-child a[href*='/rapportino/']", (a) => a.getAttribute("href"));
  const pk = href.match(/rapportino\/(\d+)/)[1];
  await d.goto(`${BASE}/ufficio/rapportini/rapportino/${pk}/revisione/`);
  await d.waitForTimeout(600);
  await d.screenshot({ path: path.join(OUT, "desktop-dettaglio.png") });
  await d.screenshot({ path: path.join(OUT, "desktop-dettaglio-completo.png"), fullPage: true });
  await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });
