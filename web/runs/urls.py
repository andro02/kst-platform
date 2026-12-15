from django.urls import path

from . import views

urlpatterns = [
    path("catalogue", views.catalogue),
    path("analyses/<str:analysis_id>", views.analysis_detail),
    path("datasets", views.datasets),
    path("datasets/<str:dataset_id>", views.dataset_detail),
    path("datasets/<str:dataset_id>/content", views.dataset_content),
    path("pipelines/options", views.pipeline_options),
    path("pipelines/check", views.pipeline_check),
    path("runs", views.runs),
    path("runs/<str:run_id>", views.run_detail),
    path("runs/<str:run_id>/steps/<str:step_id>", views.step_detail),
]
