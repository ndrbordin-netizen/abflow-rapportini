from django.urls import path

from . import views

app_name = "pwa"
urlpatterns = [
    path("app/", views.home, name="home"),
    path("app/nuovo/", views.nuovo, name="nuovo"),
    path("app/rapportini/<int:pk>/", views.dettaglio, name="dettaglio"),
    path("app/rapportini/<int:pk>/modifica/", views.modifica, name="modifica"),
    path("app/offline/", views.offline, name="offline"),
    path("manifest.webmanifest", views.manifest, name="manifest"),
    path("sw.js", views.service_worker, name="service_worker"),
]
