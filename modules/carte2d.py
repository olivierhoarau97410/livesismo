"""
carte2d.py — Carte Folium 230 km × 230 km centrée sur La Réunion
Séismes colorés par magnitude, taille proportionnelle.
"""

import folium
import pandas as pd
import numpy as np
from folium.plugins import FastMarkerCluster, MiniMap

# ── Paramètres géographiques ──────────────────────────────────────────────────
CENTER      = (-21.11, 55.54)   # centre de La Réunion
# 230 km → ≈ 1.04° lat, 1.12° lon (à lat 21°)
BOX_DLAT    = 1.036
BOX_DLON    = 1.112
BOX_BOUNDS  = [
    [CENTER[0] - BOX_DLAT, CENTER[1] - BOX_DLON],   # SW
    [CENTER[0] + BOX_DLAT, CENTER[1] + BOX_DLON],   # NE
]

# ── Couleur selon magnitude ───────────────────────────────────────────────────
def _mag_color(mag: float) -> str:
    if pd.isna(mag) or mag < 1:   return "#a0a0a0"
    if mag < 2:                    return "#4fc3f7"
    if mag < 3:                    return "#81c784"
    if mag < 4:                    return "#ffb74d"
    if mag < 5:                    return "#ef5350"
    return "#b71c1c"

def _mag_radius(mag: float) -> float:
    if pd.isna(mag): return 3
    return max(3, min(22, 2 + 3 ** (mag - 0.5)))

# ── Construction de la carte ──────────────────────────────────────────────────

def make_carte(df: pd.DataFrame,
               cluster: bool = True,
               show_box: bool = True,
               basemap: str = "OpenStreetMap",
               reperes: pd.DataFrame = None) -> folium.Map:
    """
    Retourne une carte Folium prête à injecter dans Streamlit.
    df doit contenir : latitude, longitude, magnitude, profondeur_km, date
    """
    # Fond natif folium (les fonds CARTO exigent désormais une clé API)
    TILES_NATIFS = {"OpenStreetMap"}

    # Fonds personnalisés avec attribution
    TILES_CUSTOM = {
        "Esri World Imagery": {
            "tiles": "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
            "attr": "Esri, Maxar, Earthstar Geographics",
            "name": "Esri World Imagery",
        },
        "Esri Topo": {
            "tiles": "https://server.arcgisonline.com/ArcGIS/rest/services/World_Topo_Map/MapServer/tile/{z}/{y}/{x}",
            "attr": "Esri, HERE, Garmin, FAO, NOAA, USGS",
            "name": "Esri Topo",
        },
    }

    if basemap in TILES_NATIFS:
        m = folium.Map(location=CENTER, zoom_start=10, tiles=basemap, max_bounds=True)
    elif basemap in TILES_CUSTOM:
        cfg = TILES_CUSTOM[basemap]
        m = folium.Map(location=CENTER, zoom_start=10, tiles=None, max_bounds=True)
        folium.TileLayer(tiles=cfg["tiles"], attr=cfg["attr"], name=cfg["name"]).add_to(m)
    else:
        m = folium.Map(location=CENTER, zoom_start=9, tiles="OpenStreetMap", max_bounds=True)

    # Rectangle 230 km
    if show_box:
        folium.Rectangle(
            bounds=BOX_BOUNDS,
            color="#ffffff",
            weight=1.5,
            dash_array="6 4",
            fill=False,
            tooltip="Zone 230 km × 230 km",
        ).add_to(m)

    # Marqueur sommet Piton de la Fournaise
    folium.Marker(
        location=(-21.244, 55.712),
        tooltip="🌋 Piton de la Fournaise (2 632 m)",
        icon=folium.Icon(color="red", icon="fire", prefix="fa"),
    ).add_to(m)

    # Marqueur Piton des Neiges
    folium.Marker(
        location=(-21.091, 55.483),
        tooltip="⛰ Piton des Neiges (3 070 m)",
        icon=folium.Icon(color="darkblue", icon="mountain", prefix="fa"),
    ).add_to(m)

    # Séismes marquants absents du catalogue en ligne
    if reperes is not None:
        for _, r in reperes.iterrows():
            approx = " (position approximative)" if r["position"] == "approximative" else ""
            folium.Marker(
                location=(r["latitude"], r["longitude"]),
                icon=folium.DivIcon(icon_size=(26, 26), icon_anchor=(13, 13), html=(
                    "<div style='font-size:24px;line-height:26px;text-align:center;color:#fdd835;"
                    "-webkit-text-stroke:1.2px #1a1a2e'>★</div>")),
                tooltip=f"★ {r['titre']} : {r['magnitude_txt']} ({r['date_reunion']:%Y})",
                popup=folium.Popup(
                    f"<div style='font-size:12px;min-width:200px'><b>★ {r['titre']}</b><br>"
                    f"{r['date_reunion']:%d/%m/%Y à %H:%M} (heure Réunion)<br>"
                    f"<b>Magnitude :</b> {r['magnitude_txt']}<br>"
                    f"<b>Profondeur :</b> {r['profondeur']}{approx}<br>{r['commentaire']}<br>"
                    f"<i>Absent du catalogue en ligne.</i> "
                    f"<a href='{r['source_url']}' target='_blank'>{r['source_nom']}</a></div>",
                    max_width=280),
            ).add_to(m)

    if df.empty:
        MiniMap(toggle_display=True).add_to(m)
        return m

    # Couche séismes : données compactes, dessinées par le navigateur
    # (une carte de 3 000 séismes pèse ainsi quelques centaines de Ko au lieu de 4 Mo)
    points = [
        [round(r.latitude, 4), round(r.longitude, 4),
         round(_mag_radius(r.magnitude), 1), _mag_color(r.magnitude),
         f"{r.type_magnitude} {r.magnitude:.1f}" if pd.notna(r.magnitude) else "M ?",
         f"{r.profondeur_km:.1f} km" if pd.notna(r.profondeur_km) else "?",
         f"{r.date_reunion:%d/%m/%Y %H:%M}"]
        for r in df.itertuples(index=False)
        if pd.notna(r.latitude) and pd.notna(r.longitude)
    ]
    dessin = """
    function (r) {
        var c = L.circleMarker(new L.LatLng(r[0], r[1]), {
            radius: r[2], color: r[3], fillColor: r[3],
            fill: true, fillOpacity: 0.75, weight: 0.8});
        c.bindTooltip(r[4] + ', ' + r[5]);
        c.bindPopup('<b>' + r[4] + '</b><br>' + r[6] + ' (heure Réunion)<br>Profondeur : '
                    + r[5] + '<br>' + r[0].toFixed(3) + ' / ' + r[1].toFixed(3));
        return c;
    }"""
    layer = FastMarkerCluster(points, callback=dessin, name="Séismes",
                              disableClusteringAtZoom=10 if cluster else 1)
    layer.add_to(m)

    # Légende magnitude (coin bas-gauche, au-dessus du zoom)
    legend_html = """
    <div style='
        position:fixed; bottom:30px; left:12px; z-index:1000;
        background:rgba(255,255,255,0.93); border-radius:8px;
        padding:10px 14px; font-family:monospace; font-size:12px; color:#333;
        border:1px solid #ccc; box-shadow:0 2px 8px rgba(0,0,0,0.12);'>
      <b style='color:#1a1a2e'>Magnitude</b><br>
      <span style='color:#a0a0a0'>●</span> &lt; 1 &nbsp;
      <span style='color:#4fc3f7'>●</span> 1–2 &nbsp;
      <span style='color:#81c784'>●</span> 2–3<br>
      <span style='color:#ffb74d'>●</span> 3–4 &nbsp;
      <span style='color:#ef5350'>●</span> 4–5 &nbsp;
      <span style='color:#b71c1c'>●</span> ≥ 5
    </div>"""
    m.get_root().html.add_child(folium.Element(legend_html))

    folium.LayerControl().add_to(m)
    MiniMap(toggle_display=True).add_to(m)

    return m
