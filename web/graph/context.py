from . import client


def graph(request):
    """Lets every page know whether the knowledge graph is connected (for the menu)."""
    return {"graph_connected": client.configured(), "graph_importable": client.IMPORTABLE_ANALYSES}
