"""Outils partagés par toutes les plateformes."""
import json
import re
import unicodedata


class Blocage(Exception):
    """La plateforme a renvoyé un captcha / une page anti-robot."""


def sans_accents(s):
    s = unicodedata.normalize("NFKD", str(s or ""))
    return "".join(c for c in s if not unicodedata.combining(c)).lower().strip()


def gamme_canonique(s):
    """'Série 3', '3er Reihe', '3-Serie', 'Classe C', 'C-Klasse' -> '3', 'c'."""
    s = sans_accents(s).replace("-", " ")
    s = re.sub(r"\b(\d)er\b", r"\1", s)
    s = re.sub(r"\b(serie|series|reihe|classe|klasse|class|klasa|clase)\b", " ", s)
    return re.sub(r"\s+", " ", s).strip()


MERCEDES = re.compile(r"^(CLA|CLS|CLK|CLC|CLE|CL|GLA|GLB|GLC|GLE|GLK|GLS|GL|SLC|SLK|SLR|SLS|SL|ML|EQ\w|[ABCEGSRVX])\b", re.I)


def gamme_depuis_modele(marque, modele):
    """Devine la gamme quand la plateforme ne donne que le modèle précis (ex. mobile.de '520')."""
    m = (modele or "").strip()
    slug = sans_accents(marque)
    if "bmw" in slug:
        if re.match(r"^\d{3}", m):
            return f"Série {m[0]}"
        r = re.match(r"^([XMZi]\d)", m)
        return r.group(1) if r else m
    if "mercedes" in slug:
        r = MERCEDES.match(m)
        return r.group(1).upper() if r else m
    if "audi" in slug:
        r = re.match(r"^(RS ?Q?\d|SQ\d|[ASQ]\d|TTS?|R8)", m, re.I)
        return r.group(1) if r else m
    return m


def entier(s):
    if s is None:
        return None
    d = re.sub(r"[^\d]", "", str(s))
    return int(d) if d else None


def ch_depuis_texte(s):
    """'140 kW (190 PS)' / '190 ch' / '190 pk' -> 190"""
    s = str(s or "")
    m = re.search(r"(\d{2,4})\s*(ch|ps|pk|cv|hp)\b", s, re.I)
    if m:
        return int(m.group(1))
    m = re.search(r"(\d{2,4})\s*kw", s, re.I)
    return round(int(m.group(1)) * 1.35962) if m else None


def json_next_data(html):
    m = re.search(r'<script id="__NEXT_DATA__" type="application/json"[^>]*>(.*?)</script>', html, re.S)
    if not m:
        raise Blocage("page sans données (captcha ou blocage anti-robot ?)")
    return json.loads(m.group(1))["props"]["pageProps"]


def flight_next(html):
    """Reconstitue le flux de données des sites Next.js récents (self.__next_f.push)."""
    morceaux = []
    for m in re.finditer(r"<script[^>]*>self\.__next_f\.push\((\[.*?\])\)</script>", html, re.S):
        try:
            v = json.loads(m.group(1))
            if len(v) > 1 and isinstance(v[1], str):
                morceaux.append(v[1])
        except ValueError:
            pass
    return "".join(morceaux)


def objet_json_apres(texte, cle):
    """Extrait l'objet JSON qui suit '"cle":' dans un gros texte."""
    i = texte.find(f'"{cle}":')
    if i < 0:
        return None
    i = texte.index(":", i) + 1
    obj, _ = json.JSONDecoder().raw_decode(texte[i:].lstrip())
    return obj


# Mots-clés pour vérifier les équipements quand la plateforme n'a pas de filtre
MOTS_EQUIPEMENTS = {
    "sieges_chauffants": ["sièges chauffants", "siège chauffant", "sieges avant chauffants", "chauffage des sièges",
                          "sitzheizung", "beheizbare sitze", "stoelverwarming", "heated seat", "seat heating",
                          "sedili riscaldati", "riscaldamento sedili", "asientos calefactables", "asientos calefactados",
                          "podgrzewane fotele", "podgrzewanie foteli", "shz"],
    "sieges_electriques": ["sièges électriques", "siège électrique", "sièges à réglage électrique", "réglage électrique des sièges",
                           "sièges avant électriques", "sitze elektrisch", "elektrisch verstellbare sitze", "elektr. sitze",
                           "elektrische stoelverstelling", "electric seats", "power seats", "sedili elettrici",
                           "regolazione elettrica dei sedili", "asientos eléctricos", "elektrycznie regulowane fotele",
                           "mémoire", "memory"],
    "regulateur": ["régulateur", "regulateur de vitesse", "tempomat", "cruise", "regolatore di velocità",
                   "cruise control", "control de crucero", "velocidad de crucero", "tempomat", "distronic",
                   "abstandsregeltempomat", "acc adaptatif"],
    "cuir": ["cuir", "leder", "leather", "pelle", "cuero", "piel", "skóra", "skórzana", "alcantara", "lederen"],
}


# Tournures libres : "sièges avant électriques et chauffants", "sieges elec. chauffants"…
MOTIFS_EQUIPEMENTS = {
    "sieges_chauffants": [r"sieges?[^|;:\n]{0,40}chauff", r"chauff\w*[^|;:\n]{0,15}sieges?"],
    "sieges_electriques": [r"sieges?[^|;:\n]{0,40}elec", r"elec\w*\.?[^|;:\n]{0,15}sieges?"],
    "regulateur": [r"regul\w*[^|;:\n]{0,15}vitesse"],
}


def equipements_trouves(texte, crit):
    """Renvoie la liste des équipements obligatoires NON trouvés dans le texte."""
    t = sans_accents(texte)
    manquants = []
    for cle in ("sieges_chauffants", "sieges_electriques", "regulateur"):
        ok = any(sans_accents(m) in t for m in MOTS_EQUIPEMENTS[cle]) or \
            any(re.search(r, t) for r in MOTIFS_EQUIPEMENTS.get(cle, []))
        if crit.get(cle) and not ok:
            manquants.append(cle)
    if crit.get("sellerie") and not any(sans_accents(m) in t for m in MOTS_EQUIPEMENTS["cuir"]):
        manquants.append("sellerie")
    return manquants
