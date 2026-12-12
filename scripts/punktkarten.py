#!/usr/bin/env python3
"""
Punktkarten: jeder Straßenbaum ein Punkt (Linde / Ahorn / andere Gattungen).
Liest raw/berlin_trees_lor_raw.json.gz (erzeugt von analyse.py). Ausgabe: img/*.png
Benötigt: numpy, opencv-python. Lizenz: MIT.
"""
import gzip, json, os
import numpy as np
import cv2

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "raw", "berlin_trees_lor_raw.json.gz")
IMG = os.path.join(ROOT, "img")
os.makedirs(IMG, exist_ok=True)

# Farben (BGR) – geprüft auf Farbsehschwäche-Trennung: Linde grün, Ahorn violett, andere neutral
PAPER = (247, 250, 251)          # #fbfaf7
C = {"Tilia": (23, 138, 0),      # #008a17
     "Acer": (226, 76, 106),     # #6a4ce2
     "": (130, 140, 150)}        # #968c82  andere Gattungen
LINE = (200, 205, 210)

d = json.load(gzip.open(RAW, "rt", encoding="utf-8"))
L = d["trees_csv"].split("\n")[1:]
X = np.array([float(l.split(";")[7]) for l in L])
Y = np.array([float(l.split(";")[8]) for l in L])
G = np.array([l.split(";")[2] for l in L], dtype=object)
cat = np.where(G == "Tilia", 1, np.where(G == "Acer", 2, 0))
feats = d["lor"]["features"]


def rings_of(ft):
    g = ft["geometry"]
    polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
    for p in polys:
        for r in p:
            yield np.array(r)


def render(x0, y0, x1, y1, width, dot_m, out, outline=None, lor_lines=True, ss=2, bg_dim=None):
    """dot_m: Punktdurchmesser in Metern; ss: Supersampling."""
    scale = width / (x1 - x0)
    W = int(width * ss); H = int((y1 - y0) * scale * ss)
    img = np.full((H, W, 3), PAPER, np.uint8)

    def px(xx, yy):
        return (((xx - x0) * scale * ss)).astype(np.int32), (((y1 - yy) * scale * ss)).astype(np.int32)

    if lor_lines:
        for ft in feats:
            for r in rings_of(ft):
                a, b = px(r[:, 0], r[:, 1])
                cv2.polylines(img, [np.c_[a, b]], True, LINE, max(1, int(ss * 0.6)), cv2.LINE_AA)
    m = (X >= x0) & (X <= x1) & (Y >= y0) & (Y <= y1)
    idx = np.where(m)[0]
    rng = np.random.default_rng(7)
    idx = idx[rng.permutation(len(idx))]
    a, b = px(X[idx], Y[idx])
    rad = max(1, int(round(dot_m * scale * ss / 2)))
    inside = None
    if bg_dim is not None:
        inside = bg_dim(X[idx], Y[idx])
    # alle Punkte in zufälliger Reihenfolge – keine Gattung wird bevorzugt obenauf gezeichnet
    if True:
        for j in range(len(idx)):
            c = cat[idx[j]]
            col = C["Tilia"] if c == 1 else C["Acer"] if c == 2 else C[""]
            if inside is not None and not inside[j]:
                col = (222, 226, 229)
            cv2.circle(img, (int(a[j]), int(b[j])), rad, col, -1, cv2.LINE_AA)
    if outline is not None:
        for r in outline:
            aa, bb = px(r[:, 0], r[:, 1])
            cv2.polylines(img, [np.c_[aa, bb]], True, (40, 40, 40), max(2, int(ss * 1.5)), cv2.LINE_AA)
    img = cv2.resize(img, (W // ss, H // ss), interpolation=cv2.INTER_AREA)
    cv2.imwrite(os.path.join(IMG, out), img)
    return img.shape


# Gesamtstadt
bx0, by0, bx1, by1 = 369000, 5799000, 416500, 5838000
print("stadt", render(bx0, by0, bx1, by1, 3600, 22, "stadt_punktkarte.png", lor_lines=True, ss=2))
print("stadt_poster", render(bx0, by0, bx1, by1, 4200, 34, "stadt_punktkarte_gross.png", lor_lines=True, ss=2))

# Vier Kieze im Detail (Planungsraum-ID)
from matplotlib.path import Path
KIEZE = {"08100311": "reuterplatz", "11501339": "karlshorst_west", "07200307": "bayerischer_platz", "04400727": "flinsberger_platz"}
for ft in feats:
    pid = ft["properties"]["plr_id"]
    if pid not in KIEZE:
        continue
    rings = list(rings_of(ft))
    allp = np.vstack(rings)
    cx, cy = (allp[:, 0].min() + allp[:, 0].max()) / 2, (allp[:, 1].min() + allp[:, 1].max()) / 2
    half = max(np.ptp(allp[:, 0]), np.ptp(allp[:, 1])) / 2 * 1.12
    path = Path(rings[0])
    paths = [Path(r) for r in rings]
    def inside(xx, yy, paths=paths):
        pts = np.c_[xx, yy]; res = np.zeros(len(xx), bool)
        for p in paths:
            res ^= p.contains_points(pts)
        return res
    shp = render(cx - half, cy - half, cx + half, cy + half, 1200, max(9.0, 2 * half / 75),
                 f"kiez_{KIEZE[pid]}.png", outline=rings, lor_lines=False, ss=3, bg_dim=inside)
    print(KIEZE[pid], round(2 * half), "m Kantenlänge", shp)
