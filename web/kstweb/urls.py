from django.contrib import admin
from django.urls import include, path

from literature import views as literature_views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/literature", literature_views.api_publications),
    path("api/", include("runs.urls")),
    path("literature/", include("literature.urls")),
    path("graph/", include("graph.urls")),
    path("", include("ui.urls")),
]
