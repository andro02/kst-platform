from django import template

register = template.Library()


@register.filter
def dashed(value) -> str:
    """daks.iita -> daks-iita, for suggested structure ids."""
    return str(value).replace(".", "-").replace("_", "-")



@register.simple_tag
def sent_to_graph(step):
    """The id the graph gave this step, or None if it was not sent."""
    from graph.models import SentStep

    found = SentStep.objects.filter(step=step).first()
    return found.structure_id if found else None


@register.simple_tag
def relation_in_graph(run, step):
    """For a step built from a relation of an earlier step: that step's id in the graph, if sent."""
    from graph.models import SentStep

    spec_step = next((s for s in run.spec.get("steps", []) if s.get("id") == step.step_id), {})
    source = (spec_step.get("inputs") or {}).get("relation", "")
    if not source or source.startswith("data."):
        return ""
    found = SentStep.objects.filter(step__pipeline=run, step__step_id=source).first()
    return found.structure_id if found else ""


@register.filter
def plain_math(value) -> str:
    from graph.reading import plain_math as to_text

    return to_text(value)


@register.filter
def web_url(value) -> str:
    """An address from the graph's data, only if a browser may safely follow it."""
    return value if str(value or "").startswith(("https://", "http://")) else ""
