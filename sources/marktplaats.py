"""Marktplaats — Pays-Bas.  Mode : cloud (http).

Utilise l'API JSON publique du site. Filtres équipements appliqués par la
plateforme (identifiants relevés le 04/12/2026), puis re-vérifiés sur la
liste d'options de chaque annonce.
"""
from urllib.parse import urlencode

from .commun import ch_depuis_texte, entier, sans_accents

NOM = "Marktplaats"
MODE = "http"
FILTRE_EQUIPEMENTS = True
BASE = "https://www.marktplaats.nl"

IDS = {"sieges_chauffants": 11563, "sieges_electriques": 11793, "regulateur": 11565}
SELLERIE = {"cuir": [13979, 13981], "cuir_partiel": [13981], "alcantara": [13977, 13980]}
PAR_PAGE = 100


def url_recherche(crit, page):
    p = [("l1CategoryId", 91), ("limit", PAR_PAGE), ("offset", (page - 1) * PAR_PAGE),
         ("sortBy", "SORT_INDEX"), ("sortOrder", "DECREASING"),
         ("attributeRanges[]", f"PriceCents:{crit.get('prix_min', 0) * 100}:{crit['prix_max'] * 100}"),
         ("attributeRanges[]", f"engineHorsepower:{crit['puissance_min_ch']}:null")]
    for k, i in IDS.items():
        if crit.get(k):
            p.append(("attributesById[]", i))
    ids = sorted({i for s in crit.get("sellerie", []) for i in SELLERIE.get(s, [])})
    p += [("attributesById[]", i) for i in ids]
    if crit.get("km_max"):
        p.append(("attributeRanges[]", f"mileage:null:{crit['km_max']}"))
    if crit.get("annee_min"):
        p.append(("attributeRanges[]", f"constructionYear:{crit['annee_min']}:null"))
    return f"{BASE}/lrp/api/search?{urlencode(p)}"


def _attr(x, cle):
    for a in (x.get("attributes") or []) + (x.get("extendedAttributes") or []):
        if a.get("key") == cle:
            return a.get("values") or [a.get("value")]
    return []


def normaliser(x, marque):
    titre = x.get("title") or ""
    modele = (_attr(x, "model") or [""])[0]
    ch = ch_depuis_texte((_attr(x, "engineHorsepower") or [""])[0]) or ch_depuis_texte(x.get("description"))
    photo = (x.get("imageUrls") or [None])[0]
    if photo and photo.startswith("//"):
        photo = "https:" + photo.replace("$_82", "$_85")
    loc = x.get("location") or {}
    return {
        "id": f"mp:{x['itemId']}",
        "source": NOM,
        "url": BASE + x.get("vipUrl", ""),
        "marque": marque,
        "groupe": modele,
        "modele": modele,
        "version": titre,
        "prix": ((x.get("priceInfo") or {}).get("priceCents") or 0) // 100,
        "km": entier((_attr(x, "mileage") or [None])[0]),
        "annee": entier((_attr(x, "constructionYear") or [None])[0]),
        "mois_annee": (_attr(x, "constructionYear") or [""])[0],
        "ch": ch,
        "carburant": (_attr(x, "fuel") or [""])[0],
        "boite": "Automatique" if "automaat" in sans_accents((_attr(x, "transmission") or [""])[0]) else "Manuelle",
        "pays": "NL" if loc.get("countryName", "Nederland") == "Nederland" else (loc.get("countryAbbreviation") or ""),
        "ville": loc.get("cityName") or "",
        "vendeur": "Particulier" if "Particulier" in _attr(x, "advertiser") else "Pro",
        "photo": photo,
        "avis_prix": "",
        "equipements": _attr(x, "options") + _attr(x, "upholstery"),
        "description": x.get("description") or "",
    }


def rechercher(ctx):
    slugs = {cm["slug"]: m for m, cm in ctx.cfg["marques"].items()}
    for page in range(1, ctx.pages + 1):
        try:
            j = ctx.http.get_json(url_recherche(ctx.crit, page))
        except Exception as e:
            ctx.erreur(f"{NOM} p{page} : {e}")
            return
        brutes = j.get("listings") or []
        annonces = []
        for x in brutes:
            parts = (x.get("vipUrl") or "").split("/")      # /v/auto-s/<marque>/m123-...
            marque = slugs.get(parts[3]) if len(parts) > 3 else None
            if marque:
                annonces.append(normaliser(x, marque))
        yield from annonces
        if len(brutes) < PAR_PAGE or (page > 1 and ctx.tout_vu(annonces)):
            return
