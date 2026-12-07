from django.urls import path

from . import views

app_name = "rapportini"
urlpatterns = [
    path("file/foto/<int:pk>/", views.file_foto, name="file_foto"),
    path("file/firma/<int:pk>/", views.file_firma, name="file_firma"),
    path("file/logo/", views.file_logo, name="file_logo"),
]
