from django.urls import path

from . import views

app_name = "ui"

urlpatterns = [
    path("", views.home, name="home"),
    path("pipelines/new", views.builder, name="builder"),
    path("data", views.datasets, name="datasets"),
    path("runs", views.runs, name="runs"),
    path("runs/<uuid:run_id>", views.run_detail, name="run"),
]
