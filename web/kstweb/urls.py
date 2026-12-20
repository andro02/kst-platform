from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("runs.urls")),
    path("graph/", include("graph.urls")),
    path("", include("ui.urls")),
]
