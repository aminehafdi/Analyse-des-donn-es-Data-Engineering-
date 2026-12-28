"""Parties 3 à 5 : exploration, valeurs manquantes (comparaison de traitements), transformation,
sélection de variables et ACP normée. Produit figures/*.png, data/processed/mubawab_features.csv
et data/processed/resultats.json (réutilisé par l'application et le rapport)."""
import json
import warnings
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.decomposition import PCA
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import KNNImputer
from sklearn.linear_model import LassoCV
from sklearn.preprocessing import StandardScaler

warnings.filterwarnings("ignore")
FIG = Path("figures"); FIG.mkdir(exist_ok=True)
OK = ["#0072B2", "#E69F00", "#009E73", "#CC79A7", "#D55E00", "#56B4E9", "#F0E442", "#000000"]  # Okabe-Ito (daltoniens)
plt.rcParams.update({"figure.dpi": 130, "axes.spines.top": False, "axes.spines.right": False, "font.size": 10})
R = {}

df = pd.read_csv("data/processed/mubawab_clean.csv", parse_dates=["date_publication"])
NUM = ["prix_mad", "surface_m2", "prix_m2", "pieces", "chambres", "salles_bain"]

# ---------- 3.1 description
R["dimensions"] = list(df.shape)
R["describe"] = df[NUM].describe().round(1).to_dict()
R["skew"] = df[NUM].skew().round(2).to_dict()
R["n_par_ville"] = df["ville"].value_counts().to_dict()
R["n_par_type"] = df["type_bien"].value_counts().to_dict()

# ---------- 3.2 graphiques
fig, ax = plt.subplots(1, 2, figsize=(10, 3.8))
ax[0].hist(df["prix_mad"], bins=30, color=OK[0]); ax[0].set_title("Les loyers sont très asymétriques")
ax[0].set_xlabel("Loyer mensuel (MAD)"); ax[0].set_ylabel("Nombre d'annonces")
ax[1].hist(np.log10(df["prix_mad"]), bins=30, color=OK[2]); ax[1].set_title("L'échelle log10 symétrise la distribution")
ax[1].set_xlabel("log10(loyer mensuel en MAD)"); ax[1].set_ylabel("Nombre d'annonces")
fig.tight_layout(); fig.savefig(FIG / "g1_distribution_loyer.png"); plt.close()

ordre = df.groupby("ville")["prix_m2"].median().sort_values().index
fig, ax = plt.subplots(figsize=(8, 4.2))
ax.boxplot([df.loc[df.ville == v, "prix_m2"] for v in ordre], tick_labels=list(ordre), orientation="vertical", patch_artist=True,
           boxprops=dict(facecolor="#9ecae1"), medianprops=dict(color=OK[4]))
ax.set_title("Le loyer au m² varie fortement d'une ville à l'autre"); ax.set_ylabel("Loyer au m² (MAD/m²/mois)")
ax.set_ylim(bottom=0); plt.setp(ax.get_xticklabels(), rotation=30)
fig.tight_layout(); fig.savefig(FIG / "g2_boxplot_ville.png"); plt.close()

fig, ax = plt.subplots(figsize=(6.5, 4.5))
for i, t in enumerate(df["type_bien"].value_counts().index):
    s = df[df.type_bien == t]; ax.scatter(s["surface_m2"], s["prix_mad"], s=22, alpha=.75, color=OK[i], label=t)
ax.set_xscale("log"); ax.set_yscale("log"); ax.legend(title="Type de bien")
ax.set_xlabel("Surface (m², échelle log)"); ax.set_ylabel("Loyer mensuel (MAD, échelle log)")
ax.set_title("Le loyer croît avec la surface, moins que proportionnellement")
fig.tight_layout(); fig.savefig(FIG / "g3_surface_loyer.png"); plt.close()
R["pente_loglog"] = round(float(np.polyfit(np.log(df.surface_m2), np.log(df.prix_mad), 1)[0]), 2)

corr = df[NUM + ["meuble", "ascenseur", "parking", "piscine", "terrasse_balcon", "climatisation"]].corr()
fig, ax = plt.subplots(figsize=(6.5, 5.5))
im = ax.imshow(corr, cmap="coolwarm", vmin=-1, vmax=1); ax.set_xticks(range(len(corr))); ax.set_yticks(range(len(corr)))
ax.set_xticklabels(corr.columns, rotation=60, ha="right"); ax.set_yticklabels(corr.columns)
fig.colorbar(im, label="Corrélation de Pearson"); ax.set_title("Matrice de corrélation des variables numériques")
fig.tight_layout(); fig.savefig(FIG / "g4_correlation.png"); plt.close()
R["corr_prix_surface"] = round(float(corr.loc["prix_mad", "surface_m2"]), 2)

med = df.groupby("ville")["prix_m2"].agg(["median", "count"]).sort_values("median")
fig, ax = plt.subplots(figsize=(7, 4))
ax.barh(med.index, med["median"], color=OK[0])
for y, (m, n) in enumerate(zip(med["median"], med["count"])):
    ax.text(m + 1, y, f"{m:.0f} (n={n})", va="center", fontsize=8)
ax.set_xlabel("Loyer médian au m² (MAD/m²/mois)"); ax.set_title("Où loue-t-on le moins cher au m² ? Classement des villes")
ax.set_xlim(0, med["median"].max() * 1.2)
fig.tight_layout(); fig.savefig(FIG / "g5_classement_villes.png"); plt.close()
R["classement_villes"] = med["median"].round(1).to_dict()

# ---------- 4.2 valeurs manquantes : comparaison de traitements (chambres)
m = df.copy()
for c in ["pieces", "chambres", "salles_bain"]:
    m.loc[m[c + "_manquant"] == 1, c] = np.nan
R["manquants"] = {c: int(m[c].isna().sum()) for c in ["pieces", "chambres", "salles_bain"]}
c0 = m["pieces"].astype(float)  # seule variable avec des manquants réels (8)
trait = {"Suppression": c0.dropna(), "Médiane": c0.fillna(c0.median())}
knn = KNNImputer(n_neighbors=5).fit_transform(m[["prix_mad", "surface_m2", "pieces", "chambres", "salles_bain"]])
trait["kNN (k=5)"] = pd.Series(knn[:, 2])
R["traitement_manquants"] = {k: {"n": int(len(v)), "moyenne": round(float(v.mean()), 2), "ecart_type": round(float(v.std()), 2)} for k, v in trait.items()}
fig, ax = plt.subplots(figsize=(7, 3.6))
for i, (k, v) in enumerate(trait.items()):
    ax.hist(v, bins=np.arange(0.5, 9.5, 1), histtype="step", lw=2, density=True, color=OK[i], label=k)
ax.set_xlabel("Nombre de pièces"); ax.set_ylabel("Densité"); ax.legend()
ax.set_title("Effet de trois traitements des manquants sur le nombre de pièces")
fig.tight_layout(); fig.savefig(FIG / "g6_manquants.png"); plt.close()

# ---------- 4.3 aberrants
R["outliers"] = {"iqr": int(df.out_iqr.sum()), "iforest": int(df.out_iforest.sum()),
                 "les_deux": int((df.out_iqr & df.out_iforest).sum())}
fig, ax = plt.subplots(figsize=(6.5, 4.5))
ax.scatter(df["surface_m2"], df["prix_mad"], s=16, color="#bbbbbb", label="Annonces")
o = df[df.out_iforest]; ax.scatter(o["surface_m2"], o["prix_mad"], s=34, color=OK[4], label="Isolation Forest")
o = df[df.out_iqr & ~df.out_iforest]; ax.scatter(o["surface_m2"], o["prix_mad"], s=26, marker="x", color=OK[0], label="IQR seul")
ax.set_xscale("log"); ax.set_yscale("log"); ax.legend()
ax.set_xlabel("Surface (m², log)"); ax.set_ylabel("Loyer (MAD, log)"); ax.set_title("Valeurs aberrantes : univariées (IQR) et multivariées")
fig.tight_layout(); fig.savefig(FIG / "g7_outliers.png"); plt.close()

# ---------- 5.1/5.2 variables créées + transformations
df["nb_equipements"] = df[["meuble", "ascenseur", "parking", "piscine", "terrasse_balcon", "climatisation"]].sum(axis=1)
df["loyer_par_piece"] = df["prix_mad"] / df["pieces"].clip(lower=1)
df["log_prix"] = np.log(df["prix_mad"]); df["log_surface"] = np.log(df["surface_m2"]); df["log_prix_m2"] = np.log(df["prix_m2"])
df["ville_freq"] = df["ville"].map(df["ville"].value_counts(normalize=True))
df["classe_prix_m2"] = pd.qcut(df["prix_m2"], 3, labels=["Abordable", "Moyen", "Cher"])
df["est_villa"] = (df["type_bien"] == "Villa").astype(int)
R["asymetrie_avant_apres"] = {"prix_mad": [round(float(df.prix_mad.skew()), 2), round(float(df.log_prix.skew()), 2)],
                              "surface_m2": [round(float(df.surface_m2.skew()), 2), round(float(df.log_surface.skew()), 2)]}

# ---------- 5.3 sélection
feats = ["log_surface", "pieces", "chambres", "salles_bain", "nb_equipements", "est_villa", "ville_freq",
         "meuble", "ascenseur", "parking", "piscine", "terrasse_balcon", "climatisation"]
X = df[feats]; y = df["log_prix"]
const = [c for c in feats if X[c].nunique() <= 1]
cm = X.corr().abs(); redond = [(a, b, round(float(cm.loc[a, b]), 2)) for i, a in enumerate(feats) for b in feats[i + 1:] if cm.loc[a, b] > .85]
R["constantes"] = const; R["redondantes"] = redond
Xs = StandardScaler().fit_transform(X)
lasso = LassoCV(cv=5, random_state=0).fit(Xs, y)
rf = RandomForestRegressor(300, random_state=0).fit(X, y)
imp = pd.DataFrame({"lasso_abs": np.abs(lasso.coef_), "rf": rf.feature_importances_}, index=feats).sort_values("rf", ascending=False)
R["selection"] = imp.round(3).to_dict()
R["selectionnees"] = [f for f in feats if f not in {b for a, b, _ in redond} and (imp.loc[f, "lasso_abs"] > 0.01 or imp.loc[f, "rf"] > 0.03)]
R["r2_lasso"] = round(float(lasso.score(Xs, y)), 2)
fig, ax = plt.subplots(figsize=(7, 4))
imp["rf"].sort_values().plot.barh(ax=ax, color=OK[2]); ax.set_xlabel("Importance (forêt aléatoire, cible : log du loyer)")
ax.set_title("La surface domine l'explication du loyer"); fig.tight_layout(); fig.savefig(FIG / "g8_selection.png"); plt.close()

# ---------- 5.4 ACP normée
acp_vars = ["log_prix", "log_surface", "log_prix_m2", "pieces", "chambres", "salles_bain", "nb_equipements"]
Z = StandardScaler().fit_transform(df[acp_vars])
pca = PCA().fit(Z); sc = pca.transform(Z)
ev = pca.explained_variance_ratio_
R["acp_variance"] = [round(float(v), 3) for v in ev]; R["acp_cum"] = [round(float(v), 3) for v in np.cumsum(ev)]
R["acp_valeurs_propres"] = [round(float(v), 2) for v in pca.explained_variance_]
load = pca.components_.T * np.sqrt(pca.explained_variance_)
R["acp_correlations_vars"] = {v: [round(float(load[i, k]), 2) for k in range(3)] for i, v in enumerate(acp_vars)}
cos2 = sc ** 2 / (sc ** 2).sum(axis=1, keepdims=True)
df["pc1"], df["pc2"], df["cos2_plan12"] = sc[:, 0], sc[:, 1], cos2[:, :2].sum(axis=1)
R["cos2_median_plan12"] = round(float(np.median(df["cos2_plan12"])), 2)
R["acp_nb_axes_kaiser"] = int((pca.explained_variance_ > 1).sum())

fig, ax = plt.subplots(figsize=(6, 3.8))
ax.bar(range(1, len(ev) + 1), ev * 100, color=OK[0], label="Variance de l'axe"); ax.plot(range(1, len(ev) + 1), np.cumsum(ev) * 100, "o-", color=OK[4], label="Cumul")
ax.set_xlabel("Axe"); ax.set_ylabel("Variance expliquée (%)"); ax.set_title("Deux axes résument l'essentiel de l'information"); ax.legend()
fig.tight_layout(); fig.savefig(FIG / "g9_acp_variance.png"); plt.close()

top = df.groupby("ville")["pc1"].count().sort_values(ascending=False).index[:8]
fig, ax = plt.subplots(figsize=(6.5, 5))
for i, v in enumerate(top):
    s = df[df.ville == v]; ax.scatter(s.pc1, s.pc2, s=18, alpha=.8, color=OK[i], label=v)
ax.axhline(0, color="#888", lw=.6); ax.axvline(0, color="#888", lw=.6); ax.legend(fontsize=7)
ax.set_xlabel(f"Axe 1 ({ev[0]*100:.0f} %)"); ax.set_ylabel(f"Axe 2 ({ev[1]*100:.0f} %)"); ax.set_title("Plan factoriel des annonces (ACP normée)")
fig.tight_layout(); fig.savefig(FIG / "g10_acp_individus.png"); plt.close()

fig, ax = plt.subplots(figsize=(5.5, 5.5))
for i, v in enumerate(acp_vars):
    ax.arrow(0, 0, load[i, 0], load[i, 1], head_width=.03, color=OK[i % 8]); ax.text(load[i, 0] * 1.08, load[i, 1] * 1.08, v, fontsize=8)
ax.add_patch(plt.Circle((0, 0), 1, fill=False, color="#888")); ax.set_xlim(-1.2, 1.2); ax.set_ylim(-1.2, 1.2); ax.set_aspect("equal")
ax.axhline(0, color="#ccc", lw=.6); ax.axvline(0, color="#ccc", lw=.6)
ax.set_xlabel(f"Axe 1 ({ev[0]*100:.0f} %)"); ax.set_ylabel(f"Axe 2 ({ev[1]*100:.0f} %)"); ax.set_title("Cercle des corrélations")
fig.tight_layout(); fig.savefig(FIG / "g11_acp_cercle.png"); plt.close()

df.to_csv("data/processed/mubawab_features.csv", index=False, encoding="utf-8-sig")
R["n_variables_final"] = int(df.shape[1]); R["n_numeriques_final"] = int(df.select_dtypes("number").shape[1])
Path("data/processed/resultats.json").write_text(json.dumps(R, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
print(json.dumps({k: R[k] for k in ["dimensions", "pente_loglog", "corr_prix_surface", "manquants", "traitement_manquants", "outliers",
                                      "constantes", "redondantes", "selectionnees", "r2_lasso", "acp_variance", "acp_valeurs_propres",
                                      "acp_correlations_vars", "cos2_median_plan12", "classement_villes", "n_variables_final"]}, ensure_ascii=False, indent=1))
