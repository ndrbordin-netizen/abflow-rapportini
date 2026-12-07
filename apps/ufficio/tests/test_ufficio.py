"""Fase 4: elenco, approvazione, riepilogo mensile, Excel e PDF (con controlli di isolamento)."""
import io
from datetime import date
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse
from openpyxl import load_workbook

from apps.aziende.contesto import contesto_azienda, senza_filtro_azienda
from apps.aziende.tests.fabbrica import crea_azienda_completa
from apps.rapportini import servizi
from apps.rapportini.models import RegistroModifica, Rapportino, RigaAttivita, RigaMezzo, Stato


def inviato(d, giorno=None, ore="2", quantita=None):
    """Crea e invia un rapportino nell'azienda `d`."""
    with contesto_azienda(d["azienda"]):
        r = Rapportino.objects.create(
            data=giorno or date.today(), cliente=d["cliente"], cantiere=d["cantiere"], compilato_da=d["operatore"]
        )
        RigaAttivita.objects.create(rapportino=r, attivita=d["attivita"], ore=Decimal(ore),
                                    quantita=quantita and Decimal(quantita), unita="ha" if quantita else "")
        RigaMezzo.objects.create(rapportino=r, mezzo=d["mezzo"], ore=Decimal("1"))
        servizi.invia(r)
    return r


class ApprovazioneTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.a = crea_azienda_completa("a")
        cls.b = crea_azienda_completa("b")

    def setUp(self):
        self.client.force_login(self.a["titolare"])

    def test_approva_e_rimanda(self):
        r = inviato(self.a)
        self.assertEqual(self.client.get(reverse("ufficio:rapportini_revisione", args=[r.pk])).status_code, 200)
        self.client.post(reverse("ufficio:rapportini_approva", args=[r.pk]))
        r.refresh_from_db()
        self.assertEqual(r.stato, Stato.APPROVATO)
        self.assertEqual(r.approvato_da, self.a["titolare"])
        # rimandare senza nota non è possibile
        self.client.post(reverse("ufficio:rapportini_rimanda", args=[r.pk]), {"nota": " "})
        r.refresh_from_db()
        self.assertEqual(r.stato, Stato.APPROVATO)
        self.client.post(reverse("ufficio:rapportini_rimanda", args=[r.pk]), {"nota": "Manca la firma"})
        r.refresh_from_db()
        self.assertEqual(r.stato, Stato.DA_CORREGGERE)
        self.assertEqual(r.nota_ufficio, "Manca la firma")
        with contesto_azienda(self.a["azienda"]):
            self.assertEqual(list(r.registro.values_list("azione", flat=True)), ["da correggere", "approvato"])

    def test_approvazione_in_blocco_solo_degli_inviati(self):
        r1, r2 = inviato(self.a), inviato(self.a)
        bozza = self.a["rapportino"]
        r_b = inviato(self.b)
        self.client.post(reverse("ufficio:rapportini_rapportino_changelist"), {
            "action": "approva_selezionati", "_selected_action": [r1.pk, r2.pk, bozza.pk, r_b.pk],
        })
        with senza_filtro_azienda():
            stati = dict(Rapportino.objects.values_list("pk", "stato"))
        self.assertEqual(stati[r1.pk], Stato.APPROVATO)
        self.assertEqual(stati[r2.pk], Stato.APPROVATO)
        self.assertEqual(stati[bozza.pk], Stato.BOZZA)
        self.assertEqual(stati[r_b.pk], Stato.INVIATO)  # altra azienda: non toccato

    def test_pagine_e_azioni_su_rapportini_di_altra_azienda(self):
        r_b = inviato(self.b)
        for nome in ("rapportini_revisione", "rapportini_pdf"):
            with self.subTest(nome):
                self.assertEqual(self.client.get(reverse(f"ufficio:{nome}", args=[r_b.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("ufficio:rapportini_approva", args=[r_b.pk])).status_code, 404)
        self.assertEqual(
            self.client.post(reverse("ufficio:rapportini_rimanda", args=[r_b.pk]), {"nota": "x"}).status_code, 404)
        r_b.refresh_from_db()
        self.assertEqual(r_b.stato, Stato.INVIATO)

    def test_operatore_non_approva(self):
        r = inviato(self.a)
        self.client.force_login(self.a["operatore"])
        self.client.post(reverse("ufficio:rapportini_approva", args=[r.pk]))
        r.refresh_from_db()
        self.assertEqual(r.stato, Stato.INVIATO)
        with contesto_azienda(self.a["azienda"]), self.assertRaises(Exception):
            servizi.approva(r, self.a["operatore"])

    def test_modifica_di_un_approvato_viene_registrata(self):
        r = inviato(self.a)
        with contesto_azienda(self.a["azienda"]):
            servizi.approva(r, self.a["titolare"])
        url = reverse("ufficio:rapportini_rapportino_change", args=[r.pk])
        pagina = self.client.get(url)
        self.assertContains(pagina, "ogni modifica viene registrata")
        dati = {
            "data": r.data.strftime("%d/%m/%Y"), "cliente": r.cliente_id, "cantiere": r.cantiere_id,
            "compilato_da": r.compilato_da_id, "note": "Nota cambiata dall'ufficio",
        }
        with contesto_azienda(self.a["azienda"]):
            gruppi = [("righe_attivita", list(r.righe_attivita.all())), ("righe_operatori", []),
                      ("righe_mezzi", list(r.righe_mezzi.all())), ("righe_materiali", []),
                      ("foto", []), ("registro", list(r.registro.all()))]
        for prefisso, righe in gruppi:
            dati[f"{prefisso}-TOTAL_FORMS"] = len(righe)
            dati[f"{prefisso}-INITIAL_FORMS"] = len(righe)
            for i, riga in enumerate(righe):
                dati[f"{prefisso}-{i}-id"] = riga.pk
                dati[f"{prefisso}-{i}-rapportino"] = r.pk
                if prefisso == "righe_attivita":
                    dati.update({f"{prefisso}-{i}-attivita": riga.attivita_id, f"{prefisso}-{i}-ore": "3"})
                if prefisso == "righe_mezzi":
                    dati.update({f"{prefisso}-{i}-mezzo": riga.mezzo_id, f"{prefisso}-{i}-ore": riga.ore})
        risposta = self.client.post(url, dati)
        self.assertEqual(risposta.status_code, 302, getattr(risposta, "context", None) and risposta.context.get("errors"))
        with contesto_azienda(self.a["azienda"]):
            voce = RegistroModifica.objects.filter(rapportino=r, azione="modificato dopo l'approvazione").get()
        self.assertEqual(voce.utente, self.a["titolare"])
        self.assertIn("note", " ".join(voce.modifiche["campi"]).lower())
        self.assertIn("attività", voce.modifiche["messaggio"].lower())


class ElencoEsportazioniTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.a = crea_azienda_completa("a")
        cls.b = crea_azienda_completa("b")
        cls.r1 = inviato(cls.a, ore="2.5", quantita="1.5")
        cls.r2 = inviato(cls.a, ore="4")
        inviato(cls.b, ore="9")

    def setUp(self):
        self.client.force_login(self.a["titolare"])

    def test_elenco_con_filtri_e_ricerca(self):
        url = reverse("ufficio:rapportini_rapportino_changelist")
        r = self.client.get(url, {"stato__exact": "inviato"})
        self.assertContains(r, self.r1.numero)
        self.assertNotContains(r, "Cliente b")
        r = self.client.get(url, {"q": "Trinciatura a"})
        self.assertEqual(r.context["cl"].result_count, 3)  # anche la bozza della fabbrica
        r = self.client.get(url, {"q": "Trinciatura b"})
        self.assertEqual(r.context["cl"].result_count, 0)

    def test_excel_elenco_filtrato_solo_propria_azienda(self):
        r = self.client.get(reverse("ufficio:rapportini_esporta"), {"stato__exact": "inviato"})
        self.assertEqual(r.status_code, 200)
        wb = load_workbook(io.BytesIO(r.content))
        righe = list(wb.active.iter_rows(min_row=2, values_only=True))
        self.assertEqual(len(righe), 2)
        self.assertEqual({x[2] for x in righe}, {"Cliente a"})
        self.assertEqual(sorted(x[7] for x in righe), [2.5, 4.0])

    def test_riepilogo_mensile(self):
        oggi = date.today()
        r = self.client.get(reverse("ufficio:rapportini_riepilogo"), {"mese": f"{oggi:%Y-%m}"})
        self.assertEqual(r.status_code, 200)
        rip = r.context["rip"]
        self.assertEqual(rip.rapportini, 2)  # la bozza non conta
        self.assertEqual(rip.ore, Decimal("6.5"))
        self.assertEqual(rip.ore_mezzi, Decimal("2"))
        self.assertEqual(rip.importo, Decimal("325.00"))  # 6,5 h × 50 €/h
        self.assertNotContains(r, "Cliente b")
        attivita = list(rip.clienti.values())[0].cantieri[self.a["cantiere"].pk].attivita[0]
        self.assertEqual(attivita.quantita_testo, "1,5 ettari")

    def test_riepilogo_solo_approvati_e_filtro_cliente_di_altra_azienda(self):
        oggi = date.today()
        with contesto_azienda(self.a["azienda"]):
            servizi.approva(self.r1, self.a["titolare"])
        r = self.client.get(reverse("ufficio:rapportini_riepilogo"), {"mese": f"{oggi:%Y-%m}", "solo_approvati": "1"})
        self.assertEqual(r.context["rip"].ore, Decimal("2.5"))
        r = self.client.get(reverse("ufficio:rapportini_riepilogo"),
                            {"mese": f"{oggi:%Y-%m}", "cliente": self.b["cliente"].pk})
        self.assertNotContains(r, "Cliente b")
        self.assertEqual(r.context["rip"].rapportini, 2)  # filtro ignorato, nessun dato di B

    def test_excel_riepilogo(self):
        oggi = date.today()
        r = self.client.get(reverse("ufficio:rapportini_riepilogo"), {"mese": f"{oggi:%Y-%m}", "formato": "excel"})
        self.assertEqual(r["Content-Type"], "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        wb = load_workbook(io.BytesIO(r.content))
        valori = [c for riga in wb.active.iter_rows(values_only=True) for c in riga if c is not None]
        self.assertIn("Cliente a", valori)
        self.assertNotIn("Cliente b", valori)
        self.assertIn(Decimal("325") if Decimal("325") in valori else 325, valori)

    def test_pdf_rapportino(self):
        r = self.client.get(reverse("ufficio:rapportini_pdf", args=[self.a["rapportino"].pk]))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r["Content-Type"], "application/pdf")
        self.assertTrue(r.content.startswith(b"%PDF"))

    def test_operatore_non_esporta(self):
        self.client.force_login(self.a["operatore"])
        for url in (reverse("ufficio:rapportini_esporta"), reverse("ufficio:rapportini_riepilogo"),
                    reverse("ufficio:rapportini_pdf", args=[self.r1.pk])):
            self.assertEqual(self.client.get(url).status_code, 302)
