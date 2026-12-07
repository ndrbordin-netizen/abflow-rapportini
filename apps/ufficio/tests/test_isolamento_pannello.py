"""Isolamento dei dati tra aziende nel pannello ufficio, nell'app e nei file."""
from django.test import TestCase
from django.urls import reverse

from apps.anagrafiche.models import Cantiere, Cliente
from apps.aziende.models import Azienda
from apps.aziende.tests.fabbrica import crea_azienda_completa
from apps.rapportini.models import Rapportino
from apps.utenti.models import Utente

# (url name, chiave nella fabbrica, testo che identifica il record di B)
PAGINE = [
    ("anagrafiche_cliente", "cliente", "Cliente b"),
    ("anagrafiche_cantiere", "cantiere", "Cantiere b"),
    ("anagrafiche_attivita", "attivita", "Trinciatura b"),
    ("anagrafiche_mezzo", "mezzo", "TR-b"),
    ("utenti_squadra", "squadra", "Squadra b"),
    ("utenti_utente", "operatore", "operatore_b"),
    ("rapportini_rapportino", "rapportino", "Cliente b"),
]


class PannelloUfficioTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.a = crea_azienda_completa("a")
        cls.b = crea_azienda_completa("b")

    def setUp(self):
        self.client.force_login(self.a["titolare"])

    def test_elenchi_mostrano_solo_la_propria_azienda(self):
        for nome, chiave, testo_b in PAGINE:
            with self.subTest(pagina=nome):
                r = self.client.get(reverse(f"ufficio:{nome}_changelist"))
                self.assertEqual(r.status_code, 200)
                self.assertNotContains(r, testo_b)

    def test_dettaglio_di_altra_azienda_non_accessibile(self):
        for nome, chiave, _ in PAGINE:
            with self.subTest(pagina=nome):
                url = reverse(f"ufficio:{nome}_change", args=[self.b[chiave].pk])
                r = self.client.get(url)
                self.assertNotEqual(r.status_code, 200)

    def test_modifica_di_altra_azienda_non_ha_effetto(self):
        url = reverse("ufficio:anagrafiche_cliente_change", args=[self.b["cliente"].pk])
        self.client.post(url, {"nome": "Manomesso", "attivo": "on"})
        self.assertEqual(Cliente.tutti.get(pk=self.b["cliente"].pk).nome, "Cliente b")

    def test_cancellazione_di_altra_azienda_non_ha_effetto(self):
        url = reverse("ufficio:anagrafiche_mezzo_delete", args=[self.b["mezzo"].pk])
        self.client.post(url, {"post": "yes"})
        url = reverse("ufficio:utenti_utente_delete", args=[self.b["operatore"].pk])
        self.client.post(url, {"post": "yes"})
        self.assertTrue(Utente.objects.filter(pk=self.b["operatore"].pk).exists())

    def test_cambio_password_di_utente_di_altra_azienda_negato(self):
        url = reverse("ufficio:auth_user_password_change", args=[self.b["operatore"].pk])
        r = self.client.post(url, {"password1": "NuovaPass-123!", "password2": "NuovaPass-123!"})
        self.assertNotEqual(r.status_code, 200)
        utente_b = Utente.objects.get(pk=self.b["operatore"].pk)
        self.assertTrue(utente_b.check_password("password-sicura-1"))

    def test_menu_a_tendina_senza_dati_di_altra_azienda(self):
        r = self.client.get(reverse("ufficio:anagrafiche_cantiere_add"))
        self.assertContains(r, "Cliente a")
        self.assertNotContains(r, "Cliente b")
        r = self.client.get(reverse("ufficio:rapportini_rapportino_add"))
        self.assertContains(r, "Operatorea")
        for testo in ("Cliente b", "Cantiere b", "Operatoreb", "Trinciatura b", "TR-b"):
            self.assertNotContains(r, testo)
        r = self.client.get(reverse("ufficio:utenti_squadra_add"))
        self.assertNotContains(r, "Capob")

    def test_filtri_elenco_rapportini_senza_utenti_di_altra_azienda(self):
        r = self.client.get(reverse("ufficio:rapportini_rapportino_changelist"))
        self.assertContains(r, "Operatorea")
        self.assertNotContains(r, "Operatoreb")
        self.assertNotContains(r, "Cantiere b")

    def test_non_si_crea_un_cantiere_collegato_a_cliente_di_altra_azienda(self):
        prima = Cantiere.tutti.count()
        r = self.client.post(reverse("ufficio:anagrafiche_cantiere_add"), {
            "cliente": self.b["cliente"].pk, "nome": "Intruso", "unita_superficie": "ha", "attivo": "on",
        })
        self.assertEqual(r.status_code, 200)  # il form torna con l'errore
        self.assertEqual(Cantiere.tutti.count(), prima)

    def test_nuovi_record_vanno_nella_azienda_del_titolare(self):
        self.client.post(reverse("ufficio:anagrafiche_cliente_add"), {
            "nome": "Cliente nuovo", "attivo": "on",
            "cantieri-TOTAL_FORMS": "0", "cantieri-INITIAL_FORMS": "0",
        })
        c = Cliente.tutti.get(nome="Cliente nuovo")
        self.assertEqual(c.azienda_id, self.a["azienda"].pk)

    def test_nuovo_utente_va_nella_azienda_del_titolare_e_non_e_superuser(self):
        self.client.post(reverse("ufficio:utenti_utente_add"), {
            "username": "nuovo_op", "email": "nuovo@a.it", "ruolo": "operatore",
            "password1": "Una-Password-Lunga-9", "password2": "Una-Password-Lunga-9",
            "usable_password": "true",
        })
        u = Utente.objects.get(username="nuovo_op")
        self.assertEqual(u.azienda_id, self.a["azienda"].pk)
        self.assertFalse(u.is_superuser)
        self.assertFalse(u.is_staff)

    def test_impostazioni_solo_della_propria_azienda(self):
        r = self.client.get(reverse("ufficio:aziende_impostazioniazienda_change", args=[self.b["azienda"].pk]))
        self.assertNotEqual(r.status_code, 200)
        r = self.client.get(reverse("ufficio:aziende_impostazioniazienda_changelist"))
        self.assertRedirects(
            r, reverse("ufficio:aziende_impostazioniazienda_change", args=[self.a["azienda"].pk]),
            fetch_redirect_response=False,
        )
        self.client.post(
            reverse("ufficio:aziende_impostazioniazienda_change", args=[self.b["azienda"].pk]),
            {"ragione_sociale": "Rubata", "colore_primario": "#000000", "colore_secondario": "#000000",
             "unita_abilitate": ["ore"]},
        )
        self.assertEqual(Azienda.objects.get(pk=self.b["azienda"].pk).ragione_sociale, "Azienda b")


class AccessiPerRuoloTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.a = crea_azienda_completa("a")
        cls.b = crea_azienda_completa("b")

    def test_operatore_e_caposquadra_non_entrano_in_ufficio(self):
        for chiave in ("operatore", "caposquadra"):
            with self.subTest(ruolo=chiave):
                self.client.force_login(self.a[chiave])
                r = self.client.get(reverse("ufficio:index"))
                self.assertEqual(r.status_code, 302)
                r = self.client.get(reverse("ufficio:anagrafiche_cliente_changelist"))
                self.assertEqual(r.status_code, 302)

    def test_titolare_non_entra_nel_superadmin(self):
        self.client.force_login(self.a["titolare"])
        r = self.client.get(reverse("superadmin:index"))
        self.assertEqual(r.status_code, 302)

    def test_superadmin_vede_tutte_le_aziende(self):
        admin = Utente.objects.create_superuser("abflow", "admin@abflow.it", "password-sicura-1")
        self.client.force_login(admin)
        r = self.client.get(reverse("superadmin:aziende_azienda_changelist"))
        self.assertContains(r, "Azienda a")
        self.assertContains(r, "Azienda b")
        r = self.client.get(reverse("ufficio:index"))
        self.assertEqual(r.status_code, 302)


class FileProtettiTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.a = crea_azienda_completa("a")
        cls.b = crea_azienda_completa("b")

    def test_foto_e_firme_di_altra_azienda_non_accessibili(self):
        self.client.force_login(self.a["titolare"])
        self.assertEqual(self.client.get(reverse("rapportini:file_foto", args=[self.a["foto"].pk])).status_code, 200)
        self.assertEqual(self.client.get(reverse("rapportini:file_foto", args=[self.b["foto"].pk])).status_code, 404)
        self.assertEqual(
            self.client.get(reverse("rapportini:file_firma", args=[self.a["rapportino"].pk])).status_code, 200)
        self.assertEqual(
            self.client.get(reverse("rapportini:file_firma", args=[self.b["rapportino"].pk])).status_code, 404)

    def test_operatore_vede_solo_le_foto_dei_propri_rapportini(self):
        self.client.force_login(self.a["operatore2"])
        self.assertEqual(self.client.get(reverse("rapportini:file_foto", args=[self.a["foto"].pk])).status_code, 404)
        self.client.force_login(self.a["operatore"])
        self.assertEqual(self.client.get(reverse("rapportini:file_foto", args=[self.a["foto"].pk])).status_code, 200)

    def test_anonimo_non_vede_file(self):
        r = self.client.get(reverse("rapportini:file_foto", args=[self.a["foto"].pk]))
        self.assertEqual(r.status_code, 302)


class AppOperatoriIsolamentoTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.a = crea_azienda_completa("a")
        cls.b = crea_azienda_completa("b")

    def test_home_operatore_mostra_solo_i_propri_rapportini(self):
        self.client.force_login(self.a["operatore"])
        r = self.client.get(reverse("pwa:home"))
        self.assertContains(r, "Cliente a")
        self.assertNotContains(r, "Cliente b")
        self.client.force_login(self.a["operatore2"])
        r = self.client.get(reverse("pwa:home"))
        self.assertNotContains(r, "Cliente a")

    def test_caposquadra_vede_quelli_della_squadra(self):
        self.client.force_login(self.a["caposquadra"])
        r = self.client.get(reverse("pwa:home"))
        self.assertContains(r, "Cliente a")
        self.assertNotContains(r, "Cliente b")
        self.assertEqual(Rapportino.tutti.count(), 2)
