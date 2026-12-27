from . import client


def graph(request):
    """Lets every page know whether the knowledge graph is connected (for the menu)."""
    return {"graph_connected": client.configured(), "graph_importable": client.IMPORTABLE_ANALYSES,
            "graph_kinds": {"prerequisite_relation", "knowledge_structure"}, "graph_same": client.SAME_RESULT}
