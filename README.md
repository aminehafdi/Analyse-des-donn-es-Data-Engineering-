# Où louer au meilleur rapport loyer / surface ? — données Mubawab

Projet Data Engineering (CI2, 2026/2027). Collecte par scraping de mubawab.ma (annonces de location des 3 derniers mois), nettoyage, exploration, ACP et application Streamlit d'aide à la décision.

## Installation
```powershell
pip install -r requirements.txt
```

## Exécution (dans l'ordre)
```powershell
python collecte_mubawab.py   # data/raw/mubawab_raw_<horodatage>.csv (brut, jamais modifié) ~10 min
python nettoyage.py          # data/processed/mubawab_clean.csv + bilan_nettoyage.csv
python analyse.py            # figures/*.png, mubawab_features.csv, resultats.json (parties 3 à 5)
streamlit run app.py         # application (partie 6)
python build_rapport.py      # rapport PDF -> rapport.pdf
```

## Cadre légal de la collecte
- `robots.txt` lu et appliqué : `Disallow: /*:` interdit toute URL contenant « : » (dont la pagination `:p:N`) ; le script n'en requête aucune.
- User-Agent explicite, ≥ 1,5 s entre deux requêtes, retries exponentiels, plafond de 250 pages d'annonces.
- Aucune donnée personnelle collectée (ni téléphone, ni nom d'annonceur). Source citée : mubawab.ma.
- Les conditions d'utilisation du site doivent être relues par l'équipe avant tout usage hors cadre pédagogique.

## Fichiers
| Fichier | Rôle |
|---|---|
| `collecte_mubawab.py` | Collecte (partie 2) |
| `nettoyage.py` | Nettoyage (partie 4) |
| `analyse.py` | Exploration, ACP, sélection (parties 3, 4.2, 5) |
| `app.py` | Application Streamlit (partie 6) |
| `build_rapport.py` | Génère `rapport.pdf` |
| `mubawab.py`, `main.py`, `avito.py`… | Ancien code du dossier (non utilisé : URLs interdites par robots.txt) |

## Interface de soutenance (nouvelle version)
Lancer depuis le dossier extrait : `python -m streamlit run app.py` ou double-cliquer sur LANCER.bat si les dépendances sont installées. Les annonces originales, les graphes historiques, le rapport PDF et les scripts de collecte/nettoyage/analyse ne sont pas modifiés.
- Tableau de bord de synthèse, filtres transversaux et indicateurs de médiane.
- Graphiques Altair interactifs avec infobulles ; tableau des annonces filtrées exportable.
- Préparation interactive : les indicateurs *_manquant servent à restituer les manquants avant simulation ; les fichiers sources ne sont jamais réécrits.
- ACP : variance, plan factoriel et cercle des corrélations ; classement multicritère avec poids ajustables.
- Le rapport PDF original est disponible dans Source des données.
