from django.urls import path

from . import views

app_name = "graph"

urlpatterns = [
    path("", views.structures, name="structures"),
    path("compare", views.compare, name="compare"),
    path("structures/<str:structure_id>", views.structure, name="structure"),
    path("structures/<str:structure_id>/use", views.use, name="use"),
    path("structures/<str:structure_id>/export", views.download, name="download"),
    path("structures/<str:structure_id>/provenance", views.download_provenance, name="provenance"),
    path("competencies/<str:scheme_id>", views.competencies, name="competencies"),
    path("responses/<uuid:dataset_id>", views.responses, name="responses"),
    path("runs/<uuid:run_id>/steps/<str:step_id>/send", views.send_step, name="send_step"),
]
