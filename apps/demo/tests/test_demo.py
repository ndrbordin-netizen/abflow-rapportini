from io import StringIO

from django.core.management import CommandError, call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.aziende.contesto import contesto_azienda, senza_filtro_azienda
from apps.aziende.tests.fabbrica import crea_azienda_completa
from apps.anagrafiche.models import Attivita, Cantiere, Cliente, Mezzo
from apps.demo.dati import EMAIL_DEMO, NOME_AZIENDA_DEMO, azienda_demo, crea_demo
from apps.rapportini.models import Foto, Rapportino
from apps.utenti.models import Ruolo, Utente


class SeedDemoTest(TestCase):
    def test_seed_crea_i_dati_della_specifica(self):
        call_command("seed_demo", stdout=StringIO())
        az = azienda_demo()
        self.assertEqual(az.ragione_sociale, NOME_AZIENDA_DEMO)
        with contesto_azienda(az):
            self.assertEqual(Cliente.objects.count(), 6)
            self.assertEqual(Cantiere.objects.count(), 15)
            self.assertEqual(Attivita.objects.count(), 10)
            self.assertEqual(Mezzo.objects.count(), 6)
            self.assertEqual(Rapportino.objects.count(), 60)
            self.assertGreaterEqual(Rapportino.objects.values("stato").distinct().count(), 3)
            self.assertTrue(Foto.objects.exists())
        ruoli = sorted(Utente.objects.filter(azienda=az).values_list("ruolo", flat=True))
        self.assertEqual(ruoli, sorted([Ruolo.TITOLARE, Ruolo.CAPOSQUADRA] + [Ruolo.OPERATORE] * 3))
        self.assertTrue(Utente.objects.get(email="ufficio@demo.abflow.it").check_password("demo"))
        self.assertTrue(Utente.objects.get(email="operatore@demo.abflow.it").check_password("demo"))
        with self.assertRaises(CommandError):
            call_command("seed_demo", stdout=StringIO())

    def test_reset_rifiutato_senza_demo_mode(self):
        with self.assertRaises(CommandError):
            call_command("reset_demo", stdout=StringIO())

    @override_settings(DEMO_MODE=True)
    def test_reset_ricrea_la_demo_e_non_tocca_le_altre_aziende(self):
        altra = crea_azienda_completa("x")
        crea_demo(numero_rapportini=5, con_foto=False)
        vecchia = azienda_demo().pk
        with contesto_azienda(azienda_demo()):
            Cliente.objects.create(nome="Aggiunto da un visitatore")
        call_command("reset_demo", "--senza-foto", stdout=StringIO())
        nuova = azienda_demo()
        self.assertNotEqual(nuova.pk, vecchia)
        with contesto_azienda(nuova):
            self.assertFalse(Cliente.objects.filter(nome="Aggiunto da un visitatore").exists())
            self.assertEqual(Rapportino.objects.count(), 60)
        with senza_filtro_azienda():
            self.assertTrue(Rapportino.objects.filter(pk=altra["rapportino"].pk).exists())
            self.assertTrue(Cliente.objects.filter(pk=altra["cliente"].pk).exists())


class ModalitaDemoTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        crea_demo(numero_rapportini=5, con_foto=False)

    @override_settings(DEMO_MODE=True)
    def test_pagina_accesso_mostra_utenti_di_prova_e_banner(self):
        r = self.client.get(reverse("accedi"))
        self.assertContains(r, "ufficio@demo.abflow.it")
        self.assertContains(r, "operatore@demo.abflow.it")
        self.assertContains(r, "i dati vengono azzerati ogni notte")

    def test_fuori_demo_niente_utenti_di_prova(self):
        r = self.client.get(reverse("accedi"))
        self.assertNotContains(r, "ufficio@demo.abflow.it")
        self.assertNotContains(r, "Versione dimostrativa")

    @override_settings(DEMO_MODE=True)
    def test_banner_anche_nel_pannello_ufficio(self):
        self.client.force_login(Utente.objects.get(email=EMAIL_DEMO["titolare"]))
        self.assertContains(self.client.get(reverse("ufficio:index")), "Versione dimostrativa")

    @override_settings(DEMO_MODE=True)
    def test_account_di_prova_protetti(self):
        titolare = Utente.objects.get(email=EMAIL_DEMO["titolare"])
        operatore = Utente.objects.get(email=EMAIL_DEMO["operatore"])
        self.client.force_login(titolare)
        self.client.post(reverse("ufficio:auth_user_password_change", args=[operatore.pk]),
                         {"password1": "Rotta-123-xyz", "password2": "Rotta-123-xyz"})
        self.client.post(reverse("ufficio:utenti_utente_delete", args=[operatore.pk]), {"post": "yes"})
        self.client.post(reverse("ufficio:password_change"), {
            "old_password": "demo", "new_password1": "Rotta-123-xyz", "new_password2": "Rotta-123-xyz"})
        operatore.refresh_from_db()
        titolare.refresh_from_db()
        self.assertTrue(operatore.check_password("demo"))
        self.assertTrue(titolare.check_password("demo"))
        self.assertTrue(operatore.is_active)

    def test_accesso_demo_porta_alle_aree_giuste(self):
        self.client.post(reverse("accedi"), {"username": "ufficio@demo.abflow.it", "password": "demo"})
        self.assertRedirects(self.client.get(reverse("smista")), reverse("ufficio:index"))
        self.client.logout()
        self.client.post(reverse("accedi"), {"username": "operatore@demo.abflow.it", "password": "demo"})
        self.assertRedirects(self.client.get(reverse("smista")), reverse("pwa:home"))
