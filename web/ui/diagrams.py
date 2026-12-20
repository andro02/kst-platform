"""Hasse diagrams of relations and knowledge structures, as inline SVG.

The usual pictures in knowledge space theory: for a prerequisite relation,
items with prerequisites below what builds on them; for a knowledge
structure, the empty state at the bottom and each state above the states it
covers. Only direct links are drawn (the transitive reduction), so the
picture stays readable.
"""

from __future__ import annotations

from html import escape

NODE_HEIGHT = 30
LEVEL_GAP = 46
NODE_GAP = 18
CHAR_WIDTH = 8.5
MARGIN = 16


def _layout(levels: list[list[str]], edges: list[tuple[str, str]], css_class: str) -> str:
    """Draw nodes level by level (level 0 at the bottom) with edges lower -> upper."""
    widths = {label: max(34, len(label) * CHAR_WIDTH + 18) for level in levels for label in level}
    row_widths = [sum(widths[label] for label in level) + NODE_GAP * (len(level) - 1) for level in levels]
    width = max(row_widths, default=0) + 2 * MARGIN
    height = len(levels) * NODE_HEIGHT + (len(levels) - 1) * LEVEL_GAP + 2 * MARGIN

    position = {}
    for depth, level in enumerate(levels):
        y = height - MARGIN - NODE_HEIGHT - depth * (NODE_HEIGHT + LEVEL_GAP)
        x = (width - row_widths[depth]) / 2
        for label in level:
            position[label] = (x, y)
            x += widths[label] + NODE_GAP

    lines = []
    for lower, upper in edges:
        (x1, y1), (x2, y2) = position[lower], position[upper]
        lines.append(
            f'<line x1="{x1 + widths[lower] / 2:.1f}" y1="{y1:.1f}" '
            f'x2="{x2 + widths[upper] / 2:.1f}" y2="{y2 + NODE_HEIGHT:.1f}"/>'
        )
    nodes = []
    for label, (x, y) in position.items():
        nodes.append(
            f'<g><rect x="{x:.1f}" y="{y:.1f}" width="{widths[label]:.1f}" height="{NODE_HEIGHT}" rx="5"/>'
            f'<text x="{x + widths[label] / 2:.1f}" y="{y + NODE_HEIGHT / 2 + 5:.1f}">{escape(label)}</text></g>'
        )
    return (
        f'<svg class="hasse {css_class}" viewBox="0 0 {width:.0f} {height:.0f}" width="{width:.0f}" '
        f'role="img" xmlns="http://www.w3.org/2000/svg">'
        f'<g class="edges">{"".join(lines)}</g><g class="nodes">{"".join(nodes)}</g></svg>'
    )


def relation_diagram(items: list[str], pairs: list[list[str]]) -> str:
    """Hasse diagram of a prerequisite relation: (a, b) means a is below b.

    Equivalent items (a -> b and b -> a) are drawn as one node "a = b".
    """
    reach = {item: {item} for item in items}
    for a, b in pairs:
        reach[a].add(b)
    for k in items:  # transitive closure
        for a in items:
            if k in reach[a]:
                reach[a] |= reach[k]

    classes: list[list[str]] = []
    seen: set[str] = set()
    for item in items:
        if item not in seen:
            group = [other for other in items if other in reach[item] and item in reach[other]]
            seen.update(group)
            classes.append(group)
    label = {item: " = ".join(group) for group in classes for item in group}
    nodes = [" = ".join(group) for group in classes]
    above = {label[a]: {label[b] for b in reach[a]} - {label[a]} for a in items}

    covers = [
        (lower, upper)
        for lower in nodes
        for upper in above[lower]
        if not any(upper in above[middle] for middle in above[lower] if middle != upper)
    ]
    depth = {node: 0 for node in nodes}
    for _ in nodes:  # longest path from the bottom
        for lower, upper in covers:
            depth[upper] = max(depth[upper], depth[lower] + 1)
    levels = [[n for n in nodes if depth[n] == d] for d in range(max(depth.values(), default=-1) + 1)]
    return _layout(levels, covers, "relation")


def state_label(state: list[int], items: list[str]) -> str:
    members = [item for item, bit in zip(items, state) if bit]
    return "∅" if not members else ("".join(members) if all(len(i) == 1 for i in items) else ",".join(members))


def structure_diagram(items: list[str], states: list[list[int]], limit: int = 64) -> str | None:
    """Hasse diagram of a knowledge structure, or None if it has more than `limit` states."""
    if len(states) > limit:
        return None
    sets = [frozenset(i for i, bit in enumerate(state) if bit) for state in states]
    labels = [state_label(state, items) for state in states]
    covers = []
    for i, small in enumerate(sets):
        for j, big in enumerate(sets):
            if small < big and not any(small < middle < big for middle in sets):
                covers.append((labels[i], labels[j]))
    sizes = sorted({len(s) for s in sets})
    levels = [[labels[i] for i, s in enumerate(sets) if len(s) == size] for size in sizes]
    return _layout(levels, covers, "structure")
