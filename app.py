"""
LIVESISMO — Sismicité live · île de La Réunion
=======================================================================
Auteur : Olivier Hoarau — juin 2026
Stack  : Streamlit · catalogue FDSN IPGP · Plotly · Folium

Lancement local  : streamlit run app.py
Données terrain  : générer data/terrain_250m.npz avec tools/build_dem.py
"""

import streamlit as st
import pandas as pd
import numpy as np
from datetime import date, timedelta, timezone
import plotly.graph_objects as go
import plotly.express as px

# ── Config page (doit être le 1er appel Streamlit) ───────────────────────────
st.set_page_config(
    page_title="LIVESISMO — île de La Réunion",
    page_icon="🌋",
    layout="wide",
    initial_sidebar_state="auto",   # ouverte sur ordinateur, repliée sur téléphone
)

# ── CSS personnalisé ─────────────────────────────────────────────────────────
st.markdown("""
<style>
/* Fond général clair */
[data-testid="stAppViewContainer"] {
    background: #f5f5f7;
    color: #1a1a2e;
}
[data-testid="stSidebar"] {
    background: #ffffff;
    border-right: 1px solid #e0e0e8;
}

/* Titres */
h1, h2, h3 { color: #1a1a2e; }

/* Métriques */
[data-testid="metric-container"] {
    background: #ffffff;
    border: 1px solid #dde0ea;
    border-radius: 10px;
    padding: 12px;
    box-shadow: 0 1px 4px rgba(0,0,0,0.06);
}
[data-testid="stMetricLabel"] { color: #666680; font-size: 0.8rem; }
[data-testid="stMetricValue"] { color: #1a1a2e; font-size: 1.5rem; }
[data-testid="stMetricDelta"] { font-size: 0.8rem; }

/* Onglets */
[data-testid="stTabs"] button {
    color: #666680;
    font-weight: 600;
    font-size: 0.9rem;
}
[data-testid="stTabs"] button[aria-selected="true"] {
    color: #ef5350;
    border-bottom: 3px solid #ef5350;
}

/* Séparateur sidebar */
hr { border-color: #e0e0e8; }

/* Desktop : header propre, sidebar toujours ouverte */
@media (min-width: 768px) {
    [data-testid="stToolbar"]               { display: none !important; }
    [data-testid="stDecoration"]            { display: none !important; }
    header[data-testid="stHeader"]          { display: none !important; }
    /* Cacher le bouton fermer dans la sidebar */
    [data-testid="stSidebarCollapseButton"] { display: none !important; }
    /* Forcer la sidebar ouverte même si localStorage dit "collapsed" */
    [data-testid="stSidebar"][aria-expanded="false"] {
        transform: none !important;
        visibility: visible !important;
        min-width: var(--sidebar-width, 244px) !important;
    }
    /* Cacher le bouton hamburger desktop (sidebar toujours là) */
    [data-testid="collapsedControl"] { display: none !important; }
}
/* Téléphone : les cinq chiffres tiennent sur deux lignes, la carte arrive plus vite.
   Le menu des filtres reste géré par Streamlit. */
@media (max-width: 767px) {
    [data-testid="stMainBlockContainer"] { padding-top: 3.5rem !important; }
    [data-testid="stMainBlockContainer"] h1 { font-size: 1.45rem !important; padding: 0 !important; }
    .st-key-chiffres [data-testid="stHorizontalBlock"] {
        display: grid !important;
        grid-template-columns: repeat(3, minmax(0, 1fr));
        gap: 0.6rem 0.5rem;
    }
    .st-key-chiffres [data-testid="stColumn"] { min-width: 0 !important; width: 100% !important; padding-bottom: 0.8rem; }
    [data-testid="stMainBlockContainer"] h3 { font-size: 1.2rem !important; }
    .st-key-chiffres [data-testid="stColumn"] [data-testid="stVerticalBlock"] { gap: 0 !important; }
    .st-key-chiffres [data-testid="stMetricLabel"] { font-size: 0.72rem; }
    .st-key-chiffres [data-testid="stMetricLabel"] p { font-size: 0.72rem !important; }
    .st-key-chiffres [data-testid="stMetricValue"] { font-size: 1.1rem !important; }
    .st-key-chiffres [data-testid="stCaptionContainer"] p { font-size: 0.7rem !important; line-height: 1.2; margin: 0; }
    .st-key-trait_entete { display: none !important; }
}
[data-testid="stAppViewContainer"] > .main { padding-top: 0.5rem !important; }

/* Badge source live */
.badge-live {
    display:inline-block; padding:2px 8px; border-radius:12px;
    background:#ef5350; color:white; font-size:0.7rem; font-weight:700;
    margin-left:6px; vertical-align:middle;
}
.badge-hist {
    display:inline-block; padding:2px 8px; border-radius:12px;
    background:#eeeef5; color:#666; font-size:0.7rem;
    margin-left:6px; vertical-align:middle;
}
</style>
""", unsafe_allow_html=True)

# ── Imports modules internes ──────────────────────────────────────────────────
from modules.fetch   import get_catalogue, apply_filters, vider_cache, load_historique, FUSEAU
from modules.carte2d import make_carte
from modules.vue3d   import make_vue3d_html
from modules.fiabilite import afficher as afficher_fiabilite, load_reperes, ANNEE_FIABLE, MAG_FIABLE


# ═══════════════════════════════════════════════════════════════════════════════
#  SIDEBAR — Filtres & contrôles
# ═══════════════════════════════════════════════════════════════════════════════

with st.spinner("Lecture du catalogue de l'IPGP…"):
    catalogue, info = get_catalogue()

if catalogue.empty:
    st.error("Aucune donnée disponible : le service de l'IPGP ne répond pas et la copie locale "
             "data/seismes_historique.csv est absente.")
    st.stop()

aujourdhui = pd.Timestamp.now(tz=FUSEAU).date()      # le serveur est en UTC
premier_jour = catalogue["date_reunion"].min().date()

with st.sidebar:
    st.markdown("## 🌋 LIVESISMO")
    st.markdown("Île de La Réunion · IPGP / OVPF")
    st.divider()

    # ── Bloc 1 : Sismicité récente ────────────────────────────────────────────
    st.markdown("""<div style='background:#fff3f3;border-left:4px solid #ef5350;
        border-radius:6px;padding:8px 12px;margin-bottom:8px'>
        <b style='color:#c62828'>⚡ SISMICITÉ RÉCENTE</b><br>
        <small style='color:#888'>Catalogue en ligne de l'IPGP, relu toutes les heures</small>
        </div>""", unsafe_allow_html=True)

    days_live = st.slider("Fenêtre temporelle (jours)", 7, 365, 90, step=7,
                          help="Ce que l'appli compte comme « récent ». Si la case du dessous est décochée, seuls ces jours-là sont affichés.")

    if st.button("🔄 Forcer le rafraîchissement", width="stretch"):
        vider_cache()
        st.rerun()

    st.divider()

    # ── Bloc 2 : Sismicité pluridécennale ────────────────────────────────────
    st.markdown(f"""<div style='background:#f3f6ff;border-left:4px solid #5c6bc0;
        border-radius:6px;padding:8px 12px;margin-bottom:8px'>
        <b style='color:#283593'>📚 TOUT LE CATALOGUE</b><br>
        <small style='color:#888'>Surtout depuis {ANNEE_FIABLE} : voir l'onglet Fiabilité</small>
        </div>""", unsafe_allow_html=True)

    show_historique = st.checkbox("Afficher tout le catalogue", value=True,
                                  help="Décocher pour ne voir que la sismicité récente (fenêtre ci-dessus)")

    if show_historique:
        st.caption(f"Du {premier_jour:%d/%m/%Y} à aujourd'hui · {len(catalogue)} séismes, "
                   f"dont {int((catalogue['annee'] < ANNEE_FIABLE).sum())} seulement avant {ANNEE_FIABLE}")
        d_start = st.date_input("Depuis", premier_jour, min_value=premier_jour,
                                max_value=aujourdhui, format="DD/MM/YYYY")
        d_end = st.date_input("Jusqu'au", aujourdhui, min_value=premier_jour,
                              max_value=aujourdhui, format="DD/MM/YYYY")
    else:
        d_start, d_end = None, None

    st.divider()

    # ── Filtres communs ───────────────────────────────────────────────────────
    st.markdown("**🎚 Filtres communs**")
    mag_range = st.slider("Magnitude", -1.0, 7.0, (-1.0, 7.0), step=0.1)
    dep_range = st.slider("Profondeur (km)", -3, 60, (-3, 60),
                          help="Comptée depuis le niveau de la mer. Une valeur négative est normale : "
                               "le foyer est dans le volcan, au-dessus du niveau de la mer.")

    st.divider()

    # ── Options d'affichage ───────────────────────────────────────────────────
    st.markdown("**🗺 Carte 2D**")
    basemap = st.selectbox("Fond de carte",
                           ["OpenStreetMap", "Esri World Imagery", "Esri Topo"])
    cluster_pts = st.checkbox("Regrouper les points", value=True)
    voir_reperes = st.checkbox("Séismes marquants hors base (★)", value=True,
                               help="Séismes connus par d'autres sources mais absents du catalogue en ligne")

    st.divider()
    st.markdown("**🏔 Vue 3D**")
    vert_exag = st.slider("Exagération verticale", 1.0, 10.0, 4.0, step=0.5)

    st.divider()
    st.caption("Données : catalogue IPGP / OVPF · RGE ALTI® IGN")

# ═══════════════════════════════════════════════════════════════════════════════
#  CHARGEMENT DES DONNÉES
# ═══════════════════════════════════════════════════════════════════════════════

debut_recent = pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=days_live)
df_all = catalogue if show_historique else catalogue[catalogue["date"] >= debut_recent]

# Filtres magnitude, profondeur et dates (heure de La Réunion)
df = apply_filters(df_all, mag_range[0], mag_range[1],
                   dep_range[0], dep_range[1], d_start, d_end)
n_recent = int((df["date"] >= debut_recent).sum())

# ═══════════════════════════════════════════════════════════════════════════════
#  EN-TÊTE — métriques
# ═══════════════════════════════════════════════════════════════════════════════

st.markdown("# 🌋 LIVESISMO — île de La Réunion")
if info["en_ligne"]:
    lu = pd.Timestamp(info["heure"]).tz_convert(FUSEAU)
    st.markdown(f"Réseau PF · IPGP / OVPF · catalogue lu le {lu:%d/%m/%Y à %H:%M} (heure de La Réunion)")
else:
    derniere = load_historique()["date_reunion"].max()
    st.warning(f"Le service de l'IPGP ne répond pas. L'appli affiche sa copie locale, "
               f"arrêtée au {derniere:%d/%m/%Y} : les séismes plus récents manquent.")

m1, m2, m3, m4, m5 = st.container(key="chiffres").columns(5)

# Un séisme en ML et un séisme en Md ne se comparent pas : deux maximums séparés
def plus_fort(d):
    if d.empty:
        return "—", "aucun dans cette sélection"
    x = d.loc[d["magnitude"].idxmax()]
    return f"{x['magnitude']:.2f}".replace(".", ","), f"le {x['date_reunion']:%d/%m/%Y}"

est_ml = df["type_magnitude"].eq("ML")
with m1:
    st.metric("Séismes affichés", f"{len(df)}",
              help="Nombre de séismes correspondant aux filtres de gauche")
    st.caption(f"dont {n_recent} sur {days_live} jours")
with m2:
    valeur, quand = plus_fort(df[est_ml])
    st.metric("Plus fort en ML", valeur,
              help="Magnitude locale, calculée sur l'amplitude des ondes. Peu de séismes de la base en ont une.")
    st.caption(quand)
with m3:
    valeur, quand = plus_fort(df[~est_ml])
    st.metric("Plus fort en Md", valeur,
              help="Magnitude de durée : celle de presque toute la base. À ne pas comparer aux ML.")
    st.caption(quand)
with m4:
    if df.empty:
        st.metric("Dernier séisme", "—")
    else:
        d0 = df.loc[df["date"].idxmax()]
        st.metric("Dernier séisme", f"{d0['date_reunion']:%d/%m %H:%M}", help="Heure de La Réunion")
        st.caption(f"{d0['type_magnitude']} {d0['magnitude']:.1f}".replace(".", ","))
with m5:
    st.metric("Base fiable depuis", f"{ANNEE_FIABLE}",
              help="Avant 2020, le catalogue en ligne est presque vide. "
                   "Détails dans l'onglet « Fiabilité & records ».")
    st.caption(f"pour les magnitudes > {MAG_FIABLE}".replace(".", ","))

with st.container(key="trait_entete"):
    st.divider()

# ═══════════════════════════════════════════════════════════════════════════════
#  ONGLETS PRINCIPAUX
# ═══════════════════════════════════════════════════════════════════════════════

tab_carte, tab_3d, tab_stats, tab_fiab, tab_data = st.tabs(
    ["🗺  Carte régionale", "🌋  Vue 3D profondeur", "📊  Statistiques",
     "🔎  Fiabilité & records", "📋  Données brutes"]
)

# ── Tab 1 : Carte 2D Folium ────────────────────────────────────────────────────
with tab_carte:
    from streamlit_folium import st_folium

    st.markdown(f"### Carte sismique : {len(df)} séismes")
    if not df.empty:
        recent = df[df["date"] >= pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=7)]
        if not recent.empty:
            fort = recent.loc[recent["magnitude"].idxmax()]
            prof_txt = (f"à {fort['profondeur_km']:.0f} km de profondeur" if fort["profondeur_km"] >= 1
                        else "près de la surface")
            mag_txt = f"{fort['type_magnitude']} {fort['magnitude']:.2f}".replace(".", ",")
            st.info(f"⚡ **{len(recent)} séismes ces 7 derniers jours.** Le plus fort : "
                    f"{mag_txt}, le {fort['date_reunion']:%d/%m à %H:%M} (heure de La Réunion), "
                    f"{prof_txt}.")

    reperes = None
    if voir_reperes and show_historique:
        reperes = load_reperes()
        reperes = reperes[reperes["dans_base"] == "non"]
    carte = make_carte(df, cluster=cluster_pts, basemap=basemap, reperes=reperes)
    st_folium(carte, width="100%", height=600, returned_objects=[])

    with st.expander("ℹ️ À propos de la carte"):
        st.markdown("""
        - **Cadre blanc pointillé** : zone de 230 km × 230 km centrée sur La Réunion
        - **Taille des cercles** proportionnelle à la magnitude
        - **Couleur** : gris < M1 · bleu M1–2 · vert M2–3 · orange M3–4 · rouge M4–5 · bordeaux ≥ M5
        - **Étoile** : séisme marquant connu par une autre source, mais absent du catalogue en ligne
        - Cliquer sur un point pour voir la date, la magnitude et la profondeur
        """)

# ── Tab 2 : Vue 3D ────────────────────────────────────────────────────────────
with tab_3d:
    st.markdown("### Vue 3D — Séismes localisés sous la surface volcanique")
    st.caption("Les séismes apparaissent à leur profondeur réelle sous le relief — "
               "plus le point est bas, plus le foyer est profond.")

    src_label = "tout le catalogue" if show_historique else f"{days_live} derniers jours"
    st.caption(f"Profondeurs à l'échelle, relief exagéré environ {2.5 * vert_exag:.0f} fois. "
               f"{len(df)} séismes ({src_label}) · "
               "🖱 Glisser : tourner · Molette : zoom · Double-clic : revenir au départ")

    html_3d = make_vue3d_html(df, vert_exag=vert_exag)
    st.iframe(html_3d, height=640, alt="Vue 3D des séismes sous le relief de La Réunion")

# ── Tab 3 : Statistiques ──────────────────────────────────────────────────────
with tab_stats:
    st.markdown("### Analyse statistique de la sismicité")

    if df.empty:
        st.warning("Aucun événement pour les filtres actifs.")
    else:
        col_a, col_b = st.columns(2)

        with col_a:
            # Timeline : nb de séismes par semaine
            df_t = df.copy()
            df_t["semaine"] = df_t["date_reunion"].dt.tz_localize(None).dt.to_period("W").dt.start_time
            df_t["semaine"] = pd.to_datetime(df_t["semaine"])
            timeline = df_t.groupby("semaine").size().reset_index(name="count")
            fig_tl = px.bar(
                timeline, x="semaine", y="count",
                title="Nombre de séismes par semaine",
                labels={"semaine": "Semaine", "count": "Nombre"},
                color_discrete_sequence=["#ef5350"],
            )
            fig_tl.update_layout(
                paper_bgcolor="#ffffff", plot_bgcolor="#f9f9fb",
                font_color="#444", title_font_color="#1a1a2e",
            )
            st.plotly_chart(fig_tl, width="stretch")

        with col_b:
            # Distribution magnitudes
            fig_mag = px.histogram(
                df.dropna(subset=["magnitude"]),
                x="magnitude",
                nbins=30,
                title="Distribution des magnitudes",
                labels={"magnitude": "Magnitude"},
                color_discrete_sequence=["#4fc3f7"],
            )
            fig_mag.update_yaxes(title="Nombre")
            fig_mag.update_layout(
                paper_bgcolor="#ffffff", plot_bgcolor="#f9f9fb",
                font_color="#444", title_font_color="#1a1a2e",
            )
            st.plotly_chart(fig_mag, width="stretch")

        col_c, col_d = st.columns(2)

        with col_c:
            # Profondeur vs Magnitude
            fig_sc = px.scatter(
                df.dropna(subset=["magnitude", "profondeur_km"]),
                x="magnitude", y="profondeur_km",
                color="magnitude",
                color_continuous_scale="RdYlGn_r",
                title="Profondeur vs Magnitude",
                labels={"profondeur_km": "Profondeur (km)", "magnitude": "Magnitude"},
                opacity=0.6, render_mode="svg",
            )
            fig_sc.update_yaxes(autorange="reversed")
            fig_sc.update_layout(
                paper_bgcolor="#ffffff", plot_bgcolor="#f9f9fb",
                font_color="#444", title_font_color="#1a1a2e",
            )
            st.plotly_chart(fig_sc, width="stretch")

        with col_d:
            # Sismicité par année
            if "annee" in df.columns:
                ml = df["type_magnitude"].eq("ML")
                par_an = df.groupby("annee").size().reset_index(name="nb")
                max_md = df[~ml].groupby("annee")["magnitude"].max()
                fig_an = go.Figure()
                fig_an.add_bar(x=par_an["annee"], y=par_an["nb"], name="Nombre de séismes",
                               marker_color=["#6f42c1" if a >= ANNEE_FIABLE else "#cfc6e0"
                                             for a in par_an["annee"]])
                fig_an.add_scatter(x=max_md.index, y=max_md.values,
                                   name="Md max", yaxis="y2",
                                   line=dict(color="#ef5350", width=2), mode="lines+markers")
                fig_an.add_scatter(x=df.loc[ml, "annee"], y=df.loc[ml, "magnitude"],
                                   name="Séismes en ML", yaxis="y2", mode="markers",
                                   marker=dict(symbol="star", size=13, color="#1a1a2e"))
                fig_an.update_layout(
                    title=f"Séismes par an (base presque vide avant {ANNEE_FIABLE})",
                    paper_bgcolor="#ffffff", plot_bgcolor="#f9f9fb",
                    font_color="#444", title_font_color="#1a1a2e",
                    yaxis=dict(title="Nb séismes", color="#6f42c1"),
                    yaxis2=dict(title="Magnitude", overlaying="y", range=[0, 5],
                                tickmode="linear", dtick=1, showgrid=False,
                                side="right", color="#ef5350"),
                    legend=dict(orientation="h", y=-0.2),
                )
                st.plotly_chart(fig_an, width="stretch")

        # Statistiques textuelles
        st.markdown("#### Résumé")
        col_s1, col_s2, col_s3, col_s4 = st.columns(4)
        with col_s1:
            st.metric("Magnitude moyenne (Md)", f"{df.loc[~est_ml, 'magnitude'].mean():.2f}")
        with col_s2:
            st.metric("Prof. moyenne", f"{df['profondeur_km'].mean():.1f} km")
        with col_s3:
            st.metric("M ≥ 3", f"{len(df[df['magnitude'] >= 3])}")
        with col_s4:
            st.metric("Période couverte",
                      f"{(df['date'].max() - df['date'].min()).days} jours")

# ── Tab 4 : Fiabilité ─────────────────────────────────────────────────────────
with tab_fiab:
    afficher_fiabilite(catalogue, info)

# ── Tab 5 : Données brutes ────────────────────────────────────────────────────
with tab_data:
    st.markdown(f"### Données brutes : {len(df)} séismes")

    cols_show = [c for c in ["date", "date_reunion", "magnitude", "type_magnitude",
                              "profondeur_km", "latitude", "longitude",
                              "source"] if c in df.columns]

    df_show = df[cols_show].copy()
    for c in ("date", "date_reunion"):
        df_show[c] = df_show[c].dt.strftime("%Y-%m-%d %H:%M:%S")

    st.dataframe(
        df_show,
        width="stretch",
        height=500,
        column_config={
            "date"          : "Date (UTC)",
            "date_reunion"  : "Date (heure Réunion)",
            "type_magnitude": "Type",
            "source"        : "Source",
            "magnitude"     : st.column_config.NumberColumn("Mag.", format="%.2f"),
            "profondeur_km" : st.column_config.NumberColumn("Prof. (km)", format="%.1f"),
            "latitude"      : st.column_config.NumberColumn("Lat.", format="%.4f"),
            "longitude"     : st.column_config.NumberColumn("Lon.", format="%.4f"),
        }
    )

    csv_bytes = df_show.to_csv(index=False).encode("utf-8")
    st.download_button(
        "⬇️ Télécharger CSV",
        data=csv_bytes,
        file_name=f"seismes_reunion_{date.today()}.csv",
        mime="text/csv",
    )
