# LIVESISMO — Sismicité de l'île de La Réunion

## Lancement rapide (local)

```bash
cd /Desktop/mes-applis/LIVESISMO
pip install -r requirements.txt
streamlit run app.py
```

## Étape obligatoire avant la vue 3D réaliste : générer le DEM

Le fichier `data/terrain_250m.npz` n'est pas dans le repo (trop lourd).
Il se génère **une seule fois** en local à partir des tuiles IGN :

```bash
python tools/build_dem.py
# Durée : 3 à 8 min — génère data/terrain_250m.npz (~6 Mo)
```

Sans ce fichier, la vue 3D fonctionne quand même avec un terrain synthétique
(deux gaussiennes pour le Piton des Neiges et le Piton de la Fournaise).

## Déploiement Streamlit Cloud

1. `git init` puis push sur GitHub (inclure `data/terrain_250m.npz` si < 100 Mo)
2. Connecter le repo sur share.streamlit.io
3. Le catalogue de l'IPGP est relu en entier au plus une fois par heure (`@st.cache_data(ttl=3600)`), pour tous les visiteurs à la fois

## Structure

```
LIVESISMO/
├── app.py                      ← point d'entrée Streamlit
├── requirements.txt
├── modules/
│   ├── fetch.py                ← lecture du catalogue IPGP, copie locale en secours
│   ├── fiabilite.py            ← onglet « Fiabilité & records »
│   ├── carte2d.py              ← carte Folium 230 km × 230 km
│   └── vue3d.py                ← vue 3D Three.js, séismes en profondeur
├── data/
│   ├── seismes_historique.csv  ← copie locale du catalogue IPGP (secours)
│   ├── seismes_reperes.csv     ← séismes marquants et leurs sources, à compléter à la main
│   └── terrain_250m.npz        ← DEM Réunion 250 m (généré par build_dem.py)
└── tools/
    └── build_dem.py            ← mosaïque des 2 641 tuiles ASC IGN → .npz
```

## Données

- **Séismes** : catalogue public de l'IPGP (service FDSN `ws.ipgp.fr`), boîte de 230 km autour de l'île
- **Couverture** : environ 3 080 séismes au 16/12/2026, dont 73 avant 2020. Aucun classement n'est valable avant 2020
- **Magnitudes** : presque toutes en Md (durée). Quelques-unes en ML (amplitude). Ne pas les comparer entre elles
- **Secours** : si l'IPGP ne répond pas, l'appli affiche la copie locale et le signale en haut de page
- **Terrain** : RGEALTI IGN 1 m (tuiles ASC dans `../Carto RUN/RGEALTI_1M/`)
