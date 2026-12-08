"""Extract a schematic A-zone route network from local OpenSkiData."""
import json
from collections import Counter, defaultdict
from pathlib import Path
from math import hypot, cos, radians
import re

ROOT = Path(__file__).resolve().parents[1]
RESORT = "松花湖滑雪场, Songhua Lake Ski Resort"
DIFFICULTIES = {"easy": "#127751", "intermediate": "#1f67ad",
                "advanced": "#a3383c", "unknown": "#666875", "access": "#925900"}


def features(layer):
    """Stream just Songhua Lake features from the official export."""
    with (ROOT / "data" / "geojson" / f"{layer}.geojson").open(encoding="utf-8") as source:
        for line in source:
            if RESORT not in line:
                continue
            feature = json.loads(line.strip().rstrip(","))
            if any(area["properties"]["name"] == RESORT
                   for area in feature["properties"].get("skiAreas", [])):
                yield feature


def xy(point):
    """Return approximate local east and north coordinates in meters."""
    return ((point[0] - 126.62) * 111320 * cos(radians(43.67)),
            (point[1] - 43.67) * 111320)


def build():
    """Split mapped lines at shared vertices and label candidate station access."""
    rows = {}
    for f in features("runs"):
        p, g = f["properties"], f["geometry"]
        name = p.get("name") or ""
        if (g["type"] == "LineString" and "downhill" in p.get("uses", [])
                and re.fullmatch(r"A\d+(?:-A?\d+)?|B1|A-F connect|A-G连接道|A3-G3|山顶连接路", name)):
            points = g["coordinates"]
            if points[0][2] < points[-1][2]:
                points = points[::-1]
            rows[name] = (p.get("difficulty") or "unknown", points, p["sources"])
    lift = next(f for f in features("lifts") if f["properties"]["name"] == "A route, A索")
    stations = {{"bottom": "Base", "mid": "Middle", "top": "Summit"}[s["properties"]["position"]]:
                s["geometry"]["coordinates"] for s in lift["properties"]["stations"]}
    hits = Counter(tuple(p[:2]) for _, points, _ in rows.values() for p in points)
    station_links = [("Summit", "A1", 0), ("Middle", "A10", 0),
                     ("Base", "A1", -1), ("Base", "B1", -1)]
    link_keys = {tuple(rows[name][1][i][:2]) for _, name, i in station_links}
    coordinates = dict(stations)
    node_ids, edges = {}, []
    for name, (difficulty, points, sources) in sorted(rows.items()):
        cuts = [i for i, p in enumerate(points) if i in (0, len(points)-1)
                or hits[tuple(p[:2])] > 1 or tuple(p[:2]) in link_keys]
        ids = []
        for i in cuts:
            key = tuple(points[i][:2])
            node = node_ids.setdefault(key, f"J{len(node_ids)+1:02}")
            coordinates[node] = points[i]
            ids.append(node)
        for j, (a, b) in enumerate(zip(cuts, cuts[1:])):
            geometry = points[a:b+1]
            meters = sum(hypot(x1-x0, y1-y0) for (x0,y0),(x1,y1)
                         in zip(map(xy, geometry), map(xy, geometry[1:])))
            edges.append(dict(id=f"{name}:{j+1}", name=name, difficulty=difficulty,
                              start=ids[j], end=ids[j+1], geometry=geometry,
                              minutes=max(.1, meters / 200), sources=sources))
    for i, (station, name, offset) in enumerate(station_links):
        point = rows[name][1][offset]
        node = node_ids[tuple(point[:2])]
        start, end = (station, node) if station == "Summit" else (node, station)
        edges.append(dict(id=f"access:{i+1}", name=f"{station} access", difficulty="access",
                          start=start, end=end, geometry=[coordinates[start], coordinates[end]],
                          minutes=.5, inferred=True))
    return dict(nodes=list(coordinates), return_nodes=["Middle", "Base"], trails=edges,
                coordinates=coordinates, preferences={
                    "beginner": {"easy": 1, "access": 1},
                    "intermediate": {"easy": 2, "intermediate": 3, "access": 2},
                    "advanced": {"easy": 1, "intermediate": 2, "advanced": 3, "access": 2},
                })


def draw(network):
    """Draw a geographically arranged schematic with explicit junction markers."""
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    fig, ax = plt.subplots(figsize=(8, 11), layout="constrained", facecolor="#f5f8fb")
    ax.set_facecolor("#edf3f8")
    degree = Counter(node for e in network["trails"] for node in (e["start"], e["end"]))
    labels = defaultdict(list)
    for edge in network["trails"]:
        xs, ys = zip(*map(xy, edge["geometry"]))
        color = DIFFICULTIES.get(edge["difficulty"], DIFFICULTIES["unknown"])
        inferred = edge.get("inferred")
        ax.plot(xs, ys, color=color, lw=2.5 if inferred else 1.8,
                ls=":" if inferred else "-", zorder=3)
        if not inferred:
            labels[edge["name"]].append((xs, ys, color))
            j = (len(xs)-1)//2
            ax.annotate("", (xs[j+1], ys[j+1]), (xs[j], ys[j]),
                        arrowprops=dict(arrowstyle="->", color=color, lw=1))
    for name, parts in labels.items():
        xs, ys, color = max(parts, key=lambda p: hypot(p[0][-1]-p[0][0], p[1][-1]-p[1][0]))
        j = len(xs)//2
        ax.annotate(name if name.isascii() else {"山顶连接路":"Summit link",
                    "A-G连接道":"A–G link"}.get(name, name),
                    (xs[j], ys[j]), xytext=(4, 6), textcoords="offset points",
                    color=color, fontsize=8, bbox=dict(fc="#f5f8fb", ec="none", alpha=.86, pad=1))
    for node, point in network["coordinates"].items():
        x, y = xy(point)
        if node in {"Base", "Middle", "Summit"}:
            ax.scatter(x, y, s=88, color="#9b5208", edgecolor="white", zorder=8)
            ax.annotate(node, (x, y), xytext=(12, 9), textcoords="offset points",
                        fontsize=13, weight="bold", bbox=dict(fc="white", ec="none"), zorder=9)
        elif degree[node] >= 3:
            ax.scatter(x, y, s=24, facecolor="white", edgecolor="#142e48", zorder=6)
            ax.annotate(node, (x, y), xytext=(-5, -10), textcoords="offset points",
                        fontsize=6.5, color="#142e48", ha="right", zorder=7)
    lift_xy = [xy(network["coordinates"][n]) for n in ("Base", "Middle", "Summit")]
    ax.plot(*zip(*lift_xy), "--", color="#9b5208", alpha=.6, zorder=2)
    ax.legend(handles=[Line2D([], [], color=DIFFICULTIES[k], label=v,
                             ls=":" if k=="access" else "-")
                       for k,v in zip(DIFFICULTIES, ("Easy", "Intermediate", "Advanced",
                                                    "Unclassified", "Inferred station access"))]
              + [Line2D([], [], color="#9b5208", ls="--", label="Gondola A (uphill)")],
              loc="upper left", ncol=2, framealpha=.95)
    ax.set_aspect("equal")
    ax.margins(.12)
    ax.invert_xaxis()
    ax.invert_yaxis()
    ax.set_ylabel("North ↓   ·   local meters")
    ax.set_xlabel("East ←   ·   local meters\nRoutes: OpenSkiData / OpenSkiMap · © OpenStreetMap contributors (ODbL)\nSkimap.org · Who’s On First · Mapterhorn\n"
                  "Shared vertices define junctions. Dotted station links are modeled access assumptions.")
    ax.set_title("Songhua Lake  |  Gondola A downhill routing network", loc="left",
                 fontsize=14, fontweight="bold", pad=16)
    fig.savefig(ROOT / "examples/songhua-a-route-network.png", dpi=155)
    plt.close(fig)


if __name__ == "__main__":
    network = build()
    draw(network)
    print(len(network["nodes"]), "nodes;", len(network["trails"]), "downhill branches")
    (ROOT / "configs/flow/songhua_a.json").write_text(
        json.dumps(network, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
