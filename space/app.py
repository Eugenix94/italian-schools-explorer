"""
Sistema Educativo Italiano - Explorer Nazionale & Open Data Hub
===============================================================
81.584 scuole | 30 tipologie | 20 regioni | 108 province
Dall'Infanzia all'Universita | Edilizia SNAES | Cittadinanza | MUR
"""
import warnings; warnings.filterwarnings("ignore")
import sys
try:
    sys.set_int_max_str_digits(0)
except AttributeError:
    pass

import gradio as gr
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
import re
import os
from functools import lru_cache

# == Theme & Constants =========================================================
THEME = gr.themes.Soft(
    primary_hue="blue", secondary_hue="indigo", neutral_hue="slate",
    font=[gr.themes.GoogleFont("Inter"), "ui-sans-serif", "system-ui"],
)
REPO = "diatribe00/italian-schools-opendata"
HF = f"hf://datasets/{REPO}"

COLORS_6 = ["#3b82f6", "#10b981", "#f59e0b", "#ef4444", "#8b5cf6", "#ec4899"]
COLORS_20 = px.colors.qualitative.Vivid + px.colors.qualitative.Pastel

LIVELLO_COLORS = {
    "Infanzia": "#10b981",
    "Primaria": "#f59e0b",
    "Secondaria I Grado": "#8b5cf6",
    "Secondaria II Grado": "#ef4444",
    "Istituto Comprensivo": "#0ea5e9",
    "Istituto Principale / Direttiva": "#64748b",
    "Post-secondaria / Altro": "#ec4899",
}

# == Utility Functions =========================================================
def fmt(n):
    if pd.isna(n) or n == 0: return "0"
    return f"{int(n):,}".replace(",", ".")

def safe_num(s):
    return pd.to_numeric(s, errors="coerce").fillna(0)

def sfig(fig, h=420):
    fig.update_layout(
        height=h, template="plotly_white",
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter", size=12),
        margin=dict(t=50, b=40, l=40, r=20),
    )
    return fig

def kpi(cards):
    html = []
    for t, v, c1, c2, ic in cards:
        html.append(f"""<div class="kpi-card" style="flex:1;min-width:140px;background:linear-gradient(135deg,{c1},{c2});
            padding:16px;border-radius:14px;color:white;text-align:center;
            box-shadow:0 4px 15px rgba(0,0,0,0.2);">
            <div style="font-size:.85em;opacity:.95;font-weight:600;">{ic} {t}</div>
            <div style="font-size:1.85em;font-weight:800;line-height:1.15;margin-top:4px;">{v}</div></div>""")
    return f'<div style="display:flex;gap:12px;flex-wrap:wrap;justify-content:center;margin:12px 0;">{"".join(html)}</div>'

def safe_load(p):
    import glob
    for loc in [p, f"backend/{p}", f"../{p}", f"../../{p}", os.path.basename(p)]:
        if os.path.exists(loc):
            try: return pd.read_parquet(loc)
            except Exception: pass
    base = os.path.basename(p).replace(".parquet", "")
    matches = glob.glob(f"**/*{base}*.parquet", recursive=True)
    if matches:
        try: return pd.read_parquet(matches[0])
        except Exception: pass
    try:
        from huggingface_hub import hf_hub_download
        cached = hf_hub_download(repo_id=REPO, filename=p, repo_type="dataset")
        return pd.read_parquet(cached)
    except Exception as e:
        print(f"hf_hub_download fail {p}: {e}")
    try: return pd.read_parquet(f"{HF}/{p}")
    except Exception as e:
        print(f"Load fail {p}: {e}")
        return pd.DataFrame()

# == Label Normalization Maps ==================================================
_LIVELLO_MAP = {
    "Scuola dell'Infanzia": "Infanzia",
    "Scuola Primaria": "Primaria",
    "Scuola Secondaria di I Grado": "Secondaria I Grado",
    "Scuola Secondaria di II Grado": "Secondaria II Grado",
    "Educazione degli Adulti": "Post-secondaria / Altro",
}
_TIPO_MAP = {
    "ISTITUTO COMPRENSIVO": "Istituto Comprensivo",
    "SCUOLA INFANZIA": "Scuola dell'Infanzia", "SCUOLA INFANZIA NON STATALE": "Scuola dell'Infanzia",
    "SCUOLA PRIMARIA": "Scuola Primaria", "SCUOLA PRIMARIA NON STATALE": "Scuola Primaria",
    "SCUOLA PRIMO GRADO": "Scuola Sec. di I Grado", "SCUOLA SEC. PRIMO GRADO NON STATALE": "Scuola Sec. di I Grado",
    "SCUOLA SEC. SECONDO GRADO NON STATALE": "Scuola Sec. di II Grado (Altro)",
    "ISTITUTO SUPERIORE": "Istituto di Istruzione Superiore",
    "CENTRO TERRITORIALE": "CPIA (Centro Istruzione Adulti)",
    "ISTITUTO TECNICO COMMERCIALE": "Istituto Tecnico Economico",
    "IST TEC COMMERCIALE E PER GEOMETRI": "Istituto Tecnico Economico",
    "IST TECNICO ECONOMICO E TECNOLOGICO": "Istituto Tecnico Economico",
    "ISTITUTO TECNICO PER ATTIVITA' SOCIALI (GIA' ITF)": "Istituto Tecnico",
    "ISTITUTO TECNICO PER GEOMETRI": "Istituto Tecnico (Geometri)",
    "ISTITUTO TECNICO INDUSTRIALE": "Istituto Tecnico Tecnologico",
    "ISTITUTO MAGISTRALE": "Liceo delle Scienze Umane",
    "IST PROF PER I SERVIZI COMMERCIALI": "Ist. Professionale Servizi Commerciali",
    "IST PROF INDUSTRIA E ARTIGIANATO": "Ist. Professionale Industria e Artigianato",
    "IST PROF ALBERGHIERO": "Ist. Professionale Servizi Enogastronomici",
}
_PROV_CODE = {
    "AG":"AGRIGENTO","AL":"ALESSANDRIA","AN":"ANCONA","AO":"AOSTA","AP":"ASCOLI PICENO",
    "AQ":"L'AQUILA","AR":"AREZZO","AT":"ASTI","AV":"AVELLINO","BA":"BARI","BG":"BERGAMO",
    "BI":"BIELLA","BL":"BELLUNO","BN":"BENEVENTO","BO":"BOLOGNA","BR":"BRINDISI",
    "BS":"BRESCIA","BT":"BARLETTA-ANDRIA-TRANI","BZ":"BOLZANO","CA":"CAGLIARI",
    "CB":"CAMPOBASSO","CE":"CASERTA","CH":"CHIETI","CL":"CALTANISSETTA","CN":"CUNEO",
    "CO":"COMO","CR":"CREMONA","CS":"COSENZA","CT":"CATANIA","CZ":"CATANZARO",
    "EN":"ENNA","FC":"FORLI'-CESENA","FE":"FERRARA","FG":"FOGGIA","FI":"FIRENZE",
    "FM":"FERMO","FR":"FROSINONE","GE":"GENOVA","GO":"GORIZIA","GR":"GROSSETO",
    "IM":"IMPERIA","IS":"ISERNIA","KR":"CROTONE","LC":"LECCO","LE":"LECCE",
    "LI":"LIVORNO","LO":"LODI","LT":"LATINA","LU":"LUCCA","MB":"MONZA E DELLA BRIANZA",
    "MC":"MACERATA","ME":"MESSINA","MI":"MILANO","MN":"MANTOVA","MO":"MODENA",
    "MS":"MASSA-CARRARA","MT":"MATERA","NA":"NAPOLI","NO":"NOVARA","NU":"NUORO",
    "OR":"ORISTANO","PA":"PALERMO","PC":"PIACENZA","PD":"PADOVA","PE":"PESCARA",
    "PG":"PERUGIA","PI":"PISA","PN":"PORDENONE","PO":"PRATO","PR":"PARMA",
    "PT":"PISTOIA","PU":"PESARO E URBINO","PV":"PAVIA","PZ":"POTENZA","RA":"RAVENNA",
    "RC":"REGGIO CALABRIA","RE":"REGGIO EMILIA","RG":"RAGUSA","RI":"RIETI","RM":"ROMA",
    "RN":"RIMINI","RO":"ROVIGO","SA":"SALERNO","SI":"SIENA","SO":"SONDRIO",
    "SP":"LA SPEZIA","SR":"SIRACUSA","SS":"SASSARI","SU":"SUD SARDEGNA","SV":"SAVONA",
    "TA":"TARANTO","TE":"TERAMO","TN":"TRENTO","TO":"TORINO","TP":"TRAPANI",
    "TR":"TERNI","TS":"TRIESTE","TV":"TREVISO","UD":"UDINE","VA":"VARESE",
    "VB":"VERBANO-CUSIO-OSSOLA","VC":"VERCELLI","VE":"VENEZIA","VI":"VICENZA",
    "VR":"VERONA","VT":"VITERBO","VV":"VIBO VALENTIA","IT":"NAZIONALE",
}
_PROV_NAME = {
    "REGGIO DI CALABRIA":"REGGIO CALABRIA","REGGIO NELL'EMILIA":"REGGIO EMILIA",
    "BOLZANO/BOZEN":"BOLZANO","MEDIO CAMPIDANO":"SUD SARDEGNA","OGLIASTRA":"NUORO",
    "OLBIA-TEMPIO":"SASSARI","CARBONIA-IGLESIAS":"SUD SARDEGNA",
    "SULCIS IGLESIENTE":"SUD SARDEGNA","GALLURA NORD-EST SARDEGNA":"SASSARI",
}

# == Data Loaders ==============================================================
@lru_cache(maxsize=1)
def load_schools():
    df = safe_load("data/scuola_in_chiaro/SIC_ANAGRAFE_COMPLETA.parquet")
    if not df.empty:
        df["LATITUDINE"] = pd.to_numeric(df["LATITUDINE"], errors="coerce")
        df["LONGITUDINE"] = pd.to_numeric(df["LONGITUDINE"], errors="coerce")
        if "LIVELLO" in df.columns:
            df["LIVELLO"] = df["LIVELLO"].map(_LIVELLO_MAP).fillna(df["LIVELLO"])
        if "TIPO_ISTRUZIONE" in df.columns:
            df["TIPO_ISTRUZIONE"] = df["TIPO_ISTRUZIONE"].map(_TIPO_MAP).fillna(df["TIPO_ISTRUZIONE"])
        if "PROVINCIA_NOME" in df.columns:
            pu = df["PROVINCIA_NOME"].str.strip().str.upper()
            df["PROVINCIA_NOME"] = pu.map(_PROV_CODE).fillna(df["PROVINCIA_NOME"])
            df["PROVINCIA_NOME"] = df["PROVINCIA_NOME"].map(_PROV_NAME).fillna(df["PROVINCIA_NOME"])
        if "GESTIONE" not in df.columns:
            df["GESTIONE"] = np.where(df["SCUOLA_STATALE"].astype(str).isin(["1", "1.0", "true", "True"]), "Statale", "Paritaria / Privata / Comunale")
    return df

@lru_cache(maxsize=1)
def load_citizenship():
    frames = []
    for s in ["STA", "PAR"]:
        d = safe_load(f"data/studenti/ALUITASTRACIT{s}.parquet")
        if not d.empty: frames.append(d)
    if not frames: return pd.DataFrame()
    df = pd.concat(frames, ignore_index=True)
    for c in df.columns:
        if "ALUNNI" in c.upper() or "BAMBINI" in c.upper(): df[c] = safe_num(df[c])
    return df

@lru_cache(maxsize=1)
def load_infra():
    return safe_load("data/edifici/EDIAMBFUNZSTA.parquet")

# == Responsive High-Contrast CSS ==============================================
CSS = """
:root {
  --text-main: #1e293b;
  --text-sub: #475569;
  --card-bg: #ffffff;
  --border-col: #e2e8f0;
  --accent-col: #2563eb;
}
@media (prefers-color-scheme: dark) {
  :root {
    --text-main: #f8fafc;
    --text-sub: #cbd5e1;
    --card-bg: #1e293b;
    --border-col: #334155;
    --accent-col: #60a5fa;
  }
}
body.dark, .dark {
  --text-main: #f8fafc !important;
  --text-sub: #cbd5e1 !important;
  --card-bg: #1e293b !important;
  --border-col: #334155 !important;
  --accent-col: #60a5fa !important;
}
.gradio-container { max-width: 1400px !important; }
.main-heading { color: var(--text-main, #1e3a8a) !important; font-size: 2.2em !important; font-weight: 800 !important; margin: 0 !important; }
.sub-heading { color: var(--text-sub, #64748b) !important; font-size: 1.05em !important; margin: 4px 0 0 0 !important; }
.tab-nav { border-bottom: 2px solid var(--border-col) !important; }
.tab-nav button {
    font-size: 1.05em !important; font-weight: 600 !important;
    color: var(--text-sub) !important; transition: all 0.3s ease !important;
    border: none !important; padding: 12px 24px !important;
}
.tab-nav button.selected {
    color: var(--accent-col) !important; border-bottom: 3px solid var(--accent-col) !important;
}
.kpi-card { transition: transform 0.2s ease, box-shadow 0.2s ease !important; border-radius: 14px !important; padding: 16px !important; color: white !important; box-shadow: 0 4px 15px rgba(0,0,0,0.2) !important; text-align: center !important; }
.kpi-card:hover { transform: translateY(-4px) !important; box-shadow: 0 10px 25px rgba(0,0,0,0.35) !important; }
button.primary {
    background: linear-gradient(135deg, #2563eb, #1d4ed8) !important;
    color: white !important; font-weight: 600 !important; border: none !important;
    box-shadow: 0 4px 10px rgba(37, 99, 235, 0.3) !important; transition: all 0.2s ease !important;
}
button.primary:hover { transform: translateY(-2px) !important; box-shadow: 0 6px 15px rgba(37, 99, 235, 0.45) !important; }
td, th { padding: 10px 14px !important; }
tr:hover td { background-color: rgba(59, 130, 246, 0.08) !important; }
#big_map { min-height: 700px !important; width: 100% !important; }
"""

# == Build App =================================================================
with gr.Blocks(theme=THEME, title="Sistema Educativo Italiano", css=CSS) as app:

    schools = load_schools()
    tot = len(schools) if not schools.empty else 0
    n_regioni = schools["REGIONE"].nunique() if not schools.empty and "REGIONE" in schools.columns else 0
    n_province = schools["PROVINCIA_NOME"].nunique() if not schools.empty else 0
    n_tipi = schools["TIPO_ISTRUZIONE"].nunique() if not schools.empty else 0

    gr.HTML(f"""<div style="text-align:center;padding:10px 0;">
        <h1 class="main-heading">🏛️ Sistema Educativo Italiano — Explorer Nazionale</h1>
        <p class="sub-heading">
            {fmt(tot)} scuole · {n_tipi} tipologie · {n_regioni} regioni · {n_province} province<br>
            <span style="font-size:.85em;opacity:0.85;">Fonti: MIM / Unica Scuola in Chiaro · MUR / USTAT Open Data</span>
        </p></div>""")

    with gr.Tabs():

        # ==================================================================
        # TAB 1: ESPLORA & CERCA SCUOLE (Map & Quick Search)
        # ==================================================================
        with gr.Tab("🗺️ Esplora & Cerca Scuole"):
            gr.Markdown("### 📍 Mappa Interattiva e Ricerca Scuole")
            gr.Markdown("Esplora le scuole con coordinate di precisione (geocodifica stradale e dispersione a rosetta da 150m per le sedi collocate). Clicca su un pallino per la scheda ufficiale e il link UNICA.")

            livelli_list = ["Tutti (esclusa Infanzia)", "Tutti"] + (sorted(schools["LIVELLO"].dropna().unique().tolist()) if not schools.empty and "LIVELLO" in schools.columns else [])
            regioni_list = ["Tutte"] + (sorted(schools["REGIONE"].dropna().unique().tolist()) if not schools.empty and "REGIONE" in schools.columns else [])
            province_list = ["Tutte"] + (sorted(schools["PROVINCIA_NOME"].dropna().unique().tolist()) if not schools.empty else [])
            gestioni_list = ["Tutte"] + (sorted(schools["GESTIONE"].dropna().unique().tolist()) if not schools.empty and "GESTIONE" in schools.columns else ["Statale", "Paritaria / Privata / Comunale"])
            tipi_list = ["Tutti"] + (sorted(schools["TIPO_ISTRUZIONE"].dropna().unique().tolist()) if not schools.empty else [])

            with gr.Row():
                f_text = gr.Textbox(label="🔍 Cerca (Nome, Codice, Indirizzo)", placeholder="Es: Liceo Scientifico, RMPS12000G, Roma", scale=3)
                f_reg = gr.Dropdown(choices=regioni_list, value="Tutte", label="🗺️ Regione", scale=2)
                f_prov = gr.Dropdown(choices=province_list, value="Tutte", label="📍 Provincia", scale=2)

            with gr.Row():
                f_lv = gr.Dropdown(choices=livelli_list, value="Tutti (esclusa Infanzia)", label="🎓 Livello", scale=2)
                f_tipo = gr.Dropdown(choices=tipi_list, value="Tutti", label="📚 Tipo", scale=2)
                f_gest = gr.Dropdown(choices=gestioni_list, value="Tutte", label="🏛️ Gestione", scale=2)
                f_ruolo = gr.Dropdown(choices=["Tutti i Ruoli", "Sede Principale / Direttiva", "Plesso / Sede Associata"], value="Tutti i Ruoli", label="🏢 Gerarchia Sedi", scale=2)
                f_style = gr.Dropdown(choices=["carto-positron", "carto-darkmatter"], value="carto-positron", label="🎨 Stile Mappa", scale=2)
                btn_search = gr.Button("🔍 Cerca & Aggiorna", variant="primary", scale=1)

            map_info = gr.Markdown()
            map_plot = gr.Plot(elem_id="big_map")

            gr.Markdown("---")
            with gr.Row():
                f_select_school = gr.Dropdown(choices=[], label="🎯 Selezione Rapida Scuola (Digita codice o nome per visualizzare scheda e zoomare)", filterable=True, scale=4)
                btn_clear_sel = gr.Button("🔄 Ripristina Mappa", variant="secondary", scale=1)

            with gr.Accordion("📋 Scheda Dettagli Scuola Selezionata (Clicca su un pallino nella mappa o nel menu)", open=True):
                school_card = gr.Markdown("💡 **Suggerimento:** Clicca su qualsiasi pallino nella mappa, seleziona una scuola dal menu a tendina o clicca su una riga della tabella per visualizzare qui la scheda ufficiale con tutti i dettagli e il collegamento diretto al portale UNICA (Scuola in Chiaro).")

            search_info = gr.Markdown()
            tbl = gr.Dataframe(interactive=False, wrap=True)

            default_card_msg = "💡 **Suggerimento:** Clicca su qualsiasi pallino nella mappa, seleziona una scuola dal menu a tendina o clicca su una riga della tabella per visualizzare qui la scheda ufficiale con tutti i dettagli e il collegamento diretto al portale UNICA (Scuola in Chiaro)."

            def explore(text, regione, provincia, livello, tipo, gestione, ruolo, stile, *args):
                raw = load_schools()
                if raw.empty:
                    return "Dati non disponibili.", None, pd.DataFrame(), "Dati non disponibili.", gr.update(choices=[], value=None), "Dati non disponibili."
                df = raw.copy()

                if regione != "Tutte" and "REGIONE" in df.columns:
                    df = df[df["REGIONE"] == regione]
                if provincia != "Tutte" and "PROVINCIA_NOME" in df.columns:
                    df = df[df["PROVINCIA_NOME"] == provincia]
                if livello == "Tutti (esclusa Infanzia)" and "LIVELLO" in df.columns:
                    df = df[df["LIVELLO"] != "Infanzia"]
                elif livello != "Tutti" and livello != "Tutti (esclusa Infanzia)" and "LIVELLO" in df.columns:
                    df = df[df["LIVELLO"] == livello]
                if tipo != "Tutti" and "TIPO_ISTRUZIONE" in df.columns:
                    df = df[df["TIPO_ISTRUZIONE"] == tipo]
                if gestione != "Tutte" and "GESTIONE" in df.columns:
                    df = df[df["GESTIONE"] == gestione]
                if ruolo and ruolo != "Tutti i Ruoli" and "RUOLO_SEDE" in df.columns:
                    if "Principale" in ruolo:
                        df = df[df["RUOLO_SEDE"].astype(str).str.contains("Principale", na=False)]
                    elif "Plesso" in ruolo:
                        df = df[df["RUOLO_SEDE"].astype(str).str.contains("Plesso", na=False)]
                if text and len(text) >= 2:
                    words = text.upper().strip().split()
                    search_cols = ["CODICESCUOLA", "DENOMINAZIONESCUOLA", "DESCRIZIONECOMUNE", "INDIRIZZOSCUOLA", "PROVINCIA_NOME"]
                    combined = df[search_cols[0]].astype(str)
                    for col in search_cols[1:]:
                        if col in df.columns:
                            combined = combined + " " + df[col].fillna("").astype(str)
                    combined_up = combined.str.upper()
                    mask = pd.Series(True, index=df.index)
                    for w in words:
                        mask &= combined_up.str.contains(w, na=False)
                    df = df[mask]

                n = len(df)
                if n == 0:
                    return "Nessuna scuola trovata con i filtri selezionati.", None, pd.DataFrame(), "Nessuna scuola trovata.", gr.update(choices=[], value=None), default_card_msg

                fig = go.Figure()
                group_col = "LIVELLO" if "LIVELLO" in df.columns else "TIPO_ISTRUZIONE"
                for gv in sorted(df[group_col].dropna().unique()):
                    sub = df[df[group_col] == gv]
                    color = LIVELLO_COLORS.get(gv, "#6b7280")
                    sub_link = sub.get("LINK_UNICA", "https://unica.istruzione.gov.it/cercalatuascuola/istituti/" + sub["CODICESCUOLA"].astype(str) + "/scuola") if "LINK_UNICA" in sub.columns else ("https://unica.istruzione.gov.it/cercalatuascuola/istituti/" + sub["CODICESCUOLA"].astype(str) + "/scuola")
                    hover = sub["CODICESCUOLA"].astype(str) + " - " + sub["DENOMINAZIONESCUOLA"].astype(str) + "<br>📍 " + sub["INDIRIZZOSCUOLA"].fillna("").astype(str) + "<br>🏘️ " + sub["DESCRIZIONECOMUNE"].fillna("").astype(str) + " (" + sub["PROVINCIA_NOME"].fillna("").astype(str) + ")<br>🌐 Portale UNICA: " + sub_link.astype(str)
                    fig.add_trace(go.Scattermapbox(
                        lat=sub["LATITUDINE"].tolist(), lon=sub["LONGITUDINE"].tolist(),
                        mode="markers",
                        marker=dict(size=6, opacity=0.85, color=color),
                        text=hover.tolist(), customdata=sub["CODICESCUOLA"].tolist(), hoverinfo="text", name=str(gv)
                    ))

                zoom = 5
                if regione != "Tutte": zoom = 7
                if provincia != "Tutte": zoom = 9

                leg_bg = "rgba(0,0,0,0.85)" if stile == "carto-darkmatter" else "rgba(255,255,255,0.85)"
                leg_fg = "white" if stile == "carto-darkmatter" else "black"

                fig.update_layout(
                    mapbox=dict(
                        style=stile if stile else "carto-positron",
                        center={"lat": df["LATITUDINE"].median(), "lon": df["LONGITUDINE"].median()},
                        zoom=zoom,
                    ),
                    map=dict(
                        style=stile if stile else "carto-positron",
                        center={"lat": df["LATITUDINE"].median(), "lon": df["LONGITUDINE"].median()},
                        zoom=zoom,
                    ),
                    margin=dict(r=0, t=0, l=0, b=0),
                    height=700,
                    legend=dict(yanchor="top", y=.99, xanchor="left", x=.01,
                                bgcolor=leg_bg, font=dict(color=leg_fg, size=11)),
                )
                map_msg = f"**{fmt(n)}** scuole sulla mappa (con dispersione 150m per le sedi collocate)"

                tbl_cols = ["CODICESCUOLA", "DENOMINAZIONESCUOLA", "LIVELLO",
                            "TIPO_ISTRUZIONE", "INDIRIZZOSCUOLA", "DESCRIZIONECOMUNE",
                            "PROVINCIA_NOME", "REGIONE", "GESTIONE"]
                avail = [c for c in tbl_cols if c in df.columns]
                tbl_df = df[avail].head(5000)
                tbl_msg = f"**{fmt(n)}** scuole trovate" + (f" (mostrando le prime 5.000 — usa i filtri per affinare)" if n > 5000 else "")

                sel_choices = [f"{c} - {nm} ({cm})" for c, nm, cm in zip(df["CODICESCUOLA"].head(15000), df["DENOMINAZIONESCUOLA"].head(15000), df["DESCRIZIONECOMUNE"].fillna("").head(15000))]

                return map_msg, fig, tbl_df, tbl_msg, gr.update(choices=sel_choices, value=None), default_card_msg

            def select_school_by_code(code, update_map=True, *args):
                raw = load_schools()
                sub = raw[raw["CODICESCUOLA"] == code]
                if not sub.empty:
                    lat_val = sub.iloc[0]["LATITUDINE"]
                    lon_val = sub.iloc[0]["LONGITUDINE"]
                    name = sub.iloc[0]["DENOMINAZIONESCUOLA"]
                    commune = sub.iloc[0]["DESCRIZIONECOMUNE"]
                    indirizzo = sub.iloc[0].get("INDIRIZZOSCUOLA", "")
                    link_unica = sub.iloc[0].get("LINK_UNICA", f"https://unica.istruzione.gov.it/cercalatuascuola/istituti/{code}/scuola")
                    
                    s = sub.iloc[0]
                    b_code = s.get("CODICEEDIFICIO", None)
                    email = s.get("EMAIL", "N/D")
                    telefono = s.get("TELEFONO", "N/D")
                    cap = s.get("CAPSCUOLA", "N/D")
                    tipo_full = s.get("DESCRIZIONETIPOLOGIAGRADOISTRUZIONESCUOLA", s.get("TIPO_ISTRUZIONE", "N/D"))
                    livello = s.get("LIVELLO", "N/D")
                    tripartita = s.get("TRIPARTITA", "N/D")
                    gestione = s.get("GESTIONE", "N/D")
                    ist_cod = s.get("CODICEISTITUTO", "N/D")
                    ist_nome = s.get("DENOMINAZIONEISTITUTO", "N/D")
                    regione = s.get("REGIONE", "N/D")
                    is_carc = s.get("IS_CARCERARIA_OSPEDALIERA", "N/D")
                    ruolo = s.get("RUOLO_SEDE", "N/D")
                    ist_princ = s.get("ISTITUTO_PRINCIPALE", "N/D")
                    n_plessi = s.get("NUMERO_PLESSI_ISTITUTO", 1)
                    # Edilizia fields
                    b_stat = s.get("EDILIZIA_COLLAUDO_STATICO", "N/D")
                    b_sism = s.get("EDILIZIA_ADEGUAMENTO_SISMICO", "N/D")
                    b_migl = s.get("EDILIZIA_MIGLIORAMENTO_SISMICO", "N/D")
                    b_bar = s.get("EDILIZIA_BARRIERE_ARCHITETTONICHE", "N/D")
                    b_asc = s.get("EDILIZIA_ASCENSORE_DISABILI", "N/D")
                    b_risc = s.get("EDILIZIA_RISCALDAMENTO", "N/D")
                    b_sol = s.get("EDILIZIA_SOLARE_TERMICO", "N/D")

                    if update_map:
                        fig = go.Figure()
                        town_schools = raw[(raw["DESCRIZIONECOMUNE"] == commune) & (raw["CODICESCUOLA"] != code)]
                        if not town_schools.empty:
                            town_link = town_schools.get("LINK_UNICA", "https://unica.istruzione.gov.it/cercalatuascuola/istituti/" + town_schools["CODICESCUOLA"].astype(str) + "/scuola") if "LINK_UNICA" in town_schools.columns else ("https://unica.istruzione.gov.it/cercalatuascuola/istituti/" + town_schools["CODICESCUOLA"].astype(str) + "/scuola")
                            hover_town = town_schools["CODICESCUOLA"].astype(str) + " - " + town_schools["DENOMINAZIONESCUOLA"].astype(str) + "<br>📍 " + town_schools["INDIRIZZOSCUOLA"].fillna("").astype(str) + "<br>🌐 Portale UNICA: " + town_link.astype(str)
                            fig.add_trace(go.Scattermapbox(
                                lat=town_schools["LATITUDINE"].tolist(), lon=town_schools["LONGITUDINE"].tolist(),
                                mode="markers",
                                marker=dict(size=7, opacity=0.45, color="#64748b"),
                                text=hover_town.tolist(), customdata=town_schools["CODICESCUOLA"].tolist(), hoverinfo="text", name=f"Altre scuole a {commune}"
                            ))

                        fig.add_trace(go.Scattermapbox(
                            lat=[lat_val], lon=[lon_val],
                            mode="markers",
                            marker=dict(size=18, opacity=1.0, color="#ef4444"),
                            text=[f"⭐ {code} - {name}<br>📍 {indirizzo}<br>🏘️ {commune}<br>🌐 Portale UNICA: {link_unica}"], customdata=[code], hoverinfo="text", name="🎯 Scuola Selezionata"
                        ))
                        fig.update_layout(
                            mapbox=dict(style="carto-positron", center={"lat": lat_val, "lon": lon_val}, zoom=15),
                            map=dict(style="carto-positron", center={"lat": lat_val, "lon": lon_val}, zoom=15),
                            margin=dict(r=0, t=0, l=0, b=0), height=700,
                            legend=dict(yanchor="top", y=.99, xanchor="left", x=.01, bgcolor="rgba(255,255,255,0.85)", font=dict(color="black", size=11))
                        )
                    else:
                        fig = gr.skip()

                    msg = f"### ⭐ Scheda Completa: `{code}` — **{name}**\n\n"
                    msg += f"---\n"
                    msg += f"#### 📍 Ubicazione\n"
                    msg += f"| Campo | Valore |\n|---|---|\n"
                    msg += f"| **Indirizzo** | {indirizzo} |\n"
                    msg += f"| **CAP** | {cap} |\n"
                    msg += f"| **Comune** | {commune} |\n"
                    msg += f"| **Provincia** | {s.get('PROVINCIA_NOME', 'N/D')} |\n"
                    msg += f"| **Regione** | {regione} |\n"
                    msg += f"| **Coordinate** | {lat_val:.6f}, {lon_val:.6f} |\n\n"

                    msg += f"#### 🎓 Informazioni Didattiche\n"
                    msg += f"| Campo | Valore |\n|---|---|\n"
                    msg += f"| **Tipologia Completa** | {tipo_full} |\n"
                    msg += f"| **Livello** | {livello} |\n"
                    if str(tripartita) not in ('N/D', 'nan', 'None', ''):
                        msg += f"| **Ramo Tripartito** | {tripartita} |\n"
                    msg += f"| **Gestione** | {gestione} |\n"
                    if str(is_carc) not in ('N/D', 'nan', 'None', '', '0', '0.0'):
                        msg += f"| **Carceraria/Ospedaliera** | ✅ Sì |\n"
                    msg += f"\n"

                    msg += f"#### 📞 Contatti\n"
                    msg += f"| Campo | Valore |\n|---|---|\n"
                    msg += f"| **Email** | {email} |\n"
                    msg += f"| **Telefono** | {telefono} |\n\n"

                    msg += f"#### 🏢 Struttura Organizzativa\n"
                    msg += f"| Campo | Valore |\n|---|---|\n"
                    msg += f"| **Codice Istituto** | `{ist_cod}` |\n"
                    msg += f"| **Nome Istituto** | {ist_nome} |\n"
                    msg += f"| **Ruolo Sede** | {ruolo} |\n"
                    msg += f"| **Istituto Principale** | `{ist_princ}` |\n"
                    msg += f"| **Totale Plessi** | {n_plessi} |\n\n"

                    if pd.notna(b_code) and str(b_code).strip() not in ('', 'nan'):
                        msg += f"#### 🏛️ Edilizia Scolastica (SNAES)\n"
                        msg += f"| Campo | Valore |\n|---|---|\n"
                        msg += f"| **Codice Edificio** | `{b_code}` |\n"
                        msg += f"| **Collaudo Statico** | {b_stat} |\n"
                        msg += f"| **Adeguamento Sismico** | {b_sism} |\n"
                        msg += f"| **Miglioramento Sismico** | {b_migl} |\n"
                        msg += f"| **Barriere Architettoniche** | {b_bar} |\n"
                        msg += f"| **Ascensore Disabili** | {b_asc} |\n"
                        msg += f"| **Riscaldamento** | {b_risc} |\n"
                        msg += f"| **Solare Termico** | {b_sol} |\n\n"

                    link_unica = s.get("LINK_UNICA", f"https://unica.istruzione.gov.it/cercalatuascuola/istituti/{code}/scuola")
                    msg += f"---\n"
                    msg += f"### 🌐 **[👉 APRI SCHEDA UFFICIALE SUL PORTALE UNICA / SCUOLA IN CHIARO ↗️]({link_unica})**\n"
                    msg += f"\n*Link diretto: {link_unica}*"
                    return fig, msg
                return gr.skip(), "Scuola non trovata."

            def on_table_select(evt: gr.SelectData, current_df=None, *args):
                if current_df is None or current_df.empty:
                    return gr.skip(), "Dati non disponibili."
                row_idx = evt.index[0] if isinstance(evt.index, (list, tuple)) else evt.index
                if row_idx < len(current_df):
                    code = str(current_df.iloc[row_idx]["CODICESCUOLA"]).strip().upper()
                    return select_school_by_code(code, update_map=True)
                return gr.skip(), "Seleziona una riga valida."

            def on_dropdown_select(val, *args):
                if not val:
                    return gr.skip(), "Seleziona una scuola dal menu."
                code = val.split(" - ")[0].strip()
                return select_school_by_code(code, update_map=True)

            def on_plot_select(evt: gr.SelectData, *args):
                val_str = str(evt.value) if evt.value is not None else ""
                m = re.search(r'\b([A-Z0-9]{6,12})\b', val_str)
                if m:
                    c = m.group(1).strip().upper()
                    raw = load_schools()
                    if c in raw["CODICESCUOLA"].values:
                        return select_school_by_code(c, update_map=True)
                lat_val, lon_val = None, None
                if isinstance(evt.value, dict):
                    lat_val = evt.value.get("lat", evt.value.get("y"))
                    lon_val = evt.value.get("lon", evt.value.get("x"))
                elif isinstance(evt.value, (list, tuple)) and len(evt.value) >= 2:
                    lon_val, lat_val = evt.value[0], evt.value[1]
                if lat_val is not None and lon_val is not None:
                    try:
                        lat_f, lon_f = float(lat_val), float(lon_val)
                        raw = load_schools()
                        dist = (raw["LATITUDINE"] - lat_f)**2 + (raw["LONGITUDINE"] - lon_f)**2
                        best_idx = dist.idxmin()
                        code = str(raw.loc[best_idx, "CODICESCUOLA"]).strip().upper()
                        return select_school_by_code(code, update_map=True)
                    except Exception:
                        pass
                if evt.index is not None:
                    try:
                        raw = load_schools()
                        if isinstance(evt.index, (list, tuple)) and len(evt.index) >= 2:
                            pt_idx = int(evt.index[1])
                            if pt_idx < len(raw):
                                code = str(raw.iloc[pt_idx]["CODICESCUOLA"]).strip().upper()
                                return select_school_by_code(code, update_map=True)
                        elif isinstance(evt.index, int) and evt.index < len(raw):
                            code = str(raw.iloc[evt.index]["CODICESCUOLA"]).strip().upper()
                            return select_school_by_code(code, update_map=True)
                    except Exception:
                        pass
                return gr.skip(), "Clicca su un pallino della mappa per visualizzare i dettagli ufficiali."

            inputs = [f_text, f_reg, f_prov, f_lv, f_tipo, f_gest, f_ruolo, f_style]
            outputs = [map_info, map_plot, tbl, search_info, f_select_school, school_card]

            btn_search.click(fn=explore, inputs=inputs, outputs=outputs)
            f_text.submit(fn=explore, inputs=inputs, outputs=outputs)
            f_reg.change(fn=explore, inputs=inputs, outputs=outputs)
            f_prov.change(fn=explore, inputs=inputs, outputs=outputs)
            f_lv.change(fn=explore, inputs=inputs, outputs=outputs)
            f_tipo.change(fn=explore, inputs=inputs, outputs=outputs)
            f_gest.change(fn=explore, inputs=inputs, outputs=outputs)
            f_ruolo.change(fn=explore, inputs=inputs, outputs=outputs)
            tbl.select(fn=on_table_select, inputs=[tbl], outputs=[map_plot, school_card])
            if hasattr(map_plot, "select"):
                map_plot.select(fn=on_plot_select, outputs=[map_plot, school_card])
            f_select_school.change(fn=on_dropdown_select, inputs=[f_select_school], outputs=[map_plot, school_card])
            btn_clear_sel.click(fn=explore, inputs=inputs, outputs=outputs)
            app.load(fn=explore, inputs=inputs, outputs=outputs)

        # ==================================================================
        # TAB 2: PANORAMICA NAZIONALE & TIPOLOGIE
        # ==================================================================
        with gr.Tab("📊 Panoramica Nazionale & Tipologie"):
            gr.Markdown("### 📊 Struttura del Sistema Educativo Nazionale")
            gr.Markdown("Visualizzazione aggregata di tutte le **81.584** scuole italiane pre-calcolate in tempo reale dal dataset ufficiale.")

            has_livello = not schools.empty and "LIVELLO" in schools.columns
            if has_livello:
                lv = schools["LIVELLO"].value_counts()
                n_inf = int(lv.get("Infanzia", 0))
                n_pri = int(lv.get("Primaria", 0))
                n_s1 = int(lv.get("Secondaria I Grado", 0))
                n_s2 = int(lv.get("Secondaria II Grado", 0))
                n_comp = int(lv.get("Istituto Comprensivo", 0))
                n_post = int(lv.get("Post-secondaria / Altro", 0))
            else:
                n_inf = n_pri = n_s1 = n_s2 = n_comp = n_post = 0

            statali = int((schools["SCUOLA_STATALE"] == "1").sum()) if not schools.empty else 0
            paritarie = int((schools["SCUOLA_PARITARIA"] == "1").sum()) if not schools.empty else 0

            gr.HTML(kpi([
                ("Totale Scuole", fmt(tot), "#1e3a8a", "#3b82f6", "🏫"),
                ("Infanzia", fmt(n_inf), "#059669", "#34d399", "💒"),
                ("Primaria", fmt(n_pri), "#d97706", "#fbbf24", "📚"),
                ("Ist. Comprensivi", fmt(n_comp), "#0f766e", "#14b8a6", "🏛️"),
                ("Sec. I Grado", fmt(n_s1), "#7c3aed", "#a78bfa", "🏫"),
                ("Sec. II Grado", fmt(n_s2), "#dc2626", "#f87171", "🎓"),
                ("Post-secondaria", fmt(n_post), "#475569", "#94a3b8", "📋"),
            ]))

            gr.HTML(kpi([
                ("Statali", fmt(statali), "#1e40af", "#3b82f6", "🏛️"),
                ("Paritarie", fmt(paritarie), "#b45309", "#f59e0b", "🏠"),
                ("Regioni", str(n_regioni), "#7c3aed", "#a78bfa", "🗺️"),
                ("Province", str(n_province), "#0f766e", "#14b8a6", "📍"),
                ("Tipologie", str(n_tipi), "#dc2626", "#f87171", "📑"),
            ]))

            with gr.Row():
                if has_livello:
                    pyr_data = pd.DataFrame({
                        "Livello": ["Infanzia", "Primaria", "Ist. Comprensivo", "Sec. I Grado", "Sec. II Grado", "Post-secondaria"],
                        "Scuole": [n_inf, n_pri, n_comp, n_s1, n_s2, n_post],
                    })
                    fig_pyr = px.bar(pyr_data, x="Scuole", y="Livello", orientation="h",
                                     color="Livello", color_discrete_sequence=COLORS_6,
                                     title="Struttura per Livello d'Istruzione")
                    fig_pyr.update_layout(yaxis=dict(categoryorder="array",
                        categoryarray=["Post-secondaria", "Sec. II Grado", "Sec. I Grado",
                                       "Ist. Comprensivo", "Primaria", "Infanzia"]),
                        showlegend=False)
                    gr.Plot(value=sfig(fig_pyr, 380))

                fig_gest = px.pie(values=[statali, paritarie, tot - statali - paritarie],
                                  names=["Statali", "Paritarie", "Altra Gestione"],
                                  title="Gestione: Statale vs Paritaria",
                                  color_discrete_sequence=["#3b82f6", "#f59e0b", "#94a3b8"], hole=0.45)
                gr.Plot(value=sfig(fig_gest, 380))

            if "TIPO_ISTRUZIONE" in schools.columns:
                ti = schools["TIPO_ISTRUZIONE"].value_counts().reset_index()
                ti.columns = ["Tipo", "Scuole"]
                fig_ti = px.bar(ti.sort_values("Scuole"), x="Scuole", y="Tipo", orientation="h",
                                color="Scuole", color_continuous_scale="Viridis",
                                title=f"Classificazione Dettagliata - Tutte le {n_tipi} Tipologie di Scuola")
                fig_ti.update_layout(yaxis=dict(categoryorder="total ascending"))
                gr.Plot(value=sfig(fig_ti, 720))

            with gr.Row():
                if "REGIONE" in schools.columns:
                    reg = schools["REGIONE"].value_counts().reset_index()
                    reg.columns = ["Regione", "Scuole"]
                    fig_reg = px.bar(reg.sort_values("Scuole"), x="Scuole", y="Regione", orientation="h",
                                     color="Scuole", color_continuous_scale="Blues",
                                     title="Distribuzione Scuole per Regione")
                    gr.Plot(value=sfig(fig_reg, 480))

                if "TRIPARTITA" in schools.columns:
                    sec2 = schools[schools["LIVELLO"] == "Secondaria II Grado"]
                    tri = sec2["TRIPARTITA"].value_counts().reset_index()
                    tri.columns = ["Ramo", "Scuole"]
                    fig_tri = px.pie(tri, values="Scuole", names="Ramo",
                                      title="Sistema Tripartito - Secondaria II Grado (Licei, Tecnici, Professionali)",
                                      color_discrete_sequence=COLORS_6, hole=0.45)
                    gr.Plot(value=sfig(fig_tri, 480))

        # ==================================================================
        # TAB 3: EDILIZIA SCOLASTICA, INFRASTRUTTURE & STUDENTI
        # ==================================================================
        with gr.Tab("🏛️ Edilizia, Infrastrutture & Studenti"):
            gr.Markdown("### 🏗️ Edilizia Scolastica (SNAES) e Dotazione Infrastrutturale")
            gr.Markdown("Esplora lo stato strutturale e i servizi disponibili nelle scuole statali (Mensa, Palestra, Auditorium, Piscina, Aule Informatiche).")

            infra = load_infra()
            if not infra.empty:
                metrics = {"Mensa": "MENSA", "Palestra": "PALESTRA", "Piscina": "PISCINA",
                           "Auditorium": "AUDITORIUM", "Aule Informatiche": "AULEINFORMATICHE"}
                res = []
                for label, col in metrics.items():
                    if col in infra.columns:
                        val = pd.to_numeric(infra[col], errors="coerce").fillna(0).apply(lambda x: 1 if x > 0 else 0).sum()
                        res.append({"Infrastruttura": label, "Scuole": int(val)})
                if res:
                    idf = pd.DataFrame(res).sort_values("Scuole", ascending=False)
                    fig_inf = px.bar(idf, x="Scuole", y="Infrastruttura", orientation="h",
                                     color="Scuole", color_continuous_scale="Greens",
                                     title="Dotazione Infrastrutturale nelle Scuole Statali")
                    gr.Plot(value=sfig(fig_inf, 380))
            else:
                gr.Markdown("Dati edilizia non disponibili.")

            gr.Markdown("---")
            gr.Markdown("### 👦 Studenti e Cittadinanza (Demografia Scolastica)")
            cit = load_citizenship()
            if not cit.empty:
                t_ita = int(cit.get("ALUNNICITTADINANZAITALIANA", pd.Series([0])).sum())
                t_stra = int(cit.get("ALUNNICITTADINANZANONITALIANA", pd.Series([0])).sum())
                t_stra_ue = int(cit.get("ALUNNICITTADINANZANONITALIANAPAESIUE", pd.Series([0])).sum())
                t_stra_nue = int(cit.get("ALUNNICITTADINANZANONITALIANAPAESINONUE", pd.Series([0])).sum())
                gr.HTML(kpi([
                    ("Studenti Italiani", fmt(t_ita), "#1e3a8a", "#3b82f6", "🇮🇹"),
                    ("Studenti Stranieri", fmt(t_stra), "#047857", "#10b981", "🌍"),
                    ("Stranieri (UE)", fmt(t_stra_ue), "#7c3aed", "#a78bfa", "🇪🇺"),
                    ("Stranieri (Non UE)", fmt(t_stra_nue), "#b45309", "#f59e0b", "🌐"),
                ]))
                with gr.Row():
                    fig_cit = px.pie(values=[t_ita, t_stra], names=["Italiani", "Stranieri"],
                                     title="Distribuzione Cittadinanza Studenti",
                                     color_discrete_sequence=["#3b82f6", "#10b981"], hole=0.45)
                    gr.Plot(value=sfig(fig_cit, 400))
                    fig_stra = px.pie(values=[t_stra_ue, t_stra_nue], names=["Paesi UE", "Paesi Non UE"],
                                      title="Dettaglio Studenti Stranieri (UE vs Non UE)",
                                      color_discrete_sequence=["#a78bfa", "#f59e0b"], hole=0.45)
                    gr.Plot(value=sfig(fig_stra, 400))
            else:
                gr.Markdown("Dati cittadinanza non disponibili.")

        # ==================================================================
        # TAB 4: UNIVERSITA & RICERCA (MUR / USTAT)
        # ==================================================================
        with gr.Tab("🎓 Università & Ricerca"):
            gr.Markdown("### 🎓 Dati Universitari e Istruzione Superiore (MUR / USTAT)")
            gr.Markdown("Fonte: [USTAT Open Data](https://ustat.mur.gov.it/opendata/) - Ministero dell'Universita e della Ricerca.")

            iscritti = safe_load("data/mur/2025-contribuzione-e-interventi-atenei__2025_Iscritti_atenei.parquet")
            if not iscritti.empty and "ISCRITTI_LAUREA" in iscritti.columns:
                iscritti["ISCRITTI_LAUREA"] = safe_num(iscritti["ISCRITTI_LAUREA"])
                top_at = iscritti.groupby("NOME_ATENEO")["ISCRITTI_LAUREA"].sum().reset_index()
                top_at = top_at.sort_values("ISCRITTI_LAUREA", ascending=False).head(20)
                tot_isc = int(iscritti["ISCRITTI_LAUREA"].sum())
                n_atenei = iscritti["NOME_ATENEO"].nunique()
                gr.HTML(kpi([
                    ("Iscritti Laurea", fmt(tot_isc), "#1e3a8a", "#3b82f6", "🎓"),
                    ("Atenei Italiani", str(n_atenei), "#7c3aed", "#a78bfa", "🏛️"),
                ]))
                fig_isc = px.bar(top_at.sort_values("ISCRITTI_LAUREA"), x="ISCRITTI_LAUREA", y="NOME_ATENEO",
                                 orientation="h", title="Top 20 Atenei per Numero di Iscritti",
                                 color="ISCRITTI_LAUREA", color_continuous_scale="Blues")
                gr.Plot(value=sfig(fig_isc, 550))

            abbandoni = safe_load("data/mur/analisi-dati-e-indicatori__Tasso_di_abbandono.parquet")
            if not abbandoni.empty and "TASSO_ABBANDONO_TRA_1_E_2_ANNO" in abbandoni.columns:
                abbandoni["TASSO_ABBANDONO_TRA_1_E_2_ANNO"] = safe_num(abbandoni["TASSO_ABBANDONO_TRA_1_E_2_ANNO"])
                abb = abbandoni.groupby("ANNO_ACCADEMICO")["TASSO_ABBANDONO_TRA_1_E_2_ANNO"].mean().reset_index()
                fig_abb = px.line(abb, x="ANNO_ACCADEMICO", y="TASSO_ABBANDONO_TRA_1_E_2_ANNO",
                                  title="Andamento del Tasso di Abbandono tra 1° e 2° Anno (%)", markers=True,
                                  color_discrete_sequence=["#ef4444"])
                gr.Plot(value=sfig(fig_abb, 400))

        # ==================================================================
        # TAB 5: OPEN DATA & DOWNLOAD HUB (Dataset Files & Table Browser)
        # ==================================================================
        with gr.Tab("📥 Open Data & Download Hub"):
            gr.Markdown("### 📥 Scarica i Dataset ed Esplora i Dati Open Data")
            gr.Markdown("Tutti i dataset sono ad accesso libero, verificati e normalizzati. Puoi esplorare la tabella completa interattiva o scaricare i file Parquet/CSV per le tue analisi e ricerche.")

            with gr.Row():
                gr.Markdown("""
                **🔗 Repository Ufficiale HuggingFace Dataset:**
                - [👉 Accesso Diretto al Dataset `diatribe00/italian-schools-opendata` ↗️](https://huggingface.co/datasets/diatribe00/italian-schools-opendata)
                - `SIC_ANAGRAFE_COMPLETA.parquet` (81.584 scuole con coordinate validate, geocodifica, SNAES ed edilizia)
                - Dati MUR, Iscritti Atenei, Edilizia e Studenti
                """)

            gr.Markdown("---")
            gr.Markdown("#### 📋 Browser Tabellare Completo (Cerca, Filtra e Ispeziona i Singoli Record)")

            all_cols = [c for c in (schools.columns if not schools.empty else [])]
            default_cols = ["CODICESCUOLA", "DENOMINAZIONESCUOLA", "TIPO_ISTRUZIONE", "LIVELLO",
                           "INDIRIZZOSCUOLA", "DESCRIZIONECOMUNE", "PROVINCIA_NOME", "REGIONE",
                           "GESTIONE", "EMAIL", "TELEFONO", "TRIPARTITA", "LINK_UNICA"]
            default_cols = [c for c in default_cols if c in all_cols]

            with gr.Row():
                db_text = gr.Textbox(label="🔍 Cerca in Tabella (Nome, Codice, Indirizzo, Comune)", placeholder="Es: Liceo Volta, RMPS12000G, Milano", scale=3)
                db_cols = gr.Dropdown(choices=all_cols, value=default_cols, label="📊 Colonne da Visualizzare", multiselect=True, scale=3)

            with gr.Row():
                db_reg = gr.Dropdown(choices=regioni_list, value="Tutte", label="🗺️ Regione", scale=2)
                db_prov = gr.Dropdown(choices=province_list, value="Tutte", label="📍 Provincia", scale=2)
                db_lv = gr.Dropdown(choices=livelli_list, value="Tutti", label="🎓 Livello", scale=2)
                db_btn = gr.Button("🔍 Cerca e Mostra Dati", variant="primary", scale=1)

            db_info = gr.Markdown()
            db_tbl = gr.Dataframe(interactive=False, wrap=True)

            with gr.Accordion("📋 Scheda Dettagli Scuola Selezionata (Clicca su una riga della tabella sopra per aprire)", open=True):
                db_card = gr.Markdown("💡 Clicca su qualsiasi riga della tabella sopra per visualizzare la scheda ufficiale isolata e aprire il portale UNICA.")

            def browse_data(text, cols, regione, provincia, livello, *args):
                df = load_schools()
                if df.empty:
                    return "Dati non disponibili.", pd.DataFrame(), "Dati non disponibili."

                if regione != "Tutte" and "REGIONE" in df.columns:
                    df = df[df["REGIONE"] == regione]
                if provincia != "Tutte" and "PROVINCIA_NOME" in df.columns:
                    df = df[df["PROVINCIA_NOME"] == provincia]
                if livello == "Tutti (esclusa Infanzia)" and "LIVELLO" in df.columns:
                    df = df[df["LIVELLO"] != "Infanzia"]
                elif livello not in ("Tutti", "Tutti (esclusa Infanzia)") and "LIVELLO" in df.columns:
                    df = df[df["LIVELLO"] == livello]

                if text and len(text) >= 2:
                    words = text.upper().strip().split()
                    search_cols = ["CODICESCUOLA", "DENOMINAZIONESCUOLA", "DESCRIZIONECOMUNE", "INDIRIZZOSCUOLA", "PROVINCIA_NOME", "EMAIL"]
                    combined = df[search_cols[0]].astype(str)
                    for col in search_cols[1:]:
                        if col in df.columns:
                            combined = combined + " " + df[col].fillna("").astype(str)
                    combined_up = combined.str.upper()
                    mask = pd.Series(True, index=df.index)
                    for w in words:
                        mask &= combined_up.str.contains(w, na=False)
                    df = df[mask]

                n = len(df)
                if n == 0:
                    return "Nessuna scuola corrisponde ai filtri.", pd.DataFrame(), "Nessuna scuola trovata."

                display_cols = [c for c in (cols if cols else default_cols) if c in df.columns]
                if "CODICESCUOLA" not in display_cols:
                    display_cols = ["CODICESCUOLA"] + display_cols

                tbl_df = df[display_cols].head(5000)
                info_msg = f"**{fmt(n)}** scuole trovate" + (f" (mostrando le prime 5.000 righe)" if n > 5000 else "")

                return info_msg, tbl_df, "💡 Clicca su una riga nella tabella sopra per visualizzare la scheda ufficiale."

            def on_db_table_select(evt: gr.SelectData, current_df=None, *args):
                if current_df is None or current_df.empty:
                    return "Dati non disponibili."
                row_idx = evt.index[0] if isinstance(evt.index, (list, tuple)) else evt.index
                if row_idx < len(current_df):
                    code = str(current_df.iloc[row_idx]["CODICESCUOLA"]).strip().upper()
                    _, card = select_school_by_code(code, update_map=False)
                    return card
                return "Seleziona una riga valida."

            db_btn.click(fn=browse_data, inputs=[db_text, db_cols, db_reg, db_prov, db_lv], outputs=[db_info, db_tbl, db_card])
            db_text.submit(fn=browse_data, inputs=[db_text, db_cols, db_reg, db_prov, db_lv], outputs=[db_info, db_tbl, db_card])
            db_reg.change(fn=browse_data, inputs=[db_text, db_cols, db_reg, db_prov, db_lv], outputs=[db_info, db_tbl, db_card])
            db_prov.change(fn=browse_data, inputs=[db_text, db_cols, db_reg, db_prov, db_lv], outputs=[db_info, db_tbl, db_card])
            db_lv.change(fn=browse_data, inputs=[db_text, db_cols, db_reg, db_prov, db_lv], outputs=[db_info, db_tbl, db_card])
            db_tbl.select(fn=on_db_table_select, inputs=[db_tbl], outputs=[db_card])

if __name__ == "__main__":
    app.launch(server_name="0.0.0.0", server_port=7860)
