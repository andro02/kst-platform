from runs.models import PipelineRun


def activity(user) -> dict:
    """The person's runs that have not finished, and those that finished since they last looked."""
    mine = PipelineRun.objects.filter(owner=user)
    return {
        "active": mine.filter(status__in=PipelineRun.UNFINISHED).count(),
        "new": mine.filter(seen_at=None).exclude(status__in=PipelineRun.UNFINISHED).count(),
    }


def runs(request):
    """For the mark next to "Runs" in the menu."""
    user = getattr(request, "user", None)
    return {"run_activity": activity(user)} if user is not None and user.is_authenticated else {}
