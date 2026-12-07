from io import StringIO
from datetime import datetime
from zoneinfo import ZoneInfo

from django.core.management import CommandError, call_command
from django.test import SimpleTestCase, TestCase, override_settings

from apps.aziende.tests.fabbrica import crea_azienda_completa
from apps.demo.dati import azienda_demo

from apps.demo.management.commands.cron_demo import leggi_ora, prossima_esecuzione

ROMA = ZoneInfo("Europe/Rome")


class ProssimaEsecuzioneTest(SimpleTestCase):
    def test_stessa_notte_se_non_ancora_passata(self):
        adesso = datetime(2026, 12, 7, 1, 30, tzinfo=ROMA)
        self.assertEqual(prossima_esecuzione(adesso, 3, 0), datetime(2026, 12, 7, 3, 0, tzinfo=ROMA))

    def test_notte_dopo_se_gia_passata(self):
        adesso = datetime(2026, 12, 7, 3, 0, tzinfo=ROMA)
        self.assertEqual(prossima_esecuzione(adesso, 3, 0), datetime(2026, 12, 8, 3, 0, tzinfo=ROMA))

    def test_resta_alle_tre_con_ora_legale_e_solare(self):
        # Notte del cambio a ora legale (29/3/2026) e a ora solare (25/10/2026).
        legale = prossima_esecuzione(datetime(2026, 3, 28, 12, 0, tzinfo=ROMA), 3, 0)
        solare = prossima_esecuzione(datetime(2026, 10, 24, 12, 0, tzinfo=ROMA), 3, 0)
        self.assertEqual((legale.hour, legale.utcoffset().total_seconds()), (3, 7200))
        self.assertEqual((solare.hour, solare.utcoffset().total_seconds()), (3, 3600))

    def test_ora_non_valida(self):
        self.assertEqual(leggi_ora("03:00"), (3, 0))
        for testo in ("3", "25:00", "aa:bb"):
            with self.assertRaises(CommandError):
                leggi_ora(testo)

    @override_settings(DEMO_MODE=False)
    def test_non_parte_senza_demo_mode(self):
        with self.assertRaises(CommandError):
            call_command("cron_demo")


class SeedSeVuotoTest(TestCase):
    def test_crea_solo_a_database_vuoto(self):
        crea_azienda_completa("A")
        uscita = StringIO()
        call_command("seed_demo", "--se-vuoto", "--senza-foto", stdout=uscita)
        self.assertIsNone(azienda_demo())
        self.assertIn("già dati", uscita.getvalue())

    def test_database_vuoto_crea_la_demo(self):
        call_command("seed_demo", "--se-vuoto", "--senza-foto", "--rapportini", "5", stdout=StringIO())
        self.assertIsNotNone(azienda_demo())
