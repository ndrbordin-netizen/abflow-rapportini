import json
import uuid
from decimal import Decimal

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.aziende.contesto import senza_filtro_azienda
from apps.aziende.tests.fabbrica import crea_azienda_completa, immagine_png
from apps.rapportini.models import Rapportino, Stato
from apps.rapportini import servizi


def foto(nome="f.jpg", colore=(10, 120, 40), dim=(2400, 1800)):
    import io

    from PIL import Image

    b = io.BytesIO()
    Image.new("RGB", dim, colore).save(b, "JPEG")
    return SimpleUploadedFile(nome, b.getvalue(), content_type="image/jpeg")


class ApiRapportiniTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.a = crea_azienda_completa("a")
        cls.b = crea_azienda_completa("b")

    def setUp(self):
        self.client.force_login(self.a["operatore"])

    def dati(self, **extra):
        d = {
            "uuid_client": str(uuid.uuid4()),
            "azione": "invia",
            "data": self.a["rapportino"].data.isoformat(),
            "cliente": self.a["cliente"].pk,
            "cantiere": self.a["cantiere"].pk,
            "note": "Tutto ok",
            "righe_attivita": [{"attivita": self.a["attivita"].pk, "ore": 3.5, "quantita": 2, "unita": "ha"}],
            "righe_mezzi": [{"mezzo": self.a["mezzo"].pk, "ore": 3}],
            "righe_materiali": [{"descrizione": "Gasolio", "quantita": 20, "unita": "l"}],
        }
        d.update(extra)
        return d

    def invia(self, dati, **files):
        return self.client.post(reverse("rapportini:api_salva"), {"dati": json.dumps(dati), **files})

    def test_invio_crea_rapportino_numerato(self):
        r = self.invia(self.dati(), foto=[foto(), foto("g.jpg")], firma=SimpleUploadedFile("firma.png", immagine_png()))
        self.assertEqual(r.status_code, 201, r.content)
        j = r.json()
        self.assertEqual(j["stato"], "inviato")
        with senza_filtro_azienda():
            rap = Rapportino.objects.get(pk=j["id"])
            self.assertEqual(rap.azienda_id, self.a["azienda"].pk)
            self.assertEqual(rap.compilato_da_id, self.a["operatore"].pk)
            self.assertEqual(rap.numero, j["numero"])
            self.assertEqual(rap.righe_attivita.get().ore, Decimal("3.5"))
            # senza operatori indicati si usa chi compila con le ore delle attività
            self.assertEqual(rap.righe_operatori.get().operatore_id, self.a["operatore"].pk)
            self.assertEqual(rap.foto.count(), 2)
            from PIL import Image

            img = Image.open(rap.foto.first().file)
            self.assertLessEqual(max(img.size), 1600)  # ridotta anche lato server
            self.assertTrue(rap.firma_immagine)
            self.assertIsNotNone(rap.firmato_il)

    def test_stesso_uuid_due_volte_nessun_doppione(self):
        dati = self.dati()
        r1 = self.invia(dati)
        r2 = self.invia(dati)
        self.assertEqual(r1.status_code, 201)
        self.assertEqual(r2.status_code, 200)
        self.assertTrue(r2.json()["duplicato"])
        self.assertEqual(r1.json()["id"], r2.json()["id"])
        with senza_filtro_azienda():
            self.assertEqual(Rapportino.objects.filter(uuid_client=dati["uuid_client"]).count(), 1)

    def test_bozza_senza_numero_poi_invio(self):
        dati = self.dati(azione="bozza")
        j = self.invia(dati).json()
        self.assertEqual(j["stato"], "bozza")
        self.assertEqual(j["numero"], "bozza")
        dati["azione"] = "invia"
        dati["note"] = "Aggiornate"
        j2 = self.invia(dati).json()
        self.assertEqual(j2["id"], j["id"])
        self.assertEqual(j2["stato"], "inviato")
        self.assertRegex(j2["numero"], r"^\d{4}/0001$")

    def test_errori_di_validazione_in_italiano(self):
        r = self.invia(self.dati(righe_attivita=[{"attivita": self.a["attivita"].pk, "ore": 0.3}]))
        self.assertEqual(r.status_code, 400)
        self.assertIn("passi di 0,25", " ".join(r.json()["errori"]))
        r = self.invia(self.dati(righe_attivita=[{"attivita": self.a["attivita"].pk, "ore": 25}]))
        self.assertIn("al massimo 24", " ".join(r.json()["errori"]))
        r = self.invia(self.dati(righe_attivita=[]))
        self.assertIn("almeno un'attività", " ".join(r.json()["errori"]))
        r = self.invia(self.dati(cliente=None))
        self.assertIn("Scegli il cliente.", r.json()["errori"])

    def test_dati_di_altra_azienda_rifiutati(self):
        casi = {
            "cliente": self.dati(cliente=self.b["cliente"].pk, cantiere=self.b["cantiere"].pk),
            "cantiere": self.dati(cantiere=self.b["cantiere"].pk),
            "attivita": self.dati(righe_attivita=[{"attivita": self.b["attivita"].pk, "ore": 1}]),
            "mezzo": self.dati(righe_mezzi=[{"mezzo": self.b["mezzo"].pk, "ore": 1}]),
            "operatore": self.dati(righe_operatori=[{"operatore": self.b["operatore"].pk, "ore": 1}]),
        }
        with senza_filtro_azienda():
            prima = Rapportino.objects.count()
        for nome, dati in casi.items():
            with self.subTest(campo=nome):
                r = self.invia(dati)
                self.assertEqual(r.status_code, 400, r.content)
        with senza_filtro_azienda():
            self.assertEqual(Rapportino.objects.count(), prima)

    def test_uuid_di_altra_azienda_non_tocca_quel_rapportino(self):
        rap_b = self.b["rapportino"]
        r = self.invia(self.dati(uuid_client=str(rap_b.uuid_client), azione="bozza", note="intruso"))
        self.assertEqual(r.status_code, 201)  # nuovo rapportino nell'azienda A
        with senza_filtro_azienda():
            self.assertEqual(Rapportino.objects.get(pk=rap_b.pk).note, "Note segrete b")
            self.assertEqual(Rapportino.objects.get(pk=r.json()["id"]).azienda_id, self.a["azienda"].pk)

    def test_operatore_non_puo_indicare_altri_operatori(self):
        r = self.invia(self.dati(righe_operatori=[{"operatore": self.a["operatore2"].pk, "ore": 4}]))
        self.assertEqual(r.status_code, 400)

    def test_caposquadra_indica_la_sua_squadra(self):
        self.client.force_login(self.a["caposquadra"])
        r = self.invia(self.dati(righe_operatori=[
            {"operatore": self.a["caposquadra"].pk, "ore": 8},
            {"operatore": self.a["operatore"].pk, "ore": 6},
        ]))
        self.assertEqual(r.status_code, 201, r.content)
        r = self.invia(self.dati(righe_operatori=[{"operatore": self.a["operatore2"].pk, "ore": 6}]))
        self.assertEqual(r.status_code, 400)  # non è nella sua squadra

    def test_non_si_modifica_il_rapportino_di_un_altro(self):
        rap = self.a["rapportino"]  # compilato da "operatore"
        self.client.force_login(self.a["caposquadra"])
        r = self.invia(self.dati(uuid_client=str(rap.uuid_client), azione="bozza"))
        self.assertEqual(r.status_code, 403)

    @override_settings(FOTO_MAX_PER_RAPPORTINO=2)
    def test_limite_foto(self):
        r = self.invia(self.dati(), foto=[foto(), foto("b.jpg"), foto("c.jpg")])
        self.assertEqual(r.status_code, 400)
        self.assertIn("massimo 2 foto", " ".join(r.json()["errori"]))

    def test_file_non_immagine_rifiutato(self):
        finto = SimpleUploadedFile("x.jpg", b"non sono una foto", content_type="image/jpeg")
        r = self.invia(self.dati(), foto=[finto])
        self.assertEqual(r.status_code, 400)

    def test_firma_obbligatoria(self):
        azienda = self.a["azienda"]
        azienda.firma_obbligatoria = True
        azienda.save()
        r = self.invia(self.dati())
        self.assertIn("La firma del cliente è obbligatoria.", r.json()["errori"])
        r = self.invia(self.dati(firma_nome="Mario Rossi"), firma=SimpleUploadedFile("f.png", immagine_png()))
        self.assertEqual(r.status_code, 201, r.content)

    def test_avviso_oltre_24_ore_nello_stesso_giorno_senza_blocco(self):
        dati1 = self.dati(righe_operatori=[{"operatore": self.a["operatore"].pk, "ore": 16}])
        self.assertEqual(self.invia(dati1).status_code, 201)
        dati2 = self.dati(righe_operatori=[{"operatore": self.a["operatore"].pk, "ore": 10}])
        r = self.invia(dati2)
        self.assertEqual(r.status_code, 201)
        self.assertTrue(r.json()["avvisi"])
        self.assertIn("più di 24 ore", r.json()["avvisi"][0])

    def test_correzione_dopo_rimando_dell_ufficio(self):
        j = self.invia(self.dati()).json()
        with senza_filtro_azienda():
            rap = Rapportino.objects.get(pk=j["id"])
        from apps.aziende.contesto import contesto_azienda

        with contesto_azienda(self.a["azienda"]):
            servizi.rimanda_da_correggere(rap, self.a["titolare"], "Manca il mezzo")
        dati = self.dati(uuid_client=j["uuid_client"], note="Corretto")
        r = self.invia(dati)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["stato"], "inviato")
        self.assertEqual(r.json()["numero"], j["numero"])  # il numero non cambia

    def test_utente_anonimo(self):
        self.client.logout()
        r = self.invia(self.dati())
        self.assertEqual(r.status_code, 401)
        self.assertTrue(r.json()["accedi"])


class PagineAppTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.a = crea_azienda_completa("a")
        cls.b = crea_azienda_completa("b")

    def test_modulo_contiene_solo_anagrafiche_della_propria_azienda(self):
        self.client.force_login(self.a["operatore"])
        r = self.client.get(reverse("pwa:nuovo"))
        self.assertContains(r, "Cliente a")
        for testo in ("Cliente b", "Cantiere b", "Trinciatura b", "TR-b", "Operatoreb", "Solitariaa"):
            self.assertNotContains(r, testo)

    def test_caposquadra_vede_la_squadra_nel_modulo(self):
        self.client.force_login(self.a["caposquadra"])
        r = self.client.get(reverse("pwa:nuovo"))
        self.assertContains(r, "Operatorea")
        self.assertNotContains(r, "Solitariaa")

    def test_dettaglio_di_altra_azienda_o_altro_operatore(self):
        self.client.force_login(self.a["operatore"])
        self.assertEqual(self.client.get(reverse("pwa:dettaglio", args=[self.a["rapportino"].pk])).status_code, 200)
        self.assertEqual(self.client.get(reverse("pwa:dettaglio", args=[self.b["rapportino"].pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("pwa:modifica", args=[self.b["rapportino"].pk])).status_code, 404)
        self.client.force_login(self.a["operatore2"])
        self.assertEqual(self.client.get(reverse("pwa:dettaglio", args=[self.a["rapportino"].pk])).status_code, 404)

    def test_rapportino_inviato_in_sola_lettura(self):
        rap = self.a["rapportino"]
        with senza_filtro_azienda():
            Rapportino.objects.filter(pk=rap.pk).update(stato=Stato.INVIATO)
        self.client.force_login(self.a["operatore"])
        r = self.client.get(reverse("pwa:modifica", args=[rap.pk]))
        self.assertRedirects(r, reverse("pwa:dettaglio", args=[rap.pk]))

    def test_manifest_e_service_worker(self):
        r = self.client.get(reverse("pwa:manifest"))
        self.assertEqual(r["Content-Type"], "application/manifest+json")
        self.assertEqual(r.json()["lang"], "it")
        r = self.client.get(reverse("pwa:service_worker"))
        self.assertEqual(r["Content-Type"], "application/javascript")
        self.assertEqual(r["Service-Worker-Allowed"], "/")


class OfflineTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.a = crea_azienda_completa("a")

    def test_csrf_indica_l_utente_per_non_inviare_la_coda_di_un_altro(self):
        self.assertIsNone(self.client.get(reverse("rapportini:api_csrf")).json()["utente_id"])
        self.client.force_login(self.a["operatore"])
        j = self.client.get(reverse("rapportini:api_csrf")).json()
        self.assertEqual(j["utente_id"], self.a["operatore"].pk)
        self.assertTrue(j["csrf"])

    def test_service_worker_include_la_coda_e_il_background_sync(self):
        r = self.client.get(reverse("pwa:service_worker"))
        testo = r.content.decode()
        self.assertIn("importScripts(", testo)
        self.assertIn("coda.js", testo)
        self.assertIn('"invia-rapportini"', testo)
        self.assertIn("no-cache", r["Cache-Control"])
