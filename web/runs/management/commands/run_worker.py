"""Run the pipelines people start on the site, so that no page has to wait for them.

    python web/manage.py run_worker              # 3 pipelines at a time, until stopped
    python web/manage.py run_worker --reload     # and start again when the code changes

Run one worker: when it starts, it takes over every run that was left in the middle.
"""

import threading
import time

from django.core.management.base import BaseCommand
from django.db import DatabaseError, close_old_connections
from django.utils import autoreload

from runs import services

WAIT_SECONDS = 1


class Command(BaseCommand):
    help = "Run queued pipelines."

    def add_arguments(self, parser):
        parser.add_argument("--at-once", type=int, default=3, help="pipelines at a time (default 3)")
        parser.add_argument("--reload", action="store_true", help="start again when the code changes (development)")

    def handle(self, *args, **options):
        if options["reload"]:
            autoreload.run_with_reloader(self.work, options["at_once"])
        else:
            self.work(options["at_once"])

    def work(self, at_once: int) -> None:
        while True:
            try:
                left = services.requeue_interrupted()
                break
            except DatabaseError as error:      # e.g. new code before its migration
                self.stderr.write(f"The database is not ready: {error}")
                time.sleep(5)
        self.stdout.write(f"Waiting for pipelines, {at_once} at a time." + (f" {left} start again." if left else ""))
        for _ in range(at_once - 1):
            threading.Thread(target=self.serve, daemon=True).start()
        self.serve()

    def serve(self) -> None:
        while True:
            try:
                close_old_connections()
                claimed = services.claim()
                if claimed is None:
                    time.sleep(WAIT_SECONDS)
                    continue
                services.execute(claimed)
                self.stdout.write(f"{claimed.pk} {claimed.status} in {claimed.seconds()} s")
            except Exception as error:          # one bad run must not stop the others
                self.stderr.write(f"Error: {error!r}")
                time.sleep(5)
