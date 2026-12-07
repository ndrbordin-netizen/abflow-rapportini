from django.conf import settings


def azienda(request):
    az = getattr(request, "azienda", None)
    return {
        "azienda": az,
        "colore_primario": az.colore_primario if az else "#1B2A41",
        "colore_secondario": az.colore_secondario if az else "#C2571A",
        "DEMO_MODE": settings.DEMO_MODE,
    }
