"""Collecte Mubawab (location) - annonces publiées sur les 3 derniers mois uniquement.

Respect du cadre légal (énoncé, partie 2) :
- robots.txt lu et appliqué (Disallow: /*: => aucune URL contenant ':' n'est requêtée ;
  la pagination ':p:N' est donc volontairement NON utilisée) ;
- User-Agent explicite, >= 1,5 s entre deux requêtes, retries exponentiels (403/429/5xx) ;
- aucune donnée personnelle (pas de téléphone / nom d'annonceur) ;
- plafond MAX_OFFRES : on ne parcourt pas tout le site.
Sortie : data/raw/mubawab_raw_<horodatage>.csv (jamais modifié ensuite).
"""
import json
import logging
import random
import re
import time
import warnings
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import urlparse

import pandas as pd
import requests
from bs4 import BeautifulSoup

warnings.filterwarnings("ignore")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("collecte")

BASE = "https://www.mubawab.ma"
UA = "ProjetEtudiantDataEng/1.0 (projet academique CI2; collecte limitee)"
HEADERS = {"User-Agent": UA, "Accept-Language": "fr-FR,fr;q=0.9"}
MAX_OFFRES = 250          # plafond de pages détail visitées
MOIS = 3
SEUIL = datetime.now() - timedelta(days=30 * MOIS)
RAW_DIR = Path("data/raw")

# Pages de liste SANS ':' (autorisées). Ville x catégorie.
VILLES = ["casablanca", "rabat", "marrakech", "tanger", "agadir", "fes", "meknes",
          "kenitra", "sale", "temara", "mohammedia", "el-jadida", "tetouan", "oujda"]
CATEGORIES = ["appartements-a-louer", "villas-et-maisons-a-louer", "bureaux-et-commerces-a-louer"]


def autorise(url):
    """Applique la règle robots.txt du User-agent * (dont Disallow: /*: et /*?n=1)."""
    p = urlparse(url)
    chemin = p.path + ("?" + p.query if p.query else "")
    if ":" in chemin or "?n=1" in chemin:
        return False
    return not re.match(r"^/(fr/)?(login|signin|cms/|backoffice/|ads/b/|report-inappropriate)", chemin)


_last = [0.0]


def get(url, tentatives=4):
    if not autorise(url):
        log.warning("URL interdite par robots.txt, ignorée : %s", url)
        return None
    for i in range(tentatives):
        attente = 1.5 + random.uniform(0, 1) - (time.time() - _last[0])
        if attente > 0:
            time.sleep(attente)
        _last[0] = time.time()
        try:
            r = requests.get(url, headers=HEADERS, timeout=20)
        except requests.RequestException as e:
            log.warning("erreur réseau %s (%s)", url, e)
            time.sleep(2 ** i)
            continue
        if r.status_code == 200:
            return r.text
        if r.status_code in (403, 429) or r.status_code >= 500:
            log.warning("HTTP %s sur %s, retry", r.status_code, url)
            time.sleep(2 ** (i + 1))
            continue
        log.info("HTTP %s (page absente) : %s", r.status_code, url)
        return None
    return None


def liste_urls():
    """Liens d'annonces (+ données de carte) sur chaque page de liste autorisée."""
    vus = {}
    pages = [(v, "immobilier-a-louer", f"{BASE}/fr/ct/{v}/immobilier-a-louer") for v in VILLES]
    pages += [("national", c, f"{BASE}/fr/sc/{c}") for c in ("maisons-a-louer", "riads-a-louer")]
    for ville, cat, url in pages:
        if True:
            html = get(url)
            if not html:
                continue
            boxes = BeautifulSoup(html, "lxml").select("div.listingBox")
            nouveaux = 0
            for b in boxes:
                lien = b.get("linkref")
                if lien and lien not in vus and autorise(lien):
                    vus[lien] = {"liste_ville": ville, "liste_categorie": cat}
                    nouveaux += 1
            log.info("%s : %d annonces (%d nouvelles) | total %d", url, len(boxes), nouveaux, len(vus))
            if len(vus) >= MAX_OFFRES * 2:
                return vus
    return vus


def txt(el):
    return re.sub(r"\s+", " ", el.get_text(" ", strip=True)).strip() if el else None


def parse_detail(html, url):
    s = BeautifulSoup(html, "lxml")
    ld = {}
    for sc in s.find_all("script", type="application/ld+json"):
        try:
            d = json.loads(sc.string or "")
            for x in (d if isinstance(d, list) else [d]):
                if isinstance(x, dict) and "datePosted" in x:
                    ld = x
        except Exception:
            pass
    date_pub = ld.get("datePosted")
    if not date_pub:
        m = re.search(r'"datePosted"\s*:\s*"(\d{4}-\d{2}-\d{2})"', html)
        date_pub = m.group(1) if m else None
    caracs = [txt(x) for x in s.select(".adDetailFeature")]
    equip = [txt(x) for x in s.select(".adFeature")]
    principaux = {}
    for x in s.select(".adMainFeature"):
        t = txt(x) or ""
        for cle in ("Type de bien", "Etat", "Type de bien"):
            if t.startswith(cle):
                principaux[cle] = t[len(cle):].strip()
    ad = s.select_one("input.adId") or s.select_one("[adid]")
    return {
        "id_annonce": (re.search(r"/a/(\d+)/", url) or [None, None])[1],
        "url": url,
        "titre": txt(s.select_one("h1")),
        "prix_brut": txt(s.select_one(".orangeTit")) or txt(s.select_one(".priceTag")),
        "localisation_brute": txt(s.select_one(".greyTit")) or txt(s.select_one(".listingH3")),
        "caracteristiques_brutes": " | ".join(c for c in caracs if c),
        "equipements": " | ".join(e for e in equip if e),
        "type_bien_brut": principaux.get("Type de bien"),
        "etat_brut": principaux.get("Etat"),
        "date_publication": date_pub,
        "description": (txt(s.select_one(".blockProp p")) or "")[:500],
    }


def main():
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    cibles = liste_urls()
    log.info("%d URLs d'annonces candidates", len(cibles))
    lignes, hors_periode, erreurs, visitees = [], 0, 0, 0
    for url, meta in cibles.items():
        if visitees >= MAX_OFFRES:
            break
        visitees += 1
        html = get(url)
        if not html:
            erreurs += 1
            continue
        try:
            row = parse_detail(html, url)
        except Exception as e:
            log.warning("parsing échoué %s : %s", url, e)
            erreurs += 1
            continue
        try:
            d = datetime.strptime(row["date_publication"], "%Y-%m-%d")
        except Exception:
            d = None  # date absente : conservée, marquée par NaN au nettoyage
        if d is not None and d < SEUIL:
            hors_periode += 1
            continue
        row.update(meta)
        row["scraped_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        row["source"] = "mubawab.ma"
        lignes.append(row)
        if visitees % 25 == 0:
            log.info("visitées=%d gardées=%d hors_période=%d erreurs=%d", visitees, len(lignes), hors_periode, erreurs)
    df = pd.DataFrame(lignes)
    sortie = RAW_DIR / f"mubawab_raw_{datetime.now():%Y%m%d_%H%M%S}.csv"
    df.to_csv(sortie, index=False, encoding="utf-8-sig")
    log.info("RÉSUMÉ : candidates=%d visitées=%d gardées(<=%d mois)=%d hors_période=%d erreurs=%d -> %s",
             len(cibles), visitees, MOIS, len(df), hors_periode, erreurs, sortie)


if __name__ == "__main__":
    main()
