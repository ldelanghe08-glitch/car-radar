"""mobile.de — Allemagne (+ quelques pros européens).  Mode : PC (navigateur).

Le site est protégé contre les robots : il est lu avec un vrai navigateur
Chrome piloté sur ton PC. Filtres équipements appliqués par la plateforme.
Structure relevée le 04/12/2026.
"""
import json
import re
from urllib.parse import urlencode

from .commun import Blocage, ch_depuis_texte, entier, flight_next, gamme_depuis_modele, objet_json_apres

NOM = "mobile.de"
MODE = "navigateur"
FILTRE_EQUIPEMENTS = True
BASE = "https://suchen.mobile.de"

MARQUES = {"bmw": 3500, "audi": 1900, "mercedes-benz": 17200, "volkswagen": 25200,
           "land-rover": 14800, "jaguar": 12400, "porsche": 20100}
FEATURES = {"sieges_chauffants": "ELECTRIC_HEATED_SEATS", "sieges_electriques": "ELECTRIC_ADJUSTABLE_SEATS",
            "regulateur": "CRUISE_CONTROL"}
SELLERIE = {"cuir": "LEATHER", "cuir_partiel": "PARTIAL_LEATHER", "alcantara": "ALCANTARA"}
AVIS = {"VERY_GOOD_PRICE": "top", "GOOD_PRICE": "bon"}


def url_recherche(id_marque, crit, page):
    p = [("isSearchRequest", "true"), ("s", "Car"), ("vc", "Car"), ("ms", f"{id_marque};;;"),
         ("p", f"{crit.get('prix_min', '')}:{crit['prix_max']}"),
         ("pw", f"{round(crit['puissance_min_ch'] * 0.7355)}:"), ("sb", "doc"), ("od", "down")]
    p += [("fe", v) for k, v in FEATURES.items() if crit.get(k)]
    p += [("it", SELLERIE[s]) for s in crit.get("sellerie", []) if s in SELLERIE]
    if crit.get("km_max"):
        p.append(("ml", f":{crit['km_max']}"))
    if crit.get("annee_min"):
        p.append(("fr", f"{crit['annee_min']}:"))
    if page > 1:
        p.append(("pageNumber", page))
    return f"{BASE}/fahrzeuge/search.html?{urlencode(p)}"


def extraire(html):
    """Renvoie (liste d'annonces brutes, titres {id: titre}, photos {id: url})."""
    f = flight_next(html)
    sr = objet_json_apres(f, "searchResults") if '"searchResults":{' in f else None
    if not sr or "listings" not in sr:
        raise Blocage("pas de résultats lisibles (captcha ou page modifiée)")
    titres, photos = {}, {}
    for l in sr["listings"]:
        i = f.find(f'"listingId":{l["id"]}')
        if i >= 0:
            m = re.search(r'"title":"((?:[^"\\]|\\.)*)"', f[i:i + 8000])
            if m:
                try:
                    titres[l["id"]] = json.loads('"' + m.group(1) + '"')
                except ValueError:
                    titres[l["id"]] = m.group(1)
    for m in re.finditer(r'details\.html\?id=(\d+).{0,3000}?<img[^>]+src="(https://img\.classistatic\.de/[^"]+)"', html, re.S):
        photos.setdefault(int(m.group(1)), m.group(2).replace("&amp;", "&"))
    return sr["listings"], titres, photos


def normaliser(l, marque, titre, photo):
    a = l.get("attr") or {}
    modele = (l.get("model") or {}).get("localized") or ""
    fr = a.get("fr") or ""
    return {
        "id": f"mde:{l['id']}",
        "source": NOM,
        "url": f"{BASE}/fahrzeuge/details.html?id={l['id']}",
        "marque": marque,
        "groupe": gamme_depuis_modele(marque, modele),
        "modele": modele,
        "version": titre or "",
        "prix": ((l.get("price") or {}).get("grs") or {}).get("amount"),
        "km": entier(a.get("ml")),
        "annee": entier(fr[-4:]) if len(fr) >= 4 else None,
        "mois_annee": fr,
        "ch": ch_depuis_texte(a.get("pw")),
        "carburant": a.get("ft") or "",
        "boite": "Automatique" if "auto" in (a.get("tr") or "").lower() else (a.get("tr") or ""),
        "pays": a.get("cn") or "DE",
        "ville": a.get("loc") or "",
        "vendeur": "Pro" if (l.get("contact") or {}).get("enumType") == "DEALER" else "Particulier",
        "photo": photo,
        "avis_prix": AVIS.get((l.get("priceRating") or {}).get("rating"), ""),
        "equipements": [],
    }


def rechercher(ctx):
    for marque, cm in ctx.cfg["marques"].items():
        id_marque = MARQUES.get(cm["slug"])
        if not id_marque:
            continue
        for page in range(1, ctx.pages + 1):
            try:
                brutes, titres, photos = extraire(ctx.http.get(url_recherche(id_marque, ctx.crit, page)))
            except Exception as e:
                ctx.erreur(f"{NOM} {marque} p{page} : {e}")
                break
            annonces = [normaliser(l, marque, titres.get(l["id"]), photos.get(l["id"])) for l in brutes]
            yield from annonces
            if len(brutes) < 20 or ctx.tout_vu(annonces):
                break


def details(http, a):
    html = http.get(a["url"])
    texte = re.sub(r"<[^>]+>", " ", html)
    texte = re.sub(r"\s+", " ", texte)
    # On garde seulement la zone "Ausstattung" (équipements) + description
    i = texte.find("Ausstattung")
    return {"description": texte[i:i + 5000] if i >= 0 else texte[:5000]}
