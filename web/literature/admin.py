from django.contrib import admin

from .models import Fetch, Publication, Topic


@admin.register(Topic)
class TopicAdmin(admin.ModelAdmin):
    list_display = ("name", "query", "active")


@admin.register(Publication)
class PublicationAdmin(admin.ModelAdmin):
    list_display = ("title", "published", "source", "venue")
    search_fields = ("title", "doi")
    list_filter = ("source", "topics")


@admin.register(Fetch)
class FetchAdmin(admin.ModelAdmin):
    list_display = ("started_at", "source", "topic", "found", "new", "error")
