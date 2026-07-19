"""
🏛️ Sistema Educativo Italiano — Explorer Nazionale
====================================================
63.844 scuole · 28 tipologie · 20 regioni · 111 province
Dall'Infanzia all'Università · Sistema Tripartito Completo
Fonti: MIM / Unica Scuola in Chiaro · MUR / USTAT Open Data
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
import json
import plotly.express as px
import plotly.graph_objects as go
from functools import lru_cache

# ── Theme & Constants ─────────────────────────────────────────────────────────
THEME = gr.themes.Soft(
    primary_hue="blue", secondary_hue="indigo", neutral_hue="slate",
    font=[gr.themes.GoogleFont("Inter"), "ui-sans-serif", "system-ui"],
)
REPO = "diatribe00/italian-schools-opendata"
HF = f"hf://datasets/{REPO}"

COLORS_6 = ["#3b82f6", "#10b981", "#f59e0b", "#ef4444", "#8b5cf6", "#ec4899"]
COLORS_20 = px.colors.qualitative.Vivid + px.colors.qualitative.Pastel

# ── Utility Functions ─────────────────────────────────────────────────────────
def fmt(n):
    if pd.isna(n) or n == 0: return "0"
    return f"{int(n):,}".replace(",", ".")

def safe_num(s):
    return pd.to_numeric(s, errors="coerce").fillna(0)

def sfig(fig, h=420):
    fig.update_layout(
        height=h, template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter", size=12),
        margin=dict(t=50, b=40, l=40, r=20),
    )
    return fig

def kpi(cards):
    html = []
    for t, v, c1, c2, ic in cards:
        html.append(f"""<div class="kpi-card" style="flex:1;min-width:130px;background:linear-gradient(135deg,{c1},{c2});
            padding:14px;border-radius:14px;color:white;text-align:center;
            box-shadow:0 4px 15px rgba(0,0,0,0.2);">
            <div style="font-size:.8em;opacity:.9;">{ic} {t}</div>
            <div style="font-size:1.8em;font-weight:800;line-height:1.1;">{v}</div></div>""")
    return f'<div style="display:flex;gap:10px;flex-wrap:wrap;justify-content:center;margin:10px 0;">{"".join(html)}</div>'

def safe_load(p):
    import os
    for loc in [p, f"backend/{p}", f"../{p}", f"../../{p}"]:
        if os.path.exists(loc):
            try: return pd.read_parquet(loc)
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

# ── Data Loaders ──────────────────────────────────────────────────────────────
@lru_cache(maxsize=1)
def load_schools():
    df = safe_load("data/scuola_in_chiaro/SIC_ANAGRAFE_COMPLETA.parquet")
    if not df.empty:
        df["LATITUDINE"] = pd.to_numeric(df["LATITUDINE"], errors="coerce")
        df["LONGITUDINE"] = pd.to_numeric(df["LONGITUDINE"], errors="coerce")
        c_centroids = df.groupby(['PROVINCIA_NOME', 'DESCRIZIONECOMUNE'])[['LATITUDINE', 'LONGITUDINE']].median().reset_index()
        df = df.merge(c_centroids, on=['PROVINCIA_NOME', 'DESCRIZIONECOMUNE'], suffixes=('', '_c'), how='left')
        df['LATITUDINE'] = df['LATITUDINE'].fillna(df['LATITUDINE_c'])
        df['LONGITUDINE'] = df['LONGITUDINE'].fillna(df['LONGITUDINE_c'])
        p_centroids = df.groupby('PROVINCIA_NOME')[['LATITUDINE', 'LONGITUDINE']].median().reset_index()
        df = df.merge(p_centroids, on='PROVINCIA_NOME', suffixes=('', '_p'), how='left')
        df['LATITUDINE'] = df['LATITUDINE'].fillna(df['LATITUDINE_p']).fillna(41.8919)
        df['LONGITUDINE'] = df['LONGITUDINE'].fillna(df['LONGITUDINE_p']).fillna(12.5113)
        df.drop(columns=['LATITUDINE_c', 'LONGITUDINE_c', 'LATITUDINE_p', 'LONGITUDINE_p'], inplace=True, errors='ignore')
        # Gestione label
        df["GESTIONE"] = np.where(df["SCUOLA_STATALE"] == "1", "Statale",
                         np.where(df["SCUOLA_PARITARIA"] == "1", "Paritaria", "Altra"))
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
def load_pathways():
    frames = []
    for s in ["STA", "PAR"]:
        d = safe_load(f"data/studenti/ALUSECGRADOIND{s}.parquet")
        if not d.empty: frames.append(d)
    if not frames: return pd.DataFrame()
    df = pd.concat(frames, ignore_index=True)
    for c in df.columns:
        if "ALUNNI" in c.upper(): df[c] = safe_num(df[c])
    return df

@lru_cache(maxsize=1)
def load_infra():
    return safe_load("data/edifici/EDIAMBFUNZSTA.parquet")

# ── CSS ───────────────────────────────────────────────────────────────────────
CSS = """
/* Base Container */
.gradio-container { max-width: 1400px !important; }

/* Tabs & Navigation */
.tab-nav { border-bottom: 2px solid #e2e8f0 !important; }
.tab-nav button { 
    font-size: 1.05em !important; 
    font-weight: 600 !important; 
    color: #64748b !important;
    transition: all 0.3s ease !important;
    border: none !important;
    padding: 12px 24px !important;
}
.tab-nav button.selected { 
    color: #1e3a8a !important; 
    border-bottom: 3px solid #3b82f6 !important; 
}
.tab-nav button:hover { 
    color: #3b82f6 !important; 
    background-color: #f8fafc !important; 
}

/* Premium KPI Cards */
.kpi-card {
    transition: transform 0.2s ease, box-shadow 0.2s ease !important;
}
.kpi-card:hover {
    transform: translateY(-4px) !important;
    box-shadow: 0 10px 25px rgba(0,0,0,0.3) !important;
}

/* Search Filters & Buttons */
button.primary {
    background: linear-gradient(135deg, #2563eb, #1e40af) !important;
    border: none !important;
    box-shadow: 0 4px 10px rgba(37, 99, 235, 0.3) !important;
    transition: all 0.2s ease !important;
}
button.primary:hover {
    transform: translateY(-2px) !important;
    box-shadow: 0 6px 15px rgba(37, 99, 235, 0.4) !important;
}

/* Dataframe & Tables */
.table-wrap {
    border-radius: 12px !important;
    overflow: hidden !important;
    box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1), 0 2px 4px -1px rgba(0, 0, 0, 0.06) !important;
}
td { padding: 12px 16px !important; }
tr:hover td { background-color: #f1f5f9 !important; transition: background-color 0.2s ease; }

/* Map Container */
.map-container {
    border-radius: 16px !important;
    overflow: hidden !important;
    border: 1px solid #e2e8f0 !important;
    box-shadow: 0 10px 15px -3px rgba(0, 0, 0, 0.1) !important;
}
#big_map { min-height: 800px !important; width: 100% !important; }
"""

# ── Build App ─────────────────────────────────────────────────────────────────
with gr.Blocks(theme=THEME, title="Sistema Educativo Italiano", css=CSS) as app:

    schools = load_schools()
    tot = len(schools) if not schools.empty else 0
    n_regioni = schools["REGIONE"].nunique() if not schools.empty else 0
    n_province = schools["PROVINCIA_NOME"].nunique() if not schools.empty else 0
    n_tipi = schools["TIPO_ISTRUZIONE"].nunique() if not schools.empty else 0

    gr.HTML(f"""<div style="text-align:center;padding:6px 0 6px 0;">
        <h1 style="color:#1e3a8a;margin:0;font-size:2.1em;">🏛️ Sistema Educativo Italiano — Explorer Nazionale</h1>
        <p style="color:#64748b;font-size:1.05em;margin:4px 0 0 0;">
            {fmt(tot)} scuole · {n_tipi} tipologie · {n_regioni} regioni · {n_province} province<br>
            <span style="font-size:.8em;">Fonti: MIM / Unica Scuola in Chiaro · MUR / USTAT Open Data</span>
        </p></div>""")
    
    with gr.Row():
        gr.Markdown("")
        btn_theme = gr.Button("🌓 Cambia Tema Interfaccia (Dark / Light)", size="sm", variant="secondary")
        gr.Markdown("")
    btn_theme.click(fn=None, js="""() => {
        document.body.classList.toggle('dark');
        const app = document.querySelector('gradio-app');
        if (app) app.classList.toggle('dark');
    }""")

    with gr.Tabs():

        # ================================================================
        # TAB 1: PANORAMICA NAZIONALE
        # ================================================================
        with gr.Tab("📊 Panoramica Nazionale"):
            has_livello = "LIVELLO" in schools.columns if not schools.empty else False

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
                # Education system pyramid
                if has_livello:
                    pyr_data = pd.DataFrame({
                        "Livello": ["Infanzia", "Primaria", "Ist. Comprensivo", "Sec. I Grado", "Sec. II Grado", "Post-secondaria"],
                        "Scuole": [n_inf, n_pri, n_comp, n_s1, n_s2, n_post],
                    })
                    fig_pyr = px.bar(pyr_data, x="Scuole", y="Livello", orientation="h",
                                     color="Livello", color_discrete_sequence=COLORS_6,
                                     title="Struttura del Sistema Educativo")
                    fig_pyr.update_layout(yaxis=dict(categoryorder="array",
                        categoryarray=["Post-secondaria", "Sec. II Grado", "Sec. I Grado",
                                       "Ist. Comprensivo", "Primaria", "Infanzia"]),
                        showlegend=False)
                    gr.Plot(value=sfig(fig_pyr, 380))

                # Gestione pie
                fig_gest = px.pie(values=[statali, paritarie, tot - statali - paritarie],
                                  names=["Statali", "Paritarie", "Altra Gestione"],
                                  title="Gestione: Statale vs Paritaria",
                                  color_discrete_sequence=["#3b82f6", "#f59e0b", "#94a3b8"], hole=0.45)
                gr.Plot(value=sfig(fig_gest, 380))

            # All 28 TIPO_ISTRUZIONE
            if "TIPO_ISTRUZIONE" in schools.columns:
                ti = schools["TIPO_ISTRUZIONE"].value_counts().reset_index()
                ti.columns = ["Tipo", "Scuole"]
                fig_ti = px.bar(ti.sort_values("Scuole"), x="Scuole", y="Tipo", orientation="h",
                                color="Scuole", color_continuous_scale="Viridis",
                                title=f"Tutte le {n_tipi} Tipologie di Scuola")
                fig_ti.update_layout(yaxis=dict(categoryorder="total ascending"))
                gr.Plot(value=sfig(fig_ti, 700))

            # Regione bar
            if "REGIONE" in schools.columns:
                reg = schools["REGIONE"].value_counts().reset_index()
                reg.columns = ["Regione", "Scuole"]
                fig_reg = px.bar(reg.sort_values("Scuole"), x="Scuole", y="Regione", orientation="h",
                                 color="Scuole", color_continuous_scale="Blues",
                                 title="Distribuzione Scuole per Regione")
                gr.Plot(value=sfig(fig_reg, 520))

            # Tripartita
            if "TRIPARTITA" in schools.columns:
                sec2 = schools[schools["LIVELLO"] == "Secondaria II Grado"]
                tri = sec2["TRIPARTITA"].value_counts().reset_index()
                tri.columns = ["Ramo", "Scuole"]
                fig_tri = px.pie(tri, values="Scuole", names="Ramo",
                                  title="Sistema Tripartito — Secondaria II Grado",
                                  color_discrete_sequence=COLORS_6, hole=0.45)
                gr.Plot(value=sfig(fig_tri, 400))

        # ================================================================
        # TAB 2: ESPLORA DATI (INTERACTIVE CHART BUILDER)
        # ================================================================
        with gr.Tab("📈 Esplora Dati"):
            gr.Markdown("### 🔬 Costruisci il Tuo Grafico")
            gr.Markdown("Scegli le dimensioni, il tipo di grafico e i filtri per esplorare liberamente i dati di tutte le 63.844 scuole italiane.")

            dim_choices = ["REGIONE", "PROVINCIA_NOME", "LIVELLO", "TIPO_ISTRUZIONE", "TRIPARTITA", "GESTIONE"]
            chart_types = ["Barre Orizzontali", "Barre Verticali", "Torta (Pie)", "Treemap", "Sunburst", "Heatmap"]

            with gr.Row():
                with gr.Column(scale=2):
                    dd_dim = gr.Dropdown(choices=dim_choices, value="REGIONE", label="📊 Dimensione Principale (Asse)")
                with gr.Column(scale=2):
                    dd_chart = gr.Dropdown(choices=chart_types, value="Barre Orizzontali", label="📈 Tipo di Grafico")
                with gr.Column(scale=2):
                    dd_color = gr.Dropdown(choices=["Nessuno"] + dim_choices, value="Nessuno", label="🎨 Raggruppa per (Colore)")

            with gr.Row():
                with gr.Column(scale=2):
                    filt_regione = gr.Dropdown(
                        choices=["Tutte"] + sorted(schools["REGIONE"].dropna().unique().tolist()) if not schools.empty and "REGIONE" in schools.columns else ["Tutte"],
                        value="Tutte", label="🗺️ Filtra Regione")
                with gr.Column(scale=2):
                    filt_livello = gr.Dropdown(
                        choices=["Tutti"] + sorted(schools["LIVELLO"].dropna().unique().tolist()) if not schools.empty and "LIVELLO" in schools.columns else ["Tutti"],
                        value="Tutti", label="🎓 Filtra Livello")
                with gr.Column(scale=2):
                    filt_gestione = gr.Dropdown(
                        choices=["Tutte", "Statale", "Paritaria", "Altra"],
                        value="Tutte", label="🏛️ Filtra Gestione")

            btn_build = gr.Button("🚀 Genera Grafico", variant="primary", size="lg")
            chart_info = gr.Markdown()
            chart_out = gr.Plot()

            def build_chart(dim, chart_type, color_dim, f_reg, f_liv, f_gest):
                df = load_schools()
                if df.empty:
                    return "Dati non disponibili.", None

                # Apply filters
                if f_reg != "Tutte" and "REGIONE" in df.columns:
                    df = df[df["REGIONE"] == f_reg]
                if f_liv != "Tutti" and "LIVELLO" in df.columns:
                    df = df[df["LIVELLO"] == f_liv]
                if f_gest != "Tutte" and "GESTIONE" in df.columns:
                    df = df[df["GESTIONE"] == f_gest]

                n = len(df)
                if n == 0:
                    return "Nessuna scuola corrisponde ai filtri.", None

                color_col = color_dim if color_dim != "Nessuno" and color_dim in df.columns else None

                # Build aggregation
                if color_col and color_col != dim:
                    agg = df.groupby([dim, color_col]).size().reset_index(name="Scuole")
                else:
                    agg = df.groupby(dim).size().reset_index(name="Scuole")
                    color_col = None

                title = f"{dim.replace('_', ' ').title()} — {fmt(n)} scuole"

                try:
                    if chart_type == "Barre Orizzontali":
                        fig = px.bar(agg.sort_values("Scuole"), x="Scuole", y=dim, orientation="h",
                                     color=color_col if color_col else "Scuole",
                                     color_continuous_scale="Viridis" if not color_col else None,
                                     color_discrete_sequence=COLORS_20 if color_col else None,
                                     title=title)
                        fig.update_layout(yaxis=dict(categoryorder="total ascending"))
                        h = max(400, min(900, len(agg[dim].unique()) * 28))

                    elif chart_type == "Barre Verticali":
                        fig = px.bar(agg.sort_values("Scuole", ascending=False), x=dim, y="Scuole",
                                     color=color_col if color_col else "Scuole",
                                     color_continuous_scale="Viridis" if not color_col else None,
                                     color_discrete_sequence=COLORS_20 if color_col else None,
                                     title=title)
                        fig.update_layout(xaxis=dict(categoryorder="total descending"))
                        h = 500

                    elif chart_type == "Torta (Pie)":
                        # For pie, use only top-level agg (no color grouping)
                        agg_pie = df.groupby(dim).size().reset_index(name="Scuole")
                        fig = px.pie(agg_pie, values="Scuole", names=dim, title=title,
                                     color_discrete_sequence=COLORS_20, hole=0.4)
                        h = 500

                    elif chart_type == "Treemap":
                        path_cols = [dim]
                        if color_col and color_col != dim:
                            path_cols = [color_col, dim]
                        tm = df.copy()
                        tm["_count"] = 1
                        fig = px.treemap(tm, path=path_cols, values="_count", title=title,
                                         color_discrete_sequence=COLORS_20)
                        h = 600

                    elif chart_type == "Sunburst":
                        path_cols = [dim]
                        if color_col and color_col != dim:
                            path_cols = [color_col, dim]
                        sb = df.copy()
                        sb["_count"] = 1
                        fig = px.sunburst(sb, path=path_cols, values="_count", title=title,
                                          color_discrete_sequence=COLORS_20)
                        h = 600

                    elif chart_type == "Heatmap":
                        if color_col and color_col != dim:
                            heat = df.groupby([dim, color_col]).size().reset_index(name="Scuole")
                            pivot = heat.pivot_table(index=dim, columns=color_col, values="Scuole", fill_value=0)
                            fig = px.imshow(pivot, title=title, color_continuous_scale="Blues",
                                            aspect="auto")
                            h = max(400, min(900, len(pivot) * 25))
                        else:
                            return "⚠️ Per la Heatmap, seleziona una dimensione di raggruppamento diversa dalla dimensione principale.", None
                    else:
                        return "Tipo di grafico non supportato.", None

                    fig = sfig(fig, h)
                    return f"**{fmt(n)}** scuole visualizzate · Dimensione: **{dim}**" + (f" · Colore: **{color_col}**" if color_col else ""), fig

                except Exception as e:
                    return f"Errore nella generazione: {str(e)}", None

            btn_build.click(fn=build_chart,
                           inputs=[dd_dim, dd_chart, dd_color, filt_regione, filt_livello, filt_gestione],
                           outputs=[chart_info, chart_out])

        # ================================================================
        # TAB 3: MAPPA INTERATTIVA
        # ================================================================
        with gr.Tab("🗺️ Mappa Interattiva"):
            gr.Markdown("### Esplora tutte le scuole italiane sulla mappa")
            gr.Markdown("Filtra per livello, regione, tipo di gestione e tipologia. Visualizzazione completa senza limiti di cap o filtri nascosti.")

            map_livelli = ["Tutti"] + (sorted(schools["LIVELLO"].dropna().unique().tolist()) if not schools.empty and "LIVELLO" in schools.columns else [])
            map_regioni = ["Tutte"] + (sorted(schools["REGIONE"].dropna().unique().tolist()) if not schools.empty and "REGIONE" in schools.columns else [])
            map_gestioni = ["Tutte", "Statale", "Paritaria"]
            map_tipi = ["Tutti"] + (sorted(schools["TIPO_ISTRUZIONE"].dropna().unique().tolist()) if not schools.empty and "TIPO_ISTRUZIONE" in schools.columns else [])

            with gr.Row():
                m_lv = gr.Dropdown(choices=map_livelli, value="Tutti", label="Livello Educativo")
                m_rg = gr.Dropdown(choices=map_regioni, value="Tutte", label="Regione")
                m_ge = gr.Dropdown(choices=map_gestioni, value="Tutte", label="Gestione")
                m_ti = gr.Dropdown(choices=map_tipi, value="Tutti", label="Tipo Istruzione")
                m_th = gr.Dropdown(choices=["🌙 Scura (Dark)", "☀️ Chiara (Light)", "🗺️ Stradale (OpenStreetMap)"], value="🌙 Scura (Dark)", label="Stile Mappa")

            btn_map = gr.Button("🗺️ Aggiorna Mappa", variant="primary")
            map_info = gr.Markdown()
            map_plot = gr.Plot(elem_id="big_map")

            def update_map(livello, regione, gestione, tipo, stile_mappa):
                df = load_schools()
                if df.empty:
                    return "Dati non disponibili.", None

                if livello != "Tutti" and "LIVELLO" in df.columns:
                    df = df[df["LIVELLO"] == livello]
                if regione != "Tutte" and "REGIONE" in df.columns:
                    df = df[df["REGIONE"] == regione]
                if gestione != "Tutte" and "GESTIONE" in df.columns:
                    df = df[df["GESTIONE"] == gestione]
                if tipo != "Tutti" and "TIPO_ISTRUZIONE" in df.columns:
                    df = df[df["TIPO_ISTRUZIONE"] == tipo]

                total_n = len(df)
                pf = df.copy()
                if pf.empty:
                    return "Nessuna scuola trovata.", None

                color_col = "LIVELLO" if "LIVELLO" in pf.columns else None
                import plotly.graph_objects as go
                fig = go.Figure()
                
                # Determine groupings
                group_col = color_col if color_col else "TIPO_ISTRUZIONE"
                
                # Add traces manually per category
                for group_val in pf[group_col].dropna().unique():
                    df_sub = pf[pf[group_col] == group_val]
                    
                    # Format hover text manually
                    hovertext = df_sub["DENOMINAZIONESCUOLA"] + "<br>" + df_sub["DESCRIZIONECOMUNE"] + " (" + df_sub["PROVINCIA_NOME"] + ")"
                    
                    fig.add_trace(go.Scattermap(
                        lat=df_sub["LATITUDINE"],
                        lon=df_sub["LONGITUDINE"],
                        mode='markers',
                        marker=dict(
                            size=6,
                            opacity=0.8
                        ),
                        text=hovertext,
                        hoverinfo='text',
                        name=group_val
                    ))
                    
                zoom_lvl = 7 if regione != "Tutte" else 5
                
                mb_style = "carto-darkmatter"
                template_style = "plotly_dark"
                leg_bg = "rgba(0,0,0,0.6)"
                leg_font = dict(color="white")
                
                if "Chiara" in stile_mappa:
                    mb_style = "carto-positron"
                    template_style = "plotly_white"
                    leg_bg = "rgba(255,255,255,0.8)"
                    leg_font = dict(color="black")
                elif "Stradale" in stile_mappa:
                    mb_style = "open-street-map"
                    template_style = "plotly_white"
                    leg_bg = "rgba(255,255,255,0.8)"
                    leg_font = dict(color="black")
                
                fig.update_layout(
                    template=template_style,
                    map=dict(
                        style=mb_style,
                        center={"lat": pf["LATITUDINE"].median(), "lon": pf["LONGITUDINE"].median()},
                        zoom=zoom_lvl
                    ),
                    mapbox=dict(
                        style=mb_style,
                        center={"lat": pf["LATITUDINE"].median(), "lon": pf["LONGITUDINE"].median()},
                        zoom=zoom_lvl
                    ),
                    margin=dict(r=0, t=0, l=0, b=0),
                    height=800,
                    legend=dict(yanchor="top", y=.99, xanchor="left", x=.01,
                                bgcolor=leg_bg, font=leg_font)
                )

                info = f"**{fmt(total_n)}** scuole visualizzate (100% completezza)"
                return info, fig

            btn_map.click(fn=update_map, inputs=[m_lv, m_rg, m_ge, m_ti, m_th], outputs=[map_info, map_plot])
            app.load(fn=update_map, inputs=[m_lv, m_rg, m_ge, m_ti, m_th], outputs=[map_info, map_plot])

        # ================================================================
        # TAB 4: RICERCA SCUOLE
        # ================================================================
        with gr.Tab("🔍 Cerca Scuole"):
            gr.Markdown("### Il Motore di Ricerca del Sistema Educativo Italiano")
            gr.Markdown("Cerca per nome, codice meccanografico, indirizzo, o filtra per territorio, livello e tipologia.")

            cols = ["CODICESCUOLA", "LINK_SIC", "DENOMINAZIONESCUOLA", "LIVELLO",
                    "TIPO_ISTRUZIONE", "INDIRIZZOSCUOLA", "DESCRIZIONECOMUNE", "PROVINCIA_NOME",
                    "REGIONE", "GESTIONE"]

            search_regioni = ["Tutte"] + (sorted(schools["REGIONE"].dropna().unique().tolist()) if not schools.empty and "REGIONE" in schools.columns else [])
            search_province = ["Tutte"] + (sorted(schools["PROVINCIA_NOME"].dropna().unique().tolist()) if not schools.empty and "PROVINCIA_NOME" in schools.columns else [])
            search_livelli = ["Tutti"] + (sorted(schools["LIVELLO"].dropna().unique().tolist()) if not schools.empty and "LIVELLO" in schools.columns else [])
            search_tipi = ["Tutti"] + (sorted(schools["TIPO_ISTRUZIONE"].dropna().unique().tolist()) if not schools.empty and "TIPO_ISTRUZIONE" in schools.columns else [])

            with gr.Row():
                with gr.Column(scale=3):
                    s_text = gr.Textbox(label="Testo Libero (Nome, Codice, Indirizzo)", placeholder="Es: Liceo Scientifico, RMPS12000G, Roma")
                with gr.Column(scale=2):
                    s_reg = gr.Dropdown(choices=search_regioni, value="Tutte", label="Regione")
                with gr.Column(scale=2):
                    s_prov = gr.Dropdown(choices=search_province, value="Tutte", label="Provincia")

            with gr.Row():
                with gr.Column(scale=2):
                    s_liv = gr.Dropdown(choices=search_livelli, value="Tutti", label="Livello")
                with gr.Column(scale=2):
                    s_tipo = gr.Dropdown(choices=search_tipi, value="Tutti", label="Tipo Istruzione")
                with gr.Column(scale=2):
                    btn_search = gr.Button("🔍 Cerca Scuole", variant="primary")

            search_info = gr.Markdown()
            tbl = gr.Dataframe(interactive=False, wrap=True)

            def run_search(t, reg, prov, liv, tipo):
                raw = load_schools()
                if raw.empty:
                    return pd.DataFrame(), "Dati non disponibili o in caricamento."
                df = raw.copy()
                if "LINK_SIC" not in df.columns and "CODICESCUOLA" in df.columns:
                    df["LINK_SIC"] = df["CODICESCUOLA"].apply(
                        lambda c: f'<a href="https://unica.istruzione.gov.it/cercalatuascuola/istituti/{c}/scuola" target="_blank" style="color:#2563eb;font-weight:600;">Apri Scheda ↗️</a>'
                    )
                avail = [c for c in cols if c in df.columns]
                df = df[avail]
                if reg != "Tutte" and "REGIONE" in df.columns:
                    df = df[df["REGIONE"] == reg]
                if prov != "Tutte" and "PROVINCIA_NOME" in df.columns:
                    df = df[df["PROVINCIA_NOME"] == prov]
                if liv != "Tutti" and "LIVELLO" in df.columns:
                    df = df[df["LIVELLO"] == liv]
                if tipo != "Tutti" and "TIPO_ISTRUZIONE" in df.columns:
                    df = df[df["TIPO_ISTRUZIONE"] == tipo]
                if t and len(t) >= 2:
                    t_up = t.upper()
                    mask = df.apply(lambda r: t_up in " ".join(str(v).upper() for v in r.values), axis=1)
                    df = df[mask]
                return df, f"Trovate **{fmt(len(df))}** scuole."

            btn_search.click(fn=run_search, inputs=[s_text, s_reg, s_prov, s_liv, s_tipo], outputs=[tbl, search_info])
            s_text.submit(fn=run_search, inputs=[s_text, s_reg, s_prov, s_liv, s_tipo], outputs=[tbl, search_info])
            app.load(fn=run_search, inputs=[s_text, s_reg, s_prov, s_liv, s_tipo], outputs=[tbl, search_info])

        # ================================================================
        # TAB 5: UNIVERSITÀ & INFRASTRUTTURE
        # ================================================================
        with gr.Tab("🏛️ Università & Infrastrutture"):
            # ── MUR Section ──
            gr.Markdown("""### 🎓 Dati Universitari (MUR)
            Fonte: [USTAT Open Data](https://ustat.mur.gov.it/opendata/) — Ministero dell'Università e della Ricerca""")

            iscritti = safe_load("data/mur/2025-contribuzione-e-interventi-atenei__2025_Iscritti_atenei.parquet")
            if not iscritti.empty and "ISCRITTI_LAUREA" in iscritti.columns:
                iscritti["ISCRITTI_LAUREA"] = safe_num(iscritti["ISCRITTI_LAUREA"])
                top_at = iscritti.groupby("NOME_ATENEO")["ISCRITTI_LAUREA"].sum().reset_index()
                top_at = top_at.sort_values("ISCRITTI_LAUREA", ascending=False).head(20)

                tot_isc = int(iscritti["ISCRITTI_LAUREA"].sum())
                n_atenei = iscritti["NOME_ATENEO"].nunique()
                gr.HTML(kpi([
                    ("Iscritti Laurea", fmt(tot_isc), "#1e3a8a", "#3b82f6", "🎓"),
                    ("Atenei", str(n_atenei), "#7c3aed", "#a78bfa", "🏛️"),
                ]))

                fig_isc = px.bar(top_at.sort_values("ISCRITTI_LAUREA"), x="ISCRITTI_LAUREA", y="NOME_ATENEO",
                                 orientation="h", title="Top 20 Atenei per Iscritti ai Corsi di Laurea",
                                 color="ISCRITTI_LAUREA", color_continuous_scale="Blues")
                gr.Plot(value=sfig(fig_isc, 550))

            abbandoni = safe_load("data/mur/analisi-dati-e-indicatori__Tasso_di_abbandono.parquet")
            if not abbandoni.empty and "TASSO_ABBANDONO_TRA_1_E_2_ANNO" in abbandoni.columns:
                abbandoni["TASSO_ABBANDONO_TRA_1_E_2_ANNO"] = safe_num(abbandoni["TASSO_ABBANDONO_TRA_1_E_2_ANNO"])
                abb = abbandoni.groupby("ANNO_ACCADEMICO")["TASSO_ABBANDONO_TRA_1_E_2_ANNO"].mean().reset_index()
                fig_abb = px.line(abb, x="ANNO_ACCADEMICO", y="TASSO_ABBANDONO_TRA_1_E_2_ANNO",
                                  title="Tasso di Abbandono Universitario Nazionale (Media %)",
                                  markers=True, color_discrete_sequence=["#ef4444"])
                gr.Plot(value=sfig(fig_abb, 400))

            # ── Edilizia Section ──
            gr.Markdown("---")
            gr.Markdown("### 🏗️ Edilizia Scolastica e Infrastrutture")

            infra = load_infra()
            if not infra.empty:
                metrics = {
                    "Mensa": "MENSA", "Palestra": "PALESTRA", "Piscina": "PISCINA",
                    "Auditorium": "AUDITORIUM", "Aule Informatiche": "AULEINFORMATICHE",
                }
                res = []
                for label, col in metrics.items():
                    if col in infra.columns:
                        val = pd.to_numeric(infra[col], errors="coerce").fillna(0).apply(lambda x: 1 if x > 0 else 0).sum()
                        res.append({"Infrastruttura": label, "Scuole": int(val)})

                if res:
                    idf = pd.DataFrame(res).sort_values("Scuole", ascending=False)
                    fig_inf = px.bar(idf, x="Scuole", y="Infrastruttura", orientation="h",
                                     color="Scuole", color_continuous_scale="Greens",
                                     title="Dotazione Infrastrutturale delle Scuole Statali")
                    gr.Plot(value=sfig(fig_inf, 400))

                    # Pie chart of the same data
                    fig_inf_pie = px.pie(idf, values="Scuole", names="Infrastruttura",
                                         title="Proporzione Infrastrutture Scolastiche",
                                         color_discrete_sequence=COLORS_6, hole=0.4)
                    gr.Plot(value=sfig(fig_inf_pie, 400))
            else:
                gr.Markdown("Dati edilizia non disponibili.")

            # ── Studenti & Cittadinanza ──
            gr.Markdown("---")
            gr.Markdown("### 👦 Studenti e Cittadinanza")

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
                                      title="Dettaglio Studenti Stranieri",
                                      color_discrete_sequence=["#a78bfa", "#f59e0b"], hole=0.45)
                    gr.Plot(value=sfig(fig_stra, 400))
            else:
                gr.Markdown("Dati cittadinanza non disponibili.")

if __name__ == "__main__":
    app.launch(server_name="0.0.0.0", server_port=7860)
