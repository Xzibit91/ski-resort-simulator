"""Render a Songhua Lake topographic map from local OpenSkiData and AWS terrain."""
import json
from io import BytesIO
from pathlib import Path
from urllib.request import urlopen

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LightSource
from matplotlib.lines import Line2D
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "examples" / "songhua-terrain.png"
ZOOM = 13
RADIUS = 6378137
PIXELS = 256 * 2**ZOOM
STEP = 2 * np.pi * RADIUS / PIXELS


def project(points):
    """Project geographic coordinates to Web Mercator meters."""
    longitude, latitude = np.radians(np.asarray(points)[:, :2]).T
    return RADIUS * longitude, RADIUS * np.arcsinh(np.tan(latitude))


def routes(layer):
    """Read line features associated with Songhua Lake in the local export."""
    with (ROOT / "data" / "geojson" / f"{layer}.geojson").open() as source:
        for line in source:
            if "Songhua Lake Ski Resort" not in line:
                continue
            feature = json.loads(line.strip().rstrip(","))
            props = feature["properties"]
            if not any(a["properties"]["name"] == "松花湖滑雪场, Songhua Lake Ski Resort"
                       for a in props.get("skiAreas", [])):
                continue
            geometry = feature["geometry"]
            if geometry["type"] == "LineString" and (
                layer == "lifts" or "downhill" in props.get("uses", [])
            ):
                yield project(geometry["coordinates"]), props


def terrain(bounds):
    """Fetch and decode Terrarium tiles and return a cropped elevation grid."""
    left, right, bottom, top = bounds
    u0, u1 = (np.floor(np.array([left, right]) / STEP + PIXELS / 2)).astype(int)
    v0, v1 = (np.floor(PIXELS / 2 - np.array([top, bottom]) / STEP)).astype(int)
    x0, x1, y0, y1 = u0 // 256, u1 // 256, v0 // 256, v1 // 256
    rows = []
    for y in range(y0, y1 + 1):
        tiles = []
        for x in range(x0, x1 + 1):
            url = f"https://elevation-tiles-prod.s3.amazonaws.com/terrarium/{ZOOM}/{x}/{y}.png"
            with urlopen(url, timeout=20) as response:
                rgb = np.asarray(Image.open(BytesIO(response.read())).convert("RGB"), dtype=float)
            tiles.append(rgb[..., 0] * 256 + rgb[..., 1] + rgb[..., 2] / 256 - 32768)
        rows.append(np.hstack(tiles))
    grid = np.vstack(rows)[v0-y0*256:v1-y0*256+1, u0-x0*256:u1-x0*256+1]
    xs = (np.arange(u0, u1 + 1) + .5 - PIXELS / 2) * STEP
    ys = (PIXELS / 2 - np.arange(v0, v1 + 1) - .5) * STEP
    return xs, ys, grid


def main():
    """Overlay observed route geometry and labeled Gondola A stations."""
    runs, lifts = list(routes("runs")), list(routes("lifts"))
    coords = [xy for xy, _ in runs + lifts]
    all_x, all_y = [np.concatenate(series) for series in zip(*coords)]
    xs, ys, z = terrain((all_x.min()-380, all_x.max()+380, all_y.min()-380, all_y.max()+380))
    assert z.max() > z.min()
    fig, ax = plt.subplots(figsize=(10.5, 8.7), facecolor="#f7fafb")
    shade = LightSource(azdeg=315, altdeg=45).hillshade(
        z, dx=STEP * np.cos(np.radians(43.67)), dy=STEP * np.cos(np.radians(43.67)))
    ax.imshow(shade, extent=(xs[0]-STEP/2, xs[-1]+STEP/2, ys[-1]-STEP/2, ys[0]+STEP/2),
              cmap="Blues_r", vmin=-1.7, vmax=1.25, interpolation="bilinear")
    ax.contour(xs, ys, z, levels=np.arange(250, 1050, 25), colors="#617e90", linewidths=.36, alpha=.58)
    major = ax.contour(xs, ys, z, levels=np.arange(300, 1001, 100), colors="#4a6879", linewidths=.65)
    ax.clabel(major, fmt=lambda height: f"{height:.0f} m", fontsize=7, inline=True)
    colors = {"novice":"#00824f", "easy":"#00824f", "intermediate":"#196ab7",
              "advanced":"#902d35", "expert":"#902d35", "freeride":"#902d35"}
    for (x, y), props in runs:
        ax.plot(x, y, color=colors.get(props.get("difficulty"), "#586770"), lw=1.5)
    for (x, y), props in lifts:
        focus = props.get("name") == "A route, A索"
        ax.plot(x, y, color="white", lw=4 if focus else 2, alpha=.85, zorder=5)
        ax.plot(x, y, color="#a64b09" if focus else "#514568", linestyle="--",
                lw=2.5 if focus else 1.05, zorder=6)
        if focus:
            labels = {"bottom":"Base", "mid":"Middle", "top":"Summit"}
            for station in props["stations"]:
                point = station["geometry"]["coordinates"]
                sx, sy = project([point])
                ax.scatter(sx, sy, s=43, c="#a64b09", edgecolors="white", zorder=7)
                ax.annotate(f"{labels[station['properties']['position']]}  •  {point[2]:.0f} m",
                            (sx[0], sy[0]), (8, 5), textcoords="offset points", fontsize=9,
                            fontweight="bold", color="#273747",
                            bbox={"facecolor":"white", "edgecolor":"none", "alpha":.91, "pad":3}, zorder=8)
    ax.legend(handles=[Line2D([], [], color=color, label=label, linestyle=style)
                       for label, color, style in [
                           ("Beginner", "#00824f", "-"), ("Intermediate", "#196ab7", "-"),
                           ("Advanced", "#902d35", "-"), ("Unclassified", "#586770", "-"),
                           ("Other lifts", "#514568", "--"), ("Gondola A", "#a64b09", "--")]],
              loc="lower left", framealpha=.95, fontsize=8, ncol=2)
    ax.annotate("N", xy=(.95,.95), xytext=(.95,.85), xycoords="axes fraction",
                ha="center", arrowprops={"arrowstyle":"->", "color":"#273747"})
    ax.set(xlim=(xs[0], xs[-1]), ylim=(ys[-1], ys[0]), aspect="equal")
    ax.set_axis_off()
    fig.subplots_adjust(top=.87, bottom=.07, left=.05, right=.95)
    fig.text(.06,.952,"SONGHUA LAKE SKI RESORT",fontsize=21,weight="bold",color="#182c3a")
    fig.text(.06,.918,"Jilin, China  /  Gondola A and the downhill network  /  25 m contours",
             fontsize=10,color="#486072")
    fig.text(.06,.025,"Routes: OpenSkiData / OpenSkiMap · © OpenStreetMap contributors (ODbL) · Skimap.org · Who’s On First · Mapterhorn\nTerrain: Mapzen Terrain Tiles · Station elevations: OpenSkiData",
             fontsize=7.5, color="#486072")
    fig.savefig(OUTPUT, dpi=180)
    print(f"{len(runs)} trail features, {len(lifts)} lifts; terrain {z.min():.0f}–{z.max():.0f} m")


if __name__ == "__main__":
    main()
