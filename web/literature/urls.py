from django.urls import path

from . import views

app_name = "literature"

urlpatterns = [
    path("", views.publications, name="publications"),
    path("check", views.check, name="check"),
    path("topics", views.add_topic, name="add_topic"),
    path("topics/<int:topic_id>/toggle", views.toggle_topic, name="toggle_topic"),
]
