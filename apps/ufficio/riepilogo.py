"""Riepilogo mensile per cliente e cantiere: ore per attività, ore dei mezzi, quantità e importo stimato."""
from collections import OrderedDict
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from django.db.models import Count, Sum

from apps.aziende.models import Unita
from apps.rapportini.models import Rapportino, RigaAttivita, RigaMezzo, Stato

NOMI_UNITA = dict(Unita.choices)
MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto",
        "settembre", "ottobre", "novembre", "dicembre"]
ZERO = Decimal("0")


@dataclass
class RigaRiepilogoAttivita:
    nome: str
    ore: Decimal
    tariffa: Decimal | None
    quantita: list = field(default_factory=list)  # [(quantità, unità)]

    @property
    def importo(self):
        return None if self.tariffa is None else (self.ore * self.tariffa).quantize(Decimal("0.01"))

    @property
    def quantita_testo(self):
        return "; ".join(f"{_num(q)} {NOMI_UNITA.get(u, u).lower()}" for q, u in self.quantita)


@dataclass
class RiepilogoCantiere:
    nome: str
    attivita: list = field(default_factory=list)
    mezzi: list = field(default_factory=list)  # [(nome, ore)]
    rapportini: int = 0

    @property
    def ore(self):
        return sum((a.ore for a in self.attivita), ZERO)

    @property
    def ore_mezzi(self):
        return sum((o for _, o in self.mezzi), ZERO)

    @property
    def importo(self):
        return sum((a.importo or ZERO for a in self.attivita), ZERO)


@dataclass
class RiepilogoCliente:
    nome: str
    cantieri: "OrderedDict[int, RiepilogoCantiere]" = field(default_factory=OrderedDict)

    @property
    def ore(self):
        return sum((c.ore for c in self.cantieri.values()), ZERO)

    @property
    def ore_mezzi(self):
        return sum((c.ore_mezzi for c in self.cantieri.values()), ZERO)

    @property
    def importo(self):
        return sum((c.importo for c in self.cantieri.values()), ZERO)

    @property
    def rapportini(self):
        return sum(c.rapportini for c in self.cantieri.values())


@dataclass
class Riepilogo:
    anno: int
    mese: int
    solo_approvati: bool
    clienti: "OrderedDict[int, RiepilogoCliente]" = field(default_factory=OrderedDict)

    @property
    def titolo(self):
        return f"{MESI[self.mese - 1].capitalize()} {self.anno}"

    @property
    def ore(self):
        return sum((c.ore for c in self.clienti.values()), ZERO)

    @property
    def ore_mezzi(self):
        return sum((c.ore_mezzi for c in self.clienti.values()), ZERO)

    @property
    def importo(self):
        return sum((c.importo for c in self.clienti.values()), ZERO)

    @property
    def rapportini(self):
        return sum(c.rapportini for c in self.clienti.values())


def _num(d):
    testo = f"{d:.2f}".rstrip("0").rstrip(".")
    return testo.replace(".", ",")


def calcola(anno, mese, cliente_id=None, cantiere_id=None, solo_approvati=False):
    stati = [Stato.APPROVATO] if solo_approvati else [Stato.INVIATO, Stato.APPROVATO]
    rapportini = Rapportino.objects.filter(data__year=anno, data__month=mese, stato__in=stati)
    if cliente_id:
        rapportini = rapportini.filter(cliente_id=cliente_id)
    if cantiere_id:
        rapportini = rapportini.filter(cantiere_id=cantiere_id)

    rip = Riepilogo(anno=anno, mese=mese, solo_approvati=solo_approvati)

    def cantiere(cl_id, cl_nome, ca_id, ca_nome):
        cliente = rip.clienti.setdefault(cl_id, RiepilogoCliente(nome=cl_nome))
        return cliente.cantieri.setdefault(ca_id, RiepilogoCantiere(nome=ca_nome))

    for r in (
        rapportini.values("cliente_id", "cliente__nome", "cantiere_id", "cantiere__nome", "cantiere__comune")
        .annotate(n=Count("id"))
        .order_by("cliente__nome", "cantiere__nome")
    ):
        nome_cantiere = r["cantiere__nome"] + (f" ({r['cantiere__comune']})" if r["cantiere__comune"] else "")
        cantiere(r["cliente_id"], r["cliente__nome"], r["cantiere_id"], nome_cantiere).rapportini = r["n"]

    righe = RigaAttivita.objects.filter(rapportino__in=rapportini)
    indice = {}
    for r in (
        righe.values("rapportino__cliente_id", "rapportino__cantiere_id", "attivita_id", "attivita__nome",
                     "attivita__tariffa_oraria")
        .annotate(ore=Sum("ore"))
        .order_by("attivita__nome")
    ):
        ca = rip.clienti[r["rapportino__cliente_id"]].cantieri[r["rapportino__cantiere_id"]]
        riga = RigaRiepilogoAttivita(nome=r["attivita__nome"], ore=r["ore"] or ZERO,
                                     tariffa=r["attivita__tariffa_oraria"])
        ca.attivita.append(riga)
        indice[(r["rapportino__cantiere_id"], r["attivita_id"])] = riga
    for r in (
        righe.filter(quantita__isnull=False)
        .values("rapportino__cantiere_id", "attivita_id", "unita")
        .annotate(q=Sum("quantita"))
        .order_by("unita")
    ):
        riga = indice.get((r["rapportino__cantiere_id"], r["attivita_id"]))
        if riga is not None and r["q"]:
            riga.quantita.append((r["q"], r["unita"]))

    for r in (
        RigaMezzo.objects.filter(rapportino__in=rapportini)
        .values("rapportino__cliente_id", "rapportino__cantiere_id", "mezzo__sigla", "mezzo__descrizione")
        .annotate(ore=Sum("ore"))
        .order_by("mezzo__sigla")
    ):
        ca = rip.clienti[r["rapportino__cliente_id"]].cantieri[r["rapportino__cantiere_id"]]
        nome = r["mezzo__sigla"] + (f" – {r['mezzo__descrizione']}" if r["mezzo__descrizione"] else "")
        ca.mezzi.append((nome, r["ore"] or ZERO))
    return rip


def mese_da_testo(testo, predefinito=None):
    """'2027-03' -> (2027, 3)."""
    try:
        anno, mese = (int(x) for x in str(testo).split("-")[:2])
        date(anno, mese, 1)
        return anno, mese
    except (ValueError, TypeError):
        oggi = predefinito or date.today()
        return oggi.year, oggi.month
