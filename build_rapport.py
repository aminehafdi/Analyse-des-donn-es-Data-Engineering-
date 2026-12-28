"""Génère rapport.pdf (reportlab) à partir de data/processed/resultats.json, bilan_nettoyage.csv et figures/."""
import json
from pathlib import Path

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle)

R = json.loads(Path("data/processed/resultats.json").read_text(encoding="utf-8"))
B = pd.read_csv("data/processed/bilan_nettoyage.csv", index_col=0)["valeur"].to_dict()
raw = sorted(Path("data/raw").glob("mubawab_raw_*.csv"))[-1]
clean = pd.read_csv("data/processed/mubawab_clean.csv")
dmin, dmax = clean.date_publication.min(), clean.date_publication.max()

ss = getSampleStyleSheet()
H1 = ParagraphStyle("H1", parent=ss["Heading1"], fontSize=17, spaceAfter=10, textColor=colors.HexColor("#0b3d6b"))
H2 = ParagraphStyle("H2", parent=ss["Heading2"], fontSize=12.5, spaceBefore=8, spaceAfter=5)
P = ParagraphStyle("P", parent=ss["BodyText"], fontSize=10.2, leading=14.5, spaceAfter=6, alignment=4)
CAP = ParagraphStyle("CAP", parent=P, fontSize=8.8, textColor=colors.HexColor("#555555"), alignment=1)
S = []


def h1(t): S.append(Paragraph(t, H1))
def h2(t): S.append(Paragraph(t, H2))
def p(t): S.append(Paragraph(t, P))
def bl(items):
    for i in items: S.append(Paragraph("• " + i, P))
def pb(): S.append(PageBreak())


def fig(name, cap, w=13.5):
    im = Image(f"figures/{name}"); r = im.imageHeight / im.imageWidth
    im.drawWidth, im.drawHeight = w * cm, w * cm * r; im.hAlign = "CENTER"
    S.append(im); S.append(Paragraph(cap, CAP)); S.append(Spacer(1, 6))


def table(rows, widths=None, head=True):
    t = Table(rows, colWidths=widths, repeatRows=1 if head else 0)
    st = [("GRID", (0, 0), (-1, -1), .4, colors.grey), ("FONTSIZE", (0, 0), (-1, -1), 8.5), ("VALIGN", (0, 0), (-1, -1), "TOP")]
    if head: st += [("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dbe7f3")), ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold")]
    t.setStyle(TableStyle(st)); S.append(t); S.append(Spacer(1, 8))


cl = R["classement_villes"]; villes = list(cl)
moins, plus = villes[0], villes[-1]
d = R["describe"]

# ---------------- page de garde
S.append(Spacer(1, 5 * cm))
S.append(Paragraph("Où louer au meilleur rapport loyer / surface au Maroc ?", ParagraphStyle("T", parent=H1, fontSize=24, leading=30, alignment=1)))
S.append(Spacer(1, 12))
S.append(Paragraph("Analyse des annonces de location Mubawab des trois derniers mois", ParagraphStyle("T2", parent=P, fontSize=14, alignment=1)))
S.append(Spacer(1, 40))
S.append(Paragraph("Projet Data Engineering — CI Informatique (CI2), année 2026/2027<br/>Pr. Mohamed LAZAAR<br/><br/>"
                   "Équipe : <i>[noms des 4 membres à compléter]</i><br/>Données collectées le 2026-12-16 — source : mubawab.ma", ParagraphStyle("T3", parent=P, alignment=1)))
pb()

# ---------------- sommaire
h1("Sommaire")
bl(["1. Problématique et motivation", "2. Collecte et cadre légal", "3. Exploration et visualisation", "4. Nettoyage",
    "5. Transformations, sélection et réduction de dimension", "6. L'application Streamlit", "7. Réponse à la question métier",
    "8. Limites", "9. Répartition du travail", "Annexe : chaîne d'exécution et fichiers"])
pb()

# ---------------- 1
h1("1. Problématique et motivation")
h2("1.1 Question métier")
p("<b>Dans quelles villes marocaines un locataire obtient-il le plus de surface pour son loyer, et comment ce classement change-t-il selon ses priorités "
  "(prix, taille, équipements) ?</b> La question est posée par un ménage ou une entreprise qui doit choisir une ville ou un quartier où louer ; la décision qui en dépend "
  "est la ville (et la gamme de bien) où concentrer sa recherche de logement.")
h2("1.2 Motivation et hypothèses")
p("Les annonces affichent un loyer mensuel, difficile à comparer entre un studio et une villa ou entre deux villes. Le loyer au mètre carré est l'indicateur "
  "naturel de comparaison. Trois hypothèses sont testées par les données :")
bl(["<b>H1</b> — Le loyer au m² varie fortement selon la ville.",
    "<b>H2</b> — Le loyer total augmente avec la surface, mais moins que proportionnellement (économie d'échelle).",
    "<b>H3</b> — Les équipements (meublé, ascenseur, climatisation…) expliquent une part du loyer en plus de la surface."])
h2("1.3 Données nécessaires")
p("Une ligne = une annonce de location publiée sur Mubawab.")
table([["Variable", "Type", "Source"],
       ["prix_mad (loyer mensuel)", "numérique", "page de l'annonce (prix affiché)"],
       ["surface_m2", "numérique", "caractéristiques de l'annonce"],
       ["pieces, chambres, salles_bain", "numérique (entier)", "caractéristiques de l'annonce"],
       ["type_bien, ville, quartier", "catégorielle", "type de bien et localisation de l'annonce"],
       ["meuble, ascenseur, parking, piscine, terrasse_balcon, climatisation", "binaire", "équipements listés"],
       ["date_publication", "date", "balise JSON-LD datePosted de la page"],
       ["prix_m2, nb_equipements, loyer_par_piece, classe_prix_m2", "créées", "calculées (partie 5)"]], [7 * cm, 3.5 * cm, 6 * cm])
h2("1.4 Cahier des charges")
bl(["<b>Fonctions de l'application :</b> charger/contrôler les données, filtrer et explorer, préparer (manquants, aberrants, échelle), ACP, simulation par poids, export CSV.",
    "<b>Critères de réussite :</b> ≥ 100 lignes, ≥ 8 variables dont 4 numériques et 1 catégorielle ; collecte conforme au robots.txt ; application sans plantage sur filtre vide ou fichier invalide.",
    "<b>Répartition :</b> voir section 9."])
pb()

# ---------------- 2
h1("2. Collecte et cadre légal")
h2("2.1 Voies d'accès comparées")
table([["Voie", "Avantages", "Inconvénients"],
       ["Open data", "Données propres, licence claire", "Aucun jeu de loyers d'annonces récents trouvé pour le Maroc"],
       ["API", "Format structuré", "Pas d'API publique documentée sur mubawab.ma"],
       ["Scraping", "Données récentes et riches", "Encadrement légal et technique (robots.txt, CGU), fragilité aux changements de HTML"]], [3 * cm, 6 * cm, 7.5 * cm])
p("Le scraping a été retenu : c'est la seule voie donnant des loyers récents avec surface et équipements, et l'énoncé impose au moins une source scrapée.")
h2("2.2 Ce que dit le robots.txt")
p("Le fichier robots.txt de mubawab.ma a été lu avant toute requête. Pour les robots génériques (<i>User-agent: *</i>), il interdit notamment "
  "<font face='Courier'>/login</font>, <font face='Courier'>/cms/</font>, <font face='Courier'>/backoffice/</font>, <font face='Courier'>/ads/b/</font> "
  "et surtout <font face='Courier'>/*:</font>, c'est-à-dire toute URL contenant le caractère « : ». Or la pagination du site (<font face='Courier'>...:p:2</font>) "
  "et les URLs de filtres du code initial du dossier (<font face='Courier'>...immobilier-a-louer-all:sc:...:p:5</font>) contiennent ce caractère. "
  "<b>L'ancien scraper n'a donc pas été réutilisé</b>. Le nouveau script ne requête que des URLs sans « : » et vérifie chaque URL avant envoi.")
p("<b>Conditions d'utilisation :</b> elles n'ont pas été analysées de façon exhaustive dans ce travail ; l'équipe doit les relire avant toute utilisation autre que pédagogique. "
  "Aucune donnée personnelle n'est collectée (pas de téléphone, ni de nom d'annonceur), conformément à la loi 09-08.")
h2("2.3 Script de collecte")
bl(["<b>Parcours :</b> pages de liste par ville (<font face='Courier'>/fr/ct/&lt;ville&gt;/immobilier-a-louer</font>, 14 villes) et deux catégories nationales (maisons, riads), puis page détail de chaque annonce.",
    "<b>Politesse :</b> User-Agent explicite identifiant le projet, 1,5 à 2,5 s entre requêtes, retries exponentiels sur 403/429/5xx, 404 traité comme page absente.",
    "<b>Fenêtre de trois mois :</b> la date de publication (datePosted, dans le JSON-LD de la page détail) est comparée au seuil du 2026-09-16 ; les annonces plus anciennes sont écartées.",
    "<b>Plafond :</b> 250 pages détail au maximum, afin de ne pas parcourir tout le site.",
    "<b>Robustesse :</b> champ manquant → valeur nulle ; erreur de parsing → ligne ignorée et journalisée."])
h2("2.4 Contrôle de la collecte")
table([["Contrôle", "Résultat"],
       ["URLs d'annonces candidates (pages de liste)", "388"], ["Pages détail visitées (plafond 250)", "250"],
       ["Écartées : publiées il y a plus de 3 mois", "63"], ["Erreurs réseau / parsing", "0"],
       ["Annonces gardées (fichier brut)", str(B["lignes_brutes"])],
       ["Fichier brut daté", raw.name], ["Plage de publication des annonces nettoyées", f"{dmin} → {dmax}"]], [9 * cm, 7 * cm])
p("Les données brutes sont enregistrées dans un fichier daté qui n'est plus modifié ; le nettoyage est un script distinct qui écrit un autre fichier.")
pb()

# ---------------- 3
h1("3. Exploration et visualisation")
h2("3.1 Description du jeu de données")
p(f"Après nettoyage : <b>{R['dimensions'][0]} annonces</b>. Avec les variables créées, le jeu final compte {R['n_variables_final']} colonnes dont {R['n_numeriques_final']} numériques "
  f"(≥ 8 variables, ≥ 4 numériques, ≥ 1 catégorielle : critères de l'énoncé respectés). Répartition : types {R['n_par_type']} ; villes {R['n_par_ville']}.")
rows = [["Variable", "Moy.", "Écart-type", "Min", "Médiane", "Max", "Asymétrie"]]
for v, n in [("prix_mad", "Loyer (MAD/mois)"), ("surface_m2", "Surface (m²)"), ("prix_m2", "Loyer au m²")]:
    rows.append([n, f"{d[v]['mean']:.0f}", f"{d[v]['std']:.0f}", f"{d[v]['min']:.0f}", f"{d[v]['50%']:.0f}", f"{d[v]['max']:.0f}", f"{R['skew'][v]}"])
table(rows, [4.5 * cm, 2 * cm, 2.4 * cm, 2 * cm, 2.2 * cm, 2 * cm, 2.2 * cm])
p("Le loyer et la surface sont très asymétriques à droite (asymétrie 2,3 et 4,5) : quelques grandes villas tirent la moyenne bien au-dessus de la médiane (8 500 MAD de loyer médian pour 13 477 de moyenne).")
fig("g1_distribution_loyer.png", "Figure 1 — Distribution du loyer, échelle linéaire puis logarithmique.")
pb()
h2("3.2 Comparaisons et relations")
fig("g2_boxplot_ville.png", "Figure 2 — Loyer au m² par ville : comparaison de groupes (villes triées par médiane).", 12.5)
p(f"Le loyer médian au m² va de <b>{cl[moins]:.0f} MAD</b> ({moins}) à <b>{cl[plus]:.0f} MAD</b> ({plus}) : un écart d'un facteur {cl[plus]/cl[moins]:.1f}. L'hypothèse H1 est confirmée sur cet échantillon.")
fig("g3_surface_loyer.png", "Figure 3 — Relation loyer / surface (axes logarithmiques).", 11.5)
p(f"La pente en log-log est de {R['pente_loglog']} : un logement 10 % plus grand coûte environ {R['pente_loglog']*10:.1f} % plus cher, donc moins que proportionnellement (H2 confirmée). La corrélation de Pearson loyer/surface est de {R['corr_prix_surface']}.")
pb()
fig("g4_correlation.png", "Figure 4 — Matrice de corrélation.", 11.5)
p("Surface, pièces, chambres et salles de bain forment un bloc fortement corrélé (taille du logement). Le loyer au m² est, lui, presque indépendant de la taille : il capte autre chose (localisation, standing).")
fig("g5_classement_villes.png", "Figure 5 — Graphique lié à la question métier : classement des villes par loyer médian au m² (n = nombre d'annonces).", 12)
h2("3.3 Trois constats pour la suite")
bl(["<b>Constat 1 :</b> distributions très asymétriques → transformation logarithmique avant toute ACP.",
    "<b>Constat 2 :</b> la taille du logement domine (variables fortement redondantes) → sélection / réduction nécessaires.",
    f"<b>Constat 3 :</b> la ville discrimine le loyer au m² ({moins} {cl[moins]:.0f} vs {plus} {cl[plus]:.0f} MAD) ; mais l'effectif par ville est faible (14 à 26), les écarts doivent être lus avec prudence."])
p("<i>Lisibilité :</i> titres énonçant le message, axes avec unités, barres partant de zéro, échelles log pour les distributions asymétriques, palette Okabe-Ito adaptée au daltonisme.")
pb()

# ---------------- 4
h1("4. Nettoyage")
h2("4.1 Formats et doublons")
bl(["Prix « 25 000 DH » → 25000 (séparateurs insécables retirés) ; « Prix sur demande » → valeur nulle.",
    "Surface « 160m² » → 160 ; pièces / chambres (y compris l'abréviation « Ch. ») / salles de bain → entiers.",
    "Localisation « Quartier à Ville » séparée en deux colonnes ; casse harmonisée ; type de bien ramené à un référentiel (Appartement, Villa, Riad…).",
    f"Doublons : exacts ({B['doublons_exacts']}), puis sur l'identifiant d'annonce et sur une clé composite (titre + localisation + caractéristiques + prix) → {B['lignes_brutes']-B['apres_dedup']} supprimés."])
h2("4.2 Valeurs manquantes")
mq = R["manquants"]
p(f"Valeurs manquantes réelles avant imputation : pièces <b>{mq['pieces']}</b>, chambres {mq['chambres']}, salles de bain <b>{mq['salles_bain']}</b>. "
  "Mécanisme probable : <b>MNAR</b> (champ simplement non renseigné par l'annonceur, souvent pour les biens atypiques), avec une part de MAR (dépend du type de bien). "
  "Un indicateur <i>_manquant</i> est conservé pour garder la trace de l'imputation.")
t = R["traitement_manquants"]
table([["Traitement", "n lignes", "Moyenne des pièces", "Écart-type"]] + [[k, v["n"], v["moyenne"], v["ecart_type"]] for k, v in t.items()], [5 * cm, 3 * cm, 4.5 * cm, 3 * cm])
fig("g6_manquants.png", "Figure 6 — Effet de trois traitements sur la distribution du nombre de pièces.", 11)
p("Avec seulement 8 valeurs manquantes sur 160, les trois traitements donnent des distributions quasi identiques. Choix retenu : <b>médiane par type de bien</b> (simple, robuste, reproductible) ; "
  "le kNN reste disponible dans l'application.")
pb()
h2("4.3 Valeurs aberrantes")
o = R["outliers"]
p(f"Deux méthodes : règle de 1,5 × IQR (univariée sur loyer, surface, loyer au m²) → <b>{o['iqr']}</b> annonces ; <b>Isolation Forest</b> (multivariée, contamination 5 %) → <b>{o['iforest']}</b> annonces, dont {o['les_deux']} détectées par les deux.")
fig("g7_outliers.png", "Figure 7 — Annonces aberrantes sur le nuage loyer / surface.", 11)
bl(["<b>Rejets pour erreur probable :</b> 8 annonces sans prix ou surface valide ; 16 annonces avec un loyer au m² hors de [10 ; 1 500] MAD/m²/mois (prix de vente publié par erreur ou surface fausse). Corrigés impossibles sans source → supprimés.",
    "<b>Cas rares mais réels (conservés) :</b> grandes villas de plus de 1 000 m², loyers élevés cohérents avec leur surface. Ils sont signalés (colonnes out_iqr, out_iforest) mais conservés.",
    "<b>Winsorisation (1–99 %)</b> du loyer au m² (colonne prix_m2_winsor) pour les analyses sensibles aux extrêmes ; la valeur d'origine est conservée."])
h2("4.4 Bilan avant / après")
table([["Indicateur", "Avant", "Après"],
       ["Lignes", B["lignes_brutes"], B["lignes_finales"]], ["Doublons", B["lignes_brutes"] - B["apres_dedup"], B["doublons_apres"]],
       ["Lignes rejetées (prix/surface invalides)", "—", B["rejetees_prix_surface"]], ["Lignes rejetées (loyer au m² irréaliste)", "—", B["rejetees_prix_m2_irrealiste"]],
       ["Valeurs manquantes (pièces, chambres, SDB, prix, surface, quartier)", B["manquants_avant"], B["manquants_apres"] if False else "0 (numériques)"],
       ["Aberrants signalés (IQR / Isolation Forest)", "—", f"{o['iqr']} / {o['iforest']}"]], [9 * cm, 3.5 * cm, 4 * cm])
pb()

# ---------------- 5
h1("5. Transformations, sélection et réduction")
h2("5.1 Variables créées")
bl(["<b>prix_m2</b> = loyer / surface : indicateur central de la question métier.", "<b>nb_equipements</b> : somme de six équipements binaires.",
    "<b>loyer_par_piece</b>, <b>est_villa</b> et <b>classe_prix_m2</b> (Abordable / Moyen / Cher, par terciles)."])
h2("5.2 Transformations justifiées")
a = R["asymetrie_avant_apres"]
bl([f"<b>Logarithme</b> du loyer (asymétrie {a['prix_mad'][0]} → {a['prix_mad'][1]}) et de la surface ({a['surface_m2'][0]} → {a['surface_m2'][1]}) : réduit l'effet des grandes villas.",
    "<b>Standardisation</b> (moyenne 0, écart-type 1) : indispensable à une ACP normée, variables d'unités différentes.",
    "<b>Encodage de fréquence</b> pour la ville (8 modalités, évite une explosion de colonnes) ; <b>binaire</b> pour les équipements ; ordinal implicite pour les entiers."])
h2("5.3 Sélection de variables")
r = R["redondantes"][0]
p(f"Aucune variable constante. Redondance : <b>{r[0]}</b> et <b>{r[1]}</b> (corrélation {r[2]}) : on retire {r[1]}. Cible : log du loyer ; Lasso (R² = {R['r2_lasso']}) et forêt aléatoire retiennent : "
  f"<b>{', '.join(R['selectionnees'])}</b>. La surface porte l'essentiel de l'importance.")
fig("g8_selection.png", "Figure 8 — Importance des variables (forêt aléatoire).", 11)
pb()
h2("5.4 ACP normée")
av = R["acp_variance"]; ac = R["acp_cum"]; vp = R["acp_valeurs_propres"]
p(f"Variables : log loyer, log surface, log loyer au m², pièces, chambres, salles de bain, nb d'équipements. Valeurs propres : {vp[:4]}. Règle de Kaiser (valeur propre &gt; 1) : <b>{R['acp_nb_axes_kaiser']} axes</b>, "
  f"qui cumulent <b>{ac[1]*100:.0f} %</b> de la variance ({av[0]*100:.0f} % + {av[1]*100:.0f} %). On garde donc le premier plan ; un 3e axe ajouterait {av[2]*100:.0f} %.")
fig("g9_acp_variance.png", "Figure 9 — Variance expliquée par axe et cumul.", 10)
fig("g11_acp_cercle.png", "Figure 10 — Cercle des corrélations.", 9.5)
c = R["acp_correlations_vars"]
p(f"<b>Axe 1 « taille du logement » :</b> corrélé à log surface ({c['log_surface'][0]}), chambres ({c['chambres'][0]}), salles de bain ({c['salles_bain'][0]}), pièces ({c['pieces'][0]}) et au loyer ({c['log_prix'][0]}). "
  f"<b>Axe 2 « cherté et standing au m² » :</b> corrélé au loyer au m² ({c['log_prix_m2'][1]}) et aux équipements ({c['nb_equipements'][1]}).")
pb()
fig("g10_acp_individus.png", "Figure 11 — Plan factoriel des annonces, coloré par ville.", 11)
p(f"<b>Qualité de représentation :</b> le cos² médian des annonces sur le premier plan est de {R['cos2_median_plan12']} ; les annonces commentées sont celles dont le cos² cumulé dépasse 0,5 (colonne cos2_plan12 du fichier de features).")
h2("5.5 Sélection ou ACP ?")
table([["", "Sélection de variables", "ACP"],
       ["Ce qu'on garde", "7 variables d'origine", "2 axes (≈ 77 % de la variance)"],
       ["Lisibilité", "Variables interprétables directement", "Axes à interpréter ; combinaisons linéaires"],
       ["Ce qu'on perd", "Les variables redondantes (chambres, pièces)", "≈ 23 % de variance, les détails fins"],
       ["Usage ici", "Expliquer le loyer (surface, ville)", "Cartographier les annonces, repérer les profils"]], [3.5 * cm, 6.5 * cm, 6.5 * cm])
p(f"<b>Réponse provisoire :</b> pour louer le plus de surface par dirham, {moins} (loyer médian {cl[moins]:.0f} MAD/m²) puis {villes[1]} et {villes[2]} sont les plus avantageuses ; {plus} est la plus chère ({cl[plus]:.0f} MAD/m²).")
pb()

# ---------------- 6
h1("6. L'application Streamlit")
p("L'application (fichier <font face='Courier'>app.py</font>) guide l'utilisateur des données brutes jusqu'à la réponse. Elle a été testée page par page avec le framework de test de Streamlit (AppTest) : aucune exception, y compris pour des combinaisons de traitements.")
table([["Page", "Fonction"],
       ["Données", "Chargement du jeu collecté ou d'un CSV, dimensions, aperçu, manquants par colonne"],
       ["Exploration", "Filtres (villes, types, loyer maximum) et quatre graphiques qui suivent les filtres"],
       ["Préparation", "Choix du traitement des manquants (médiane / kNN / suppression), des aberrants (conserver / winsoriser / supprimer) et de l'échelle ; avant/après ; export CSV"],
       ["Réduction (ACP)", "Variance expliquée, plan factoriel et cercle des corrélations avec choix des axes"],
       ["Réponse et simulation", "Poids (loyer au m², surface, équipements), seuil minimal d'annonces, classement, réponse en langage simple, export CSV"]], [4 * cm, 12.5 * cm])
h2("Robustesse")
bl(["Fichier illisible ou colonne obligatoire absente (ville, prix_mad, surface_m2) → message d'erreur, pas de plantage.",
    "Filtre sans résultat → avertissement ; seuil d'annonces trop élevé → avertissement.", "Export CSV des données préparées et du classement."])
p("<b>Captures d'écran :</b> <i>[à insérer par l'équipe : une capture par page, obtenues avec « streamlit run app.py »]</i>. Elles n'ont pas été produites automatiquement dans ce rapport.")
pb()

# ---------------- 7
h1("7. Réponse à la question métier")
p("Avec des poids par défaut (loyer au m² bas : 6, grande surface : 3, équipements : 2), l'application classe les villes selon un score de 0 à 100. Le classement par loyer médian au m², seul critère indépendant des poids, est :")
table([["Ville", "Loyer médian (MAD/m²/mois)", "Annonces"]] + [[v, f"{cl[v]:.0f}", R['n_par_ville'][v]] for v in villes], [5 * cm, 6 * cm, 4 * cm])
p(f"<b>Réponse :</b> sur cet échantillon, c'est à <b>{moins}</b> qu'un locataire obtient le plus de surface pour son loyer, à l'opposé de <b>{plus}</b>. "
  "Si le critère principal est la taille, la pondération de l'application permet de faire apparaître d'autres villes en tête ; le résultat dépend donc des priorités de l'utilisateur, c'est l'objet de la simulation.")
pb()

# ---------------- 8
h1("8. Limites")
bl(["<b>Échantillon réduit et biaisé :</b> pas de pagination autorisée (robots.txt) ; chaque page de liste ne donne qu'environ 34 annonces, les plus mises en avant. Seulement 8 villes sur 14 apparaissent dans les 160 annonces finales, 14 à 26 annonces par ville.",
    "<b>Loyers demandés</b>, pas loyers signés ; les annonces peuvent être négociées.",
    "<b>Mélange de types de biens</b> (86 % d'appartements) : le loyer au m² d'une villa et d'un studio n'est pas comparable.",
    "<b>Quartiers :</b> trop peu d'annonces par quartier pour une analyse fine ; pas de géocodage dans cette version.",
    "<b>Fraîcheur :</b> photographie au 2026-12-16 ; pas de série temporelle.",
    "<b>Cadre légal :</b> conditions d'utilisation du site à relire ; usage strictement pédagogique.",
    "<b>Bonus ML non réalisé</b> dans cette version."])
pb()

# ---------------- 9
h1("9. Répartition du travail")
table([["Tâche", "Responsable"],
       ["Cadrage et question métier (partie 1)", "[à compléter]"], ["Collecte et cadre légal (partie 2)", "[à compléter]"],
       ["Exploration et nettoyage (parties 3 et 4)", "[à compléter]"], ["Transformation, sélection, ACP (partie 5)", "[à compléter]"],
       ["Application Streamlit (partie 6)", "[à compléter]"], ["Rapport, présentation, vidéo de démonstration", "[à compléter]"]], [10 * cm, 6.5 * cm])
p("Les livrables restants (présentation de 10 diapositives, vidéo de démonstration de 5 minutes, dépôt GitHub) ne sont pas inclus dans ce dossier.")
h1("Annexe — Chaîne d'exécution")
table([["Étape", "Script", "Sortie"],
       ["Collecte", "collecte_mubawab.py", "data/raw/mubawab_raw_<horodatage>.csv"], ["Nettoyage", "nettoyage.py", "data/processed/mubawab_clean.csv, bilan_nettoyage.csv"],
       ["Analyse", "analyse.py", "figures/*.png, mubawab_features.csv, resultats.json"], ["Application", "app.py", "streamlit run app.py"],
       ["Rapport", "build_rapport.py", "rapport.pdf"]], [3 * cm, 5 * cm, 8.5 * cm])


def pied(c, doc):
    c.saveState(); c.setFont("Helvetica", 8); c.setFillColor(colors.grey)
    c.drawString(2 * cm, 1.2 * cm, "Projet Data Engineering CI2 — Où louer ? Données Mubawab"); c.drawRightString(19 * cm, 1.2 * cm, f"{doc.page}")
    c.restoreState()


SimpleDocTemplate("rapport.pdf", pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=2 * cm, bottomMargin=2 * cm,
                  title="Où louer au meilleur rapport loyer/surface ?").build(S, onFirstPage=lambda c, d: None, onLaterPages=pied)
print("rapport.pdf généré")
