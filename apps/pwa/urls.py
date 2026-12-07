from django.urls import path

from . import views

app_name = "pwa"
urlpatterns = [
    path("app/", views.home, name="home"),
]
