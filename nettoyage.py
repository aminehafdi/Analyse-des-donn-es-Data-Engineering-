"""Nettoyage des données brutes Mubawab -> data/processed/mubawab_clean.csv.
Lit le dernier fichier data/raw/mubawab_raw_*.csv (jamais modifié)."""
import logging
import re
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("nettoyage")
OUT = Path("data/processed")


def num(pattern, s):
    m = re.search(pattern, s or "", flags=re.I)
    return float(m.group(1).replace(",", ".")) if m else np.nan


def parse_prix(s):
    if not isinstance(s, str):
        return np.nan
    s = s.replace(" ", "").replace("\xa0", "").replace(" ", "")
    m = re.search(r"(\d+(?:[.,]\d+)?)", s)
    return float(m.group(1).replace(",", ".")) if m else np.nan  # "Prix sur demande" -> NaN


def iqr_flags(x):
    q1, q3 = x.quantile([.25, .75])
    i = q3 - q1
    return (x < q1 - 1.5 * i) | (x > q3 + 1.5 * i)


def main():
    raw = sorted(Path("data/raw").glob("mubawab_raw_*.csv"))[-1]
    df = pd.read_csv(raw)
    bilan = {"lignes_brutes": len(df), "doublons_exacts": int(df.duplicated().sum())}
    log.info("Lecture %s : %s", raw, df.shape)

    # --- chaînes
    for c in df.select_dtypes("object"):
        df[c] = df[c].astype("string").str.replace(r"\s+", " ", regex=True).str.strip().replace({"": pd.NA, "N/A": pd.NA, "-": pd.NA})

    # --- déduplication (id annonce puis clé composite)
    df = df.drop_duplicates(subset="id_annonce")
    df["_cle"] = (df["titre"].str.lower().fillna("") + df["localisation_brute"].fillna("") +
                  df["caracteristiques_brutes"].fillna("").str[:30] + df["prix_brut"].fillna(""))
    df = df.drop_duplicates(subset="_cle").drop(columns="_cle")
    bilan["apres_dedup"] = len(df)

    # --- numériques
    df["prix_mad"] = df["prix_brut"].map(parse_prix)
    c = df["caracteristiques_brutes"].fillna("")
    df["surface_m2"] = c.map(lambda s: num(r"(\d+(?:[.,]\d+)?)\s*m²", s))
    df["pieces"] = c.map(lambda s: num(r"(\d+)\s*Pi[eè]ces?", s))
    df["chambres"] = c.map(lambda s: num(r"(\d+)\s*(?:Chambres?|Ch\.)", s))
    df["salles_bain"] = c.map(lambda s: num(r"(\d+)\s*Salles? de bains?", s))
    df["date_publication"] = pd.to_datetime(df["date_publication"], errors="coerce")
    df["anciennete_jours"] = (pd.to_datetime(df["scraped_at"]) - df["date_publication"]).dt.days

    # --- localisation : quartier / ville
    loc = df["localisation_brute"].fillna("")
    parts = loc.str.rsplit(r" à ", n=1, expand=True)  # format Mubawab : "Quartier à Ville"
    if parts.shape[1] == 1:
        parts[1] = pd.NA
    df["quartier"] = pd.Series(np.where(parts[1].notna(), parts[0].str.strip(), None), index=df.index, dtype="string")
    df["ville"] = pd.Series(np.where(parts[1].notna(), parts[1].str.strip(), parts[0].str.strip()), index=df.index, dtype="string")
    df["ville"] = df["ville"].fillna(df["liste_ville"]).str.title()

    # --- catégories normalisées
    tb = df["type_bien_brut"].str.lower().fillna(df["liste_categorie"].fillna(""))
    def typ(s):
        for k, v in [("appart", "Appartement"), ("villa", "Villa"), ("maison", "Maison"), ("riad", "Riad"),
                     ("bureau", "Bureau"), ("local", "Local commercial"), ("studio", "Studio"), ("terrain", "Terrain")]:
            if k in s:
                return v
        return "Autre"
    df["type_bien"] = tb.map(typ)
    eq = df["equipements"].fillna("").str.lower()
    for k, col in [("meubl", "meuble"), ("ascenseur", "ascenseur"), ("parking|garage", "parking"),
                   ("piscine", "piscine"), ("terrasse|balcon", "terrasse_balcon"), ("climatisation", "climatisation")]:
        df[col] = (eq.str.contains(k) | df["titre"].fillna("").str.lower().str.contains(k)).astype(int)

    # --- règles de validité (signalées, pas silencieuses)
    invalide = (df["prix_mad"].isna() | (df["prix_mad"] <= 0) | df["surface_m2"].isna() | (df["surface_m2"] <= 0))
    log.warning("%d lignes sans prix/surface valides rejetées", invalide.sum())
    bilan["rejetees_prix_surface"] = int(invalide.sum())
    df = df[~invalide].copy()
    df["prix_m2"] = df["prix_mad"] / df["surface_m2"]
    borne = (df["prix_m2"] < 10) | (df["prix_m2"] > 1500)  # loyer mensuel/m² irréaliste (MAD)
    log.warning("%d lignes avec prix_m2 hors bornes [10;1500] rejetées (erreurs de saisie/prix de vente)", borne.sum())
    bilan["rejetees_prix_m2_irrealiste"] = int(borne.sum())
    df = df[~borne].copy()

    # --- valeurs manquantes (avant imputation)
    bilan["manquants_avant"] = int(df[["prix_mad", "surface_m2", "pieces", "chambres", "salles_bain", "quartier"]].isna().sum().sum())
    for col in ["pieces", "chambres", "salles_bain"]:
        df[col + "_manquant"] = df[col].isna().astype(int)  # MNAR probable (champ non renseigné) : on garde la trace
        df[col] = df[col].fillna(df.groupby("type_bien")[col].transform("median")).fillna(df[col].median())
    df[["pieces", "chambres", "salles_bain"]] = df[["pieces", "chambres", "salles_bain"]].round().astype("Int64")

    # --- aberrants : IQR (univarié) + Isolation Forest (multivarié) ; on conserve et on signale
    df["out_iqr"] = iqr_flags(df["prix_mad"]) | iqr_flags(df["surface_m2"]) | iqr_flags(df["prix_m2"])
    X = np.log1p(df[["prix_mad", "surface_m2", "prix_m2"]])
    df["out_iforest"] = IsolationForest(contamination=0.05, random_state=42).fit_predict(X) == -1
    # winsorisation 1-99 % du prix/m² pour les analyses ; valeurs originales conservées
    lo, hi = df["prix_m2"].quantile([.01, .99])
    df["prix_m2_winsor"] = df["prix_m2"].clip(lo, hi)
    bilan.update(outliers_iqr=int(df.out_iqr.sum()), outliers_iforest=int(df.out_iforest.sum()),
                 lignes_finales=len(df), manquants_apres=int(df[["prix_mad", "surface_m2", "pieces", "chambres", "salles_bain"]].isna().sum().sum()),
                 doublons_apres=int(df.duplicated().sum()))

    # --- validation de schéma
    for col in ["id_annonce", "url", "prix_mad", "surface_m2", "ville"]:
        assert df[col].notna().all(), f"{col} contient des nuls"
    assert (df["prix_mad"] > 0).all() and (df["surface_m2"] > 0).all()

    OUT.mkdir(parents=True, exist_ok=True)
    cols = ["id_annonce", "url", "source", "scraped_at", "date_publication", "anciennete_jours", "titre", "type_bien",
            "ville", "quartier", "prix_mad", "surface_m2", "prix_m2", "prix_m2_winsor", "pieces", "chambres", "salles_bain",
            "meuble", "ascenseur", "parking", "piscine", "terrasse_balcon", "climatisation",
            "pieces_manquant", "chambres_manquant", "salles_bain_manquant", "out_iqr", "out_iforest"]
    df[cols].to_csv(OUT / "mubawab_clean.csv", index=False, encoding="utf-8-sig")
    pd.Series(bilan).to_csv(OUT / "bilan_nettoyage.csv", header=["valeur"])
    log.info("BILAN avant/après : %s", bilan)
    log.info("-> %s (%d lignes, %d colonnes)", OUT / "mubawab_clean.csv", len(df), len(cols))


if __name__ == "__main__":
    main()
