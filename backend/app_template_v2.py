"""
🏛️ Sistema Educativo Italiano — Explorer Nazionale (UNICA Style)
====================================================
Complete multi-level dashboard: Infanzia → Primaria → 
Secondaria I → Secondaria II (Licei/Tecnici/Professionali) → Università
Powered by MIM, Unica SIC, and MUR/USTAT open data.
"""
import warnings; warnings.filterwarnings("ignore")
import sys; sys.set_int_max_str_digits(0)

import gradio as gr
import pandas as pd
import numpy as np
import plotly.express as px
from functools import lru_cache

THEME = gr.themes.Soft(
    primary_hue="blue", secondary_hue="indigo", neutral_hue="slate",
    font=[gr.themes.GoogleFont("Inter"), "ui-sans-serif", "system-ui"],
)
REPO = "diatribe00/italian-schools-opendata"
HF = f"https://huggingface.co/datasets/{REPO}/resolve/main"
VIVID = px.colors.qualitative.Vivid

def fmt(n):
    if pd.isna(n) or n == 0: return "0"
    return f"{int(n):,}".replace(",", ".")

def safe_num(s):
    return pd.to_numeric(s, errors="coerce").fillna(0)

def sfig(fig, h=420):
    fig.update_layout(height=h, template="plotly_dark",
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      font=dict(family="Inter"), margin=dict(t=50, b=40, l=40, r=20))
    return fig

def kpi(cards):
    html = []
    for t, v, c1, c2, ic in cards:
        html.append(f"""<div style="flex:1;min-width:140px;background:linear-gradient(135deg,{c1},{c2});
            padding:14px;border-radius:14px;color:white;text-align:center;
            box-shadow:0 4px 15px rgba(0,0,0,0.2);">
            <div style="font-size:.85em;opacity:.9;">{ic} {t}</div>
            <div style="font-size:2em;font-weight:800;line-height:1.1;">{v}</div></div>""")
    return f'<div style="display:flex;gap:12px;flex-wrap:wrap;justify-content:center;margin:10px 0;">{"".join(html)}</div>'

def safe_load(p):
    try: return pd.read_parquet(f"{HF}/{p}")
    except Exception as e:
        print(f"Load fail {p}: {e}")
        return pd.DataFrame()

# ---- Data Loaders ----
@lru_cache(maxsize=1)
def load_schools():
    df = safe_load("data/scuola_in_chiaro/SIC_ANAGRAFE_COMPLETA.parquet")
    if not df.empty:
        c_centroids = df.groupby(['PROVINCIA_NOME', 'DESCRIZIONECOMUNE'])[['LATITUDINE', 'LONGITUDINE']].median().reset_index()
        df = df.merge(c_centroids, on=['PROVINCIA_NOME', 'DESCRIZIONECOMUNE'], suffixes=('', '_c'), how='left')
        df['LATITUDINE'] = df['LATITUDINE'].fillna(df['LATITUDINE_c'])
        df['LONGITUDINE'] = df['LONGITUDINE'].fillna(df['LONGITUDINE_c'])
        p_centroids = df.groupby('PROVINCIA_NOME')[['LATITUDINE', 'LONGITUDINE']].median().reset_index()
        df = df.merge(p_centroids, on='PROVINCIA_NOME', suffixes=('', '_p'), how='left')
        df['LATITUDINE'] = df['LATITUDINE'].fillna(df['LATITUDINE_p'])
        df['LONGITUDINE'] = df['LONGITUDINE'].fillna(df['LONGITUDINE_p'])
        df.drop(columns=['LATITUDINE_c', 'LONGITUDINE_c', 'LATITUDINE_p', 'LONGITUDINE_p'], inplace=True, errors='ignore')
    return df

@lru_cache(maxsize=1)
def load_students():
    frames = [safe_load(f"data/studenti/ALUCORSOINDCLA{s}.parquet").assign(GESTIONE="Statale" if s=="STA" else "Paritaria") for s in ["STA", "PAR"]]
    frames = [f for f in frames if not f.empty]
    if not frames: return pd.DataFrame()
    df = pd.concat(frames, ignore_index=True)
    return df

@lru_cache(maxsize=1)
def load_citizenship():
    frames = [safe_load(f"data/studenti/ALUITASTRACIT{s}.parquet") for s in ["STA", "PAR"]]
    frames = [f for f in frames if not f.empty]
    if not frames: return pd.DataFrame()
    return pd.concat(frames, ignore_index=True)

@lru_cache(maxsize=1)
def load_pathways():
    frames = [safe_load(f"data/studenti/ALUSECGRADOIND{s}.parquet") for s in ["STA", "PAR"]]
    frames = [f for f in frames if not f.empty]
    if not frames: return pd.DataFrame()
    return pd.concat(frames, ignore_index=True)

@lru_cache(maxsize=1)
def load_infra():
    return safe_load("data/edifici/EDIAMBFUNZSTA.parquet")

def create_school_map(df, height=500, zoom=4.5):
    pf = df.dropna(subset=["LATITUDINE", "LONGITUDINE"]).copy()
    if pf.empty:
        fig = px.scatter_mapbox(lat=[41.8], lon=[12.5], zoom=4, mapbox_style="carto-darkmatter", height=height)
        fig.update_layout(margin=dict(r=0, t=0, l=0, b=0))
        return fig
    pf["LINK_UNICA"] = pf["CODICESCUOLA"].apply(lambda c: f"https://unica.istruzione.gov.it/cercalatuascuola/istituti/{c}/scuola/")
    
    # Improve hover text formatting
    pf["STATO"] = np.where(pf["SCUOLA_STATALE"] == "1", "Statale", "Paritaria")
    
    color_col = "LIVELLO" if "LIVELLO" in pf.columns else ("TIPO_ISTRUZIONE" if "TIPO_ISTRUZIONE" in pf.columns else None)
    
    fig = px.scatter_mapbox(pf, lat="LATITUDINE", lon="LONGITUDINE",
        color=color_col, hover_name="DENOMINAZIONESCUOLA",
        hover_data={"INDIRIZZOSCUOLA": True, "DESCRIZIONECOMUNE": True,
                    "PROVINCIA_NOME": True, "CODICESCUOLA": True,
                    "STATO": True, "TIPO_ISTRUZIONE": True,
                    "LINK_UNICA": False, "LATITUDINE": False, "LONGITUDINE": False},
        color_discrete_sequence=px.colors.qualitative.Pastel,
        zoom=zoom,
        center={"lat": pf["LATITUDINE"].median(), "lon": pf["LONGITUDINE"].median()},
        mapbox_style="carto-darkmatter", height=height, opacity=0.8)
    fig.update_layout(margin=dict(r=0, t=0, l=0, b=0),
        legend=dict(yanchor="top", y=.99, xanchor="left", x=.01,
                    bgcolor="rgba(0,0,0,0.6)", font=dict(color="white")))
    fig.update_traces(customdata=pf["CODICESCUOLA"])
    return fig

CSS = """
.gradio-container { max-width: 1400px !important; }
.tab-nav button { font-size: 1.05em !important; font-weight: 600 !important; }
.hero-box { background: linear-gradient(135deg, #1e3a8a, #3b82f6); border-radius: 12px; padding: 20px; color: white; text-align: center; margin-bottom: 20px; box-shadow: 0 4px 15px rgba(0,0,0,0.2); }
"""

with gr.Blocks(theme=THEME, title="Sistema Educativo Italiano", css=CSS) as app:

    schools = load_schools()
    
    gr.HTML("""<div class="hero-box">
        <h1 style="color:white;margin:0;font-size:2.5em;font-weight:800;">🏛️ Cerca la tua Scuola (UNICA Explorer)</h1>
        <p style="font-size:1.1em;margin:8px 0 0 0;opacity:0.9;">
            Il motore di ricerca avanzato open-data. Trova istituti, filtra per territorio, e visualizzali sulla mappa interattiva.
        </p></div>""")

    with gr.Tabs():
        # ================================================================
        # TAB 1: RICERCA SCUOLE & MAPPA (UNICA STYLE)
        # ================================================================
        with gr.Tab("🔍 Motore di Ricerca & Mappa"):
            if not schools.empty:
                cols = ["CODICESCUOLA", "LINK_SIC", "DENOMINAZIONESCUOLA", "LIVELLO",
                        "TIPO_ISTRUZIONE", "INDIRIZZOSCUOLA", "DESCRIZIONECOMUNE", "PROVINCIA_NOME",
                        "REGIONE", "SCUOLA_STATALE", "SCUOLA_PARITARIA"]
                
                schools["LINK_SIC"] = schools["CODICESCUOLA"].apply(
                    lambda c: f'<a href="https://cercalatuascuola.istruzione.gov.it/cercalatuascuola/istituti/{c}/scuola/" target="_blank" style="color:#2563eb;font-weight:600;">Apri Scheda ↗️</a>'
                )
                
                avail = [c for c in cols if c in schools.columns]
                edf = schools[avail].copy()
                
                with gr.Group():
                    with gr.Row():
                        s_text = gr.Textbox(label="Testo Libero (Nome, Codice, Comune, Indirizzo)", placeholder="Es: Liceo Scientifico, RMPS12000G, Roma...", scale=3)
                        btn_search = gr.Button("🔍 Cerca", variant="primary", scale=1)
                    with gr.Row():
                        s_reg = gr.Dropdown(choices=["Tutte"] + sorted(edf["REGIONE"].dropna().unique().tolist()) if "REGIONE" in edf.columns else [], value="Tutte", label="Regione", scale=1)
                        s_prov = gr.Dropdown(choices=["Tutte"] + sorted(edf["PROVINCIA_NOME"].dropna().unique().tolist()) if "PROVINCIA_NOME" in edf.columns else [], value="Tutte", label="Provincia", scale=1)
                        s_liv = gr.Dropdown(choices=["Tutti"] + sorted(edf["LIVELLO"].dropna().unique().tolist()) if "LIVELLO" in edf.columns else [], value="Tutti", label="Livello", scale=1)
                        s_tipo = gr.Dropdown(choices=["Tutti"] + sorted(edf["TIPO_ISTRUZIONE"].dropna().unique().tolist()) if "TIPO_ISTRUZIONE" in edf.columns else [], value="Tutti", label="Tipo Scuola", scale=1)

                search_info = gr.Markdown(f"Trovate **{fmt(len(edf))}** scuole in totale nel database nazionale.")
                
                with gr.Row():
                    with gr.Column(scale=5):
                        mp = gr.Plot(value=create_school_map(schools, height=550, zoom=4.5))
                    with gr.Column(scale=2):
                        gr.Markdown("### Dettaglio Scuola")
                        gr.Markdown("Clicca su un segnaposto nella mappa per vedere i dettagli veloci.")
                        mp_card = gr.HTML("<div style='padding:10px;color:#64748b;'>Nessuna scuola selezionata sulla mappa.</div>")
                
                gr.Markdown("### Risultati della Ricerca")
                dtypes = ["html" if c == "LINK_SIC" else "str" for c in avail]
                tbl = gr.Dataframe(value=edf.head(100), interactive=False, datatype=dtypes, wrap=True)
                
                def run_search(t, reg, prov, liv, tipo):
                    df = schools.copy()
                    if reg != "Tutte": df = df[df["REGIONE"] == reg]
                    if prov != "Tutte": df = df[df["PROVINCIA_NOME"] == prov]
                    if liv != "Tutti": df = df[df["LIVELLO"] == liv]
                    if tipo != "Tutti": df = df[df["TIPO_ISTRUZIONE"] == tipo]
                    
                    if t and len(t) >= 2:
                        t = t.upper()
                        # Search in multiple columns
                        mask = (
                            df["DENOMINAZIONESCUOLA"].str.upper().str.contains(t, na=False) |
                            df["CODICESCUOLA"].str.upper().str.contains(t, na=False) |
                            df["DESCRIZIONECOMUNE"].str.upper().str.contains(t, na=False) |
                            df["INDIRIZZOSCUOLA"].str.upper().str.contains(t, na=False)
                        )
                        df = df[mask]
                    
                    # Update Map
                    zoom = 4.5
                    if prov != "Tutte": zoom = 8.5
                    elif reg != "Tutte": zoom = 7.0
                    elif len(df) < 50: zoom = 9.0
                    
                    fig = create_school_map(df, height=550, zoom=zoom)
                    
                    # Update Table
                    res_df = df[avail].head(500)
                    info = f"Trovate **{fmt(len(df))}** scuole" + (" (limite 500 risultati in tabella)" if len(df) >= 500 else ".")
                    return fig, res_df, info

                inputs = [s_text, s_reg, s_prov, s_liv, s_tipo]
                btn_search.click(fn=run_search, inputs=inputs, outputs=[mp, tbl, search_info])
                s_text.submit(fn=run_search, inputs=inputs, outputs=[mp, tbl, search_info])
                s_reg.change(fn=run_search, inputs=inputs, outputs=[mp, tbl, search_info])
                s_prov.change(fn=run_search, inputs=inputs, outputs=[mp, tbl, search_info])
                s_liv.change(fn=run_search, inputs=inputs, outputs=[mp, tbl, search_info])
                s_tipo.change(fn=run_search, inputs=inputs, outputs=[mp, tbl, search_info])
            else:
                gr.Markdown("Dati non disponibili.")

        # ================================================================
        # TAB 2: PANORAMICA STATISTICHE
        # ================================================================
        with gr.Tab("📊 Statistiche Nazionali"):
            tot = len(schools)
            has_livello = "LIVELLO" in schools.columns if not schools.empty else False

            if has_livello:
                lv = schools["LIVELLO"].value_counts()
                gr.HTML(kpi([
                    ("Totale Scuole", fmt(tot), "#1e3a8a", "#3b82f6", "🏫"),
                    ("Infanzia", fmt(lv.get("Infanzia", 0)), "#059669", "#34d399", "💒"),
                    ("Primaria", fmt(lv.get("Primaria", 0)), "#d97706", "#fbbf24", "📚"),
                    ("Sec. I Grado", fmt(lv.get("Secondaria I Grado", 0)), "#7c3aed", "#a78bfa", "🏫"),
                    ("Sec. II Grado", fmt(lv.get("Secondaria II Grado", 0)), "#dc2626", "#f87171", "🎓"),
                ]))

                pyramid_data = pd.DataFrame({"Livello": ["Infanzia", "Primaria", "Sec. I Grado", "Sec. II Grado", "Post-secondaria"],
                                             "Scuole": [lv.get("Infanzia", 0), lv.get("Primaria", 0), lv.get("Secondaria I Grado", 0), lv.get("Secondaria II Grado", 0), lv.get("Post-secondaria / Altro", 0)]})
                fig_pyr = px.bar(pyramid_data, x="Scuole", y="Livello", orientation="h", color="Livello", color_discrete_sequence=["#34d399", "#fbbf24", "#a78bfa", "#f87171", "#94a3b8"], title="Struttura del Sistema Educativo Italiano")
                fig_pyr.update_layout(yaxis=dict(categoryorder="array", categoryarray=["Post-secondaria", "Sec. II Grado", "Sec. I Grado", "Primaria", "Infanzia"]), showlegend=False)
                sfig(fig_pyr, 350)
                
                with gr.Row():
                    gr.Plot(value=fig_pyr)
                    
                    if "TRIPARTITA" in schools.columns:
                        sec2 = schools[schools["LIVELLO"] == "Secondaria II Grado"]
                        tri = sec2["TRIPARTITA"].value_counts().reset_index()
                        tri.columns = ["Ramo", "Scuole"]
                        fig_tri = px.pie(tri, values="Scuole", names="Ramo", title="Sistema Tripartito — Sec. II Grado", color_discrete_sequence=["#3b82f6", "#10b981", "#f59e0b", "#8b5cf6", "#94a3b8"], hole=0.45)
                        sfig(fig_tri, 350)
                        gr.Plot(value=fig_tri)

        # ================================================================
        # TAB 3: INFRASTRUTTURE
        # ================================================================
        with gr.Tab("🏗️ Edilizia e Infrastrutture"):
            infra = load_infra()
            if not infra.empty:
                metrics = {"Mensa": "MENSA", "Palestra": "PALESTRA", "Piscina": "PISCINA", "Auditorium": "AUDITORIUM", "Aule Informatiche": "AULEINFORMATICHE"}
                res = []
                for label, col in metrics.items():
                    if col in infra.columns:
                        val = pd.to_numeric(infra[col], errors="coerce").fillna(0).apply(lambda x: 1 if x > 0 else 0).sum()
                        res.append({"Infrastruttura": label, "Scuole": val})
                
                if res:
                    idf = pd.DataFrame(res).sort_values("Scuole", ascending=False)
                    fig_inf = px.bar(idf, x="Scuole", y="Infrastruttura", orientation="h", color="Scuole", color_continuous_scale="Blues", title="Dotazione Infrastrutturale delle Scuole")
                    sfig(fig_inf, 500)
                    gr.Plot(value=fig_inf)

if __name__ == "__main__":
    app.launch(server_name="0.0.0.0", server_port=7860)
