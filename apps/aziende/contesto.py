"""Azienda corrente della richiesta (o del comando) in corso.

Il middleware imposta l'azienda dell'utente collegato; i manager dei modelli
la usano per filtrare ogni query. Se nessuna azienda è impostata, i manager
restituiscono un elenco vuoto: in caso di dubbio non si mostra nulla.
"""
from contextlib import contextmanager
from contextvars import ContextVar

_azienda_corrente = ContextVar("azienda_corrente", default=None)
_senza_filtro = ContextVar("senza_filtro", default=False)


def azienda_corrente():
    return _azienda_corrente.get()


def azienda_corrente_id():
    azienda = _azienda_corrente.get()
    return azienda.pk if azienda is not None else None


def filtro_disattivato():
    return _senza_filtro.get()


@contextmanager
def contesto_azienda(azienda):
    """Esegue il blocco come se l'utente appartenesse ad `azienda`."""
    token_azienda = _azienda_corrente.set(azienda)
    token_filtro = _senza_filtro.set(False)
    try:
        yield azienda
    finally:
        _senza_filtro.reset(token_filtro)
        _azienda_corrente.reset(token_azienda)


@contextmanager
def senza_filtro_azienda():
    """Disattiva il filtro: solo per superadmin AB Flow e comandi di sistema."""
    token_azienda = _azienda_corrente.set(None)
    token_filtro = _senza_filtro.set(True)
    try:
        yield
    finally:
        _senza_filtro.reset(token_filtro)
        _azienda_corrente.reset(token_azienda)
