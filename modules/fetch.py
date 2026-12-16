"""
fetch.py — Récupération des événements sismiques

Source principale : le catalogue public de l'IPGP (service FDSN), interrogé en
entier sur une boîte de 230 km autour de La Réunion, une fois par heure au plus.
Secours : data/seismes_historique.csv, copie locale du même catalogue, utilisée
seulement si le service de l'IPGP ne répond pas.
"""

import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import requests
import streamlit as st

DATA_DIR = Path(__file__).parent.parent / "data"
HIST_CSV = DATA_DIR / "seismes_historique.csv"

# Boîte de 230 km centrée sur La Réunion
ZONE_ILE = dict(minlat=-22.15, maxlat=-20.07, minlon=54.43, maxlon=56.65)

URLS_FDSN = ("https://ws.ipgp.fr/fdsnws/event/1/query",
             "http://ws.ipgp.fr/fdsnws/event/1/query")
FUSEAU = "Indian/Reunion"
PAUSE_APRES_ECHEC = 300   # secondes avant de retenter si l'IPGP ne répond pas

SRC_LIGNE = "IPGP en ligne"
SRC_COPIE = "copie locale"


def _finir(df: pd.DataFrame, source: str) -> pd.DataFrame:
    """Colonnes communes aux deux sources."""
    df = df.copy()
    df["date"] = pd.to_datetime(df["date"], utc=True, errors="coerce", format="ISO8601")
    df = df.dropna(subset=["latitude", "longitude", "date"])
    df["type_magnitude"] = df["type_magnitude"].fillna("").replace("", "?")
    df["date_reunion"] = df["date"].dt.tz_convert(FUSEAU)
    df["annee"] = df["date_reunion"].dt.year
    df["source"] = source
    return df.sort_values("date", ascending=False).reset_index(drop=True)


# ── Copie locale ──────────────────────────────────────────────────────────────

@st.cache_data(show_spinner=False)
def load_historique() -> pd.DataFrame:
    """Copie locale du catalogue IPGP (embarquée dans le dépôt)."""
    if not HIST_CSV.exists():
        return pd.DataFrame()
    return _finir(pd.read_csv(HIST_CSV), SRC_COPIE)


# ── Catalogue en ligne ────────────────────────────────────────────────────────

def lire_texte_fdsn(texte: str) -> pd.DataFrame:
    """Lit le format texte FDSN (colonnes séparées par « | »)."""
    # EventID|Time|Lat|Lon|Depth|Author|Catalog|Contributor|ContributorID|MagType|Magnitude|…
    lignes = []
    for ligne in texte.splitlines():
        p = ligne.split("|")
        if ligne.startswith("#") or len(p) < 11:
            continue
        try:
            lignes.append({
                "date": p[1].strip(),
                "latitude": float(p[2]),
                "longitude": float(p[3]),
                "profondeur_km": float(p[4]) if p[4].strip() else np.nan,
                "magnitude": float(p[10]) if p[10].strip() else np.nan,
                "type_magnitude": p[9].strip(),
            })
        except ValueError:
            continue
    return pd.DataFrame(lignes)


@st.cache_data(ttl=3600, show_spinner=False)
def _telecharger_catalogue():
    """
    Tout le catalogue, partagé entre tous les visiteurs pendant 1 h.
    Lève une erreur en cas d'échec : un échec n'est donc jamais gardé en cache.
    """
    params = dict(ZONE_ILE, starttime="1980-01-01T00:00:00", orderby="time", format="text")
    erreur = None
    for url in URLS_FDSN:
        try:
            r = requests.get(url, params=params, timeout=20)
            r.raise_for_status()
            df = lire_texte_fdsn(r.text)
            if df.empty:
                raise ValueError("réponse vide")
            return _finir(df, SRC_LIGNE), datetime.now(timezone.utc)
        except Exception as e:          # réseau, HTTP ou format
            erreur = e
    raise RuntimeError(str(erreur))


def vider_cache():
    _telecharger_catalogue.clear()
    load_historique.clear()
    st.session_state.pop("fdsn_echec", None)


def get_catalogue():
    """
    Renvoie (df, info).
    info : en_ligne (bool), heure (datetime UTC de la lecture), erreur (str ou None)
    """
    hist = load_historique()
    echec = st.session_state.get("fdsn_echec")
    if echec and time.time() - echec[0] < PAUSE_APRES_ECHEC:
        return hist, dict(en_ligne=False, heure=None, erreur=echec[1])

    try:
        df, heure = _telecharger_catalogue()
        # Garde-fou : une réponse tronquée ne doit pas remplacer la copie locale
        if len(df) < 0.8 * len(hist):
            raise RuntimeError(f"réponse incomplète ({len(df)} séismes)")
        st.session_state.pop("fdsn_echec", None)
        return df, dict(en_ligne=True, heure=heure, erreur=None)
    except Exception as e:
        _telecharger_catalogue.clear()
        st.session_state["fdsn_echec"] = (time.time(), str(e))
        return hist, dict(en_ligne=False, heure=None, erreur=str(e))


# ── Filtre utilitaire ─────────────────────────────────────────────────────────

def apply_filters(df: pd.DataFrame,
                  mag_min: float, mag_max: float,
                  depth_min: float, depth_max: float,
                  date_start=None, date_end=None) -> pd.DataFrame:
    """Filtres de la barre latérale. Les dates sont en heure de La Réunion, jour de fin inclus."""
    mask = (df["magnitude"].between(mag_min, mag_max)
            & df["profondeur_km"].between(depth_min, depth_max))
    if date_start and date_end:
        debut = pd.Timestamp(date_start, tz=FUSEAU)
        fin = pd.Timestamp(date_end, tz=FUSEAU) + pd.Timedelta(days=1)
        mask &= (df["date"] >= debut) & (df["date"] < fin)
    return df[mask].copy()
