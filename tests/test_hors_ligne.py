"""Test complet sans réseau, sur de vraies annonces capturées le 04/12/2026.
Lancer depuis le dossier du bot :  python tests/test_hors_ligne.py
"""
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path
from urllib.parse import parse_qs, urlparse

RACINE = Path(__file__).resolve().parents[1]
T = RACINE / "tests"
sys.path.insert(0, str(RACINE))

import yaml  # noqa: E402
import bot  # noqa: E402

AS24 = json.loads((T / "fixture_autoscout24.json").read_text(encoding="utf-8"))
MP = json.loads((T / "fixture_marktplaats.json").read_text(encoding="utf-8"))
LBC = json.loads((T / "fixture_leboncoin.json").read_text(encoding="utf-8"))
LBC_D = json.loads((T / "fixture_leboncoin_details.json").read_text(encoding="utf-8"))
MDE = (T / "fixture_mobilede.html").read_text(encoding="utf-8")
EXTRA = {"as24": [], "lbc": []}


def _vider(html):
    def f(m):
        arr = json.loads(m.group(1))
        c = arr[1]
        if '"searchResults":' in c:
            i = c.index('"listings":[')
            c = c[:i] + '"listings":[]}}]'
        return "<script>self.__next_f.push(" + json.dumps([1, c]) + ")</script>"
    return re.sub(r"<script>self\.__next_f\.push\((\[.*?\])\)</script>", f, html, flags=re.S)


MDE_VIDE = _vider(MDE)
APPELS = []


def next_data(pp):
    return f'<script id="__NEXT_DATA__" type="application/json">{json.dumps({"props": {"pageProps": pp}})}</script>'


class Faux:
    def __init__(self, *a, **k):
        pass

    def get(self, url):
        APPELS.append(url)
        u = urlparse(url)
        q = parse_qs(u.query)
        page = int((q.get("page") or q.get("pageNumber") or ["1"])[0])
        if "autoscout24" in u.netloc and u.path.startswith("/lst/"):
            slug = u.path.split("/")[2]
            l = AS24[slug]["listings"] + [x for x in EXTRA["as24"] if x["_slug"] == slug] if page == 1 else []
            return next_data({"listings": l, "numberOfPages": 1})
        if "autoscout24" in u.netloc:
            return next_data({"listingDetails": {"vehicle": {"equipment": {"c": [
                {"id": "Sièges chauffants"}, {"id": "Sièges électriques avec fonction mémoire"}]}},
                "description": "Toit ouvrant <b>panoramique</b>", "images": []}})
        if "mobile.de" in u.netloc and "details" in u.path:
            return "<html>Ausstattung Sitzheizung Memory-Sitze</html>"
        if "mobile.de" in u.netloc:
            if q["ms"][0].startswith("3500") and page == 1:
                return MDE
            return MDE_VIDE
        if "leboncoin" in u.netloc and "/ad/" in u.path:
            i = u.path.rsplit("/", 1)[1]
            return next_data({"ad": {"body": LBC_D.get(i, ""), "images": {"urls": []}}})
        if "leboncoin" in u.netloc:
            ads = (LBC["ads"] + EXTRA["lbc"]) if q["u_car_brand"][0] == "BMW" and page == 1 else []
            return next_data({"searchData": {"ads": ads, "total": len(ads)}})
        raise AssertionError("URL inattendue " + url)

    def get_json(self, url):
        APPELS.append(url)
        off = int(parse_qs(urlparse(url).query)["offset"][0])
        return {"listings": MP["listings"] if off == 0 else []}

    def fermer(self):
        pass


def run():
    tmp = Path(tempfile.mkdtemp())
    bot.DATA, bot.DOCS = tmp / "data", tmp / "docs"
    bot.Http = bot.Navigateur = Faux
    cfg = yaml.safe_load((RACINE / "config.yaml").read_text(encoding="utf-8"))
    cfg["bot"]["verification_equipements"] = "stricte"
    cfg["bot"]["pause_entre_requetes"] = [0, 0]
    envoyes = []
    bot.telegram = lambda cfg, m, **d: envoyes.append((m, d)) or True

    # ---------- 1er passage cloud + pc : remplit la base, 1 message chacun
    c1 = bot.passage(cfg, "cloud")
    p1 = bot.passage(cfg, "pc")
    src_c = {a["source"] for a in c1}
    src_p = {a["source"] for a in p1}
    print(f"Cloud : {len(c1)} annonces ({src_c}) | PC : {len(p1)} annonces ({src_p})")
    assert src_c == {"AutoScout24", "Marktplaats"} and src_p == {"mobile.de", "Leboncoin"}
    assert len(envoyes) == 2 and all("en route" in e[1]["text"] for e in envoyes)

    mp = {a["id"]: a for a in c1 if a["source"] == "Marktplaats"}
    assert set(mp) == {"mp:m2467946663", "mp:m2462294731", "mp:m2464152289"}, mp.keys()  # Evoque + Jeep exclus
    assert mp["mp:m2467946663"]["prioritaire"] and mp["mp:m2462294731"]["groupe"] == "5-Serie"
    lbc = {a["id"]: a for a in p1 if a["source"] == "Leboncoin"}
    # Série 3 : équipements trouvés ; Série 5 : "sièges électriques" jamais cité -> exclue (mode strict)
    # X1 : hors modèles ; X3 : aucun équipement cité -> exclu
    assert set(lbc) == {"lbc:3285938179"}, lbc.keys()
    assert lbc["lbc:3285938179"]["prioritaire"]
    mde = {a["id"]: a for a in p1 if a["source"] == "mobile.de"}
    assert set(mde) == {"mde:59760525812352"}, mde.keys()                  # X1 exclu
    m = mde["mde:59760525812352"]
    assert m["groupe"] == "Série 5" and m["ch"] == 306 and m["version"].startswith("BMW 535i") and m["photo"]

    # ---------- 2e passage : une nouvelle annonce sur AutoScout24 et une sur Leboncoin
    n = json.loads(json.dumps(AS24["bmw"]["listings"][0]))
    n.update(id="test-nouvelle", _slug="bmw", url="/offres/test")
    n["vehicle"].update(modelGroup="Série 3", model="330", modelVersionInput="330d xDrive M Sport")
    n["price"]["priceRaw"] = 12900
    EXTRA["as24"].append(n)
    nl = json.loads(json.dumps(LBC["ads"][0]))
    nl.update(list_id=999, subject="BMW 530d Touring Luxury", url="https://www.leboncoin.fr/ad/voitures/999")
    nl["attributes"][1]["value_label"] = "Série 5"
    LBC_D["999"] = "Sièges chauffants électriques, régulateur adaptatif, cuir Dakota, affichage tête haute"
    EXTRA["lbc"].append(nl)
    envoyes.clear()
    c2, p2 = bot.passage(cfg, "cloud"), bot.passage(cfg, "pc")
    assert [a["id"] for a in c2] == ["as24:test-nouvelle"] and [a["id"] for a in p2] == ["lbc:999"], (c2, p2)
    assert len(envoyes) == 2
    for m, d in envoyes:
        print("\n--- Alerte Telegram ---\n" + (d.get("caption") or d.get("text")))

    # ---------- 3e passage : rien de neuf, aucune alerte
    envoyes.clear()
    assert bot.passage(cfg, "cloud") == [] and bot.passage(cfg, "pc") == [] and not envoyes

    page = (bot.DOCS / "local.html").read_text(encoding="utf-8")
    assert "test-nouvelle" in page and "lbc:999" in page and "/*__DONNEES__*/null" not in page
    shutil.copy(bot.DOCS / "local.html", T / "apercu.html")
    print("\nOK — tous les tests passent. Aperçu de la page : tests/apercu.html")


if __name__ == "__main__":
    run()
