from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

app_name = "ui"

urlpatterns = [
    path("", views.home, name="home"),
    path("pipelines/new", views.builder, name="builder"),
    path("pipelines/saved", views.saved_pipelines, name="saved"),
    path("pipelines/saved/<uuid:pipeline_id>/delete", views.delete_saved_pipeline, name="delete_saved"),
    path("data", views.datasets, name="datasets"),
    path("data/<uuid:dataset_id>", views.dataset_detail, name="dataset"),
    path("data/<uuid:dataset_id>/file", views.dataset_file, name="dataset_file"),
    path("data/<uuid:dataset_id>/labels/remove", views.remove_labels, name="remove_labels"),
    path("runs", views.runs, name="runs"),
    path("runs/activity", views.run_activity, name="run_activity"),
    path("runs/<uuid:run_id>/steps/<str:step_id>/students.csv", views.students_file, name="students_file"),
    path("runs/<uuid:run_id>", views.run_detail, name="run"),
    path("runs/<uuid:run_id>/save", views.save_run_pipeline, name="save_run"),
    path("account", views.account, name="account"),
    path("account/sign-in", auth_views.LoginView.as_view(template_name="ui/login.html",
                                                         redirect_authenticated_user=True), name="login"),
    path("account/sign-out", auth_views.LogoutView.as_view(), name="logout"),
    path("account/new", views.register, name="register"),
]
