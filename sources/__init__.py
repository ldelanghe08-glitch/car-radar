"""Une plateforme = un fichier dans ce dossier.

Pour en ajouter une, copie _modele_nouvelle_source.py, remplis-le, puis
ajoute-la dans la liste SOURCES ci-dessous (et active-la dans config.yaml).
"""
from . import autoscout24, leboncoin, marktplaats, mobilede

SOURCES = {
    "autoscout24": autoscout24,
    "marktplaats": marktplaats,
    "mobilede": mobilede,
    "leboncoin": leboncoin,
}
