from django.test import TestCase, override_settings


class SaluteTest(TestCase):
    @override_settings(ALLOWED_HOSTS=["rapportini.abflow.it"], SECURE_SSL_REDIRECT=True)
    def test_salute_risponde_senza_https_e_con_qualsiasi_dominio(self):
        r = self.client.get("/salute/", HTTP_HOST="10.0.0.5:10000")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.content, b"ok")

    @override_settings(ALLOWED_HOSTS=["rapportini.abflow.it"], SECURE_SSL_REDIRECT=True)
    def test_health_per_coolify(self):
        r = self.client.get("/health/", HTTP_HOST="localhost:8000")
        self.assertEqual(r.status_code, 200)

    @override_settings(ALLOWED_HOSTS=["rapportini.abflow.it"], SECURE_SSL_REDIRECT=True)
    def test_le_altre_pagine_passano_a_https(self):
        r = self.client.get("/accedi/", HTTP_HOST="rapportini.abflow.it")
        self.assertEqual(r.status_code, 301)
        self.assertTrue(r["Location"].startswith("https://"))
