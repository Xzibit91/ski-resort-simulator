"""Render a configured resort as a directional SVG network map."""

from html import escape

from .layout import Resort


def render_map(resort: Resort) -> str:
    """Draw each lift segment and trail, with stations in configuration order."""
    lifts = [
        (start, end, lift.name)
        for lift in resort.lifts
        for start, end in zip(lift.stops, lift.stops[1:])
    ]
    trails = [(trail.start, trail.end, trail.name) for trail in resort.trails]
    spacing = max(155, 8 * max(len(name) for name in resort.stations) + 50)
    positions = {name: 85 + index * spacing for index, name in enumerate(resort.stations)}
    width = max(640, max(positions.values()) + 85)
    center = 116 + 40 * len(lifts)
    height = center + 90 + 40 * len(trails)
    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">',
        '<title>Ski resort layout</title>',
        '<rect width="100%" height="100%" fill="#f3f7fb"/>',
        '<text x="24" y="34" font-size="24" font-weight="bold">Ski resort layout</text>',
        '<text x="24" y="60" font-size="14">Blue: lifts · Green: trails · Arrows show travel direction</text>',
    ]
    for edges, color, direction, marker in (
        (lifts, "#175ca5", -1, "lift"),
        (trails, "#237347", 1, "trail"),
    ):
        svg.append(
            f'<defs><marker id="{marker}" markerWidth="8" markerHeight="8" '
            'refX="7" refY="4" orient="auto">'
            f'<path d="M0 0 L8 4 L0 8 Z" fill="{color}"/></marker></defs>'
        )
        for index, (start, end, label) in enumerate(edges):
            x1, x2 = positions[start], positions[end]
            lane = center + direction * (46 + 40 * index)
            stop = center + direction * 18
            svg.append(
                f'<path d="M{x1} {stop} C{x1} {lane} {x2} {lane} {x2} {stop}" '
                f'fill="none" stroke="{color}" stroke-width="2" marker-end="url(#{marker})"/>'
            )
            label_y = round((stop + 3 * lane) / 4) + (-8 if direction < 0 else 17)
            svg.append(
                f'<text x="{(x1 + x2) / 2}" y="{label_y}" text-anchor="middle" '
                f'font-size="13" fill="{color}" stroke="#f3f7fb" stroke-width="4" '
                f'paint-order="stroke">{escape(label)}</text>'
            )
    for name, x in positions.items():
        box_width = min(spacing - 20, max(96, 8 * len(name) + 18))
        svg.append(
            f'<rect x="{x - box_width / 2}" y="{center - 16}" width="{box_width}" '
            'height="32" rx="8" fill="white" stroke="#9aadc1"/>'
        )
        svg.append(
            f'<text x="{x}" y="{center + 5}" text-anchor="middle" '
            f'font-size="14" font-weight="bold">{escape(name)}</text>'
        )
    return "\n".join([svg[0], '<g font-family="system-ui, sans-serif" fill="#14283b">', *svg[1:], '</g>', '</svg>']) + "\n"
