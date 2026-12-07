"""Isolamento dei dati tra aziende a livello di modelli e manager."""
import uuid
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import TestCase

from apps.anagrafiche.models import Attivita, Cantiere, Cliente, Mezzo
from apps.aziende.contesto import contesto_azienda, senza_filtro_azienda
from apps.aziende.models import ErroreAzienda
from apps.rapportini import servizi
from apps.rapportini.models import (
    Foto, Rapportino, RegistroModifica, RigaAttivita, RigaMateriale, RigaMezzo, RigaOperatore,
)
from apps.utenti.models import Squadra, Utente

from .fabbrica import crea_azienda_completa

MODELLI_AZIENDA = {
    Squadra: "squadra",
    Cliente: "cliente",
    Cantiere: "cantiere",
    Attivita: "attivita",
    Mezzo: "mezzo",
    Rapportino: "rapportino",
    RigaAttivita: "riga_attivita",
    RigaOperatore: "riga_operatore",
    RigaMezzo: "riga_mezzo",
    RigaMateriale: "riga_materiale",
    Foto: "foto",
    RegistroModifica: "registro",
}


class IsolamentoManagerTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.a = crea_azienda_completa("a")
        cls.b = crea_azienda_completa("b")

    def test_ogni_modello_mostra_solo_i_dati_della_propria_azienda(self):
        for modello, chiave in MODELLI_AZIENDA.items():
            with self.subTest(modello=modello.__name__):
                with contesto_azienda(self.a["azienda"]):
                    pks = set(modello.objects.values_list("pk", flat=True))
                self.assertIn(self.a[chiave].pk, pks)
                self.assertNotIn(self.b[chiave].pk, pks)

    def test_get_su_un_record_di_altra_azienda_non_lo_trova(self):
        for modello, chiave in MODELLI_AZIENDA.items():
            with self.subTest(modello=modello.__name__):
                with contesto_azienda(self.a["azienda"]), self.assertRaises(modello.DoesNotExist):
                    modello.objects.get(pk=self.b[chiave].pk)

    def test_senza_azienda_non_si_vede_nulla(self):
        for modello in MODELLI_AZIENDA:
            with self.subTest(modello=modello.__name__):
                self.assertEqual(modello.objects.count(), 0)
        self.assertEqual(Utente.objects.nella_azienda().count(), 0)

    def test_superadmin_senza_filtro_vede_tutto(self):
        with senza_filtro_azienda():
            self.assertEqual(Cliente.objects.count(), 2)
            self.assertEqual(Rapportino.objects.count(), 2)

    def test_utenti_nella_azienda(self):
        with contesto_azienda(self.a["azienda"]):
            pks = set(Utente.objects.nella_azienda().values_list("pk", flat=True))
        self.assertIn(self.a["operatore"].pk, pks)
        self.assertNotIn(self.b["operatore"].pk, pks)

    def test_relazioni_inverse_restano_nella_azienda(self):
        with contesto_azienda(self.a["azienda"]):
            self.assertEqual(list(self.a["cliente"].cantieri.all()), [self.a["cantiere"]])
            self.assertEqual(self.a["rapportino"].righe_attivita.count(), 1)

    def test_aggregazioni_e_ricerche_non_superano_il_confine(self):
        with contesto_azienda(self.a["azienda"]):
            self.assertFalse(Rapportino.objects.filter(note__icontains="segrete b").exists())
            self.assertEqual(RigaAttivita.objects.filter(rapportino__cliente__nome__startswith="Cliente").count(), 1)


class ScritturaTraAziendeTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.a = crea_azienda_completa("a")
        cls.b = crea_azienda_completa("b")

    def test_non_si_salva_un_record_di_altra_azienda(self):
        cliente_b = Cliente.tutti.get(pk=self.b["cliente"].pk)
        cliente_b.nome = "Manomesso"
        with contesto_azienda(self.a["azienda"]), self.assertRaises(ErroreAzienda):
            cliente_b.save()
        self.assertEqual(Cliente.tutti.get(pk=cliente_b.pk).nome, "Cliente b")

    def test_non_si_cancella_un_record_di_altra_azienda(self):
        mezzo_b = Mezzo.tutti.get(pk=self.b["mezzo"].pk)
        with contesto_azienda(self.a["azienda"]), self.assertRaises(ErroreAzienda):
            mezzo_b.delete()
        self.assertTrue(Mezzo.tutti.filter(pk=mezzo_b.pk).exists())

    def test_non_si_salva_una_riga_su_rapportino_di_altra_azienda(self):
        with contesto_azienda(self.a["azienda"]), self.assertRaises(ErroreAzienda):
            RigaMateriale.objects.create(rapportino=self.b["rapportino"], descrizione="intruso")

    def test_nuovo_record_prende_l_azienda_corrente(self):
        with contesto_azienda(self.a["azienda"]):
            c = Cliente.objects.create(nome="Nuovo")
        self.assertEqual(c.azienda_id, self.a["azienda"].pk)

    def test_senza_azienda_non_si_crea_nulla(self):
        with self.assertRaises(ErroreAzienda):
            Cliente.objects.create(nome="Orfano")

    def test_collegamenti_ad_altra_azienda_rifiutati(self):
        a, b = self.a, self.b
        casi = [
            ("cantiere con cliente di B", lambda: Cantiere(cliente=b["cliente"], nome="X")),
            ("rapportino con cliente di B", lambda: Rapportino(
                data=a["rapportino"].data, cliente=b["cliente"], cantiere=b["cantiere"], compilato_da=a["operatore"])),
            ("rapportino con cantiere di B", lambda: Rapportino(
                data=a["rapportino"].data, cliente=a["cliente"], cantiere=b["cantiere"], compilato_da=a["operatore"])),
            ("rapportino compilato da utente di B", lambda: Rapportino(
                data=a["rapportino"].data, cliente=a["cliente"], cantiere=a["cantiere"], compilato_da=b["operatore"])),
            ("riga con attività di B", lambda: RigaAttivita(
                rapportino=a["rapportino"], attivita=b["attivita"], ore=Decimal("1"))),
            ("riga con operatore di B", lambda: RigaOperatore(
                rapportino=a["rapportino"], operatore=b["operatore"], ore=Decimal("1"))),
            ("riga con mezzo di B", lambda: RigaMezzo(rapportino=a["rapportino"], mezzo=b["mezzo"], ore=Decimal("1"))),
            ("squadra con caposquadra di B", lambda: Squadra(nome="X", caposquadra=b["caposquadra"])),
        ]
        for descrizione, costruisci in casi:
            with self.subTest(descrizione):
                with contesto_azienda(a["azienda"]):
                    oggetto = costruisci()
                    with self.assertRaises(ValidationError):
                        oggetto.full_clean()
                    with self.assertRaises(ErroreAzienda):
                        oggetto.save()

    def test_utente_con_squadra_di_altra_azienda_rifiutato(self):
        operatore = Utente.objects.get(pk=self.a["operatore"].pk)
        operatore.squadra = self.b["squadra"]
        with self.assertRaises(ValidationError):
            operatore.full_clean()


class NumerazioneTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.a = crea_azienda_completa("a")
        cls.b = crea_azienda_completa("b")

    def test_numerazione_separata_per_azienda_e_assegnata_all_invio(self):
        with contesto_azienda(self.a["azienda"]):
            r = Rapportino.objects.get(pk=self.a["rapportino"].pk)
            self.assertEqual(r.numero, "bozza")
            servizi.invia(r)
            self.assertEqual(r.numero, f"{r.data.year}/0001")
            altro = Rapportino.objects.create(
                data=r.data, cliente=r.cliente, cantiere=r.cantiere, compilato_da=r.compilato_da
            )
            RigaAttivita.objects.create(rapportino=altro, attivita=self.a["attivita"], ore=Decimal("1"))
            servizi.invia(altro)
            self.assertEqual(altro.progressivo, 2)
        with contesto_azienda(self.b["azienda"]):
            rb = Rapportino.objects.get(pk=self.b["rapportino"].pk)
            servizi.invia(rb)
            self.assertEqual(rb.numero, f"{rb.data.year}/0001")

    def test_stesso_uuid_client_ammesso_in_aziende_diverse(self):
        u = uuid.uuid4()
        for d in (self.a, self.b):
            with contesto_azienda(d["azienda"]):
                Rapportino.objects.create(
                    data=d["rapportino"].data, cliente=d["cliente"], cantiere=d["cantiere"],
                    compilato_da=d["operatore"], uuid_client=u,
                )
        with senza_filtro_azienda():
            self.assertEqual(Rapportino.objects.filter(uuid_client=u).count(), 2)
