import json
from pathlib import Path

import folium
import requests
import streamlit as st
from streamlit_folium import st_folium

APP_DIR = Path(__file__).parent
AUDIO_DIR = APP_DIR / "audio"
CATALOG_PATH = APP_DIR / "catalog.json"

COUNTRIES_URL = (
    "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/"
    "master/geojson/ne_110m_admin_0_countries.geojson"
)
GREECE_NUTS3_URL = (
    "https://gisco-services.ec.europa.eu/distribution/v2/nuts/geojson/"
    "NUTS_RG_20M_2024_4326_LEVL_3.geojson"
)

st.set_page_config(
    page_title="Christmas Carols Around Europe",
    page_icon="🎄",
    layout="wide",
)

st.markdown("""
<style>
    .main { background: linear-gradient(180deg, #f8fbf8 0%, #fffaf3 100%); }
    h1 { color: #14532d; }
    .stButton button { border-radius: 12px; }
    [data-testid="stAudio"] { width: 100%; }
</style>
""", unsafe_allow_html=True)

st.title("🎄 Christmas Carols Around Europe")
st.caption("Ανακάλυψε τα χριστουγεννιάτικα κάλαντα της Ευρώπης, χώρα προς χώρα και περιοχή προς περιοχή.")

def load_catalog():
    if CATALOG_PATH.exists():
        try:
            return json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            st.error("Το catalog.json δεν είναι έγκυρο JSON.")
    return {"countries": {}, "greece_regions": {}}

@st.cache_data(show_spinner=False)
def fetch_geojson(url):
    response = requests.get(url, timeout=30)
    response.raise_for_status()
    return response.json()

def first_property(properties, candidates):
    for key in candidates:
        value = properties.get(key)
        if value:
            return str(value)
    return "Άγνωστη περιοχή"

def add_audio_player(audio_path, title):
    st.subheader(f"🎧 {title}")
    if audio_path and Path(audio_path).is_file():
        st.audio(str(audio_path))
    else:
        st.warning(
            "Δεν έχει προστεθεί ακόμη ηχογράφηση για αυτή την επιλογή. "
            "Πρόσθεσε ένα αρχείο MP3 ή WAV στον φάκελο audio και δήλωσέ το "
            "στο catalog.json."
        )

catalog = load_catalog()
countries_catalog = catalog.get("countries", {})
regions_catalog = catalog.get("greece_regions", {})

if "selected_country" not in st.session_state:
    st.session_state.selected_country = "Greece"
if "selected_region" not in st.session_state:
    st.session_state.selected_region = None

tab_map, tab_about = st.tabs(["🗺️ Εξερεύνηση χάρτη", "ℹ️ Πληροφορίες"])

with tab_map:
    st.markdown("### 1. Διάλεξε χώρα στον χάρτη της Ευρώπης")
    try:
        countries_geo = fetch_geojson(COUNTRIES_URL)
        europe_map = folium.Map(
            location=[52, 15], zoom_start=4, tiles="CartoDB positron",
            control_scale=True
        )
        def country_style(feature):
            props = feature.get("properties", {})
            name = first_property(props, ["ADMIN", "NAME", "NAME_EN"])
            selected = name.lower() in ("greece", "ελλάδα")
            return {
                "fillColor": "#e6a15a" if selected else "#75b9a5",
                "color": "#ffffff",
                "weight": 1,
                "fillOpacity": 0.72,
            }

        folium.GeoJson(
            countries_geo,
            name="Χώρες",
            style_function=country_style,
            highlight_function=lambda _: {
                "weight": 3, "color": "#14532d", "fillOpacity": 0.9
            },
            tooltip=folium.GeoJsonTooltip(
                fields=["ADMIN"] if countries_geo["features"] and
                "ADMIN" in countries_geo["features"][0]["properties"]
                else ["NAME"],
                aliases=["Χώρα:"],
                sticky=True,
            ),
            popup=folium.GeoJsonPopup(
                fields=["ADMIN"] if countries_geo["features"] and
                "ADMIN" in countries_geo["features"][0]["properties"]
                else ["NAME"],
                aliases=["Επιλογή χώρας:"],
            ),
        ).add_to(europe_map)

        map_result = st_folium(
            europe_map, use_container_width=True, height=520,
            returned_objects=["last_active_drawing"]
        )
        if map_result and map_result.get("last_active_drawing"):
            props = map_result["last_active_drawing"].get("properties", {})
            clicked_country = first_property(props, ["ADMIN", "NAME", "NAME_EN"])
            if clicked_country:
                st.session_state.selected_country = clicked_country
                st.session_state.selected_region = None
    except Exception as exc:
        st.error("Δεν ήταν δυνατή η φόρτωση του χάρτη χωρών. "
                 "Μπορείς να συνεχίσεις με την επιλογή από τη λίστα.")
        st.caption(f"Τεχνική λεπτομέρεια: {exc}")

    # Η λίστα λειτουργεί και ως εναλλακτικός τρόπος επιλογής.
    known_countries = sorted(set(
        ["Greece"] + list(countries_catalog.keys())
    ))
    chosen = st.selectbox(
        "Ή επίλεξε χώρα από τη λίστα:",
        known_countries,
        index=known_countries.index(st.session_state.selected_country)
        if st.session_state.selected_country in known_countries else 0,
        format_func=lambda x: "Ελλάδα" if x == "Greece" else x,
    )
    st.session_state.selected_country = chosen

    st.divider()
    if chosen.lower() in ("greece", "ελλάδα"):
        st.markdown("### 2. Ελλάδα — επίλεξε περιφερειακή ενότητα")
        st.info(
            "Ο χάρτης χρησιμοποιεί τις περιφερειακές ενότητες (επίπεδο NUTS 3), "
            "ώστε η επιλογή να είναι πιο αναλυτική από τις 13 περιφέρειες."
        )
        try:
            nuts_geo = fetch_geojson(GREECE_NUTS3_URL)
            features = [
                f for f in nuts_geo.get("features", [])
                if f.get("properties", {}).get("CNTR_CODE") == "EL"
                and str(f.get("properties", {}).get("LEVL_CODE")) == "3"
            ]
            if not features:
                # Ορισμένες εκδόσεις αρχείων ενδέχεται να μην έχουν LEVL_CODE.
                features = [
                    f for f in nuts_geo.get("features", [])
                    if str(f.get("properties", {}).get("NUTS_ID", "")).startswith("EL")
                    and len(str(f.get("properties", {}).get("NUTS_ID", ""))) == 5
                ]
            greece_geo = {"type": "FeatureCollection", "features": features}

            gr_map = folium.Map(
                location=[38.5, 23.5], zoom_start=6,
                tiles="CartoDB positron", control_scale=True
            )
            folium.GeoJson(
                greece_geo,
                name="Περιφερειακές ενότητες Ελλάδας",
                style_function=lambda _: {
                    "fillColor": "#e6a15a", "color": "#ffffff",
                    "weight": 1, "fillOpacity": 0.65
                },
                highlight_function=lambda _: {
                    "weight": 3, "color": "#14532d", "fillOpacity": 0.9
                },
                tooltip=folium.GeoJsonTooltip(
                    fields=["NAME_LATN"],
                    aliases=["Περιοχή:"],
                    sticky=True,
                ),
                popup=folium.GeoJsonPopup(
                    fields=["NAME_LATN", "NUTS_ID"],
                    aliases=["Περιοχή:", "Κωδικός:"],
                ),
            ).add_to(gr_map)

            region_result = st_folium(
                gr_map, use_container_width=True, height=500,
                returned_objects=["last_active_drawing"]
            )
            if region_result and region_result.get("last_active_drawing"):
                p = region_result["last_active_drawing"].get("properties", {})
                st.session_state.selected_region = first_property(
                    p, ["NAME_LATN", "NAME_EN", "NUTS_ID"]
                )

            region_names = sorted({
                first_property(f.get("properties", {}), ["NAME_LATN", "NAME_EN", "NUTS_ID"])
                for f in features
            })
            if region_names:
                current = st.session_state.selected_region
                default_index = region_names.index(current) if current in region_names else 0
                selected_region = st.selectbox(
                    "Ή επίλεξε περιοχή από τη λίστα:",
                    region_names,
                    index=default_index,
                )
                st.session_state.selected_region = selected_region

            if st.session_state.selected_region:
                region_key = st.session_state.selected_region
                record = regions_catalog.get(region_key, {})
                audio_file = record.get("audio")
                audio_path = AUDIO_DIR / audio_file if audio_file else None
                st.markdown(f"#### 🇬🇷 Κάλαντα: {region_key}")
                if record.get("lyrics"):
                    st.markdown("**Στίχοι**")
                    st.write(record["lyrics"])
                add_audio_player(audio_path, f"Κάλαντα από {region_key}")
        except Exception as exc:
            st.error("Δεν ήταν δυνατή η φόρτωση των ελληνικών περιοχών.")
            st.caption(f"Τεχνική λεπτομέρεια: {exc}")
            st.write("Μπορείς να προσθέσεις τις περιοχές και τις ηχογραφήσεις στο catalog.json.")

    else:
        st.markdown(f"### 🎶 Κάλαντα — {chosen}")
        record = countries_catalog.get(chosen, {})
        audio_file = record.get("audio")
        audio_path = AUDIO_DIR / audio_file if audio_file else None
        if record.get("language"):
            st.caption(f"Γλώσσα: {record['language']}")
        if record.get("lyrics"):
            st.markdown("**Στίχοι**")
            st.write(record["lyrics"])
        add_audio_player(audio_path, f"Κάλαντα από {chosen}")

with tab_about:
    st.markdown("""
    ### Πώς προσθέτεις πραγματικές ηχογραφήσεις
    1. Βρες ή ηχογράφησε ένα αρχείο MP3/WAV για την περιοχή ή τη χώρα.
    2. Έλεγξε ότι έχεις δικαίωμα χρήσης και δημοσίευσης του αρχείου.
    3. Βάλε το αρχείο μέσα στον φάκελο `audio/`.
    4. Δήλωσε τη διαδρομή του στο `catalog.json` (π.χ. `greece/thessaloniki.mp3`).
    5. Προαιρετικά συμπλήρωσε γλώσσα, πηγή, άδεια και στίχους.

    ### Σημαντικό
    Ο χάρτης Ελλάδας βασίζεται σε γεωγραφικά δεδομένα NUTS 2024 επιπέδου 3.
    Οι περιφερειακές ενότητες δεν ταυτίζονται πάντα με παραδοσιακές μουσικές
    περιοχές. Για αυθεντική τοπική ταξινόμηση, μπορούμε να προσθέσουμε ξεχωριστό
    κατάλογο παραδόσεων (π.χ. Μακεδονία, Θράκη, Ήπειρος, Κρήτη, Πόντος).
    """)
    st.markdown("**Πηγές γεωγραφικών δεδομένων:** Natural Earth και Eurostat/GISCO.")
