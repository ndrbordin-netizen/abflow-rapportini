from django.contrib.auth import views as auth_views
from django.urls import include, path

from apps.ufficio.sito import sito_superadmin, sito_ufficio
from apps.utenti import views as utenti_views

urlpatterns = [
    path("", utenti_views.smista, name="smista"),
    path("accedi/", utenti_views.Accedi.as_view(), name="accedi"),
    path("esci/", auth_views.LogoutView.as_view(), name="esci"),
    path("ufficio/", include("apps.ufficio.urls")),
    path("ufficio/", sito_ufficio.urls),
    path("superadmin/", sito_superadmin.urls),
    path("", include("apps.rapportini.urls")),
    path("", include("apps.pwa.urls")),
]
