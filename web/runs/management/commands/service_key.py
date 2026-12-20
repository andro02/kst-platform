"""Make a key for a service that reads every person's runs, such as the knowledge graph.

    python web/manage.py service_key                  # account "knowledge-graph"
    python web/manage.py service_key --name other-service

The account cannot sign in to the pages (it has no password) and may only read
runs, steps and datasets by id (permission runs.read_all). Running the command
again replaces the key.
"""

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.management.base import BaseCommand

from runs.models import ApiToken


class Command(BaseCommand):
    help = "Make (or replace) the key of a service account that may read every run by id."

    def add_arguments(self, parser):
        parser.add_argument("--name", default="knowledge-graph", help="the service account's username")

    def handle(self, *args, name: str, **options):
        user, created = get_user_model().objects.get_or_create(username=name)
        if created:
            user.set_unusable_password()
            user.save()
        user.user_permissions.add(Permission.objects.get(codename="read_all", content_type__app_label="runs"))
        key = ApiToken.issue(user).key
        self.stderr.write(f"Key for the service account '{name}' (send as Authorization: Token <key>):")
        self.stdout.write(key)
