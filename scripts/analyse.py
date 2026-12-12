#!/usr/bin/env python3
"""
Berliner Straßenbäume: Gattungsvielfalt und Altersstruktur je LOR-Planungsraum.

Quelle 1: Baumbestand Berlin – Straßenbäume (WFS, Geoportal Berlin, dl-de/zero-2.0)
          https://gdi.berlin.de/services/wfs/baumbestand  Layer baumbestand:strassenbaeume
Quelle 2: Lebensweltlich orientierte Räume (LOR) 01.01.2021 – Planungsräume (WFS, Geoportal Berlin)
          https://gdi.berlin.de/services/wfs/lor_2021     Layer lor_2021:a_lor_plr_2021

Aufruf:
  python3 scripts/analyse.py --fetch      # lädt beide Datensätze frisch vom WFS (ca. 1–2 min)
  python3 scripts/analyse.py              # nutzt raw/berlin_trees_lor_raw.json.gz (Cache)

Benötigt: Python >= 3.10, numpy, matplotlib (nur für Punkt-in-Polygon). Lizenz: MIT.
"""
import argparse, csv, gzip, io, json, math, os, sys, urllib.request
from collections import Counter, defaultdict
import numpy as np
from matplotlib.path import Path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "raw", "berlin_trees_lor_raw.json.gz")
OUT = os.path.join(ROOT, "data")

WFS_TREES = ("https://gdi.berlin.de/services/wfs/baumbestand?service=WFS&version=2.0.0&request=GetFeature"
             "&typeNames=baumbestand:strassenbaeume&propertyName=gisid,gattung,art_bot,pflanzjahr,standalter,"
             "kronedurch,bezirk,geom&outputFormat=csv&sortBy=gisid&count=100000&startIndex={}")
WFS_LOR = ("https://gdi.berlin.de/services/wfs/lor_2021?service=WFS&version=2.0.0&request=GetFeature"
           "&typeNames=lor_2021:a_lor_plr_2021&outputFormat=application/json")

STAND = 2026        # Bezugsjahr für das Standalter (= Feld "standalter" im Datensatz: 2026 - Pflanzjahr)
OLD_AGE = 60        # "In Berlin gelten 60 Jahre als das durchschnittliche Höchstalter für Straßenbäume" (berlin.de)
NEW_FROM = 2015     # "Neupflanzungen" = Pflanzjahr 2015 bis Datenstand
MIN_TREES = 50      # Planungsräume mit weniger Bäumen werden nicht eingefärbt

# Familienzuordnung (APG IV) für die 30-%-Regel – alle Gattungen mit > 0,05 % Anteil
FAMILY = {
 "Tilia": "Malvaceae", "Acer": "Sapindaceae", "Aesculus": "Sapindaceae", "Koelreuteria": "Sapindaceae",
 "Quercus": "Fagaceae", "Fagus": "Fagaceae", "Castanea": "Fagaceae",
 "Platanus": "Platanaceae", "Fraxinus": "Oleaceae", "Syringa": "Oleaceae",
 "Betula": "Betulaceae", "Corylus": "Betulaceae", "Carpinus": "Betulaceae", "Alnus": "Betulaceae", "Ostrya": "Betulaceae",
 "Robinia": "Fabaceae", "Gleditsia": "Fabaceae", "Sophora": "Fabaceae", "Styphnolobium": "Fabaceae",
 "Cercis": "Fabaceae", "Gymnocladus": "Fabaceae", "Laburnum": "Fabaceae",
 "Ulmus": "Ulmaceae", "Zelkova": "Ulmaceae", "Celtis": "Cannabaceae",
 "Prunus": "Rosaceae", "Crataegus": "Rosaceae", "Sorbus": "Rosaceae", "Pyrus": "Rosaceae", "Malus": "Rosaceae",
 "Amelanchier": "Rosaceae", "Mespilus": "Rosaceae",
 "Populus": "Salicaceae", "Salix": "Salicaceae",
 "Pinus": "Pinaceae", "Picea": "Pinaceae", "Larix": "Pinaceae", "Abies": "Pinaceae", "Pseudotsuga": "Pinaceae", "Cedrus": "Pinaceae",
 "Liquidambar": "Altingiaceae", "Ginkgo": "Ginkgoaceae", "Juglans": "Juglandaceae", "Pterocarya": "Juglandaceae",
 "Ailanthus": "Simaroubaceae", "Magnolia": "Magnoliaceae", "Liriodendron": "Magnoliaceae",
 "Catalpa": "Bignoniaceae", "Paulownia": "Paulowniaceae", "Morus": "Moraceae", "Parrotia": "Hamamelidaceae",
 "Rhus": "Anacardiaceae", "Cotinus": "Anacardiaceae", "Tetradium": "Rutaceae", "Phellodendron": "Rutaceae",
 "Taxus": "Taxaceae", "Chamaecyparis": "Cupressaceae", "Thuja": "Cupressaceae", "Juniperus": "Cupressaceae",
 "Cupressocyparis": "Cupressaceae", "Metasequoia": "Cupressaceae", "Cornus": "Cornaceae", "Davidia": "Cornaceae",
 "Sambucus": "Viburnaceae", "Elaeagnus": "Elaeagnaceae", "Hippophae": "Elaeagnaceae",
 "Cercidiphyllum": "Cercidiphyllaceae", "Rhamnus": "Rhamnaceae", "Euonymus": "Celastraceae",
}
GERMAN = {"Tilia": "Linde", "Acer": "Ahorn", "Quercus": "Eiche", "Platanus": "Platane", "Aesculus": "Rosskastanie",
          "Fraxinus": "Esche", "Betula": "Birke", "Robinia": "Robinie", "Corylus": "Baumhasel", "Carpinus": "Hainbuche",
          "Ulmus": "Ulme", "Prunus": "Kirsche", "Populus": "Pappel", "Crataegus": "Weißdorn", "Sorbus": "Mehlbeere",
          "Pinus": "Kiefer", "Gleditsia": "Gleditschie", "Pyrus": "Birne", "Liquidambar": "Amberbaum",
          "Sophora": "Schnurbaum", "Malus": "Apfel", "Alnus": "Erle", "Ginkgo": "Ginkgo", "Salix": "Weide",
          "Fagus": "Buche", "Ostrya": "Hopfenbuche", "Zelkova": "Zelkove", "Celtis": "Zürgelbaum"}


def fetch_raw():
    print("Lade LOR-Planungsräume …", file=sys.stderr)
    lor = json.load(urllib.request.urlopen(WFS_LOR, timeout=300))
    rows = ["gisid;art_bot;gattung;pflanzjahr;standalter;kronedurch;bezirk;x;y"]
    for start in range(0, 600000, 100000):
        print(f"Lade Straßenbäume ab {start} …", file=sys.stderr)
        txt = urllib.request.urlopen(WFS_TREES.format(start), timeout=600).read().decode("utf-8")
        rd = csv.reader(io.StringIO(txt))
        next(rd, None)
        n = 0
        for f in rd:
            g = f[8]
            if not g.startswith("POINT"):
                continue
            x, y = g[g.index("(") + 1:g.index(")")].split()
            rows.append(";".join(s.replace(";", ",") for s in f[1:8]) + f";{float(x):.1f};{float(y):.1f}")
            n += 1
        if n < 100000:
            break
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    with gzip.open(RAW, "wt", encoding="utf-8") as fh:
        json.dump({"trees_csv": "\n".join(rows), "lor": lor}, fh)


def species_key(art):
    """'Tilia cordata 'Greenspire'' -> 'Tilia cordata'; Sorten und Hybridschreibweisen zusammenfassen."""
    a = art.replace("×", "x").replace(" x ", " ").split("'")[0].strip()
    parts = [p for p in a.split() if p not in ("x", "X")]
    if len(parts) >= 2 and parts[1][0].islower() and parts[1] not in ("spec.", "sp.", "spec", "sp"):
        return f"{parts[0]} {parts[1]}"
    return None


def year_of(v):
    try:
        y = int(float(v))
    except ValueError:
        return None
    return y if 1700 <= y <= STAND else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fetch", action="store_true")
    a = ap.parse_args()
    if a.fetch or not os.path.exists(RAW):
        fetch_raw()
    d = json.load(gzip.open(RAW, "rt", encoding="utf-8"))
    os.makedirs(OUT, exist_ok=True)

    # ---------- Bäume einlesen
    lines = d["trees_csv"].split("\n")[1:]
    N = len(lines)
    X = np.empty(N); Y = np.empty(N)
    gen = []; spe = []; yr = np.full(N, -1, dtype=np.int32)
    for i, l in enumerate(lines):
        f = l.split(";")
        g = f[2].strip()
        gen.append(g if g and g != "Unbekannt" else "")
        spe.append(species_key(f[1]) if g else None)
        y = year_of(f[3])
        if y: yr[i] = y
        X[i] = float(f[7]); Y[i] = float(f[8])
    gen = np.array(gen, dtype=object)

    # ---------- Punkt-in-Polygon je Planungsraum
    plr_of = np.full(N, -1, dtype=np.int32)
    feats = d["lor"]["features"]
    for k, ft in enumerate(feats):
        geom = ft["geometry"]
        polys = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
        for poly in polys:
            verts, codes = [], []
            for ring in poly:
                verts += ring; codes += [Path.MOVETO] + [Path.LINETO] * (len(ring) - 2) + [Path.CLOSEPOLY]
            p = Path(np.array(verts), codes)
            bb = p.get_extents()
            cand = np.where((plr_of < 0) & (X >= bb.x0) & (X <= bb.x1) & (Y >= bb.y0) & (Y <= bb.y1))[0]
            if len(cand):
                inside = p.contains_points(np.c_[X[cand], Y[cand]])
                plr_of[cand[inside]] = k
    unassigned = int((plr_of < 0).sum())

    # ---------- Hilfsfunktionen
    def shares(idx):
        gc = Counter(g for g in gen[idx] if g)
        known = sum(gc.values())
        sc = Counter(spe[i] for i in idx if spe[i])
        sk = sum(sc.values())
        fc = Counter()
        for g, c in gc.items():
            fc[FAMILY.get(g, g)] += c
        return gc, known, sc, sk, fc

    def top(c, tot):
        if not tot: return ("", 0.0)
        k, v = c.most_common(1)[0]
        return (k, v / tot)

    # ---------- Gesamtstadt
    allidx = np.arange(N)
    gc, known, sc, sk, fc = shares(allidx)
    valid = yr > 0
    age = STAND - yr
    summary = {
        "abgerufen": d.get("fetched", ""),
        "baeume_gesamt": N, "baeume_mit_gattung": known, "baeume_mit_pflanzjahr": int(valid.sum()),
        "baeume_ohne_planungsraum": unassigned, "gattungen": len(gc),
        "top_gattung": gc.most_common(1)[0][0], "top_gattung_anteil": gc.most_common(1)[0][1] / known,
        "linde_plus_ahorn_anteil": (gc["Tilia"] + gc["Acer"]) / known,
        "top_art": sc.most_common(1)[0][0], "top_art_anteil": sc.most_common(1)[0][1] / sk,
        "top_familie": fc.most_common(1)[0][0], "top_familie_anteil": fc.most_common(1)[0][1] / known,
        "anteil_ueber_60_jahre": float((age[valid] >= OLD_AGE).mean()),
        "median_pflanzjahr": int(np.median(yr[valid])),
    }

    with open(os.path.join(OUT, "gattungen_gesamt.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh); w.writerow(["gattung", "deutsch", "familie", "anzahl", "anteil"])
        for g, c in gc.most_common():
            w.writerow([g, GERMAN.get(g, ""), FAMILY.get(g, ""), c, f"{c/known:.4f}"])
    with open(os.path.join(OUT, "arten_gesamt.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh); w.writerow(["art", "anzahl", "anteil"])
        for s, c in sc.most_common(40):
            w.writerow([s, c, f"{c/sk:.4f}"])
    with open(os.path.join(OUT, "familien_gesamt.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh); w.writerow(["familie", "anzahl", "anteil"])
        for s, c in fc.most_common():
            w.writerow([s, c, f"{c/known:.4f}"])

    # ---------- Pflanzdekaden x Gattung (heutiger Bestand nach Pflanzjahr)
    dec = np.where(valid, (yr // 10) * 10, -1)
    TOPG = ["Tilia", "Acer", "Quercus", "Platanus", "Aesculus"]
    with open(os.path.join(OUT, "bestand_nach_pflanzdekade.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh); w.writerow(["dekade", "baeume"] + [f"anteil_{g}" for g in TOPG] + ["anteil_andere", "gattungen", "anzahl_linde", "anzahl_ahorn", "anzahl_andere"])
        for de in range(1870, 2030, 10):
            idx = np.where(dec == de)[0]
            c = Counter(g for g in gen[idx] if g); t = sum(c.values()) or 1
            w.writerow([de, len(idx)] + [f"{c[g]/t:.4f}" for g in TOPG] + [f"{1-sum(c[g] for g in TOPG)/t:.4f}", len(c), c["Tilia"], c["Acer"], sum(c.values()) - c["Tilia"] - c["Acer"]])
        idx = np.where(valid & (yr < 1900))[0]
        summary["baeume_vor_1900"] = int(len(idx))

    # ---------- Neupflanzungen vs. Bestand
    new = np.where(valid & (yr >= NEW_FROM))[0]
    old = np.where(valid & (yr < NEW_FROM))[0]
    gn, kn, sn, skn, fn = shares(new)
    go, ko, so, sko, fo = shares(old)
    with open(os.path.join(OUT, "neupflanzungen_vs_bestand.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh); w.writerow(["gattung", "deutsch", f"anteil_vor_{NEW_FROM}", f"anteil_ab_{NEW_FROM}", f"anzahl_ab_{NEW_FROM}"])
        for g in sorted(set(list(dict(go.most_common(15))) + list(dict(gn.most_common(15)))), key=lambda g: -gn[g]):
            w.writerow([g, GERMAN.get(g, ""), f"{go[g]/ko:.4f}", f"{gn[g]/kn:.4f}", gn[g]])
    summary.update({
        "neupflanzungen_ab": NEW_FROM, "neupflanzungen_anzahl": int(len(new)),
        "neupflanzungen_gattungen": len(gn),
        "neupflanzungen_top_gattung": gn.most_common(1)[0][0], "neupflanzungen_top_anteil": gn.most_common(1)[0][1] / kn,
        "neupflanzungen_linde_anteil": gn["Tilia"] / kn, "neupflanzungen_ahorn_anteil": gn["Acer"] / kn,
        "bestand_vor_linde_anteil": go["Tilia"] / ko, "bestand_vor_ahorn_anteil": go["Acer"] / ko,
        "neupflanzungen_top_art": sn.most_common(1)[0][0], "neupflanzungen_top_art_anteil": sn.most_common(1)[0][1] / skn,
        "neupflanzungen_top10_gattungen_anteil": sum(v for _, v in gn.most_common(10)) / kn,
        "bestand_vor_top10_gattungen_anteil": sum(v for _, v in go.most_common(10)) / ko,
    })
    # Gedankenexperiment: alle Bäume >= 60 Jahre werden im Mix der Neupflanzungen ersetzt
    keep = np.where(valid & (age < OLD_AGE))[0]
    repl = int((valid & (age >= OLD_AGE)).sum())
    ck = Counter(g for g in gen[keep] if g); kk = sum(ck.values())
    for g in ("Tilia", "Acer"):
        summary[f"wenn_ersetzt_anteil_{g}"] = (ck[g] + repl * gn[g] / kn) / (kk + repl)
    summary["wenn_ersetzt_baeume"] = repl
    summary["anteil_linde_unter_ueber60"] = Counter(g for g in gen[valid & (age >= OLD_AGE)] if g)["Tilia"] / max(1, repl)

    # ---------- Bezirke
    bez = np.array([l.split(";")[6] for l in lines], dtype=object)
    with open(os.path.join(OUT, "bezirke.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh); w.writerow(["bezirk", "baeume", "top_gattung", "top_anteil", "anteil_linde", "anteil_ahorn",
                                        "anteil_ueber_60_jahre", f"neupflanzungen_ab_{NEW_FROM}"])
        for b in sorted(set(bez)):
            if not b: continue
            idx = np.where(bez == b)[0]
            c, k, *_ = shares(idx)
            t, s = top(c, k)
            v = idx[yr[idx] > 0]
            w.writerow([b, len(idx), t, f"{s:.4f}", f"{c['Tilia']/k:.4f}", f"{c['Acer']/k:.4f}",
                        f"{(age[v] >= OLD_AGE).mean():.4f}", int((yr[idx] >= NEW_FROM).sum())])

    # ---------- Planungsräume
    plr_rows = []
    order = np.argsort(plr_of, kind="stable")
    bounds = np.searchsorted(plr_of[order], np.arange(len(feats) + 1))
    for k, ft in enumerate(feats):
        p = ft["properties"]
        idx = order[bounds[k]:bounds[k + 1]]
        c, kk, s, ss, f = shares(idx)
        tg, tgs = top(c, kk); ts, tss = top(s, ss); tf, tfs = top(f, kk)
        v = idx[yr[idx] > 0]
        area_ha = p["finhalt"] / 1e4
        row = {
            "plr_id": p["plr_id"], "plr_name": p["plr_name"], "bzr_name": p["bzr_name"], "bezirk": p["bez"][5:],
            "flaeche_ha": round(area_ha, 1), "baeume": len(idx),
            "baeume_je_ha": round(len(idx) / area_ha, 2) if area_ha else 0,
            "gattungen": len(c), "top_gattung": tg, "top_gattung_anteil": round(tgs, 4),
            "top_art": ts, "top_art_anteil": round(tss, 4), "top_familie": tf, "top_familie_anteil": round(tfs, 4),
            "anteil_linde": round(c["Tilia"] / kk, 4) if kk else 0, "anteil_ahorn": round(c["Acer"] / kk, 4) if kk else 0,
            "regel_10_20_30_erfuellt": int(kk > 0 and tss <= .10 and tgs <= .20 and tfs <= .30),
            "median_pflanzjahr": int(np.median(yr[v])) if len(v) else "",
            "anteil_ueber_60_jahre": round(float((age[v] >= OLD_AGE).mean()), 4) if len(v) else "",
            f"neupflanzungen_ab_{NEW_FROM}": int((yr[idx] >= NEW_FROM).sum()),
            "bewertet": int(len(idx) >= MIN_TREES),
        }
        plr_rows.append(row)
        ft["properties"] = row
    with open(os.path.join(OUT, "planungsraeume_strassenbaeume.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(plr_rows[0].keys())); w.writeheader(); w.writerows(plr_rows)

    rated = [r for r in plr_rows if r["bewertet"]]
    summary.update({
        "planungsraeume": len(plr_rows), "planungsraeume_bewertet": len(rated), "mindestbaeume": MIN_TREES,
        "plr_regel_erfuellt": sum(r["regel_10_20_30_erfuellt"] for r in rated),
        "plr_gattung_ueber_20": sum(r["top_gattung_anteil"] > .20 for r in rated),
        "plr_gattung_ueber_30": sum(r["top_gattung_anteil"] > .30 for r in rated),
        "plr_gattung_ueber_50": sum(r["top_gattung_anteil"] > .50 for r in rated),
        "plr_top_linde": sum(r["top_gattung"] == "Tilia" for r in rated),
        "plr_top_ahorn": sum(r["top_gattung"] == "Acer" for r in rated),
        "plr_alt_ueber_50": sum((r["anteil_ueber_60_jahre"] or 0) > .5 for r in rated),
        "plr_doppelrisiko": sum(r["top_gattung_anteil"] > .5 and (r["anteil_ueber_60_jahre"] or 0) > .4 for r in rated),
    })

    # vereinfachte Geometrie (Douglas-Peucker 8 m) für Karte und Weiterverwendung
    def dp(pts, eps):
        if len(pts) < 4: return pts
        a, b = np.array(pts[0]), np.array(pts[-1])
        P = np.array(pts); ab = b - a; n = np.hypot(*ab)
        dist = np.abs(ab[0] * (P[:, 1] - a[1]) - ab[1] * (P[:, 0] - a[0])) / n if n else np.hypot(*(P - a).T)
        i = int(dist.argmax())
        if dist[i] > eps:
            return dp(pts[:i + 1], eps)[:-1] + dp(pts[i:], eps)
        return [pts[0], pts[-1]]
    sys.setrecursionlimit(10000)
    for ft in feats:
        g = ft["geometry"]
        polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        newp = []
        for poly in polys:
            rings = []
            for ring in poly:
                r = dp(ring, 8.0)
                if len(r) >= 4: rings.append([[round(x), round(y)] for x, y in r])
            if rings: newp.append(rings)
        ft["geometry"] = {"type": "MultiPolygon", "coordinates": newp}
    gj = {"type": "FeatureCollection", "name": "planungsraeume_strassenbaeume",
          "crs": {"type": "name", "properties": {"name": "urn:ogc:def:crs:EPSG::25833"}}, "features": feats}
    with open(os.path.join(OUT, "planungsraeume_strassenbaeume.geojson"), "w", encoding="utf-8") as fh:
        json.dump(gj, fh, ensure_ascii=False, separators=(",", ":"))

    with open(os.path.join(OUT, "kennzahlen.json"), "w", encoding="utf-8") as fh:
        json.dump(summary, fh, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
