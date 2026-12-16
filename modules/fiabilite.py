"""
fiabilite.py — Ce que la base permet de dire, et ce qu'elle ne permet pas.
Contenu de l'onglet « Fiabilité & records ».
"""

from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

REPERES_CSV = Path(__file__).parent.parent / "data" / "seismes_reperes.csv"
ANNEE_FIABLE = 2020      # la base devient fournie et régulière
MAG_FIABLE = 1.5         # seuil prudent sur toute l'île

MAG_TXT = str(MAG_FIABLE).replace(".", ",")

GRIS, BLEU = "#b8bcc8", "#3949ab"

LIEUX = {
    "Toute la zone": None,
    "Plaine des Cafres": (-21.208, 55.584),
    "Piton de la Fournaise": (-21.244, 55.712),
    "Plaine des Palmistes": (-21.133, 55.627),
    "Piton des Neiges": (-21.098, 55.479),
    "Cilaos": (-21.136, 55.472),
    "Salazie": (-21.028, 55.540),
    "Saint-Denis": (-20.879, 55.448),
    "Saint-Paul": (-21.010, 55.270),
    "Saint-Pierre": (-21.340, 55.478),
    "Saint-Joseph": (-21.378, 55.619),
}


@st.cache_data(show_spinner=False)
def load_reperes() -> pd.DataFrame:
    """Séismes marquants, dans la base ou non, avec leur source."""
    if not REPERES_CSV.exists():
        return pd.DataFrame()
    df = pd.read_csv(REPERES_CSV, parse_dates=["date_utc"])
    df["date_reunion"] = df["date_utc"].dt.tz_convert("Indian/Reunion")
    return df


def distance_km(lat, lon, lat0, lon0):
    """Distance horizontale, suffisante à l'échelle de l'île."""
    return np.hypot((lat - lat0) * 110.7, (lon - lon0) * 111.3 * np.cos(np.radians(lat0)))


def classement(cat, lieu="Toute la zone", rayon=10, prof_min=None, depuis=ANNEE_FIABLE):
    d = cat[cat["annee"] >= depuis]
    centre = LIEUX[lieu]
    if centre:
        d = d[distance_km(d["latitude"], d["longitude"], *centre) <= rayon]
    if prof_min is not None:
        d = d[d["profondeur_km"] >= prof_min]
    return d.sort_values("magnitude", ascending=False)


def _fig_annees(cat):
    n = cat.groupby("annee").size()
    n = n.reindex(range(int(n.index.min()), int(n.index.max()) + 1), fill_value=0)
    fig = go.Figure(go.Bar(
        x=n.index, y=n.values, text=n.values, textposition="outside",
        marker_color=[BLEU if a >= ANNEE_FIABLE else GRIS for a in n.index],
        hovertemplate="%{x} : %{y} séismes<extra></extra>", cliponaxis=False))
    fig.update_layout(
        title="Séismes dans la base, par an",
        height=340, margin=dict(t=50, b=30, l=10, r=10), showlegend=False,
        paper_bgcolor="#ffffff", plot_bgcolor="#ffffff",
        font_color="#444", title_font_color="#1a1a2e")
    fig.update_xaxes(dtick=1)
    fig.update_yaxes(showgrid=True, gridcolor="#eceef4", range=[0, n.max() * 1.15])
    return fig


def afficher(cat: pd.DataFrame, info: dict):
    avant = int((cat["annee"] < ANNEE_FIABLE).sum())
    depuis = len(cat) - avant

    st.markdown("### Que peut-on faire dire à cette base ?")
    c1, c2, c3 = st.columns(3)
    c1.success(f"**Depuis {ANNEE_FIABLE} : base fournie**\n\n"
               f"{depuis} séismes. Au-dessus de magnitude {MAG_TXT} environ, "
               "il en manque peu. On peut comparer et classer.")
    c2.warning(f"**Avant {ANNEE_FIABLE} : presque vide**\n\n"
               f"{avant} séismes seulement. Aucun classement possible : "
               "l'île tremblait, mais la base publique ne le montre pas.")
    c3.info("**Petits séismes : incomplet partout**\n\n"
            f"Sous la magnitude {MAG_TXT}, beaucoup de secousses sont enregistrées "
            "par l'observatoire sans figurer ici.")

    st.plotly_chart(_fig_annees(cat), width="stretch")
    st.markdown(
        f"⚠️ **Peu de séismes avant {ANNEE_FIABLE} ne veut pas dire que l'île était calme.** "
        "L'OVPF surveille La Réunion depuis 1979 et a localisé plus de 11 000 séismes dans "
        "l'Enclos Fouqué entre 1996 et 2021 "
        "([Duputel et al. 2021](https://comptes-rendus.academie-sciences.fr/geoscience/articles/10.5802/crgeos.77/)). "
        "Cette appli lit le catalogue que l'IPGP met en ligne, qui n'en contient qu'une partie.")

    # ── Magnitudes ────────────────────────────────────────────────────────────
    st.markdown("### Md et ML : deux magnitudes à ne pas mélanger")
    g, d = st.columns(2)
    g.markdown(
        "**Md, magnitude de durée**\n\n"
        "Elle se calcule avec la durée du signal. C'est celle de presque toute la base. "
        "Elle est réglée pour les séismes superficiels de la Fournaise et, d'après l'OVPF, "
        "elle sous-estime les séismes profonds.")
    d.markdown(
        "**ML, magnitude locale**\n\n"
        "Elle se calcule avec l'amplitude des ondes, comme l'échelle de Richter d'origine. "
        "La base la donne pour quelques séismes seulement.")
    nb_ml = int((cat["type_magnitude"] == "ML").sum())
    st.markdown(
        "**Exemple : le séisme du 15 décembre 2026** vaut **ML 3,8** et **Md 3,0**. "
        "C'est la même secousse, mesurée de deux façons. Pour parler de record, on compare "
        f"toujours des Md entre elles, ou des ML entre elles. Dans la base : {len(cat) - nb_ml} séismes "
        f"hors ML et {nb_ml} en ML.")

    # ── Classement ────────────────────────────────────────────────────────────
    st.markdown("### Est-ce un record ?")
    st.caption(f"Classement calculé sur la base depuis {ANNEE_FIABLE}, sans tenir compte des filtres de gauche.")
    a, b, c = st.columns(3)
    lieu = a.selectbox("Lieu", list(LIEUX), index=1)
    rayon = b.slider("Rayon autour du lieu (km)", 3, 40, 10, disabled=LIEUX[lieu] is None)
    prof = c.selectbox("Profondeur", ["Toutes", "Plus de 10 km", "Plus de 20 km"])
    top = classement(cat, lieu, rayon, {"Toutes": None, "Plus de 10 km": 10, "Plus de 20 km": 20}[prof])
    if top.empty:
        st.info("Aucun séisme de la base pour ce choix.")
    else:
        t = top.head(10)
        lignes = ["| Rang | Date (heure Réunion) | Magnitude | Profondeur |", "|---|---|---|---|"]
        for i, x in enumerate(t.itertuples(), 1):
            lignes.append(f"| {i} | {x.date_reunion:%d/%m/%Y %H:%M} | {x.type_magnitude} {x.magnitude:.2f} "
                          f"| {x.profondeur_km:.1f} km |".replace(".", ","))
        st.markdown("\n".join(lignes))
        phrase = f"{len(top)} séismes comparés depuis {ANNEE_FIABLE}."
        if t["type_magnitude"].nunique() > 1:
            phrase += (" Attention : cette liste mêle Md et ML. Un séisme en ML paraît souvent plus fort "
                       "que le même en Md. Celui du 15 décembre 2026, par exemple, vaut 3,0 en Md.")
        st.caption(phrase)

    # ── Repères ───────────────────────────────────────────────────────────────
    rep = load_reperes()
    if not rep.empty:
        st.markdown("### Séismes marquants, y compris hors de la base")
        st.caption("Avant de dire « record », vérifier aussi cette liste. Elle n'est pas exhaustive.")
        r = rep.sort_values("date_utc", ascending=False)
        lignes = ["| Date (heure Réunion) | Séisme | Magnitude | Profondeur | Dans la base | À savoir |",
                  "|---|---|---|---|---|---|"]
        for x in r.itertuples():
            lignes.append(
                f"| {x.date_reunion:%d/%m/%Y %H:%M} | **{x.titre}** | {x.magnitude_txt.replace('.', ',')} "
                f"| {x.profondeur} | {x.dans_base} | {x.commentaire} [{x.source_nom}]({x.source_url}) |")
        st.markdown("\n".join(lignes))

    with st.expander("🔍 Comment cette fiabilité a été estimée"):
        st.markdown(f"""
- **Par les séismes ressentis.** On a pris la liste de séismes ressentis publiée par Imaz Press
  et cherché chacun dans la base. De 2007 à 2019, aucun des 17 n'y figure.
  De 2020 à juin 2026, on en retrouve 11 sur 12.
- **Par la répartition des magnitudes.** Le nombre de petits séismes cesse d'augmenter comme prévu
  sous environ 1,0 à 1,3 pour les profonds et 0,6 à 0,8 pour les superficiels.
  Le seuil de {MAG_TXT} affiché ici est volontairement prudent.
- **C'est une estimation de Géologie Réunion**, pas un chiffre officiel de l'OVPF ou de l'IPGP.
- **Les magnitudes et les positions peuvent être révisées** par l'observatoire dans les jours
  qui suivent un séisme.
""")
