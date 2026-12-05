"""AutoScout24 — couvre DE, AT, BE, ES, FR, IT, LU, NL.  Mode : cloud (http).

Filtres équipements appliqués directement par la plateforme.
Testé le 04/12/2026 sur de vraies annonces.
"""
import re
from urllib.parse import urlencode

from .commun import ch_depuis_texte, entier, json_next_data

NOM = "AutoScout24"
MODE = "http"
FILTRE_EQUIPEMENTS = True
BASE = "https://www.autoscout24.fr"

EQ_IDS = {"sieges_chauffants": 34, "sieges_electriques": 16, "regulateur": 38}
SELLERIE = {"cuir": "FL", "cuir_partiel": "PL", "alcantara": "AL"}
PAYS = {"AT": "A", "BE": "B", "DE": "D", "ES": "E", "FR": "F", "IT": "I", "LU": "L", "NL": "NL"}


def url_recherche(slug, crit, pays, page=1):
    p = {
        "atype": "C",
        "cy": ",".join(PAYS[c] for c in pays if c in PAYS) or ",".join(PAYS.values()),
        "priceto": crit["prix_max"],
        "powerfrom": max(1, round(crit["puissance_min_ch"] * 0.7355)),
        "powertype": "kw",
        "sort": "age",
        "desc": 1,
        "ustate": "N,U",
    }
    if crit.get("prix_min"):
        p["pricefrom"] = crit["prix_min"]
    eq = [str(i) for k, i in EQ_IDS.items() if crit.get(k)]
    if eq:
        p["eq"] = ",".join(eq)
    if crit.get("sellerie"):
        p["upholstery"] = ",".join(SELLERIE[s] for s in crit["sellerie"] if s in SELLERIE)
    if crit.get("km_max"):
        p["kmto"] = crit["km_max"]
    if crit.get("annee_min"):
        p["fregfrom"] = crit["annee_min"]
    if page > 1:
        p["page"] = page
    return f"{BASE}/lst/{slug}?{urlencode(p)}"


def _photo(u):
    return re.sub(r"/\d+x\d+\.webp$", "/720x540.webp", u) if u else None


def normaliser(x, marque):
    v = x.get("vehicle", {})
    t = x.get("tracking", {})
    reg = t.get("firstRegistration") or ""
    ch = None
    for d in x.get("vehicleDetails") or []:
        if d.get("iconName") == "speedometer":
            ch = ch_depuis_texte(d.get("data"))
    return {
        "id": f"as24:{x['id']}",
        "source": NOM,
        "url": BASE + x["url"] if str(x.get("url", "")).startswith("/") else x.get("url"),
        "marque": marque,
        "groupe": v.get("modelGroup") or "",
        "modele": v.get("model") or "",
        "version": (v.get("modelVersionInput") or "").strip(),
        "prix": (x.get("price") or {}).get("priceRaw") or entier(t.get("price")),
        "km": entier(t.get("mileage")),
        "annee": entier(reg[-4:]) if len(reg) >= 4 else None,
        "mois_annee": reg.replace("-", "/"),
        "ch": ch,
        "carburant": v.get("fuel") or "",
        "boite": v.get("transmission") or "",
        "pays": (x.get("location") or {}).get("countryCode") or "",
        "ville": ((x.get("location") or {}).get("city") or "").title(),
        "vendeur": "Pro" if (x.get("seller") or {}).get("type") == "Dealer" else "Particulier",
        "photo": _photo((x.get("images") or [None])[0]),
        "avis_prix": {"top-price": "top", "good-price": "bon"}.get(t.get("priceLabel"), ""),
        "equipements": [],
    }


def rechercher(ctx):
    for marque, cm in ctx.cfg["marques"].items():
        for page in range(1, ctx.pages + 1):
            try:
                pp = json_next_data(ctx.http.get(url_recherche(cm["slug"], ctx.crit, ctx.cfg["pays"], page)))
            except Exception as e:
                ctx.erreur(f"{NOM} {marque} p{page} : {e}")
                break
            brutes = pp.get("listings") or []
            annonces = [normaliser(x, marque) for x in brutes]
            yield from annonces
            if page >= (pp.get("numberOfPages") or 1) or ctx.tout_vu(annonces):
                break


def details(http, a):
    pp = json_next_data(http.get(a["url"]))
    ld = pp.get("listingDetails") or {}
    eq = []
    for items in ((ld.get("vehicle") or {}).get("equipment") or {}).values():
        for it in items or []:
            if isinstance(it, dict) and it.get("id"):
                eq.append(it["id"])
    desc = re.sub(r"<[^>]+>", " ", ld.get("description") or "")
    return {"equipements": eq, "description": re.sub(r"\s+", " ", desc).strip(),
            "photos": [_photo(p) for p in (ld.get("images") or [])[:6]]}
