"""Observatoire des loyers — interface de soutenance, jeu de données Mubawab."""
from pathlib import Path
from html import escape
import io
import altair as alt
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st
from sklearn.decomposition import PCA
from sklearn.impute import KNNImputer
from sklearn.preprocessing import MinMaxScaler, RobustScaler, StandardScaler

ROOT = Path(__file__).resolve().parent
DEFAULT = ROOT / "data/processed/mubawab_features.csv"
REPORT = ROOT / "rapport.pdf"
REQUIRED = ["ville", "prix_mad", "surface_m2"]
EQUIP = ["meuble", "ascenseur", "parking", "piscine", "terrasse_balcon", "climatisation"]
NUM = ["prix_mad", "surface_m2", "prix_m2", "pieces", "chambres", "salles_bain", "nb_equipements"]
LABELS = {"prix_mad":"Loyer (MAD/mois)", "surface_m2":"Surface (m²)", "prix_m2":"Loyer au m² (MAD/m²/mois)", "pieces":"Pièces", "chambres":"Chambres", "salles_bain":"Salles de bain", "nb_equipements":"Équipements", "ville":"Ville", "type_bien":"Type de bien", "quartier":"Quartier", "url":"Annonce", "titre":"Titre", "date_publication":"Date de publication", "out_iqr":"Atypique (IQR)", "out_iforest":"Atypique (Isolation Forest)"}
SHORT = {"prix_mad":"Loyer", "surface_m2":"Surface", "prix_m2":"Loyer/m²", "pieces":"Pièces", "chambres":"Chambres", "salles_bain":"SdB", "nb_equipements":"Équip."}
CITIES = {"Meknes":"Meknès", "Temara":"Témara", "Fes":"Fès", "Sale":"Salé"}
TEAL="#087F76"; NAVY="#143648"; GOLD="#D89A47"; MUTED="#637786"; BORDER="#E3EAF0"
PALETTE=["#087F76","#D89A47","#4679B8","#B65B80","#705BAA","#3B9B91","#B86C45","#7891A4"]
PAGES=["Vue d’ensemble","Données","Exploration","Préparation","Réduction (ACP)","Réponse et simulation"]
st.set_page_config(page_title="Observatoire des loyers | Maroc", page_icon="🏠", layout="wide", initial_sidebar_state="expanded")

st.markdown("""
<style>
:root{--navy:#143648;--teal:#087F76;--muted:#637786;--border:#e0e8ee}
[data-testid="stAppViewContainer"]{background:#F5F7FA}
[data-testid="stHeader"]{background:rgba(245,247,250,.94)}
[data-testid="stMainBlockContainer"]{padding:4.5rem 2.3rem 3rem!important;max-width:1500px}
[data-testid="stSidebar"]{background:#fff;border-right:1px solid #e0e8ee}
[data-testid="stSidebarContent"]{padding-top:1.2rem}
[data-testid="stSidebar"] [data-testid="stVerticalBlock"]{gap:.66rem}
[data-testid="stSidebar"] [role="radiogroup"]{gap:4px}
[data-testid="stSidebar"] [role="radiogroup"] label{border-radius:8px;padding:7px 9px;margin:0;width:100%;transition:background .15s}
[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked){background:#E6F2F0;color:#086C65;font-weight:650}
[data-testid="stSidebar"] [role="radiogroup"] label:hover{background:#f1f5f8}
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p{margin:0}
[data-testid="stVerticalBlockBorderWrapper"]{border-radius:13px!important}
[data-testid="stVerticalBlockBorderWrapper"]:has(>div){background:#fff}
[class*="st-key-panel_"]{background:#fff!important;border-radius:12px!important;border-color:#dfe8ee!important}
[data-testid="stDataFrame"]{border:1px solid #e7edf2;border-radius:9px;overflow:hidden}
[data-testid="stMetric"]{background:white;border:1px solid #e2e9ef;border-radius:12px;padding:14px 16px}
[data-testid="stMetricValue"]{color:#153D4E;font-weight:700;font-size:1.75rem}
[data-testid="stDownloadButton"] button,[data-testid="stButton"] button{border-radius:8px;font-weight:600}
.brand{display:flex;align-items:center;gap:11px;padding:2px 2px 10px}
.brand-mark{background:#087F76;color:white;width:39px;height:39px;border-radius:12px;display:flex;align-items:center;justify-content:center;font-size:22px;font-weight:700}
.brand-name{font-size:17px;font-weight:750;line-height:1.15;color:#153D4E}
.brand-sub{font-size:11px;color:#637786;margin-top:4px}
.side-label{font-size:10px;text-transform:uppercase;letter-spacing:.11em;color:#637786;font-weight:750;margin:12px 0 0}
.source-note{padding:10px 12px;background:#f4f7f8;border:1px solid #e3eaef;border-radius:9px;font-size:12px;color:#526976;line-height:1.5}
.page-kicker{color:#087F76;font-size:12px;font-weight:750;letter-spacing:.07em;text-transform:uppercase;margin-bottom:6px}
.page-title{font-size:clamp(26px,3vw,40px);font-weight:760;line-height:1.1;color:#163849;letter-spacing:-.04em;margin:0}
.page-sub{font-size:14px;color:#637786;margin-top:9px;line-height:1.55}
.page-context{font-size:12px;color:#59707d;margin-top:12px;margin-bottom:8px;padding:9px 12px;border-left:3px solid #087F76;background:#eaf3f2;border-radius:5px}
.kpi-card{background:#fff;border:1px solid #dfe8ee;box-shadow:0 2px 8px #27496006;border-radius:12px;padding:16px 17px;min-height:111px;margin-bottom:10px}
.kpi-label{font-size:12px;color:#637786;font-weight:650;white-space:normal}
.kpi-value{font-size:clamp(22px,2.5vw,31px);font-weight:760;line-height:1.25;color:#143648;letter-spacing:-.035em;margin:5px 0 2px}
.kpi-unit{font-size:12px;font-weight:500;color:#637786;letter-spacing:0}
.kpi-foot{font-size:11px;color:#637786;margin-top:4px;line-height:1.35}
.insight{background:#153D4E;color:#fff;border-radius:12px;padding:19px 21px;min-height:150px;margin-bottom:10px}
.insight-label{font-size:12px;font-weight:600;color:#BBD7D6}
.insight-value{font-size:32px;font-weight:750;line-height:1.2;margin-top:9px;letter-spacing:-.02em;color:#fff}
.insight-metric{font-size:17px;font-weight:650;color:#89DFCE;margin-top:5px}
.insight-body{font-size:12px;line-height:1.5;color:#DDECEB;margin-top:13px}
.note{font-size:12px;color:#526976;line-height:1.55;background:#edf4f5;border-left:3px solid #087F76;padding:11px 13px;border-radius:5px}
h1,h2,h3 {color:#143648;letter-spacing:-.02em}
h2{font-size:1.25rem!important}
h3{font-size:1.05rem!important}
@media(max-width:700px){[data-testid="stMainBlockContainer"]{padding:4rem 1rem 2rem!important}.kpi-card{min-height:95px}.page-title{font-size:28px}}
</style>
""", unsafe_allow_html=True)

def fr(value, digits=0):
    try:
        if not np.isfinite(value): return "—"
        return f"{float(value):,.{digits}f}".replace(",", " ").replace(".", ",")
    except (TypeError, ValueError):
        return "—"

def card(target, label, value, unit="", foot=""):
    target.markdown(f'<div class="kpi-card"><div class="kpi-label">{escape(label)}</div><div class="kpi-value">{escape(str(value))} <span class="kpi-unit">{escape(unit)}</span></div><div class="kpi-foot">{escape(foot)}</div></div>',unsafe_allow_html=True)

def insight(title, value, metric, body):
    st.markdown(f'<div class="insight"><div class="insight-label">{escape(title)}</div><div class="insight-value">{escape(value)}</div><div class="insight-metric">{escape(metric)}</div><div class="insight-body">{escape(body)}</div></div>',unsafe_allow_html=True)

def note(s):
    st.markdown(f'<div class="note">{escape(s)}</div>',unsafe_allow_html=True)

def heading(title, subtitle):
    st.markdown(f'<div class="page-title">{escape(title)}</div><div class="page-sub">{escape(subtitle)}</div>',unsafe_allow_html=True)

@st.cache_data(show_spinner=False)
def read_csv(content, archive_mtime=0):
    return pd.read_csv(io.BytesIO(content) if content is not None else DEFAULT)

def validate(raw):
    absent=[c for c in REQUIRED if c not in raw]
    if absent: raise ValueError("Colonnes obligatoires absentes : "+", ".join(absent))
    d=raw.copy()
    for c in set(NUM+EQUIP)&set(d):
        d[c]=pd.to_numeric(d[c],errors="coerce").replace([np.inf,-np.inf],np.nan)
    d["ville"]=d.ville.astype("string").str.strip().replace(CITIES).replace("",pd.NA)
    d=d[d.ville.notna()&(d.prix_mad>0)&(d.surface_m2>0)].copy()
    d["prix_m2"]=d.prix_mad/d.surface_m2
    if "type_bien" not in d: d["type_bien"]="Non renseigné"
    d["type_bien"]=d.type_bien.fillna("Non renseigné").astype(str)
    if "nb_equipements" not in d:
        eq=[c for c in EQUIP if c in d];d["nb_equipements"]=d[eq].fillna(0).sum(axis=1) if eq else 0
    else:
        d["nb_equipements"]=d.nb_equipements.fillna(0)
    return d

def chartspec(c):
    return c.configure_view(strokeOpacity=0).configure_axis(labelColor=MUTED,titleColor=NAVY,labelFontSize=11,titleFontSize=11,gridColor="#E8EEF2",domain=False,ticks=False,labelPadding=6,titlePadding=8).configure_legend(labelColor=MUTED,titleColor=NAVY,labelFontSize=11).configure_text(fontSize=11,color=NAVY)

def plot(c):
    st.altair_chart(chartspec(c),width="stretch",theme=None)

def ranked(data, y, value, title, fmt=".0f", height=286, sort="ascending", domain=None):
    q=data.copy()
    order=q.sort_values(value,ascending=sort=="ascending")[y].tolist()
    enc=alt.Y(f"{y}:N",sort=order,title=None,axis=alt.Axis(labelLimit=140))
    x=alt.X(f"{value}:Q",title=title,scale=alt.Scale(zero=True,**({"domain":domain} if domain else {})),axis=alt.Axis(values=[0,20,40,60,80,100]) if domain else alt.Axis())
    base=alt.Chart(q).encode(y=enc,x=x,tooltip=[alt.Tooltip(f"{y}:N",title="Groupe"),alt.Tooltip(f"{value}:Q",title=title,format=fmt)]+([alt.Tooltip("n:Q",title="Annonces")] if "n" in q else []))
    bar=base.mark_bar(color=TEAL,cornerRadiusEnd=4,size=18)
    text=base.mark_text(align="left",dx=5,color=NAVY,fontWeight=600).encode(text=alt.Text(f"{value}:Q",format=fmt))
    # Extend x-axis slightly to keep value labels inside plot.
    if domain is None and q[value].max()>0:
        bar=bar.encode(x=alt.X(f"{value}:Q",title=title,scale=alt.Scale(domain=[0,float(q[value].max())*1.19],nice=False)))
        text=text.encode(x=alt.X(f"{value}:Q",title=title,scale=alt.Scale(domain=[0,float(q[value].max())*1.19],nice=False)))
    return (bar+text).properties(height=height)

def hist(data, col, title, color=TEAL, height=245):
    return alt.Chart(data).mark_bar(color=color,cornerRadiusTopLeft=3,cornerRadiusTopRight=3).encode(x=alt.X(f"{col}:Q",bin=alt.Bin(maxbins=22),title=title),y=alt.Y("count():Q",title="Annonces"),tooltip=[alt.Tooltip(f"{col}:Q",bin=True,title=title),alt.Tooltip("count():Q",title="Annonces")]).properties(height=height)

def stats_by_city(d):
    return d.groupby("ville",as_index=False).agg(n=("prix_mad","size"),loyer_m2=("prix_m2","median"),loyer=("prix_mad","median"),surface=("surface_m2","median"),equip=("nb_equipements","mean"))

def friendly(d):
    return d.rename(columns=LABELS)

def csv_download(d, filename, label):
    st.download_button(label,d.to_csv(index=False).encode("utf-8-sig"),filename,"text/csv",width="stretch")

def original_missing(d, columns):
    x=d[columns].copy()
    for c in columns:
        flag=c+"_manquant"
        if flag in d:
            x.loc[pd.to_numeric(d[flag],errors="coerce").fillna(0).eq(1),c]=np.nan
    return x

# Navigation + filters
st.sidebar.markdown('<div class="brand"><div class="brand-mark">⌂</div><div><div class="brand-name">Observatoire<br>des loyers</div><div class="brand-sub">Data Engineering · CI2</div></div></div>',unsafe_allow_html=True)
st.sidebar.markdown('<div class="side-label">Navigation</div>',unsafe_allow_html=True)
page=st.sidebar.radio("Navigation",PAGES,label_visibility="collapsed",key="nav")
with st.sidebar.expander("Source des données",expanded=False):
    up=st.file_uploader("Importer un CSV",type="csv",help="Colonnes minimales : ville, prix_mad, surface_m2.")
    st.caption("Sans import : jeu traité du projet Mubawab.")
    if REPORT.exists() and up is None:
        st.download_button("Rapport académique (PDF)",REPORT.read_bytes(),"rapport.pdf","application/pdf",width="stretch")
try:
    raw=read_csv(up.getvalue() if up is not None else None, DEFAULT.stat().st_mtime if DEFAULT.exists() else 0)
    df=validate(raw)
    if df.empty: raise ValueError("Aucune annonce avec ville, prix et surface valides.")
except Exception as e:
    st.error(f"Impossible de charger le jeu de données : {e}");st.stop()

villes=sorted(df.ville.unique().tolist()); types=sorted(df.type_bien.unique().tolist())
minimum=int(np.floor(df.prix_mad.min())); maximum=int(np.ceil(df.prix_mad.max())); ceiling=max(minimum+1,maximum)
data_key=("import",up.name,len(up.getvalue()),hash(up.getvalue())) if up is not None else ("mubawab",len(df),minimum,maximum)
if st.session_state.get("data_key") != data_key:
    st.session_state["data_key"]=data_key
    st.session_state["filter_city"]=[]
    st.session_state["filter_type"]=[]
    st.session_state["filter_budget"]=maximum

def reset():
    st.session_state["filter_city"]=[]
    st.session_state["filter_type"]=[]
    st.session_state["filter_budget"]=maximum

st.sidebar.markdown('<div class="side-label">Filtres globaux</div>',unsafe_allow_html=True)
sel_villes=st.sidebar.multiselect("Villes",villes,key="filter_city",placeholder="Toutes les villes")
sel_types=st.sidebar.multiselect("Types de bien",types,key="filter_type",placeholder="Tous les types")
budget=st.sidebar.slider("Loyer maximum · MAD/mois",minimum,ceiling,key="filter_budget")
st.sidebar.button("Réinitialiser les filtres",on_click=reset,width="stretch")
f=df[df.ville.isin(sel_villes or villes)&df.type_bien.isin(sel_types or types)&(df.prix_mad<=budget)].copy()
if up is None:
    source="Mubawab.ma · collecte du 16/12/2026"
else:source="CSV importé · "+up.name
st.sidebar.markdown(f'<div class="source-note"><b>{len(f)} / {len(df)} annonces</b><br>{escape(source)}<br>Échantillon pédagogique</div>',unsafe_allow_html=True)
if f.empty:
    heading(page,"Élargissez vos filtres pour voir les résultats.")
    st.warning("Aucune annonce ne correspond à ces critères.")
    st.stop()

def overview_metrics():
    a,b,c,d=st.columns(4)
    card(a,"Annonces sélectionnées",fr(len(f)),foot=f"Sur {len(df)} annonces exploitables")
    card(b,"Villes couvertes",fr(f.ville.nunique()),foot=f"{f.type_bien.nunique()} types de bien")
    card(c,"Loyer médian",fr(f.prix_mad.median()),"MAD/mois","Valeur centrale de la sélection")
    card(d,"Loyer médian au m²",fr(f.prix_m2.median(),1),"MAD/m²/mois","Indicateur du rapport loyer / surface")

if page=="Vue d’ensemble":
    heading("Où louer au meilleur prix ?", "Comparez les loyers, les surfaces et les villes à partir des annonces immobilières de votre sélection.")
    st.markdown(f'<div class="page-context">{escape(source)} · {len(f)} annonces sélectionnées · {f.ville.nunique()} villes · {raw.shape[1]} variables à la source</div>',unsafe_allow_html=True)
    overview_metrics()
    city=stats_by_city(f).sort_values("loyer_m2")
    left,right=st.columns([1.65,1],gap="medium")
    with left.container(border=True,key="panel_01"):
        st.subheader("Loyer médian au m² par ville")
        st.caption("Classement croissant · un loyer au m² plus bas est plus favorable.")
        plot(ranked(city,"ville","loyer_m2","MAD/m²/mois",fmt=".1f",height=max(210,min(325,34*len(city)))))
    with right:
        best=city.iloc[0]
        insight("Loyer au m² le plus bas",str(best.ville),f"{fr(best.loyer_m2,1)} MAD/m²/mois",f"{int(best.n)} annonces dans cette ville · surface médiane {fr(best.surface)} m². Résultat propre à l’échantillon filtré.")
        with st.container(border=True,key="panel_02"):
            st.subheader("Répartition des biens")
            types_data=f.type_bien.value_counts().rename_axis("type").reset_index(name="n")
            plot(ranked(types_data,"type","n","Annonces",height=100 if len(types_data)<=3 else 170,sort="descending"))
    with st.container(border=True,key="panel_03"):
        st.subheader("Annonces au meilleur rapport loyer / surface")
        st.caption("Les 10 loyers au m² les plus bas dans la sélection. Cliquez sur un lien pour ouvrir l’annonce si elle est encore accessible.")
        fields=[c for c in ["ville","type_bien","quartier","prix_mad","surface_m2","prix_m2","url"] if c in f]
        d=f.nsmallest(10,"prix_m2")[fields].round(1)
        st.dataframe(friendly(d),hide_index=True,width="stretch",column_config={"Annonce":st.column_config.LinkColumn("Annonce",display_text="Ouvrir")},height=320)
    note("Les prix sont les montants affichés dans les annonces, pas des loyers de baux signés. Les résultats ne représentent pas l'ensemble du marché marocain.")

elif page=="Données":
    heading("Explorer les données","Consultez les annonces filtrées, les champs utilisés et la qualité du jeu de données.")
    a,b,c,d=st.columns(4)
    card(a,"Lignes à la source",fr(len(raw)),foot="Avant le filtrage de l’interface")
    card(b,"Variables",fr(raw.shape[1]),foot="Colonnes disponibles")
    card(c,"Annonces filtrées",fr(len(f)),foot="Après sélection")
    card(d,"Valeurs manquantes",fr(int(f.isna().sum().sum())),foot="Dans les données filtrées")
    with st.container(border=True,key="panel_04"):
        left,right=st.columns([3,1])
        left.subheader("Catalogue des annonces")
        with right:csv_download(f,"annonces_filtrees.csv","Exporter CSV")
        search=st.text_input("Rechercher dans les annonces",placeholder="Ex. Rabat, Agdal, appartement")
        shown=f
        if search.strip():
            sc=[c for c in ["titre","ville","quartier","type_bien"] if c in f]
            shown=f[f[sc].astype(str).apply(lambda s:s.str.contains(search,case=False,regex=False)).any(axis=1)]
        fields=[c for c in ["ville","quartier","type_bien","prix_mad","surface_m2","prix_m2","chambres","date_publication","url"] if c in shown]
        st.dataframe(friendly(shown[fields].round(2)),hide_index=True,width="stretch",height=365,column_config={"Annonce":st.column_config.LinkColumn("Annonce",display_text="Ouvrir")})
        st.caption(f"{len(shown)} annonces affichées sur {len(f)} sélectionnées.")
        with st.expander("Toutes les colonnes techniques"):
            st.dataframe(shown,width="stretch",hide_index=True)
    with st.container(border=True,key="panel_05"):
        st.subheader("Qualité et valeurs manquantes")
        m=f.isna().sum(); missing=m[m>0].sort_values(ascending=False)
        left,right=st.columns(2)
        with left:
            if len(missing):
                plot(ranked(missing.rename_axis("colonne").reset_index(name="n"),"colonne","n","Valeurs manquantes",height=150))
            else:st.success("Aucune valeur manquante dans les données affichées.")
        with right:
            flags=[c for c in ["pieces_manquant","chambres_manquant","salles_bain_manquant"] if c in f]
            if flags:
                st.dataframe(pd.DataFrame({"Variable":[SHORT.get(c.replace("_manquant",""),c) for c in flags],"Valeurs imputées auparavant":[int(pd.to_numeric(f[c],errors="coerce").fillna(0).sum()) for c in flags]}),hide_index=True,width="stretch")
            else:st.caption("Aucun indicateur d’imputation disponible dans ce CSV.")
        note("Les données sont déjà nettoyées dans le fichier principal. Les indicateurs d'imputation conservent la trace des valeurs manquantes d'origine.")

elif page=="Exploration":
    heading("Comprendre le marché locatif","Visualisations interactives des distributions, comparaisons et relations entre variables.")
    overview_metrics()
    a,b=st.columns(2)
    with a.container(border=True,key="panel_06"):
        st.subheader("Distribution du loyer au m²")
        plot(hist(f,"prix_m2","MAD/m²/mois"))
    with b.container(border=True,key="panel_07"):
        st.subheader("Comparer les villes")
        plot(ranked(stats_by_city(f),"ville","loyer_m2","MAD/m²/mois",fmt=".1f",height=245))
    a,b=st.columns(2)
    with a.container(border=True,key="panel_08"):
        st.subheader("Relation entre surface et loyer")
        log=st.checkbox("Afficher en échelle logarithmique",value=True)
        scale=alt.Scale(type="log") if log else alt.Scale(zero=False)
        plot(alt.Chart(f).mark_circle(size=52,opacity=.7).encode(x=alt.X("surface_m2:Q",title="Surface (m²)",scale=scale),y=alt.Y("prix_mad:Q",title="Loyer (MAD/mois)",scale=scale),color=alt.Color("type_bien:N",title="Type",scale=alt.Scale(range=PALETTE),legend=alt.Legend(orient="bottom")),tooltip=[alt.Tooltip("ville:N",title="Ville"),alt.Tooltip("surface_m2:Q",title="Surface",format=".0f"),alt.Tooltip("prix_mad:Q",title="Loyer",format=".0f")]).properties(height=270))
    with b.container(border=True,key="panel_09"):
        st.subheader("Dispersion des loyers par ville")
        plot(alt.Chart(f).mark_boxplot(color=TEAL,extent=1.5,size=21).encode(y=alt.Y("ville:N",title=None),x=alt.X("prix_m2:Q",title="MAD/m²/mois")).properties(height=270))
    with st.container(border=True,key="panel_10"):
        st.subheader("Matrice de corrélation de Pearson")
        cols=[c for c in NUM if c in f and f[c].nunique()>1]
        if len(cols)<2:st.info("Pas assez de variables numériques variables.")
        else:
            corr=f[cols].corr().rename(index=SHORT,columns=SHORT)
            long=corr.rename_axis("Variable A").reset_index().melt(id_vars="Variable A",var_name="Variable B",value_name="r").dropna()
            order=corr.columns.tolist()
            base=alt.Chart(long).encode(x=alt.X("Variable B:N",sort=order,title=None,axis=alt.Axis(labelAngle=0)),y=alt.Y("Variable A:N",sort=order,title=None),tooltip=["Variable A:N","Variable B:N",alt.Tooltip("r:Q",format=".2f")])
            rect=base.mark_rect(cornerRadius=4,stroke="#fff",strokeWidth=2).encode(color=alt.Color("r:Q",scale=alt.Scale(domain=[-1,0,1],range=["#B45148","#EEF3F4","#087F76"]),title="Pearson"))
            labels=base.mark_text(fontSize=12,fontWeight=600).encode(text=alt.Text("r:Q",format=".2f"),color=alt.condition("abs(datum.r)>0.7",alt.value("#fff"),alt.value(NAVY)))
            plot((rect+labels).properties(height=335))
            st.caption("Une corrélation proche de ±1 décrit une relation linéaire forte. Elle ne démontre pas une causalité.")

elif page=="Préparation":
    heading("Préparer les données","Paramétrez le traitement et comparez les résultats avant et après sans modifier le fichier source.")
    cols=[c for c in NUM if c!="prix_m2" and c in f and f[c].notna().any()]
    x=original_missing(f,cols)
    cols=[c for c in cols if x[c].notna().any()]
    if not cols:st.warning("Pas de variables numériques exploitables.");st.stop()
    x=x[cols]
    with st.container(border=True,key="panel_11"):
        st.subheader("Paramètres de traitement")
        a,b,c=st.columns(3)
        na=a.selectbox("Valeurs manquantes",["Médiane","kNN (k=5)","Suppression"])
        ab=b.selectbox("Valeurs aberrantes",["Conserver","Winsoriser (1–99 %)","Supprimer (règle 1,5 × IQR)"])
        ech=c.selectbox("Mise à l’échelle",["Aucune","Standardisation","Min-Max","Robuste"])
        st.caption("Les indicateurs d'imputation du fichier source restaurent les manquants d'origine pour cette simulation.")
    try:
        p=x.copy()
        if na=="Médiane":p=p.fillna(p.median())
        elif na.startswith("kNN"):
            scaler=StandardScaler()
            z=scaler.fit_transform(p)
            p=pd.DataFrame(scaler.inverse_transform(KNNImputer(n_neighbors=min(5,len(p))).fit_transform(z)),columns=cols,index=p.index)
        else:p=p.dropna()
        if p.empty:st.warning("Le traitement des manquants a supprimé toutes les lignes.");st.stop()
        if ab.startswith("Winso"):p=p.clip(p.quantile(.01),p.quantile(.99),axis=1)
        elif ab.startswith("Supprimer"):
            low,high=p.quantile(.25),p.quantile(.75);iqr=high-low
            p=p[~((p<low-1.5*iqr)|(p>high+1.5*iqr)).any(axis=1)]
        if p.empty:st.warning("Le traitement a supprimé toutes les lignes.");st.stop()
        pre_scale=p.copy()
        if ech!="Aucune":
            sc={"Standardisation":StandardScaler,"Min-Max":MinMaxScaler,"Robuste":RobustScaler}[ech]()
            p=pd.DataFrame(sc.fit_transform(p),columns=cols,index=p.index)
        a,b,c,d=st.columns(4)
        card(a,"Lignes avant",fr(len(x)),foot="Jeu filtré")
        card(b,"Lignes après",fr(len(p)),foot=f"{len(x)-len(p)} supprimées")
        card(c,"Manquants avant",fr(int(x.isna().sum().sum())),foot="Trace d’origine incluse")
        card(d,"Manquants après",fr(int(p.isna().sum().sum())),foot="Après traitement")
        a,b=st.columns(2)
        with a.container(border=True,key="panel_12"):
            st.subheader("Distribution du loyer — avant")
            plot(hist(x,"prix_mad","MAD/mois",color="#7891A4"))
        with b.container(border=True,key="panel_13"):
            st.subheader("Distribution du loyer — après")
            plot(hist(p,"prix_mad","MAD/mois" if ech=="Aucune" else "Loyer transformé"))
        with st.container(border=True,key="panel_14"):
            st.subheader("Statistiques avant / après")
            a,b=st.columns(2)
            a.caption("Avant");a.dataframe(friendly(x.describe().round(2)),width="stretch")
            b.caption("Après");b.dataframe(friendly(p.describe().round(2)),width="stretch")
            csv_download(p,"donnees_preparees.csv","Exporter les données préparées")
        note("Le traitement est expérimental et ne modifie jamais les données enregistrées. Les autres modules utilisent le jeu traité d'origine.")
    except Exception as e:st.error(f"Traitement impossible : {e}")

elif page=="Réduction (ACP)":
    heading("Analyse en composantes principales","Résumez les variables numériques et interprétez les axes du plan factoriel.")
    cols=[c for c in NUM if c in f and f[c].notna().any() and f[c].nunique()>1]
    if len(cols)<2:st.warning("Il faut au moins deux variables numériques non constantes.");st.stop()
    d=f[cols].dropna()
    if len(d)<5:st.warning("Il faut au moins cinq annonces avec des valeurs complètes.");st.stop()
    transform=d.apply(lambda s:np.log(s) if (s>0).all() and s.skew()>1 else s)
    Z=StandardScaler().fit_transform(transform)
    model=PCA().fit(Z);scores=model.transform(Z);ev=model.explained_variance_ratio_;naxes=len(ev)
    a,b,c,dcol=st.columns(4)
    card(a,"Annonces analysées",fr(len(d)),foot="Lignes complètes")
    card(b,"Variables",fr(len(cols)),foot="Standardisées")
    card(c,"Variance axe 1",fr(ev[0]*100,1),"%",foot="Part d’information")
    card(dcol,"Variance axes 1 + 2",fr(ev[:2].sum()*100,1),"%",foot="Information cumulée")
    with st.container(border=True,key="panel_15"):
        st.subheader("Variance expliquée")
        vd=pd.DataFrame({"axe":list(range(1,naxes+1)),"variance":ev*100,"cumul":np.cumsum(ev)*100})
        base=alt.Chart(vd).encode(x=alt.X("axe:O",title="Composante"),tooltip=[alt.Tooltip("axe:O",title="Axe"),alt.Tooltip("variance:Q",title="Variance (%)",format=".1f"),alt.Tooltip("cumul:Q",title="Cumul (%)",format=".1f")])
        plot((base.mark_bar(color=TEAL,cornerRadiusEnd=4).encode(y=alt.Y("variance:Q",title="Variance (%)",scale=alt.Scale(domain=[0,100])))+base.mark_line(color=GOLD,point=True,strokeWidth=3).encode(y=alt.Y("cumul:Q",title="Variance (%)",scale=alt.Scale(domain=[0,100])))).properties(height=255))
        st.caption("Barres : part de chaque axe. Courbe : variance cumulée.")
    a,b=st.columns(2)
    ax1=a.selectbox("Axe horizontal",list(range(1,naxes+1)),index=0,key="acp1")
    ax2=b.selectbox("Axe vertical",list(range(1,naxes+1)),index=1,key="acp2")
    if ax1==ax2:st.warning("Choisissez deux composantes distinctes.");st.stop()
    xy=pd.DataFrame({"x":scores[:,ax1-1],"y":scores[:,ax2-1],"ville":f.loc[d.index,"ville"].to_numpy()})
    a,b=st.columns(2)
    with a.container(border=True,key="panel_16"):
        st.subheader("Plan factoriel des annonces")
        plot(alt.Chart(xy).mark_circle(size=55,opacity=.8).encode(x=alt.X("x:Q",title=f"CP{ax1} ({fr(ev[ax1-1]*100,1)} %)"),y=alt.Y("y:Q",title=f"CP{ax2} ({fr(ev[ax2-1]*100,1)} %)"),color=alt.Color("ville:N",title="Ville",scale=alt.Scale(range=PALETTE),legend=alt.Legend(orient="bottom")),tooltip=["ville:N",alt.Tooltip("x:Q",format=".2f"),alt.Tooltip("y:Q",format=".2f")]).properties(height=355))
        st.caption("Chaque point représente une annonce ; les proximités reflètent les variables retenues.")
    with b.container(border=True,key="panel_17"):
        st.subheader("Cercle des corrélations")
        # Corrélation directe des variables transformées et des composantes.
        load=np.corrcoef(Z.T,scores.T)[:len(cols),len(cols):]
        fig,ax=plt.subplots(figsize=(5.4,4.2),dpi=125)
        fig.patch.set_facecolor("#FFFFFF");ax.set_facecolor("#FFFFFF")
        ax.add_patch(plt.Circle((0,0),1,fill=False,color="#8BA3B0",linewidth=1.2))
        ax.axhline(0,color="#DCE6EB",lw=1);ax.axvline(0,color="#DCE6EB",lw=1)
        for i,c in enumerate(cols):
            xx,yy=load[i,ax1-1],load[i,ax2-1]
            if not np.isfinite(xx+yy):continue
            ax.annotate("",xy=(xx,yy),xytext=(0,0),arrowprops={"arrowstyle":"->","color":PALETTE[i%len(PALETTE)],"lw":1.8})
            ax.text(xx*1.13,yy*1.13,SHORT[c],color=PALETTE[i%len(PALETTE)],fontsize=9,ha="center")
        ax.set_xlim(-1.25,1.25);ax.set_ylim(-1.20,1.20);ax.set_aspect("equal");ax.set_xlabel(f"CP{ax1}");ax.set_ylabel(f"CP{ax2}")
        for sp in ax.spines.values():sp.set_visible(False)
        ax.tick_params(colors=MUTED,labelsize=8);fig.tight_layout()
        st.pyplot(fig,width="stretch");plt.close(fig)
        st.caption("Les flèches proches sont positivement corrélées ; les flèches opposées le sont négativement.")
    with st.container(border=True,key="panel_18"):
        st.subheader("Contributions et interprétation des variables")
        st.dataframe(pd.DataFrame({"Variable":[SHORT[c] for c in cols],f"Corrélation CP{ax1}":load[:,ax1-1].round(3),f"Corrélation CP{ax2}":load[:,ax2-1].round(3)}),hide_index=True,width="stretch")
        note("ACP normée : les variables fortement asymétriques et strictement positives sont transformées par logarithme, puis toutes les variables sont standardisées.")

else:
    heading("Trouver la ville adaptée à vos critères","Ajustez les priorités et comparez le score des villes dans la sélection actuelle.")
    with st.container(border=True,key="panel_19"):
        st.subheader("Priorités de recherche")
        a,b,c=st.columns(3)
        w_prix=a.slider("Loyer au m² bas",0,10,6)
        w_surf=b.slider("Grande surface",0,10,3)
        w_eq=c.slider("Équipements",0,10,2)
        nmin=st.slider("Nombre minimum d’annonces par ville",1,20,5)
        st.caption("Chaque critère est ramené à une échelle commune. Le score est relatif aux villes retenues.")
    g=stats_by_city(f);g=g[g.n>=nmin].copy()
    if g.empty:st.warning("Aucune ville n’atteint ce seuil d’annonces. Baissez le seuil ou élargissez les filtres.");st.stop()
    tot=w_prix+w_surf+w_eq
    if not tot:st.warning("Choisissez au moins un poids supérieur à zéro.");st.stop()
    def norm(s,inverse=False):
        v=(s-s.min())/(s.max()-s.min()) if s.max()>s.min() else pd.Series(.5,index=s.index)
        return 1-v if inverse else v
    g["score"]=(w_prix*norm(g.loyer_m2,True)+w_surf*norm(g.surface)+w_eq*norm(g.equip))/tot*100
    g=g.sort_values("score",ascending=False)
    winner=g.iloc[0];ties=g[np.isclose(g.score,winner.score)]
    a,b,c=st.columns(3)
    card(a,"Villes comparées",fr(len(g)),foot=f"Au moins {nmin} annonces par ville")
    card(b,"Score de tête",fr(winner.score,1),"/100",foot="Score relatif aux critères")
    card(c,"Loyer médian au m² (ville de tête)",fr(winner.loyer_m2,1),"MAD/m²/mois",foot=str(winner.ville))
    a,b=st.columns([1.6,1])
    with a.container(border=True,key="panel_20"):
        st.subheader("Classement selon vos priorités")
        plot(ranked(g,"ville","score","Score / 100",fmt=".1f",height=max(180,min(330,35*len(g))),sort="descending",domain=[0,115]))
    with b:
        insight("Résultat de la simulation","Ex æquo" if len(ties)>1 else str(winner.ville),f"{fr(winner.score,1)} / 100",("Villes à égalité : "+", ".join(ties.ville) if len(ties)>1 else f"{int(winner.n)} annonces · surface médiane {fr(winner.surface)} m². Ce résultat dépend des poids choisis."))
    with st.container(border=True,key="panel_21"):
        st.subheader("Détail des critères par ville")
        table=g[["ville","n","loyer_m2","surface","equip","score"]].round(2).rename(columns={"ville":"Ville","n":"Annonces","loyer_m2":"Loyer médian MAD/m²/mois","surface":"Surface médiane (m²)","equip":"Équipements moyens","score":"Score / 100"})
        st.dataframe(table,hide_index=True,width="stretch",column_config={"Score / 100":st.column_config.ProgressColumn("Score / 100",min_value=0,max_value=100,format="%.1f")})
        csv_download(g,"classement_villes.csv","Exporter le classement")
    note("Une petite taille d’échantillon peut modifier fortement le classement. Les loyers affichés ne sont pas des loyers signés. La note dépend des filtres et pondérations, et ne constitue pas une conclusion générale sur les villes.")

st.divider()
st.caption(f"Projet Data Engineering · CI2 | {source} | Analyse descriptive sur les données sélectionnées.")
