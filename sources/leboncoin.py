"""Leboncoin — France.  Mode : PC (navigateur).

Le site est protégé (DataDome) : il est lu avec un vrai navigateur sur ton PC.
Pas de filtre équipements sur Leboncoin : le bot ouvre chaque nouvelle
annonce candidate et cherche les équipements dans le titre + la description.
Structure relevée le 04/12/2026.
"""
from urllib.parse import urlencode

from .commun import entier, json_next_data

NOM = "Leboncoin"
MODE = "navigateur"
FILTRE_EQUIPEMENTS = False
BASE = "https://www.leboncoin.fr"

# valeur du filtre "u_car_brand" de Leboncoin
MARQUES = {"bmw": "BMW", "audi": "AUDI", "mercedes-benz": "MERCEDES-BENZ", "volkswagen": "VOLKSWAGEN",
           "land-rover": "LAND ROVER", "jaguar": "JAGUAR", "porsche": "PORSCHE"}
AVIS = {"Très bonne affaire": "top", "Bonne affaire": "bon"}


def url_recherche(valeur_marque, crit, page):
    p = {"category": 2, "u_car_brand": valeur_marque,
         "price": f"{crit.get('prix_min', 0)}-{crit['prix_max']}",
         "horse_power_din": f"{crit['puissance_min_ch']}-max", "sort": "time", "order": "desc"}
    if crit.get("km_max"):
        p["mileage"] = f"min-{crit['km_max']}"
    if crit.get("annee_min"):
        p["regdate"] = f"{crit['annee_min']}-max"
    if page > 1:
        p["page"] = page
    return f"{BASE}/recherche?{urlencode(p)}"


def _attrs(ad):
    return {a.get("key"): (a.get("value_label") or a.get("value")) for a in ad.get("attributes") or []}


def normaliser(ad, marque):
    at = _attrs(ad)
    loc = ad.get("location") or {}
    return {
        "id": f"lbc:{ad['list_id']}",
        "source": NOM,
        "url": ad.get("url") or f"{BASE}/ad/voitures/{ad['list_id']}",
        "marque": marque,
        "groupe": at.get("u_car_model") or at.get("model") or "",
        "modele": at.get("u_car_model") or "",
        "version": ad.get("subject") or "",
        "prix": (ad.get("price") or [None])[0],
        "km": entier(at.get("mileage")),
        "annee": entier(at.get("regdate")),
        "mois_annee": at.get("issuance_date") or at.get("regdate") or "",
        "ch": entier(at.get("horse_power_din")),
        "carburant": at.get("fuel") or "",
        "boite": at.get("gearbox") or "",
        "pays": "FR",
        "ville": loc.get("city") or "",
        "vendeur": "Pro" if (ad.get("owner") or {}).get("type") == "pro" else "Particulier",
        "photo": ((ad.get("images") or {}).get("urls") or [None])[0],
        "avis_prix": AVIS.get(at.get("car_price_positioning"), ""),
        "equipements": [],
        "description": ad.get("body") or "",
    }


def rechercher(ctx):
    for marque, cm in ctx.cfg["marques"].items():
        valeur = MARQUES.get(cm["slug"])
        if not valeur:
            continue
        for page in range(1, ctx.pages + 1):
            try:
                s = json_next_data(ctx.http.get(url_recherche(valeur, ctx.crit, page))).get("searchData") or {}
            except Exception as e:
                ctx.erreur(f"{NOM} {marque} p{page} : {e}")
                break
            ads = s.get("ads") or []
            if page == 1 and not ads:
                ctx.erreur(f"{NOM} {marque} : 0 résultat (valeur de marque '{valeur}' à vérifier)")
            annonces = [normaliser(ad, marque) for ad in ads if ad.get("list_id")]
            yield from annonces
            if len(ads) < 30 or (page > 1 and ctx.tout_vu(annonces)):
                break


def details(http, a):
    ad = json_next_data(http.get(a["url"])).get("ad") or {}
    return {"description": ad.get("body") or "",
            "photos": ((ad.get("images") or {}).get("urls") or [])[:6]}
