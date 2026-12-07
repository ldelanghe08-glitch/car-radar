#!/usr/bin/env python3
"""CAR RADAR — surveille les annonces auto en Europe et alerte sur Telegram.

  python bot.py --mode cloud            un passage, sites "cloud" (c'est ce que fait GitHub)
  python bot.py --mode pc --boucle 5    sur ton PC, en continu, toutes les 5 min
  python bot.py --test-telegram         envoie un message de test
"""
import argparse
import datetime as dt
import html as _html
import json
import os
import random
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import yaml

from sources import SOURCES
from sources.commun import Blocage, equipements_trouves, gamme_canonique, gamme_depuis_modele, sans_accents

ICI = Path(__file__).resolve().parent
DATA, DOCS = ICI / "data", ICI / "docs"
DRAPEAUX = {"DE": "🇩🇪", "AT": "🇦🇹", "BE": "🇧🇪", "ES": "🇪🇸", "FR": "🇫🇷", "IT": "🇮🇹", "LU": "🇱🇺", "NL": "🇳🇱",
            "PL": "🇵🇱", "PT": "🇵🇹", "CH": "🇨🇭", "CZ": "🇨🇿", "SE": "🇸🇪", "DK": "🇩🇰"}
NOMS_EQUIP = {"sieges_chauffants": "sièges chauffants", "sieges_electriques": "sièges électriques",
              "regulateur": "régulateur", "sellerie": "cuir/alcantara"}


def log(*a):
    print(dt.datetime.now().strftime("%H:%M:%S"), *a, flush=True)


# =============================================================== CLIENTS WEB
class Http:
    """Client léger (cloud). Se fait passer pour Chrome si curl_cffi est installé."""

    def __init__(self, pause):
        self.pause, self.derniere = pause, 0.0
        try:
            from curl_cffi import requests as cr
            self.s = cr.Session(impersonate="chrome")
        except ImportError:
            import requests
            self.s = requests.Session()
            self.s.headers["User-Agent"] = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                                            "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")
        self.s.headers["Accept-Language"] = "fr-FR,fr;q=0.9,en;q=0.8"

    def _attendre(self):
        reste = random.uniform(*self.pause) - (time.time() - self.derniere)
        if reste > 0:
            time.sleep(reste)
        self.derniere = time.time()

    def get(self, url):
        self._attendre()
        r = self.s.get(url, timeout=30)
        if r.status_code in (403, 429):
            raise Blocage(f"HTTP {r.status_code} (la plateforme freine le bot)")
        r.raise_for_status()
        return r.text

    def get_json(self, url):
        return json.loads(self.get(url))

    def fermer(self):
        pass


class Navigateur(Http):
    """Vrai Chrome piloté (PC) pour les sites protégés : mobile.de, Leboncoin…"""

    def __init__(self, pause, visible=True):
        from playwright.sync_api import sync_playwright
        self.pause, self.derniere = pause, 0.0
        self.pw = sync_playwright().start()
        opts = dict(user_data_dir=str(DATA / "navigateur"), headless=not visible,
                    viewport={"width": 1300, "height": 900}, locale="fr-FR")
        try:
            self.ctx = self.pw.chromium.launch_persistent_context(channel="chrome", **opts)
        except Exception:  # Chrome pas installé -> Chromium de Playwright
            self.ctx = self.pw.chromium.launch_persistent_context(**opts)
        self.page = self.ctx.pages[0] if self.ctx.pages else self.ctx.new_page()

    def get(self, url):
        self._attendre()
        self.page.goto(url, wait_until="domcontentloaded", timeout=60000)
        self.page.wait_for_timeout(random.randint(1500, 3000))
        h = self.page.content()
        if "captcha-delivery.com" in h or "geo.captcha" in h or "Access Denied" in h[:3000]:
            raise Blocage("captcha à résoudre dans la fenêtre du bot sur ton PC")
        return h

    def get_json(self, url):
        return json.loads(self.page.evaluate("u => fetch(u).then(r => r.text())", url))

    def fermer(self):
        try:
            self.ctx.close()
            self.pw.stop()
        except Exception:
            pass


# ================================================================== FILTRES
def regle_ok(a, regle):
    groupes = regle.get("groupe", "*")
    if groupes != "*":
        groupes = [groupes] if isinstance(groupes, str) else groupes
        voulu = {gamme_canonique(g) for g in groupes}
        candidats = {gamme_canonique(a["groupe"]), gamme_canonique(gamme_depuis_modele(a["marque"], a["modele"]))}
        if not voulu & candidats:
            return False
    if regle.get("contient") and not re.search(regle["contient"], f'{a["modele"]} {a["version"]}', re.I):
        return False
    if regle.get("annee_min") and (a["annee"] or 0) < regle["annee_min"]:
        return False
    return True


def correspond(a, cfg_marque, crit):
    if not any(regle_ok(a, r) for r in cfg_marque["regles"]):
        return False
    if not a["prix"] or a["prix"] > crit["prix_max"] or a["prix"] < crit.get("prix_min", 0):
        return False
    if a["ch"] is not None and a["ch"] < crit["puissance_min_ch"] - 1:
        return False
    if crit.get("km_max") and (a["km"] or 0) > crit["km_max"]:
        return False
    if crit.get("annee_min") and (a["annee"] or 0) < crit["annee_min"]:
        return False
    if crit.get("boite") and (crit["boite"] == "automatique") != ("auto" in sans_accents(a["boite"])):
        return False
    return True


def texte_annonce(a):
    return " | ".join([a.get("version", "")] + a.get("equipements", []) + [a.get("description", "")])


def scorer(a, bonus, crit):
    t = sans_accents(texte_annonce(a))
    trouvees, pts = [], 0
    for b in bonus:
        if b.get("champ") == "boite_auto":
            ok = "auto" in sans_accents(a["boite"])
        else:
            ok = any(re.search(r"(?<![a-z])" + re.escape(sans_accents(m)), t) for m in b.get("mots", []))
        if ok:
            trouvees.append(b["nom"])
            pts += b.get("points", 0)
    a["bonus"] = trouvees
    a["prioritaire"] = any(b.get("alerte_prioritaire") and b["nom"] in trouvees for b in bonus)
    annee, km = a["annee"] or 2005, a["km"] or 250000
    s = 25 * max(0, min(1, (crit["prix_max"] - a["prix"]) / (crit["prix_max"] * 0.5)))
    s += 25 * max(0, min(1, (300000 - km) / 250000))
    s += 20 * max(0, min(1, (annee - 2006) / 14))
    s += min(30, pts * 0.6)
    s += {"top": 5, "bon": 3}.get(a.get("avis_prix"), 0)
    a["score"] = int(round(min(100, s)))


# ================================================================= TELEGRAM
def identifiants_telegram():
    """Cloud : secrets GitHub (variables d'environnement). PC : fichier telegram.txt (jamais envoyé sur GitHub)."""
    token, chat = os.environ.get("TELEGRAM_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    f = ICI / "telegram.txt"
    if (not token or not chat) and f.exists():
        lignes = [l.split("#")[0].strip() for l in f.read_text(encoding="utf-8").splitlines()]
        lignes = [l for l in lignes if l]
        if len(lignes) >= 1:
            token = token or lignes[0]
        if len(lignes) >= 2:
            chat = chat or lignes[1]
    return token, chat


def telegram(cfg, methode, **data):
    token, chat = identifiants_telegram()
    if not token or not chat:
        return False
    import requests
    try:
        r = requests.post(f"https://api.telegram.org/bot{token}/{methode}",
                          data={"chat_id": chat, "parse_mode": "HTML", **data}, timeout=20)
        if not r.ok:
            log("Telegram :", r.text[:200])
        return r.ok
    except Exception as e:
        log("Telegram injoignable :", e)
        return False


def esc(s):
    return _html.escape(str(s or ""), quote=False)


def fmt(n):
    return f"{n:,}".replace(",", " ") if n is not None else "?"


def alerter(cfg, a, silencieux=False):
    v = a["version"] or a["modele"]
    titre = v if sans_accents(v).startswith(sans_accents(a["marque"])[:3]) else f'{a["marque"]} {v}'
    lignes = [
        f"{'🔥' if a.get('prioritaire') else '🚗'} <b>{esc(titre[:90])}</b>",
        f"💶 <b>{fmt(a['prix'])} €</b>   ·   score {a['score']}/100",
        f"📅 {a['mois_annee']}   🛣 {fmt(a['km'])} km   ⚡ {a['ch'] or '?'} ch",
        f"⛽ {esc(a['carburant'])}   ⚙️ {esc(a['boite'])}",
        f"{DRAPEAUX.get(a['pays'], '')} {esc(a['ville'])} · {a['vendeur']} · <b>{a['source']}</b>",
    ]
    if a.get("bonus"):
        lignes.append("✨ " + ", ".join(a["bonus"]))
    if a.get("avis_prix"):
        lignes.append("💡 Prix jugé « bonne affaire » par la plateforme")
    if a.get("a_verifier"):
        lignes.append("⚠️ Non mentionné dans l'annonce : " + ", ".join(NOMS_EQUIP[m] for m in a["a_verifier"]))
    lignes.append(f'\n👉 <a href="{a["url"]}">Voir l\'annonce</a>')
    texte = "\n".join(lignes)
    extra = {"disable_notification": "true"} if silencieux else {}
    if not (a.get("photo") and telegram(cfg, "sendPhoto", photo=a["photo"], caption=texte, **extra)):
        telegram(cfg, "sendMessage", text=texte, **extra)


# ================================================================= STOCKAGE
def charger(p, defaut):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return defaut


def sauver(p, obj):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def generer_pages():
    """docs/index.html (en ligne, lit les .json) + docs/local.html (à ouvrir sur le PC)."""
    DOCS.mkdir(exist_ok=True)
    modele = (ICI / "web" / "modele.html").read_text(encoding="utf-8")
    (DOCS / "index.html").write_text(modele, encoding="utf-8")
    lots = [charger(DOCS / f"annonces_{m}.json", None) for m in ("cloud", "pc")]
    tout = {"annonces": [], "etats": []}
    for lot in filter(None, lots):
        tout["annonces"] += lot["annonces"]
        tout["etats"].append(lot["etat"])
    donnees = json.dumps(tout, ensure_ascii=False).replace("</", "<\\/")
    (DOCS / "local.html").write_text(modele.replace("/*__DONNEES__*/null", donnees), encoding="utf-8")


# ================================================================== PASSAGE
class Contexte:
    def __init__(self, cfg, http, pages, vues, erreurs):
        self.cfg, self.crit, self.http, self.pages = cfg, cfg["criteres"], http, pages
        self._vues, self._erreurs = vues, erreurs

    def tout_vu(self, annonces):
        return bool(annonces) and all(a["id"] in self._vues for a in annonces)

    def erreur(self, txt):
        txt = re.sub(r"https?://\S+", "", str(txt))
        txt = re.sub(r"\(Caused by.*", "", txt)[:180]
        self._erreurs.append(txt)
        log("⚠️", txt)


def sources_actives(cfg, mode):
    actives = [n for n, on in (cfg.get("sources") or {}).items() if on and n in SOURCES]
    if mode == "pc" and cfg["bot"].get("hebergement", "cloud+pc") == "pc_seul":
        return [SOURCES[n] for n in actives]
    voulu = "http" if mode == "cloud" else "navigateur"
    return [SOURCES[n] for n in actives if SOURCES[n].MODE == voulu]


def passage(cfg, mode):
    crit, botc = cfg["criteres"], cfg["bot"]
    f_vues, f_annonces = DATA / f"vues_{mode}.json", DOCS / f"annonces_{mode}.json"
    vues = charger(f_vues, {})
    annonces = {a["id"]: a for a in charger(f_annonces, {}).get("annonces", [])}
    premier = not vues
    pages = botc["pages_premier_lancement"] if premier else botc["pages_par_marque"]
    maintenant = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    erreurs, candidates = [], []
    srcs = sources_actives(cfg, mode)
    log(f"Mode {mode} : {', '.join(s.NOM for s in srcs) or 'aucune source'}")

    clients = {}
    try:
        for src in srcs:
            if src.MODE not in clients:
                try:
                    clients[src.MODE] = (Navigateur(botc["pause_entre_requetes"], botc.get("navigateur_visible", True))
                                         if src.MODE == "navigateur" else Http(botc["pause_entre_requetes"]))
                except ImportError:
                    erreurs.append("Playwright n'est pas installé (voir LISEZMOI, étape PC)")
                    continue
            http = clients[src.MODE]
            ctx = Contexte(cfg, http, pages, vues, erreurs)
            n = 0
            for a in src.rechercher(ctx):
                n += 1
                if a["id"] in vues:
                    old = annonces.get(a["id"])
                    if old and a["prix"] and a["prix"] < old["prix"]:  # baisse de prix
                        old["ancien_prix"], old["prix"] = old["prix"], a["prix"]
                    continue
                cm = cfg["marques"].get(a["marque"])
                if not cm or not correspond(a, cm, crit):
                    vues[a["id"]] = maintenant
                    continue
                if not any(c[1]["id"] == a["id"] for c in candidates):
                    candidates.append((src, a))
            log(f"{src.NOM} : {n} annonces lues")

        # ---- vérification des équipements + fiches détaillées
        candidates.sort(key=lambda c: c[1]["prix"])
        budget = botc["details_max_par_passage"]
        nouvelles = []
        for src, a in candidates:
            manquants = [] if src.FILTRE_EQUIPEMENTS else equipements_trouves(texte_annonce(a), crit)
            besoin = bool(manquants)
            if budget > 0 and hasattr(src, "details") and src.MODE in clients:
                budget -= 1
                try:
                    a.update({k: v for k, v in src.details(clients[src.MODE], a).items() if v})
                except Exception as e:
                    log("fiche illisible :", a["url"], e)
                if not src.FILTRE_EQUIPEMENTS:
                    manquants = equipements_trouves(texte_annonce(a), crit)
            elif besoin:
                if premier:            # 1er lancement : on ne rattrape pas tout l'historique
                    vues[a["id"]] = maintenant
                continue  # sinon : pas de budget, on retentera au prochain passage

            vues[a["id"]] = maintenant
            if manquants:
                if botc.get("verification_equipements", "stricte") == "stricte":
                    continue
                a["a_verifier"] = manquants
            a["vu_le"] = maintenant
            scorer(a, cfg.get("bonus", []), crit)
            a.pop("description", None)
            annonces[a["id"]] = a
            nouvelles.append(a)
    finally:
        for c in clients.values():
            c.fermer()

    # ---- alertes
    if premier:
        log(f"Premier lancement ({mode}) : {len(nouvelles)} annonces en base, pas d'alerte.")
        telegram(cfg, "sendMessage", text=(
            f"✅ <b>Car Radar ({mode}) est en route</b> — {', '.join(s.NOM for s in srcs)}\n"
            f"{len(nouvelles)} annonces correspondent déjà à tes critères (sur ta page web). "
            "Tu recevras maintenant une alerte pour chaque nouvelle annonce."))
    else:
        nouvelles.sort(key=lambda a: (not a.get("prioritaire"), bool(a.get("a_verifier")), -a["score"]))
        # alerte seulement pour les bonnes annonces (ou avec sièges à mémoire) ; les autres restent sur la page web
        mini = botc.get("score_min_alerte", 0)
        bonnes = [a for a in nouvelles if a["score"] >= mini or a.get("prioritaire")]
        for a in bonnes[: botc["alertes_max_par_passage"]]:
            alerter(cfg, a)
        # les autres : envoyées SANS son ni notification (consultables dans Telegram)
        if botc.get("autres_en_silencieux"):
            autres = [a for a in nouvelles if a not in bonnes]
            for a in autres[: botc.get("silencieuses_max_par_passage", 20)]:
                alerter(cfg, a, silencieux=True)
    # si plus rien ne marche (site modifié ou blocage), prévenir au max toutes les 6 h
    if erreurs and not nouvelles:
        f_etat = DATA / f"etat_{mode}.json"
        dernier = charger(f_etat, {}).get("avert", "")
        seuil = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=6)).isoformat()
        nb_err = sum(1 for e in erreurs if "0 résultat" not in e)
        if nb_err >= 3 and dernier < seuil:
            telegram(cfg, "sendMessage", text=f"⚠️ Car Radar ({mode}) : {nb_err} recherches en échec.\n" +
                     "\n".join("• " + esc(e) for e in erreurs[:4]))
            sauver(f_etat, {"avert": maintenant})
    if any("captcha" in e for e in erreurs):
        telegram(cfg, "sendMessage", text="🧩 Un site demande un captcha : résous-le dans la fenêtre du bot sur ton PC.")

    # ---- sauvegarde
    limite = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=60)).isoformat()
    vues = {k: v for k, v in vues.items() if v >= limite}
    liste = sorted(annonces.values(), key=lambda a: a["vu_le"], reverse=True)[: botc["annonces_max_page_web"]]
    sauver(f_vues, vues)
    sauver(f_annonces, {"etat": {"mode": mode, "maj": maintenant, "nouvelles": len(nouvelles),
                                 "sources": [s.NOM for s in srcs], "erreurs": erreurs[:10]},
                        "annonces": liste})
    generer_pages()
    log(f"Terminé : {len(nouvelles)} nouvelle(s), {len(liste)} annonces {mode} sur la page web.")
    return nouvelles


# ================================================================== GIT (PC)
def git(*args):
    r = subprocess.run(["git", *args], cwd=ICI, capture_output=True, text=True)
    if r.returncode:
        log("git", args[0], ":", (r.stderr or r.stdout).strip()[:200])
    return r.returncode == 0


def sync_avant():
    git("pull", "--rebase", "--autostash")


def sync_apres():
    git("add", "docs/annonces_pc.json")
    if git("commit", "-m", "annonces PC"):
        git("push")


# ===================================================================== MAIN
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["cloud", "pc"], default="pc")
    ap.add_argument("--boucle", type=float, metavar="MIN", help="tourner en continu (minutes entre passages)")
    ap.add_argument("--sync-git", action="store_true", help="(PC) envoie les annonces sur ta page web en ligne")
    ap.add_argument("--test-telegram", action="store_true")
    ap.add_argument("--trouver-chat-id", action="store_true", help="affiche ton identifiant Telegram")
    args = ap.parse_args()
    charge = lambda: yaml.safe_load((ICI / "config.yaml").read_text(encoding="utf-8"))  # noqa: E731
    cfg = charge()
    if args.trouver_chat_id:
        import requests
        token, _ = identifiants_telegram()
        if not token:
            print("Mets d'abord le token de ton bot sur la 1re ligne de telegram.txt")
            return 1
        r = requests.get(f"https://api.telegram.org/bot{token}/getUpdates", timeout=20).json()
        ids = {u["message"]["chat"]["id"] for u in r.get("result", []) if "message" in u}
        print("Ton chat_id :", ", ".join(map(str, ids)) if ids else "aucun — envoie d'abord un message à ton bot sur Telegram, puis relance.")
        return 0
    if args.test_telegram:
        ok = telegram(cfg, "sendMessage", text="👋 Test Car Radar : les alertes arriveront ici.")
        print("OK, message envoyé." if ok else "Échec : vérifie TELEGRAM_TOKEN et TELEGRAM_CHAT_ID.")
        return 0 if ok else 1
    while True:
        try:
            if args.sync_git and shutil.which("git"):
                sync_avant()          # récupère aussi tes modifs de config.yaml faites sur GitHub
            cfg = charge()
            passage(cfg, args.mode)
            if args.sync_git and shutil.which("git"):
                sync_apres()
        except Exception as e:
            log("Erreur :", repr(e))
            if not args.boucle:
                raise
        if not args.boucle:
            return 0
        time.sleep(args.boucle * 60 * random.uniform(0.85, 1.15))


if __name__ == "__main__":
    sys.exit(main())
