#!/usr/bin/env python3
"""Baut index.html aus web/vorlage.html und den Ergebnissen in data/. Lizenz: MIT."""
import csv, json, os, re
from collections import Counter
import cv2

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = lambda *p: os.path.join(ROOT, *p)
REPO_URL = os.environ.get("REPO_URL", "https://github.com/OWNER/berlin-strassenbaeume")
AUTOR = os.environ.get("AUTOR", "Elyas Tursun")

K = json.load(open(D("data", "kennzahlen.json"), encoding="utf-8"))
gj = json.load(open(D("data", "planungsraeume_strassenbaeume.geojson"), encoding="utf-8"))
props = {f["properties"]["plr_id"]: f["properties"] for f in gj["features"]}
rated = [p for p in props.values() if p["bewertet"]]

def p0(v): return f"{v*100:.0f}".replace(".", ",")
def p1(v): return f"{v*100:.1f}".replace(".", ",")
def n(v): return f"{v:,}".replace(",", ".")

by_name = {p["plr_name"]: p for p in rated}
reuter, oranke = by_name["Reuterplatz"], by_name["Orankesee"]
doppel = [p for p in rated if p["top_gattung_anteil"] > .5 and p["anteil_ueber_60_jahre"] != "" and p["anteil_ueber_60_jahre"] > .4]
dbz = Counter(p["bezirk"] for p in doppel).most_common(2)

# Rohdaten-Qualität aus dem Cache zählen
import gzip
raw = json.load(gzip.open(D("raw", "berlin_trees_lor_raw.json.gz"), "rt", encoding="utf-8"))
leer_g = leer_j = bad_j = krone = 0
for l in raw["trees_csv"].split("\n")[1:]:
    f = l.split(";")
    if not f[2] or f[2] == "Unbekannt": leer_g += 1
    if not f[3]: leer_j += 1
    else:
        try:
            y = int(float(f[3]))
            if not 1700 <= y <= 2026: bad_j += 1
        except ValueError: bad_j += 1
    if f[5] in ("", "0"): krone += 1

dt = K["abgerufen"][:10].split("-")
T = {
 "abruf_datum": f"{int(dt[2])}.{int(dt[1])}.{dt[0]}",
 "baeume_gesamt": n(K["baeume_gesamt"]), "linde_pct": p1(K["top_gattung_anteil"]),
 "plr_bewertet": str(K["planungsraeume_bewertet"]), "alt_pct": p0(K["anteil_ueber_60_jahre"]),
 "alt_n": n(K["wenn_ersetzt_baeume"]), "alt_linde_unter_pct": p0(K["anteil_linde_unter_ueber60"]),
 "neu_linde_pct": p0(K["neupflanzungen_linde_anteil"]), "alt_linde_pct": p0(K["bestand_vor_linde_anteil"]),
 "gattungen": str(K["gattungen"]), "gattungen_andere": str(K["gattungen"] - 2),
 "art_pct": p1(K["top_art_anteil"]), "linde_ahorn_pct": p0(K["linde_plus_ahorn_anteil"]),
 "plr_ueber20": str(K["plr_gattung_ueber_20"]), "plr_ueber50": str(K["plr_gattung_ueber_50"]),
 "reuter_pct": p0(reuter["top_gattung_anteil"]), "reuter_n": n(reuter["baeume"]),
 "plr_linde": str(K["plr_top_linde"]), "plr_ahorn": str(K["plr_top_ahorn"]),
 "plr_andere": str(K["planungsraeume_bewertet"] - K["plr_top_linde"] - K["plr_top_ahorn"]),
 "oranke_g": str(oranke["gattungen"]), "oranke_pct": p0(oranke["top_gattung_anteil"]),
 "plr_doppel": str(len(doppel)), "doppel_bez1": dbz[0][0], "doppel_bez2": dbz[1][0],
 "neu_n": n(K["neupflanzungen_anzahl"]), "wenn_linde_pct": p0(K["wenn_ersetzt_anteil_Tilia"]),
 "baeume_vor_1900": n(K["baeume_vor_1900"]), "ohne_plr": str(K["baeume_ohne_planungsraum"]),
 "plr_nicht": str(K["planungsraeume"] - K["planungsraeume_bewertet"]),
 "leer_gattung": n(leer_g), "leer_jahr": n(leer_j), "bad_jahr": n(bad_j), "krone_fehlt": n(krone),
 "repo_url": REPO_URL, "autor": AUTOR,
}
assert len(doppel) == K["plr_doppelrisiko"], (len(doppel), K["plr_doppelrisiko"])

dek = []
for r in csv.DictReader(open(D("data", "bestand_nach_pflanzdekade.csv"), encoding="utf-8")):
    dek.append({"dekade": int(r["dekade"]), "gattungen": int(r["gattungen"]),
                "anzahl_linde": int(r["anzahl_linde"]), "anzahl_ahorn": int(r["anzahl_ahorn"]), "anzahl_andere": int(r["anzahl_andere"])})
neu = []
for r in csv.DictReader(open(D("data", "neupflanzungen_vs_bestand.csv"), encoding="utf-8")):
    neu.append({"gattung": r["gattung"], "deutsch": r["deutsch"] or r["gattung"], "vor": float(r["anteil_vor_2015"]), "ab": float(r["anteil_ab_2015"])})
neu = sorted(neu, key=lambda r: -r["ab"])[:14]

KZ = [("08100311", "reuterplatz", "Linden-Monokultur", "der Straßenbäume sind Linden, fast ausschließlich Winterlinden."),
      ("11501339", "karlshorst_west", "Ahorn-Schwerpunkt", "der Straßenbäume sind Ahorne – typisch für viele Planungsräume im Osten."),
      ("07200307", "bayerischer_platz", "Vielfältig", "erreicht hier die häufigste Gattung – einer der vielfältigsten Kieze der Stadt."),
      ("04400727", "flinsberger_platz", "Doppelter Erneuerungsdruck", "Linden; {alt} der Bäume stehen seit 60 Jahren oder länger.")]
kieze = []
for pid, bild, tag, satz in KZ:
    p = props[pid]
    satz = satz.replace("{alt}", p0(p["anteil_ueber_60_jahre"]) + " %")
    alt = (f"Punktkarte des Planungsraums {p['plr_name']} ({p['bezirk']}): {p['baeume']} Straßenbäume, "
           f"davon {p0(p['anteil_linde'])} Prozent Linden (grün) und {p0(p['anteil_ahorn'])} Prozent Ahorn (violett), übrige Gattungen grau.")
    kieze.append({**{k: p[k] for k in ("plr_name", "bezirk", "baeume", "gattungen", "top_gattung_anteil")}, "bild": bild, "tag": tag, "satz": satz, "alt": alt})
    im = cv2.imread(D("img", f"kiez_{bild}.png"))
    cv2.imwrite(D("img", f"kiez_{bild}.jpg"), cv2.resize(im, (900, 900), interpolation=cv2.INTER_AREA), [cv2.IMWRITE_JPEG_QUALITY, 88])
im = cv2.imread(D("img", "stadt_punktkarte.png"))
h = round(im.shape[0] * 2400 / im.shape[1])
cv2.imwrite(D("img", "stadt_punktkarte.jpg"), cv2.resize(im, (2400, h), interpolation=cv2.INTER_AREA), [cv2.IMWRITE_JPEG_QUALITY, 86])

html = open(D("web", "vorlage.html"), encoding="utf-8").read()
html = html.replace('height="1970"', f'height="{h}"')
for k, v in T.items():
    html = html.replace("{{" + k + "}}", v)
left = re.findall(r"\{\{(\w+)\}\}", html)
assert not left, left
js = lambda o: json.dumps(o, ensure_ascii=False, separators=(",", ":"))
html = (html.replace("/*__PLR__*/null", js(gj)).replace("/*__DEK__*/null", js(dek)).replace("/*__NEU__*/null", js(neu))
        .replace("/*__KIEZE__*/null", js(kieze)).replace("/*__ART__*/0", str(round(K["top_art_anteil"], 4)))
        .replace("/*__GAT__*/0", str(round(K["top_gattung_anteil"], 4))).replace("/*__FAM__*/0", str(round(K["top_familie_anteil"], 4))))
open(D("index.html"), "w", encoding="utf-8").write(html)
json.dump(T, open(D("web", "textwerte.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("index.html", len(html) // 1024, "KB")
print(json.dumps(T, ensure_ascii=False, indent=1))

# ---------- Poster (A1) ----------
SITE_URL = os.environ.get("SITE_URL", "OWNER.github.io/berlin-strassenbaeume")
im = cv2.imread(D("img", "stadt_punktkarte_gross.png"))
cv2.imwrite(D("img", "stadt_punktkarte_poster.jpg"), cv2.resize(im, (4200, round(im.shape[0] * 4200 / im.shape[1])), interpolation=cv2.INTER_AREA), [cv2.IMWRITE_JPEG_QUALITY, 90])
ps = open(D("web", "poster_vorlage.html"), encoding="utf-8").read()
for k, v in {**T, "site_url": SITE_URL}.items():
    ps = ps.replace("{{" + k + "}}", v)
assert not re.findall(r"\{\{(\w+)\}\}", ps)
ps = (ps.replace("/*__PLR__*/null", js(gj)).replace("/*__DEK__*/null", js(dek)).replace("/*__NEU__*/null", js(neu))
      .replace("/*__KIEZE__*/null", js(kieze)).replace("/*__ART__*/0", str(round(K["top_art_anteil"], 4)))
      .replace("/*__GAT__*/0", str(round(K["top_gattung_anteil"], 4))).replace("/*__FAM__*/0", str(round(K["top_familie_anteil"], 4))))
os.makedirs(D("poster"), exist_ok=True)
open(D("poster", "poster.html"), "w", encoding="utf-8").write(ps)
print("poster/poster.html")
