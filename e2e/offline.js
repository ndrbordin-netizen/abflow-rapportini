// Prova della modalità offline con l'operatore demo. Uso: node e2e/offline.js
const path = require("path");
const os = require("os");
const fs = require("fs");
const { chromium, devices } = require("playwright");

const BASE = process.env.BASE_URL || "http://localhost:8000";
const EMAIL = process.env.EMAIL || "operatore@demo.abflow.it";
const PASSWORD = process.env.PASSWORD || "demo";

function controlla(condizione, messaggio) {
  if (!condizione) { console.error("✗ " + messaggio); process.exitCode = 1; throw new Error(messaggio); }
  console.log("✓ " + messaggio);
}

(async () => {
  // Una foto qualsiasi da allegare (JPEG minimo valido 1x1).
  const foto = path.join(os.tmpdir(), "rapportini-e2e.jpg");
  fs.writeFileSync(foto, Buffer.from(
    "/9j/4AAQSkZJRgABAQEASABIAAD/2wBDAP//////////////////////////////////////////////////////////////////" +
    "////////////////////wAALCAABAAEBAREA/8QAFAABAAAAAAAAAAAAAAAAAAAACf/EABQQAQAAAAAAAAAAAAAAAAAAAAD/2gAI" +
    "AQEAAD8AKp//2Q==", "base64"));

  const browser = await chromium.launch();
  const ctx = await browser.newContext({ ...devices["Pixel 7"] });
  const p = await ctx.newPage();
  try {
    await p.goto(BASE + "/accedi/");
    await p.fill("#id_username", EMAIL);
    await p.fill("#id_password", PASSWORD);
    await p.click("button[type=submit]");
    await p.waitForURL("**/app/");
    await p.evaluate(() => navigator.serviceWorker.ready);
    await p.waitForTimeout(1500);
    await p.reload();
    controlla(await p.evaluate(() => !!navigator.serviceWorker.controller), "service worker attivo");

    await ctx.setOffline(true);
    await p.goto(BASE + "/app/nuovo/");
    controlla(await p.locator("#campo-cliente option").count() > 1, "modulo aperto senza rete con le anagrafiche");
    await p.selectOption("#campo-cliente", { index: 1 });
    await p.selectOption("#campo-cantiere", { index: 1 });
    await p.selectOption(".r-attivita", { index: 1 });
    await p.setInputFiles("#foto-galleria", [foto]);
    await p.waitForSelector("#griglia-foto img");
    await p.uncheck("#campo-gps");
    await p.click("#btn-invia");
    await p.waitForURL("**/app/");
    await p.waitForSelector("#indicatore-coda.visibile");
    controlla((await p.textContent("#indicatore-coda")).includes("1"), "indicatore «Da inviare: 1»");

    await ctx.setOffline(false);
    await p.waitForFunction(() => !document.querySelector("#indicatore-coda.visibile"), null, { timeout: 30000 });
    await p.waitForLoadState();
    controlla((await p.textContent("main")).includes("inviato dal telefono"), "inviato da solo al ritorno della rete");
  } finally {
    await browser.close();
  }
})().catch(() => { process.exitCode = 1; });
