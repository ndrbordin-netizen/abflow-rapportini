"""Esportazioni: Excel (openpyxl) del riepilogo e dell'elenco, PDF (WeasyPrint) del singolo rapportino."""
import base64
import io

from django.conf import settings
from django.http import HttpResponse
from django.template.loader import render_to_string
from django.utils import timezone
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from PIL import Image

FORMATO_ORE = '#,##0.00'
FORMATO_EURO = '#,##0.00 "€"'
FORMATO_DATA = "DD/MM/YYYY"
TIPO_XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _stile_intestazione(ws, riga, colore):
    colore = colore.lstrip("#")
    for cella in ws[riga]:
        cella.font = Font(bold=True, color="FFFFFF")
        cella.fill = PatternFill("solid", fgColor=colore)
        cella.alignment = Alignment(vertical="center", wrap_text=True)


def _larghezze(ws, larghezze):
    for i, w in enumerate(larghezze, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w


def _risposta_excel(wb, nome_file):
    buffer = io.BytesIO()
    wb.save(buffer)
    risposta = HttpResponse(buffer.getvalue(), content_type=TIPO_XLSX)
    risposta["Content-Disposition"] = f'attachment; filename="{nome_file}"'
    return risposta


def excel_riepilogo(riepilogo, azienda):
    wb = Workbook()
    ws = wb.active
    ws.title = "Riepilogo"
    ws.append([f"{azienda.ragione_sociale} – Riepilogo {riepilogo.titolo}"])
    ws["A1"].font = Font(bold=True, size=14)
    ws.append(["Solo rapportini approvati" if riepilogo.solo_approvati else "Rapportini inviati e approvati"])
    ws.append([])
    ws.append(["Cliente", "Cantiere / appezzamento", "Voce", "Tipo", "Ore", "Quantità", "Tariffa oraria", "Importo stimato"])
    _stile_intestazione(ws, 4, azienda.colore_primario)
    grassetto = Font(bold=True)
    linea = Border(top=Side(style="thin"))
    for cliente in riepilogo.clienti.values():
        for cantiere in cliente.cantieri.values():
            for a in cantiere.attivita:
                ws.append([cliente.nome, cantiere.nome, a.nome, "Attività", a.ore, a.quantita_testo,
                           a.tariffa, a.importo])
            for nome, ore in cantiere.mezzi:
                ws.append([cliente.nome, cantiere.nome, nome, "Mezzo", ore, "", None, None])
            ws.append([cliente.nome, cantiere.nome, f"Totale cantiere ({cantiere.rapportini} rapportini)", "",
                       cantiere.ore, f"mezzi: {cantiere.ore_mezzi} h", None, cantiere.importo])
            for c in ws[ws.max_row]:
                c.font = grassetto
        ws.append([cliente.nome, "", "Totale cliente", "", cliente.ore, f"mezzi: {cliente.ore_mezzi} h", None,
                   cliente.importo])
        for c in ws[ws.max_row]:
            c.font = grassetto
            c.border = linea
    ws.append([])
    ws.append(["TOTALE", "", f"{riepilogo.rapportini} rapportini", "", riepilogo.ore,
               f"mezzi: {riepilogo.ore_mezzi} h", None, riepilogo.importo])
    for c in ws[ws.max_row]:
        c.font = Font(bold=True, size=12)
    for riga in ws.iter_rows(min_row=5):
        riga[4].number_format = FORMATO_ORE
        riga[6].number_format = FORMATO_EURO
        riga[7].number_format = FORMATO_EURO
    _larghezze(ws, [28, 32, 36, 10, 10, 24, 14, 16])
    ws.freeze_panes = "A5"
    return _risposta_excel(wb, f"riepilogo-{riepilogo.anno}-{riepilogo.mese:02d}.xlsx")


def excel_elenco(queryset, azienda):
    wb = Workbook()
    ws = wb.active
    ws.title = "Rapportini"
    intestazione = ["Numero", "Data", "Cliente", "Cantiere / appezzamento", "Compilato da", "Stato",
                    "Attività", "Ore attività", "Operatori", "Mezzi", "Materiali", "Note", "Firmato da",
                    "Inviato il", "Approvato il"]
    ws.append(intestazione)
    _stile_intestazione(ws, 1, azienda.colore_primario)
    qs = queryset.select_related("cliente", "cantiere", "compilato_da").prefetch_related(
        "righe_attivita__attivita", "righe_operatori__operatore", "righe_mezzi__mezzo", "righe_materiali"
    )
    def locale(dt):
        return timezone.localtime(dt).replace(tzinfo=None) if dt else None

    for r in qs:
        attivita = r.righe_attivita.all()
        ws.append([
            r.numero if r.progressivo else "bozza",
            r.data,
            r.cliente.nome,
            str(r.cantiere),
            str(r.compilato_da),
            r.get_stato_display(),
            "; ".join(f"{a.attivita.nome} {a.ore} h" for a in attivita),
            float(sum(a.ore for a in attivita)),
            "; ".join(f"{o.operatore} {o.ore} h" for o in r.righe_operatori.all()),
            "; ".join(f"{m.mezzo.sigla} {m.ore} h" for m in r.righe_mezzi.all()),
            "; ".join(f"{m.descrizione} {m.quantita or ''} {m.unita}".strip() for m in r.righe_materiali.all()),
            r.note,
            r.firma_nome,
            locale(r.inviato_il),
            locale(r.approvato_il),
        ])
    for riga in ws.iter_rows(min_row=2):
        riga[1].number_format = FORMATO_DATA
        riga[7].number_format = FORMATO_ORE
        riga[13].number_format = "DD/MM/YYYY HH:MM"
        riga[14].number_format = "DD/MM/YYYY HH:MM"
    _larghezze(ws, [11, 11, 26, 28, 20, 13, 40, 11, 32, 24, 24, 40, 18, 16, 16])
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    return _risposta_excel(wb, f"rapportini-{timezone.localdate():%Y%m%d}.xlsx")


# ---------------------------------------------------------------- PDF
def _immagine_data_uri(campo_file, lato_max=None, formato="JPEG"):
    if not campo_file:
        return None
    try:
        with campo_file.open("rb") as f:
            img = Image.open(io.BytesIO(f.read()))
            img.load()
    except (OSError, ValueError):
        return None
    if lato_max:
        img.thumbnail((lato_max, lato_max))
    if formato == "JPEG" and img.mode not in ("RGB", "L"):
        sfondo = Image.new("RGB", img.size, "white")
        sfondo.paste(img, mask=img.split()[-1] if img.mode in ("RGBA", "LA") else None)
        img = sfondo
    buffer = io.BytesIO()
    img.save(buffer, formato, quality=80) if formato == "JPEG" else img.save(buffer, formato)
    mime = "image/jpeg" if formato == "JPEG" else "image/png"
    return f"data:{mime};base64,{base64.b64encode(buffer.getvalue()).decode()}"


def pdf_rapportino(rapportino):
    from weasyprint import HTML

    azienda = rapportino.azienda
    contesto = {
        "r": rapportino,
        "azienda": azienda,
        "logo": _immagine_data_uri(azienda.logo, 600, "PNG"),
        "firma": _immagine_data_uri(rapportino.firma_immagine, 900, "PNG"),
        "foto": [u for u in (_immagine_data_uri(f.file, 700) for f in rapportino.foto.all()) if u],
        "righe_attivita": rapportino.righe_attivita.select_related("attivita"),
        "righe_operatori": rapportino.righe_operatori.select_related("operatore"),
        "righe_mezzi": rapportino.righe_mezzi.select_related("mezzo"),
        "righe_materiali": rapportino.righe_materiali.all(),
        "generato_il": timezone.localtime(),
    }
    html = render_to_string("ufficio/pdf_rapportino.html", contesto)
    return HTML(string=html, base_url=str(settings.BASE_DIR / "static")).write_pdf()


def risposta_pdf(rapportino, scarica=False):
    pdf = pdf_rapportino(rapportino)
    nome = f"rapportino-{rapportino.numero.replace('/', '-')}.pdf"
    risposta = HttpResponse(pdf, content_type="application/pdf")
    risposta["Content-Disposition"] = f'{"attachment" if scarica else "inline"}; filename="{nome}"'
    return risposta
