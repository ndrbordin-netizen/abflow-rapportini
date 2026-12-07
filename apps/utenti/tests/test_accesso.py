from django.test import TestCase, override_settings
from django.urls import reverse

from apps.aziende.tests.fabbrica import crea_azienda_completa


class AccessoTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.a = crea_azienda_completa("a")

    def _accedi(self, username, password="password-sicura-1"):
        return self.client.post(reverse("accedi"), {"username": username, "password": password})

    def test_accesso_con_email(self):
        r = self._accedi("Operatore@A.it")
        self.assertRedirects(r, reverse("smista"), fetch_redirect_response=False)
        self.assertRedirects(self.client.get(reverse("smista")), reverse("pwa:home"))

    def test_accesso_con_nome_utente(self):
        r = self._accedi("titolare_a")
        self.assertEqual(r.status_code, 302)
        self.assertRedirects(self.client.get(reverse("smista")), reverse("ufficio:index"))

    def test_password_errata(self):
        r = self._accedi("operatore@a.it", "sbagliata")
        self.assertContains(r, "non corretti")

    def test_azienda_disattivata_non_accede(self):
        azienda = self.a["azienda"]
        azienda.attiva = False
        azienda.save()
        r = self._accedi("operatore@a.it")
        self.assertEqual(r.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_pagina_di_accesso_in_italiano(self):
        r = self.client.get(reverse("accedi"))
        self.assertContains(r, "Email o nome utente")
        self.assertContains(r, 'lang="it"')

    @override_settings(AXES_ENABLED=True)
    def test_blocco_dopo_10_tentativi_falliti(self):
        for _ in range(10):
            self._accedi("operatore@a.it", "sbagliata")
        r = self._accedi("operatore@a.it")  # anche la password giusta ora è rifiutata
        self.assertContains(r, "Accesso bloccato", status_code=429)
        self.assertNotIn("_auth_user_id", self.client.session)
