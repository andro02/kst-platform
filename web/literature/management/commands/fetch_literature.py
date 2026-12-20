"""Fetch new publications for every active topic.

    python web/manage.py fetch_literature                 # once
    python web/manage.py fetch_literature --every 12      # keep fetching every 12 hours
    python web/manage.py fetch_literature --source arxiv  # one source only
"""

import time

from django.core.management.base import BaseCommand

from literature.fetching import update
from literature.sources import SOURCES


class Command(BaseCommand):
    help = "Fetch new publications on the followed topics from OpenAlex and arXiv."

    def add_arguments(self, parser):
        parser.add_argument("--source", action="append", choices=sorted(SOURCES), help="only this source")
        parser.add_argument("--every", type=float, metavar="HOURS", help="repeat every HOURS hours")

    def handle(self, *args, source=None, every=None, **options):
        while True:
            summary = update(sources=source)
            for fetch in summary.fetches:
                outcome = f"error: {fetch.error}" if fetch.error else f"{fetch.found} found, {fetch.new} new"
                self.stdout.write(f"{fetch.source:9} {fetch.topic.name}: {outcome}")
            self.stdout.write(f"{summary.new} new publications.")
            if not every:
                return
            time.sleep(every * 3600)
