"""
fetch.py — Récupération des événements sismiques
Combine l'historique local (CSV) avec les événements frais (FDSN IPGP).
"""

import json
import pandas as pd
import numpy as np
from pathlib import Path
from datetime import datetime, timezone

import streamlit as st

DATA_DIR = Path(__file__).parent.parent / "data"
HIST_CSV  = DATA_DIR / "seismes_historique.csv"

# Coordonnées La Réunion (zone élargie PF + île entière)
ZONE_ILE = dict(minlat=-22.15, maxlat=-20.07, minlon=54.43, maxlon=56.65)  # boîte 230 km
ZONE_PF  = dict(minlat=-21.35, maxlat=-21.15, minlon=55.60, maxlon=55.85)

# ── Chargement de l'historique local ─────────────────────────────────────────

@st.cache_data(show_spinner=False)
def load_historique() -> pd.DataFrame:
    """Charge le CSV des 20 ans (embarqué dans le repo)."""
    if not HIST_CSV.exists():
        return pd.DataFrame()
    df = pd.read_csv(HIST_CSV, parse_dates=["date"])
    df["date"] = pd.to_datetime(df["date"], utc=True, errors="coerce")
    df = df.dropna(subset=["latitude", "longitude", "date"])
    df["source"] = "historique"
    return df

# ── Fetch FDSN (caché par session navigateur) ─────────────────────────────────

def fetch_fdsn(days: int = 90, zone: str = "ile") -> pd.DataFrame:
    """
    Télécharge les événements récents depuis FDSN IPGP.
    Résultat mis en cache dans st.session_state :
      - 1 seul fetch par session (par onglet navigateur)
      - le bouton 'Forcer le rafraîchissement' vide ce cache pour l'user courant
    """
    cache_key = f"fdsn_cache_{days}_{zone}"

    if cache_key in st.session_state:
        return st.session_state[cache_key]

    try:
        import requests
        from datetime import timedelta

        coords = ZONE_PF if zone == "pf" else ZONE_ILE
        now   = datetime.now(timezone.utc)
        start = now - timedelta(days=days)

        # API FDSN text — aucune extension C, pure HTTP
        url = "http://ws.ipgp.fr/fdsnws/event/1/query"
        params = {
            "starttime" : start.strftime("%Y-%m-%dT%H:%M:%S"),
            "endtime"   : now.strftime("%Y-%m-%dT%H:%M:%S"),
            "minlat"    : coords["minlat"],
            "maxlat"    : coords["maxlat"],
            "minlon"    : coords["minlon"],
            "maxlon"    : coords["maxlon"],
            "orderby"   : "time",
            "format"    : "text",
        }
        resp = requests.get(url, params=params, timeout=30)
        resp.raise_for_status()

        # Format text FDSN : colonnes séparées par "|"
        # EventID|Time|Latitude|Longitude|Depth/km|Author|Catalog|Contributor|ContributorID|MagType|Magnitude|MagAuthor|EventLocationName
        rows = []
        for line in resp.text.splitlines():
            if line.startswith("#") or not line.strip():
                continue
            parts = line.split("|")
            if len(parts) < 11:
                continue
            try:
                rows.append({
                    "date"          : parts[1].strip(),
                    "latitude"      : float(parts[2]),
                    "longitude"     : float(parts[3]),
                    "profondeur_km" : float(parts[4]) if parts[4].strip() else np.nan,
                    "magnitude"     : float(parts[10]) if parts[10].strip() else np.nan,
                    "type_magnitude": parts[9].strip(),
                    "source"        : "fdsn_live",
                })
            except (ValueError, IndexError):
                continue

        df = pd.DataFrame(rows)
        if df.empty:
            st.session_state[cache_key] = df
            return df
        df["date"] = pd.to_datetime(df["date"], utc=True, errors="coerce")
        df["annee"] = df["date"].dt.year
        st.session_state[cache_key] = df
        return df

    except Exception as e:
        st.warning(f"⚠️ FDSN IPGP inaccessible : {e}")
        return pd.DataFrame()


# ── Fusion historique + live ──────────────────────────────────────────────────

def get_all_events(days_live: int = 90) -> pd.DataFrame:
    """
    Retourne un DataFrame unifié :
      - Historique complet (CSV local)
      - Événements frais FDSN (derniers N jours), dédupliqués
    """
    hist = load_historique()
    live = fetch_fdsn(days=days_live)

    if hist.empty and live.empty:
        return pd.DataFrame()

    if hist.empty:
        return live
    if live.empty:
        return hist

    # Dédupliquation : on retire de l'historique les dates déjà dans live
    cutoff = live["date"].min()
    hist_old = hist[hist["date"] < cutoff].copy()

    combined = pd.concat([hist_old, live], ignore_index=True)
    combined = combined.sort_values("date", ascending=False).reset_index(drop=True)

    # Colonne annee au cas où absente
    if "annee" not in combined.columns:
        combined["annee"] = combined["date"].dt.year

    return combined


# ── Filtre utilitaire ─────────────────────────────────────────────────────────

def apply_filters(df: pd.DataFrame,
                  mag_min: float, mag_max: float,
                  depth_min: float, depth_max: float,
                  date_start, date_end) -> pd.DataFrame:
    """Applique les filtres sidebar sur le DataFrame complet."""
    mask = (
        (df["magnitude"].between(mag_min, mag_max, inclusive="both")) &
        (df["profondeur_km"].between(depth_min, depth_max, inclusive="both"))
    )
    if date_start and date_end:
        ds = pd.Timestamp(date_start, tz="UTC")
        de = pd.Timestamp(date_end,   tz="UTC")
        mask &= (df["date"] >= ds) & (df["date"] <= de)
    return df[mask].copy()
