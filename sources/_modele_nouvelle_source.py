"""MODÈLE pour ajouter une plateforme (ex. Willhaben, Otomoto, Subito, La Centrale…).

1. Copie ce fichier sous un nouveau nom (ex. willhaben.py).
2. Remplis les 3 fonctions. Le plus simple : ouvre une page de résultats du
   site dans Chrome, clic droit > "Afficher le code source", et cherche
   "__NEXT_DATA__" : beaucoup de sites y rangent leurs annonces en JSON
   (json_next_data() les lit pour toi).
3. Ajoute-le dans sources/__init__.py et dans "sources:" de config.yaml.

Astuce : tu peux demander à Claude de le faire en lui donnant l'URL du site.
"""
from .commun import entier, json_next_data  # noqa: F401

NOM = "Nom du site"
MODE = "http"              # "http" (cloud) ou "navigateur" (PC, pour les sites protégés)
FILTRE_EQUIPEMENTS = False  # True si l'URL de recherche filtre déjà sièges chauffants/élec/régulateur/cuir


def rechercher(ctx):
    """Doit produire (yield) des annonces au format standard ci-dessous.

    ctx.cfg / ctx.crit : la config ; ctx.pages : nb de pages à lire ;
    ctx.http.get(url) -> HTML ; ctx.http.get_json(url) -> dict ;
    ctx.tout_vu(liste) -> True si toutes déjà connues (pour s'arrêter) ;
    ctx.erreur(texte) pour signaler un problème.
    """
    for marque, cm in ctx.cfg["marques"].items():
        for page in range(1, ctx.pages + 1):
            # html = ctx.http.get(f"https://exemple.com/recherche?marque={cm['slug']}&page={page}")
            # data = json_next_data(html)
            annonces = []
            # for x in data["annonces"]:
            #     annonces.append({
            #         "id": f"ex:{x['id']}",   # préfixe unique par site
            #         "source": NOM, "url": ..., "marque": marque,
            #         "groupe": "Série 3",      # gamme (comme dans config.yaml)
            #         "modele": "320", "version": "320d Luxury",
            #         "prix": 12900, "km": 150000, "annee": 2016, "mois_annee": "06/2016",
            #         "ch": 190, "carburant": "Diesel", "boite": "Automatique",
            #         "pays": "AT", "ville": "Wien", "vendeur": "Pro",
            #         "photo": "https://...jpg", "avis_prix": "",
            #         "equipements": [], "description": "",
            #     })
            yield from annonces
            if not annonces or ctx.tout_vu(annonces):
                break


def details(http, a):
    """Optionnel : lit la fiche complète. Renvoie un dict avec description/equipements/photos."""
    return {}
