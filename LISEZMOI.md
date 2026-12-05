# 🛰️ Car Radar — ton radar d'annonces auto en Europe

Car Radar surveille les sites d'annonces et t'envoie une **alerte Telegram** (photo, prix, km, options, lien) dès qu'une **nouvelle** voiture correspond à tes critères. En plus, toutes les annonces trouvées sont regroupées sur **ta page web**, lisible sur PC et sur téléphone.

| Site | Pays | Où tourne la surveillance | Équipements vérifiés |
|---|---|---|---|
| AutoScout24 | DE AT BE ES FR IT LU NL | ☁️ Cloud, 24h/24 | filtre du site |
| Marktplaats | NL | ☁️ Cloud, 24h/24 | filtre du site |
| mobile.de | DE | 💻 PC allumé | filtre du site (+ mémoire) |
| Leboncoin | FR | 💻 PC allumé | le bot lit chaque annonce |

> mobile.de et Leboncoin bloquent les robots simples. Le bot les lit donc avec un **vrai navigateur Chrome** qui tourne sur ton PC.

---

## Étape 1 — Telegram (5 min, sur ton téléphone)

1. Dans Telegram, cherche **@BotFather**, puis envoie `/newbot`. Donne un nom au bot (par exemple *Car Radar*) et un identifiant qui finit par `bot`.
2. BotFather te répond avec un **token**, du genre `7123456789:AAH…`. Garde-le précieusement : c'est le mot de passe de ton bot.
3. Ouvre ton nouveau bot et envoie-lui n'importe quel message, par exemple « salut ».
4. Dans ton navigateur, ouvre `https://api.telegram.org/bot<TON_TOKEN>/getUpdates` en remplaçant `<TON_TOKEN>`. Repère `"chat":{"id":123456789` : ce nombre est ton **chat_id**.

## Étape 2 — Le cloud GitHub (15 min, plus simple sur PC)

1. Crée un compte gratuit sur **github.com**. En tant qu'étudiant, le *GitHub Student Developer Pack* te donne des avantages en plus.
2. Clique sur **New repository**, nomme-le `car-radar` et choisis **Public**. C'est nécessaire pour avoir les minutes de calcul illimitées. Tes identifiants Telegram restent secrets (étape 3).
3. Dans le dépôt, clique sur **Add file → Upload files** et glisse **tout le contenu** du dossier dézippé, y compris le dossier `.github`. Clique ensuite sur **Commit changes**.
   - ⚠️ Sur Mac, `.github` est un dossier caché. Pour l'afficher dans le Finder : `Cmd + Maj + .`
4. Va dans **Settings → Secrets and variables → Actions → New repository secret** et crée deux secrets :
   - `TELEGRAM_TOKEN` = ton token
   - `TELEGRAM_CHAT_ID` = ton chat_id
5. Ouvre l'onglet **Actions**. Si GitHub le demande, active les workflows. Clique ensuite sur **Car Radar (cloud)**, puis **Run workflow**. Au bout de 3 à 5 minutes, tu reçois « ✅ Car Radar (cloud) est en route ». Le bot repasse ensuite tout seul toutes les ~10 minutes.
6. Pour mettre la page web en ligne : **Settings → Pages → Source : Deploy from a branch → `main` / `/docs` → Save**. Ta page sera à l'adresse `https://TON-PSEUDO.github.io/car-radar/`. Sur ton téléphone, ouvre-la puis choisis **Partager → Sur l'écran d'accueil** : tu l'auras comme une appli.

## Étape 3 — Le PC, pour mobile.de et Leboncoin (15 min)

1. Installe **Python 3.12** depuis python.org. Sur Windows, ⚠️ coche bien **« Add python.exe to PATH »** pendant l'installation.
2. Installe **Git** depuis git-scm.com, en gardant les options par défaut.
3. Récupère *ton* dépôt. Ouvre un terminal dans le dossier de ton choix et tape :
   `git clone https://github.com/TON-PSEUDO/car-radar.git`
4. Dans ce dossier, renomme `telegram.txt.exemple` en `telegram.txt` et mets-y ton token (ligne 1) et ton chat_id (ligne 2). Ce fichier n'est **jamais** envoyé sur GitHub.
5. Double-clique sur **`installer_pc.bat`** (sur Mac : `installer_mac.command`), une seule fois.
6. Double-clique sur **`lancer_pc.bat`** (sur Mac : `lancer_mac.command`). Une fenêtre Chrome s'ouvre et le bot y travaille tout seul : **ne la ferme pas**, tu peux juste la réduire. Si un site demande un captcha, tu reçois un message Telegram : il suffit de le résoudre dans cette fenêtre.

Les annonces trouvées par le PC sont envoyées automatiquement sur ta page web en ligne. Sur le PC, tu peux aussi ouvrir `docs/local.html`.

> **Tu ne veux pas utiliser GitHub ?** Dans `config.yaml`, mets `hebergement: pc_seul`, et dans `lancer_pc.bat`, enlève `--sync-git`. Ton PC surveillera alors les 4 sites, mais seulement quand il est allumé.

---

## ✏️ Modifier tes critères (même depuis ton téléphone)

Tout se règle dans **`config.yaml`** : prix, puissance, équipements obligatoires, marques et modèles, pays, options bonus, sites actifs, km/année max…

- **Sur ton téléphone** : ouvre le fichier sur github.com, touche le ✏️, modifie, puis **Commit changes**. La modification est prise en compte au scan suivant, dans le cloud comme sur le PC.
- **Exemples** :
  - limiter le kilométrage : enlève le `#` devant `km_max: 220000` ;
  - ajouter l'Audi Q5 : ajoute `Q5` dans la liste `groupe` d'Audi ;
  - couper Leboncoin : mets `leboncoin: false`.

## Le score /100

Le score combine le prix (moins cher, c'est mieux), le kilométrage, l'âge et les **options bonus** : sièges à mémoire 🔥, affichage tête haute, toit pano, régulateur adaptatif, hi-fi premium, boîte auto… Les annonces avec **sièges à mémoire** passent en tête des alertes avec un 🔥. Tu peux changer les points ou ajouter tes propres options dans `bonus:`.

## Ajouter un site (Willhaben, Otomoto, Subito, La Centrale…)

Copie `sources/_modele_nouvelle_source.py` : les explications sont dedans. Le plus simple reste de demander à Claude : « ajoute Willhaben à mon Car Radar », en lui donnant le fichier.

## Tester sans internet

`python tests/test_hors_ligne.py` rejoue le bot sur de vraies annonces enregistrées le 04/12/2026, pour les 4 sites.

---

## ⚠️ À savoir

- **Les équipements sont ceux déclarés par les vendeurs.** Certaines voitures ont des sièges chauffants sans que le vendeur l'ait coché. Réglage actuel : `verification_equipements: souple`. Les annonces qui ne mentionnent pas tous les équipements arrivent quand même, avec un ⚠️ « à vérifier » qui liste ce qui manque. Mets `stricte` si tu reçois trop d’alertes.
- **Les sites changent parfois leur code.** Si une source tombe en panne, le bot t'envoie un message « ⚠️ recherches en échec ». Il faudra alors adapter le fichier de cette source.
- **Si AutoScout24 bloque les serveurs de GitHub** (message d'échec répété dans Telegram), passe en `hebergement: pc_seul`.
- GitHub peut décaler les passages de quelques minutes aux heures chargées. Ton PC, lui, scanne toutes les ~5 minutes.
- Le bot reste discret : il fait des pauses entre les pages et ne lit que les annonces les plus récentes. Il est fait pour ton **usage personnel**, pas pour copier les sites en masse.
