import os
import streamlit as st
import pandas as pd
import duckdb
import plotly.express as px
import requests

st.set_page_config(layout="wide", page_title="Italian Schools Explorer", page_icon="🇮🇹", initial_sidebar_state="expanded")

# -----------------------------------------------------------------------------
# Premium Styling
# -----------------------------------------------------------------------------
st.markdown("""
<style>
    /* Premium KPI Cards */
    div[data-testid="metric-container"] {
        background: rgba(255, 255, 255, 0.05);
        border-radius: 12px;
        padding: 20px;
        border: 1px solid rgba(255, 255, 255, 0.1);
        text-align: center;
        box-shadow: 0 4px 6px rgba(0,0,0,0.3);
    }
    div[data-testid="metric-container"] label {
        color: #b0bec5 !important;
        font-size: 1.1rem !important;
        font-weight: 600;
    }
    div[data-testid="metric-container"] div[data-testid="stMetricValue"] {
        color: #00e676 !important;
        font-size: 2.5rem !important;
        font-weight: 800;
    }
    /* Headers */
    h1 {
        text-align: center;
        background: -webkit-linear-gradient(45deg, #00e676, #1de9b6);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        font-weight: 900;
        margin-bottom: 0px !important;
    }
    .subtitle {
        text-align: center;
        color: #90a4ae;
        font-size: 1.2rem;
        margin-bottom: 40px;
    }
    /* Hide index on dataframe */
    .row_heading.level0 {display:none}
    .blank {display:none}
</style>
""", unsafe_allow_html=True)

# -----------------------------------------------------------------------------
# Paths
# -----------------------------------------------------------------------------
DATA_DIR = "backend/data/processed"
COMUNI_CACHE = "backend/data/comuni_coords.csv"

# -----------------------------------------------------------------------------
# Data Loading
# -----------------------------------------------------------------------------

@st.cache_data(show_spinner=False)
def fetch_comuni_coordinates():
    if os.path.exists(COMUNI_CACHE):
        return pd.read_csv(COMUNI_CACHE)
    url = "https://raw.githubusercontent.com/matteocontrini/comuni-json/master/comuni.json"
    try:
        data = requests.get(url).json()
        rows = [{"COMUNE": str(c["nome"]).upper().strip(), "PROVINCIA": str(c.get("sigla", "")).upper().strip(), "LAT": float(c["coordinate"].get("lat", 0)), "LON": float(c["coordinate"].get("lng", 0))} for c in data if "coordinate" in c and c["coordinate"]]
        df = pd.DataFrame(rows)
        df.to_csv(COMUNI_CACHE, index=False)
        return df
    except Exception:
        return pd.DataFrame()

@st.cache_resource
def get_db():
    return duckdb.connect(database=':memory:')

@st.cache_data(show_spinner="Analisi dei dati in corso... (duckdb engine)")
def load_and_prepare_data():
    con = get_db()
    
    # 1. Base Layer: The exact 56,232 schools from the Unica SIC API
    # 2. Stats Layer: Infrastructure data joined via CODICESCUOLA
    query = f"""
    WITH schools AS (
        SELECT 
            CODICESCUOLA, 
            DENOMINAZIONESCUOLA, 
            INDIRIZZOSCUOLA,
            CAPSCUOLA,
            DESCRIZIONECOMUNE, 
            PROVINCIA_NOME as PROVINCIA, 
            TIPO_ISTRUZIONE as GRADO,
            LATITUDINE as LAT,
            LONGITUDINE as LON,
            SCUOLA_STATALE,
            SCUOLA_PARITARIA
        FROM read_parquet('{DATA_DIR}/SIC_ANAGRAFE_COMPLETA.parquet')
    ),
    infra AS (
        SELECT 
            CODICESCUOLA,
            MAX(MENSA) as HA_MENSA,
            MAX(PALESTRA) as HA_PALESTRA,
            MAX(AULEINFORMATICHE) as HA_INFORMATICA
        FROM read_parquet('{DATA_DIR}/EDIAMBFUNZSTA*.parquet', union_by_name=true)
        GROUP BY CODICESCUOLA
    )
    SELECT 
        s.*,
        COALESCE(i.HA_MENSA, 'NO') as MENSA,
        COALESCE(i.HA_PALESTRA, 'NO') as PALESTRA,
        COALESCE(i.HA_INFORMATICA, '0') as INFORMATICA
    FROM schools s
    LEFT JOIN infra i ON s.CODICESCUOLA = i.CODICESCUOLA
    """
    
    try:
        df = con.execute(query).df()
    except Exception as e:
        st.error(f"Errore caricamento dati: {e}")
        return pd.DataFrame()
    
    # Mappa delle Regioni
    region_map = {
        "AVELLINO": "Campania", "BENEVENTO": "Campania", "CASERTA": "Campania", "NAPOLI": "Campania", "SALERNO": "Campania",
        "BOLOGNA": "Emilia-Romagna", "FERRARA": "Emilia-Romagna", "FORLI'-CESENA": "Emilia-Romagna", "MODENA": "Emilia-Romagna", "PARMA": "Emilia-Romagna", "PIACENZA": "Emilia-Romagna", "RAVENNA": "Emilia-Romagna", "REGGIO NELL'EMILIA": "Emilia-Romagna", "RIMINI": "Emilia-Romagna",
        "FROSINONE": "Lazio", "LATINA": "Lazio", "RIETI": "Lazio", "ROMA": "Lazio", "VITERBO": "Lazio",
        "GENOVA": "Liguria", "IMPERIA": "Liguria", "LA SPEZIA": "Liguria", "SAVONA": "Liguria",
        "BERGAMO": "Lombardia", "BRESCIA": "Lombardia", "COMO": "Lombardia", "CREMONA": "Lombardia", "LECCO": "Lombardia", "LODI": "Lombardia", "MANTOVA": "Lombardia", "MILANO": "Lombardia", "MONZA E DELLA BRIANZA": "Lombardia", "PAVIA": "Lombardia", "SONDRIO": "Lombardia", "VARESE": "Lombardia",
        "ANCONA": "Marche", "ASCOLI PICENO": "Marche", "FERMO": "Marche", "MACERATA": "Marche", "PESARO E URBINO": "Marche",
        "ALESSANDRIA": "Piemonte", "ASTI": "Piemonte", "BIELLA": "Piemonte", "CUNEO": "Piemonte", "NOVARA": "Piemonte", "TORINO": "Piemonte", "VERBANO-CUSIO-OSSOLA": "Piemonte", "VERCELLI": "Piemonte",
        "BARI": "Puglia", "BARLETTA-ANDRIA-TRANI": "Puglia", "BRINDISI": "Puglia", "FOGGIA": "Puglia", "LECCE": "Puglia", "TARANTO": "Puglia",
        "AGRIGENTO": "Sicilia", "CALTANISSETTA": "Sicilia", "CATANIA": "Sicilia", "ENNA": "Sicilia", "MESSINA": "Sicilia", "PALERMO": "Sicilia", "RAGUSA": "Sicilia", "SIRACUSA": "Sicilia", "TRAPANI": "Sicilia",
        "AREZZO": "Toscana", "FIRENZE": "Toscana", "GROSSETO": "Toscana", "LIVORNO": "Toscana", "LUCCA": "Toscana", "MASSA-CARRARA": "Toscana", "PISA": "Toscana", "PISTOIA": "Toscana", "PRATO": "Toscana", "SIENA": "Toscana",
        "BELLUNO": "Veneto", "PADOVA": "Veneto", "ROVIGO": "Veneto", "TREVISO": "Veneto", "VENEZIA": "Veneto", "VERONA": "Veneto", "VICENZA": "Veneto",
        "CHIETI": "Abruzzo", "L'AQUILA": "Abruzzo", "PESCARA": "Abruzzo", "TERAMO": "Abruzzo",
        "MATERA": "Basilicata", "POTENZA": "Basilicata",
        "CATANZARO": "Calabria", "COSENZA": "Calabria", "CROTONE": "Calabria", "REGGIO DI CALABRIA": "Calabria", "VIBO VALENTIA": "Calabria",
        "GORIZIA": "Friuli Venezia Giulia", "PORDENONE": "Friuli Venezia Giulia", "TRIESTE": "Friuli Venezia Giulia", "UDINE": "Friuli Venezia Giulia",
        "CAMPOBASSO": "Molise", "ISERNIA": "Molise",
        "CAGLIARI": "Sardegna", "NUORO": "Sardegna", "ORISTANO": "Sardegna", "SASSARI": "Sardegna", "SUD SARDEGNA": "Sardegna",
        "BOLZANO/BOZEN": "Trentino-Alto Adige", "TRENTO": "Trentino-Alto Adige",
        "PERUGIA": "Umbria", "TERNI": "Umbria",
        "AOSTA": "Valle d'Aosta"
    }
    df["REGIONE"] = df["PROVINCIA"].map(region_map).fillna("Sconosciuta")
    
    # Format booleans
    df["HA_PALESTRA"] = df["PALESTRA"].apply(lambda x: True if str(x) in ['SI', '1'] else False)
    df["HA_MENSA"] = df["MENSA"].apply(lambda x: True if str(x) in ['SI', '1'] else False)
    df["HA_INFORMATICA"] = df["INFORMATICA"].apply(lambda x: True if str(x) not in ['0', 'NO', 'None', 'nan'] else False)

    # Note: We do NOT drop NA here because we want the KPI to show exactly 56,232.
    # We will drop them safely during map rendering only!
    return df

# -----------------------------------------------------------------------------
# Main Dashboard
# -----------------------------------------------------------------------------

def main():
    st.markdown("<h1>Scuole Italiane: Il Panorama Interattivo</h1>", unsafe_allow_html=True)
    st.markdown("<div class='subtitle'>L'intero patrimonio scolastico nazionale a portata di click, senza limiti o gergo tecnico.</div>", unsafe_allow_html=True)

    df = load_and_prepare_data()
    
    if df.empty:
        st.warning("Impossibile caricare i dati. Verifica che i file parquet siano presenti in backend/data/processed.")
        return

    # --- GUIDED SIDEBAR FILTERS ---
    st.sidebar.title("🎯 Filtra i Dati")
    st.sidebar.markdown("Usa questi filtri per restringere la visualizzazione a ciò che ti interessa.")
    
    st.sidebar.subheader("📍 Geografia")
    selected_regioni = st.sidebar.multiselect("Seleziona Regioni", options=sorted(df["REGIONE"].unique()))
    
    # Filter provinces based on selected regions
    if selected_regioni:
        available_provs = df[df["REGIONE"].isin(selected_regioni)]["PROVINCIA"].unique()
    else:
        available_provs = df["PROVINCIA"].unique()
        
    selected_provs = st.sidebar.multiselect("Seleziona Province", options=sorted(available_provs))
    
    st.sidebar.subheader("📚 Grado Scolastico")
    selected_gradi = st.sidebar.multiselect("Seleziona Grado", options=sorted(df["GRADO"].unique()))
    
    st.sidebar.subheader("🏗️ Servizi e Strutture")
    req_palestra = st.sidebar.checkbox("🏋️ Deve avere la Palestra", value=False)
    req_mensa = st.sidebar.checkbox("🍲 Deve avere la Mensa", value=False)
    req_informatica = st.sidebar.checkbox("💻 Deve avere aule d'Informatica", value=False)

    # --- APPLY FILTERS ---
    df_filtered = df.copy()
    if selected_regioni: df_filtered = df_filtered[df_filtered["REGIONE"].isin(selected_regioni)]
    if selected_provs: df_filtered = df_filtered[df_filtered["PROVINCIA"].isin(selected_provs)]
    if selected_gradi: df_filtered = df_filtered[df_filtered["GRADO"].isin(selected_gradi)]
    if req_palestra: df_filtered = df_filtered[df_filtered["HA_PALESTRA"] == True]
    if req_mensa: df_filtered = df_filtered[df_filtered["HA_MENSA"] == True]
    if req_informatica: df_filtered = df_filtered[df_filtered["HA_INFORMATICA"] == True]

    # --- THE PANORAMIC (KPIs) ---
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("Totale Scuole Trovate", f"{len(df_filtered):,}")
    with col2:
        st.metric("Comuni Serviti", f"{df_filtered['DESCRIZIONECOMUNE'].nunique():,}")
    with col3:
        pct_palestra = (df_filtered['HA_PALESTRA'].sum() / len(df_filtered) * 100) if len(df_filtered)>0 else 0
        st.metric("Dotate di Palestra", f"{pct_palestra:.1f}%")

    st.markdown("---")
    
    # --- THE DEEP DIVE (Map) ---
    st.subheader("🗺️ Mappa Geografica")
    st.markdown("Esplora la densità e la posizione esatta delle scuole. Clicca sui link nella tabella in basso per esplorare i percorsi specifici sul portale Unica.")
    
    # Costruisci il link ufficiale per Scuola in Chiaro (Unica)
    df_filtered["LINK_UNICA"] = "https://unica.istruzione.gov.it/sic"
    # Nota: su Unica SIC si cerca spesso tramite il Codice Meccanografico
    
    if not df_filtered.empty:
        # Prevent WebGL crashes by capping points plotted at once
        plot_df = df_filtered.dropna(subset=['LAT', 'LON'])
        
        # If looking at the whole country, sample down to 5000 to keep it lightning fast.
        # If filtered to a region/province, show all of them.
        if len(plot_df) > 5000:
            plot_df = plot_df.sample(5000, random_state=42)
            st.info(f"💡 Mostrando un campione di 5.000 scuole sulla mappa per mantenere la fluidità (su {len(df_filtered.dropna(subset=['LAT', 'LON']))} totali). Filtra per Regione o Provincia per vederle tutte!")
        
        if not plot_df.empty:
            # Determine zoom center based on filtering
            center_lat = plot_df["LAT"].median()
            center_lon = plot_df["LON"].median()
            zoom_level = 5 if not selected_provs else 8
    
            fig = px.scatter_mapbox(
                plot_df, 
                lat="LAT", lon="LON", 
                color="GRADO",
                hover_name="DENOMINAZIONESCUOLA", 
                hover_data={"INDIRIZZOSCUOLA": True, "CAPSCUOLA": True, "DESCRIZIONECOMUNE": True, "CODICESCUOLA": True, "LAT": False, "LON": False, "GRADO": False},
                color_discrete_sequence=px.colors.qualitative.Pastel,
                zoom=zoom_level, 
                center={"lat": center_lat, "lon": center_lon},
                height=600,
                mapbox_style="carto-darkmatter",
                opacity=0.8
            )
            fig.update_layout(margin={"r":0,"t":0,"l":0,"b":0}, legend=dict(yanchor="top", y=0.99, xanchor="left", x=0.01, bgcolor="rgba(0,0,0,0.5)", font=dict(color="white")))
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.warning("Nessuna scuola selezionata possiede coordinate GPS.")
    else:
        st.error("I filtri selezionati non hanno prodotto alcun risultato. Rimuovi qualche filtro per vedere le scuole.")

    # --- EXTRA CHARTS & DATA ---
    st.markdown("---")
    st.subheader("📊 Analisi per Grado")
    
    if not df_filtered.empty:
        dist_fig = px.histogram(
            df_filtered, y="GRADO", color="GRADO", 
            orientation="h", title="Distribuzione per Tipologia/Grado Scolastico",
            color_discrete_sequence=px.colors.qualitative.Pastel
        ).update_layout(
            xaxis_title="Numero di Scuole", yaxis_title="", template="plotly_dark", showlegend=False, height=400,
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)"
        )
        st.plotly_chart(dist_fig, use_container_width=True)
        
    with st.expander("🔎 Visualizza i dati e vai ai Percorsi (Unica SIC)", expanded=True):
        # Select clean columns for user
        display_df = df_filtered[["DENOMINAZIONESCUOLA", "INDIRIZZOSCUOLA", "CAPSCUOLA", "CODICECOMUNESCUOLA", "DESCRIZIONECOMUNE", "PROVINCIA", "LAT", "LON", "GRADO", "LINK_UNICA", "CODICESCUOLA"]].copy()
        display_df.columns = ["Nome Scuola", "Indirizzo", "CAP", "Cod. Nazionale", "Comune", "Prov", "Latitudine", "Longitudine", "Grado Scolastico", "Portale Unica (SIC)", "Codice Meccanografico"]
        
        st.dataframe(
            display_df, 
            use_container_width=True,
            column_config={
                "Portale Unica (SIC)": st.column_config.LinkColumn(
                    "Esplora su Unica",
                    help="Clicca per aprire il portale ufficiale Scuola in Chiaro.",
                    display_text="Apri Portale SIC 🔗"
                )
            }
        )

if __name__ == "__main__":
    main()
