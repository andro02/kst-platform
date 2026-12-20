from django import template

register = template.Library()


@register.filter
def short_hash(value: str) -> str:
    return (value or "")[:10]


@register.filter
def item_list(values) -> str:
    return ", ".join(values) if values else "none"


@register.filter
def get(mapping, key):
    return mapping.get(key) if hasattr(mapping, "get") else None


@register.filter
def number(value, digits: int = 3) -> str:
    if value is None:
        return "–"
    if isinstance(value, float):
        return f"{value:.{digits}f}"
    return str(value)


@register.filter
def percent(value) -> str:
    return "–" if value is None else f"{value * 100:.1f} %"
