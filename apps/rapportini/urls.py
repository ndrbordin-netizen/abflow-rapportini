from django.urls import path

from . import api, views

app_name = "rapportini"
urlpatterns = [
    path("api/csrf/", api.csrf, name="api_csrf"),
    path("api/rapportini/", api.salva, name="api_salva"),
    path("file/foto/<int:pk>/", views.file_foto, name="file_foto"),
    path("file/firma/<int:pk>/", views.file_firma, name="file_firma"),
    path("file/logo/", views.file_logo, name="file_logo"),
]
