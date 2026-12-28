# CLAUDE.md — Pipeline Data Engineering : Offres Immobilières (Mubawab)

## 1. Objectif du projet
Construire, structurer et exécuter un pipeline Data Engineering complet autour des **offres immobilières** (scraping/collecte depuis Mubawab, nettoyage, normalisation, déduplication, validation et stockage structuré) **en respectant strictement les exigences, formats, conventions et livrables définis dans `projet_data_engineering_enonce`**.

> **Règle absolue :** Toujours lire et aligner l'architecture, les schémas de données, les noms de colonnes/tables, les formats de sortie et les étapes attendues sur `projet_data_engineering_enonce` avant de modifier ou d'ajouter du code.

---

## 2. Inspection préalable du dépôt (à faire en premier)
Avant toute exécution ou modification :
1. Lister l'arborescence du dossier courant et inspecter tous les fichiers `.py`, `.md`, `.txt`, `.pdf`, `.docx`, `.json`, `.yaml`, `.env`, etc.
2. Lire attentivement **`projet_data_engineering_enonce`** (ou son équivalent dans le dossier) pour extraire :
   - Les étapes obligatoires du pipeline (ingestion, staging/raw, cleaning/transform, load/warehouse/export).
   - Les formats attendus (CSV, Parquet, JSON, SQLite/PostgreSQL, etc.).
   - Les règles de qualité, métriques, logs, tests ou contraintes spécifiques.
3. Identifier le point d'entrée Python existant et vérifier les dépendances (`requirements.txt` / `pyproject.toml` / environnement virtuel).

---

## 3. Collecte des données (Source : Mubawab)
Lors de l'exécution ou de l'adaptation du scraper sur des offres immobilières (type Mubawab) :
- **Respect et robustesse réseau :**
  - Utiliser des délais raisonnables entre les requêtes (`time.sleep` avec jitter), une rotation d'en-têtes (`User-Agent`) et une gestion propre des timeouts / codes HTTP (`403`, `429`, `5xx`) avec retries exponentiels.
  - Ne jamais écraser les données brutes : sauvegarder un snapshot **Raw** horodaté/traçable (ex. `data/raw/`) avant toute transformation.
- **Champs immobiliers types à extraire et tracer :**
  - Identifiant de l'annonce / URL source / date de scraping (`scraped_at`).
  - Type de transaction (vente / location) et type de bien (appartement, villa, terrain, bureau, local commercial, riad, etc.).
  - Prix brut et devise (MAD, EUR, etc.).
  - Surface brute (m²), nombre de pièces / chambres / salles de bain.
  - Localisation brute (ville, quartier/zone, coordonnées si disponibles).
  - Description textuelle, caractéristiques/équipements (ascenseur, parking, terrasse, balcon, piscine, etc.) et type d'annonceur (particulier, agence, promoteur).

---

## 4. Techniques de nettoyage et normalisation des données
Appliquer un nettoyage déterministe, reproductible et journalisé (`logging`) à chaque étape :

1. **Déduplication :**
   - Supprimer les doublons exacts et les doublons d'annonces sur l'identifiant d'annonce, l'URL canonique ou une clé composite normalisée (titre + quartier + surface + prix arrondi), en conservant l'enregistrement le plus complet ou le plus récent selon la règle de l'énoncé.
2. **Nettoyage des chaînes de caractères (Text & Catégories) :**
   - Supprimer les espaces superflus, retours à la ligne parasites, caractères invisibles et balises HTML résiduelles.
   - Normaliser la casse (minuscules/Title Case cohérent) et mapper les synonymes/variantes vers un référentiel propre (ex. types de biens, villes et quartiers).
3. **Parsing et standardisation numérique :**
   - **Prix :** extraire la valeur numérique depuis des chaînes textuelles (`"1 450 000 DH"`, `"8 500 DH/mois"`, `"Prix sur demande"` -> `NaN`/null propre), convertir en type numérique cohérent et isoler l'unité/périodicité si nécessaire.
   - **Surface (`m²`) :** extraire la valeur numérique (ex. `"120 m²"` -> `120.0`), rejeter ou isoler les valeurs aberrantes (`<= 0` ou extrêmes non réalistes selon le type de bien).
   - **Chambres / Pièces / SDB :** convertir en entiers (`Int64` nullable) après extraction des motifs numériques.
4. **Gestion des valeurs manquantes et aberrantes (Outliers) :**
   - Distinguer explicitement les valeurs absentes (`NaN` / `None` / `NULL`) des chaînes vides ou `"N/A"`.
   - Calculer des indicateurs dérivés utiles si pertinent (ex. `prix_m2 = prix / surface_m2` lorsque les deux sont valides et `> 0`).
   - Détecter et signaler/filtrer les anomalies (prix négatif ou nul, surface incohérente, `prix_m2` hors bornes métier) sans masquer silencieuxement les erreurs dans les logs.
5. **Validation de schéma :**
   - Vérifier les types de colonnes, les contraintes non nulles sur les champs critiques et la cohérence finale avant l'écriture des données nettoyées (`data/processed/` ou cible demandée par l'énoncé).

---

## 5. Conventions de travail et exécution
- **Code modulaire et lisible :** découper le code en modules clairs (ex. `scraper.py`, `cleaner.py`, `validator.py`, `pipeline.py` ou respecter la structure existante si déjà bien organisée).
- **Pas de valeurs inventées :** ne jamais simuler ou inventer de fausses annonces immobilières comme données finales ; si l'accès réseau est bloqué ou limité dans l'environnement d'exécution, l'indiquer clairement et fournir un jeu de test minimal explicitement marqué comme tel.
- **Traçabilité :** afficher un résumé clair après exécution (nombre d'annonces brutes collectées, doublons retirés, lignes nettoyées/rejetées, chemins des fichiers générés).
- **Langue :** rédiger les commentaires, logs et rapports de synthèse en français (sauf si `projet_data_engineering_enonce` impose une autre langue pour certains identifiants ou livrables).
