import os
"""
Rebuild SIC dataset v2 — merges:
  1. Scuola in Chiaro (UNICA) API dump  (56 232 records)
  2. MIM Open Data 2026/27  — STAT      (50 273)
  3. MIM Open Data 2026/27  — PAR       (11 331)
  4. MIM Open Data 2026/27  — AUT STAT  ( 1 178)  Province Autonome
  5. MIM Open Data 2026/27  — AUT PAR   (    68)  Province Autonome

Produces a single de-duplicated Parquet with ~65k schools.
"""
import json, glob, os, sys
import pandas as pd
import numpy as np
from datetime import datetime, timezone

# ============================================================================
# COMPLETE TYPE CODE MAPPING  (SIC 2-letter codes)
# ============================================================================

CODE_MAP = {
    # Infanzia
    "AA": ("Scuola dell'Infanzia", "Infanzia"),
    # Primaria
    "EE": ("Scuola Primaria", "Primaria"),
    # Secondaria I Grado
    "MM": ("Scuola Sec. di I Grado", "Secondaria I Grado"),
    # Licei
    "PC": ("Liceo Classico", "Secondaria II Grado"),
    "PS": ("Liceo Scientifico", "Secondaria II Grado"),
    "PM": ("Liceo delle Scienze Umane", "Secondaria II Grado"),
    "PL": ("Liceo Linguistico", "Secondaria II Grado"),
    "PQ": ("Liceo delle Scienze Umane", "Secondaria II Grado"),
    "SD": ("Liceo Artistico", "Secondaria II Grado"),
    "SL": ("Liceo Artistico", "Secondaria II Grado"),
    # Istituti Tecnici
    "TD": ("Istituto Tecnico Economico", "Secondaria II Grado"),
    "TF": ("Istituto Tecnico Tecnologico", "Secondaria II Grado"),
    "TL": ("Istituto Tecnico (Geometri)", "Secondaria II Grado"),
    "TA": ("Istituto Tecnico Agrario", "Secondaria II Grado"),
    "TN": ("Istituto Tecnico Nautico", "Secondaria II Grado"),
    "TH": ("Istituto Tecnico Turistico", "Secondaria II Grado"),
    "TB": ("Istituto Tecnico", "Secondaria II Grado"),
    "TE": ("Istituto Tecnico", "Secondaria II Grado"),
    # Istituti Professionali
    "RI": ("Ist. Professionale Industria e Artigianato", "Secondaria II Grado"),
    "RC": ("Ist. Professionale Servizi Enogastronomici", "Secondaria II Grado"),
    "RA": ("Ist. Professionale Agrario", "Secondaria II Grado"),
    "RH": ("Ist. Professionale Servizi Socio-Sanitari", "Secondaria II Grado"),
    "RF": ("Ist. Professionale Servizi Commerciali", "Secondaria II Grado"),
    "RV": ("Ist. Professionale", "Secondaria II Grado"),
    "RS": ("Ist. Professionale", "Secondaria II Grado"),
    "RE": ("Ist. Professionale", "Secondaria II Grado"),
    "RM": ("Ist. Professionale", "Secondaria II Grado"),
    "IP": ("Ist. Professionale", "Secondaria II Grado"),
    # Formazione Professionale
    "CF": ("Centro Formazione Professionale (IeFP)", "Secondaria II Grado"),
    # Convitti / Educandati
    "VC": ("Convitto Nazionale", "Post-secondaria / Altro"),
    "VE": ("Educandato Statale", "Post-secondaria / Altro"),
    # Generic secondary
    "SS": ("Scuola Sec. di II Grado (Altro)", "Secondaria II Grado"),
}

# Tripartite grouping
TRIPARTITE = {
    "Liceo Classico": "Licei",
    "Liceo Scientifico": "Licei",
    "Liceo delle Scienze Umane": "Licei",
    "Liceo Linguistico": "Licei",
    "Liceo Artistico": "Licei",
    "Istituto Tecnico Economico": "Istituti Tecnici",
    "Istituto Tecnico Tecnologico": "Istituti Tecnici",
    "Istituto Tecnico (Geometri)": "Istituti Tecnici",
    "Istituto Tecnico Agrario": "Istituti Tecnici",
    "Istituto Tecnico Nautico": "Istituti Tecnici",
    "Istituto Tecnico Turistico": "Istituti Tecnici",
    "Istituto Tecnico": "Istituti Tecnici",
    "Istituto Tecnico Aeronautico": "Istituti Tecnici",
    "Ist. Professionale Industria e Artigianato": "Istituti Professionali",
    "Ist. Professionale Servizi Enogastronomici": "Istituti Professionali",
    "Ist. Professionale Agrario": "Istituti Professionali",
    "Ist. Professionale Servizi Socio-Sanitari": "Istituti Professionali",
    "Ist. Professionale Servizi Commerciali": "Istituti Professionali",
    "Ist. Professionale": "Istituti Professionali",
    "Ist. Professionale Regionale": "Istituti Professionali",
    "Centro Formazione Professionale (IeFP)": "Formazione Professionale",
    "Scuola Sec. di II Grado (Altro)": "Altro",
}

# ============================================================================
# PROVINCE → REGION MAPPING (all 107+ Italian provinces)
# ============================================================================

PROV_TO_REGION = {
    "AGRIGENTO":"Sicilia","ALESSANDRIA":"Piemonte","ANCONA":"Marche","AOSTA":"Valle d'Aosta",
    "AREZZO":"Toscana","ASCOLI PICENO":"Marche","ASTI":"Piemonte","AVELLINO":"Campania",
    "BARI":"Puglia","BARLETTA-ANDRIA-TRANI":"Puglia","BELLUNO":"Veneto","BENEVENTO":"Campania",
    "BERGAMO":"Lombardia","BIELLA":"Piemonte","BOLOGNA":"Emilia-Romagna","BOLZANO":"Trentino-Alto Adige",
    "BRESCIA":"Lombardia","BRINDISI":"Puglia","CAGLIARI":"Sardegna","CALTANISSETTA":"Sicilia",
    "CAMPOBASSO":"Molise","CASERTA":"Campania","CATANIA":"Sicilia","CATANZARO":"Calabria",
    "CHIETI":"Abruzzo","COMO":"Lombardia","COSENZA":"Calabria","CREMONA":"Lombardia",
    "CROTONE":"Calabria","CUNEO":"Piemonte","ENNA":"Sicilia","FERMO":"Marche",
    "FERRARA":"Emilia-Romagna","FIRENZE":"Toscana","FOGGIA":"Puglia","FORLI'-CESENA":"Emilia-Romagna",
    "FROSINONE":"Lazio","GENOVA":"Liguria","GORIZIA":"Friuli-Venezia Giulia","GROSSETO":"Toscana",
    "IMPERIA":"Liguria","ISERNIA":"Molise","L'AQUILA":"Abruzzo","LA SPEZIA":"Liguria",
    "LATINA":"Lazio","LECCE":"Puglia","LECCO":"Lombardia","LIVORNO":"Toscana",
    "LODI":"Lombardia","LUCCA":"Toscana","MACERATA":"Marche","MANTOVA":"Lombardia",
    "MASSA-CARRARA":"Toscana","MATERA":"Basilicata","MESSINA":"Sicilia","MILANO":"Lombardia",
    "MODENA":"Emilia-Romagna","MONZA E DELLA BRIANZA":"Lombardia","NAPOLI":"Campania",
    "NOVARA":"Piemonte","NUORO":"Sardegna","ORISTANO":"Sardegna","PADOVA":"Veneto",
    "PALERMO":"Sicilia","PARMA":"Emilia-Romagna","PAVIA":"Lombardia","PERUGIA":"Umbria",
    "PESARO E URBINO":"Marche","PESCARA":"Abruzzo","PIACENZA":"Emilia-Romagna","PISA":"Toscana",
    "PISTOIA":"Toscana","PORDENONE":"Friuli-Venezia Giulia","POTENZA":"Basilicata","PRATO":"Toscana",
    "RAGUSA":"Sicilia","RAVENNA":"Emilia-Romagna","REGGIO CALABRIA":"Calabria",
    "REGGIO EMILIA":"Emilia-Romagna","RIETI":"Lazio","RIMINI":"Emilia-Romagna","ROMA":"Lazio",
    "ROVIGO":"Veneto","SALERNO":"Campania","SASSARI":"Sardegna","SAVONA":"Liguria",
    "SIENA":"Toscana","SIRACUSA":"Sicilia","SONDRIO":"Lombardia","SUD SARDEGNA":"Sardegna",
    "TARANTO":"Puglia","TERAMO":"Abruzzo","TERNI":"Umbria","TORINO":"Piemonte",
    "TRAPANI":"Sicilia","TRENTO":"Trentino-Alto Adige","TREVISO":"Veneto","TRIESTE":"Friuli-Venezia Giulia",
    "UDINE":"Friuli-Venezia Giulia","VARESE":"Lombardia","VENEZIA":"Veneto",
    "VERBANO-CUSIO-OSSOLA":"Piemonte","VERCELLI":"Piemonte","VERONA":"Veneto",
    "VIBO VALENTIA":"Calabria","VICENZA":"Veneto","VITERBO":"Lazio",
    # Sardinia old province names
    "SULCIS IGLESIENTE":"Sardegna", "MEDIO CAMPIDANO":"Sardegna",
    "OGLIASTRA":"Sardegna", "GALLURA NORD-EST SARDEGNA":"Sardegna",
}

# ============================================================================
# COMPLETE MIM TYPE MAPPING (covers ALL 50+ type descriptions)
# ============================================================================

MIM_TYPE_MAP = {
    # --- Infanzia ---
    "SCUOLA INFANZIA": ("Scuola dell'Infanzia", "Infanzia", None),
    "SCUOLA INFANZIA NON STATALE": ("Scuola dell'Infanzia", "Infanzia", None),
    # --- Primaria ---
    "SCUOLA PRIMARIA": ("Scuola Primaria", "Primaria", None),
    "SCUOLA PRIMARIA NON STATALE": ("Scuola Primaria", "Primaria", None),
    # --- Secondaria I Grado ---
    "SCUOLA PRIMO GRADO": ("Scuola Sec. di I Grado", "Secondaria I Grado", None),
    "SCUOLA SEC. PRIMO GRADO NON STATALE": ("Scuola Sec. di I Grado", "Secondaria I Grado", None),
    # --- Secondaria II Grado (Non Statale generic) ---
    "SCUOLA SEC. SECONDO GRADO NON STATALE": ("Scuola Sec. di II Grado (Altro)", "Secondaria II Grado", "Altro"),
    # --- Licei ---
    "LICEO ARTISTICO": ("Liceo Artistico", "Secondaria II Grado", "Licei"),
    "LICEO SCIENTIFICO": ("Liceo Scientifico", "Secondaria II Grado", "Licei"),
    "LICEO CLASSICO": ("Liceo Classico", "Secondaria II Grado", "Licei"),
    "LICEO LINGUISTICO": ("Liceo Linguistico", "Secondaria II Grado", "Licei"),
    "ISTITUTO MAGISTRALE": ("Liceo delle Scienze Umane", "Secondaria II Grado", "Licei"),
    "SCUOLA MAGISTRALE": ("Liceo delle Scienze Umane", "Secondaria II Grado", "Licei"),
    "ISTITUTO D'ARTE": ("Liceo Artistico", "Secondaria II Grado", "Licei"),
    # --- Istituti Tecnici ---
    "ISTITUTO TECNICO COMMERCIALE": ("Istituto Tecnico Economico", "Secondaria II Grado", "Istituti Tecnici"),
    "IST TECNICO COMMERCIALE": ("Istituto Tecnico Economico", "Secondaria II Grado", "Istituti Tecnici"),
    "ISTITUTO TECNICO INDUSTRIALE": ("Istituto Tecnico Tecnologico", "Secondaria II Grado", "Istituti Tecnici"),
    "ISTITUTO TECNICO PER GEOMETRI": ("Istituto Tecnico (Geometri)", "Secondaria II Grado", "Istituti Tecnici"),
    "ISTITUTO TECNICO AGRARIO": ("Istituto Tecnico Agrario", "Secondaria II Grado", "Istituti Tecnici"),
    "ISTITUTO TECNICO NAUTICO": ("Istituto Tecnico Nautico", "Secondaria II Grado", "Istituti Tecnici"),
    "ISTITUTO TECNICO PER IL TURISMO": ("Istituto Tecnico Turistico", "Secondaria II Grado", "Istituti Tecnici"),
    "ISTITUTO TECNICO AERONAUTICO": ("Istituto Tecnico Aeronautico", "Secondaria II Grado", "Istituti Tecnici"),
    "IST TEC COMMERCIALE E PER GEOMETRI": ("Istituto Tecnico Economico", "Secondaria II Grado", "Istituti Tecnici"),
    "IST TECNICO ECONOMICO E TECNOLOGICO": ("Istituto Tecnico Economico", "Secondaria II Grado", "Istituti Tecnici"),
    "ISTITUTO TECNICO PER ATTIVITA' SOCIALI (GIA' ITF)": ("Istituto Tecnico", "Secondaria II Grado", "Istituti Tecnici"),
    # --- Istituti Professionali ---
    "IST PROF PER I SERVIZI ALBERGHIERI E RISTORAZIONE": ("Ist. Professionale Servizi Enogastronomici", "Secondaria II Grado", "Istituti Professionali"),
    "IST PROF ALBERGHIERO": ("Ist. Professionale Servizi Enogastronomici", "Secondaria II Grado", "Istituti Professionali"),
    "IST PROF INDUSTRIA E ARTIGIANATO": ("Ist. Professionale Industria e Artigianato", "Secondaria II Grado", "Istituti Professionali"),
    "IST PROF INDUSTRIA E ARTIGIANATO PER SORDOMUTI": ("Ist. Professionale Industria e Artigianato", "Secondaria II Grado", "Istituti Professionali"),
    "IST PROF INDUSTRIA E ARTIGIANATO PER CIECHI": ("Ist. Professionale Industria e Artigianato", "Secondaria II Grado", "Istituti Professionali"),
    "IST PROF INDUSTRIA E ATTIVITA' MARINARE": ("Ist. Professionale Industria e Artigianato", "Secondaria II Grado", "Istituti Professionali"),
    "IST PROF PER I SERVIZI COMMERCIALI E TURISTICI": ("Ist. Professionale Servizi Commerciali", "Secondaria II Grado", "Istituti Professionali"),
    "IST PROF PER I SERVIZI COMMERCIALI": ("Ist. Professionale Servizi Commerciali", "Secondaria II Grado", "Istituti Professionali"),
    "IST PROF PER I SERVIZI COMM TUR E DELLA PUBB": ("Ist. Professionale Servizi Commerciali", "Secondaria II Grado", "Istituti Professionali"),
    "IST PROF PER I SERVIZI COMMERCIALI E TUR": ("Ist. Professionale Servizi Commerciali", "Secondaria II Grado", "Istituti Professionali"),
    "IST PROF PER I SERVIZI TURISTICI": ("Ist. Professionale Servizi Commerciali", "Secondaria II Grado", "Istituti Professionali"),
    "IST PROF PER I SERVIZI PUBBLICITARI": ("Ist. Professionale Servizi Commerciali", "Secondaria II Grado", "Istituti Professionali"),
    "IST PROF PER L'AGRICOLTURA E L'AMBIENTE": ("Ist. Professionale Agrario", "Secondaria II Grado", "Istituti Professionali"),
    "IST PROF PER L'AGRICOLTURA": ("Ist. Professionale Agrario", "Secondaria II Grado", "Istituti Professionali"),
    "IST PROF PER I SERVIZI SOCIALI": ("Ist. Professionale Servizi Socio-Sanitari", "Secondaria II Grado", "Istituti Professionali"),
    "IST PROF CINEMATOGRAFIA E TELEVISIONE": ("Ist. Professionale Industria e Artigianato", "Secondaria II Grado", "Istituti Professionali"),
    "IST PROF REGIONALI": ("Ist. Professionale Regionale", "Secondaria II Grado", "Istituti Professionali"),
    # --- CPIA / Centri ---
    "CENTRO TERRITORIALE": ("CPIA (Centro Istruzione Adulti)", "Post-secondaria / Altro", None),
    "CRIA Centro Regionale Istruzione Adulti": ("CPIA (Centro Istruzione Adulti)", "Post-secondaria / Altro", None),
    # --- Comprensivi / Superiori ---
    "ISTITUTO COMPRENSIVO": ("Istituto Comprensivo", "Istituto Comprensivo", None),
    "ISTITUTO SUPERIORE": ("Istituto di Istruzione Superiore", "Secondaria II Grado", "Altro"),
    # --- Convitti / Educandati ---
    "CONVITTO NAZIONALE": ("Convitto Nazionale", "Post-secondaria / Altro", None),
    "CONVITTO ANNESSO": ("Convitto Nazionale", "Post-secondaria / Altro", None),
    "EDUCANDATO": ("Educandato Statale", "Post-secondaria / Altro", None),
    # --- Fallback ---
    "Non Disponibile": ("Sconosciuto", "Sconosciuto", None),
}


# ============================================================================
# STEP 1: Rebuild SIC from raw JSON
# ============================================================================

print("=" * 70)
print("STEP 1: Rebuild SIC dataset from raw JSON")
print("=" * 70)

sic_json = "backend/data/sic_raw/all_schools_sic.json"
if not os.path.exists(sic_json):
    print(f"  ERROR: {sic_json} not found. Skipping SIC source.")
    df_sic = pd.DataFrame()
else:
    with open(sic_json, encoding="utf-8") as f:
        all_schools = json.load(f)

    now = datetime.now(timezone.utc).isoformat()
    records = []
    for s in all_schools:
        code = s.get("tipoDiIstruzione", "")
        tipo_info = CODE_MAP.get(code, ("Sconosciuto", "Sconosciuto"))
        tipo_str, livello = tipo_info
        tripartita = TRIPARTITE.get(tipo_str)

        records.append({
            "CODICESCUOLA": s.get("codiceDebole", ""),
            "DENOMINAZIONESCUOLA": s.get("denominazione", ""),
            "CODICEISTITUTO": s.get("codiceDeboleIstituto", ""),
            "DENOMINAZIONEISTITUTO": s.get("denominazioneIstituto", ""),
            "EMAIL": s.get("email", ""),
            "TELEFONO": s.get("telefono", ""),
            "INDIRIZZOSCUOLA": s.get("indirizzo", ""),
            "DESCRIZIONECOMUNE": s.get("comune", ""),
            "PROVINCIA_NOME": s.get("provincia", ""),
            "CAPSCUOLA": s.get("cap", ""),
            "LATITUDINE": pd.to_numeric(s.get("latitudine"), errors="coerce"),
            "LONGITUDINE": pd.to_numeric(s.get("longitudine"), errors="coerce"),
            "SCUOLA_STATALE": s.get("scuolaStatale", ""),
            "SCUOLA_PARITARIA": s.get("scuolaParitaria", ""),
            "TIPO_ISTRUZIONE_COD": code,
            "TIPO_ISTRUZIONE": tipo_str,
            "LIVELLO": livello,
            "TRIPARTITA": tripartita,
            "IS_CARCERARIA_OSPEDALIERA": False,
            "_source": "unica_sic_api",
            "_extracted_at": now,
        })

    df_sic = pd.DataFrame(records)
    df_sic = df_sic.drop_duplicates(subset=["CODICESCUOLA"], keep="first")
    print(f"  SIC schools: {len(df_sic):,}")
    print(f"  Unmapped types: {(df_sic['TIPO_ISTRUZIONE'] == 'Sconosciuto').sum()}")


# ============================================================================
# STEP 2: Load ALL MIM sources (STAT + PAR + AUT STAT + AUT PAR)
# ============================================================================

print("\n" + "=" * 70)
print("STEP 2: Merge ALL MIM sources (STAT, PAR, AUT_STAT, AUT_PAR)")
print("=" * 70)

sic_codes = set(df_sic["CODICESCUOLA"]) if not df_sic.empty else set()

MIM_SOURCES = [
    # (glob_pattern_or_csv, source_label, is_statale)
    # Try newest CSVs first, fall back to parquet
]

# Collect all MIM files: CSV (2026/27) + Parquet (2025/26 fallback)
csv_files = {
    "STAT": "backend/data/raw_mim/SCUANAGRAFESTAT_202627.csv",
    "PAR": "backend/data/raw_mim/SCUANAGRAFEPAR_202627.csv",
    "AUT_STAT": "backend/data/raw_mim/SCUANAAUTSTAT_202627.csv",
    "AUT_PAR": "backend/data/raw_mim/SCUANAAUTPAR_202627.csv",
}

parquet_fallback = {
    "STAT": "backend/data/processed/Scuole/SCUANAGRAFESTAT20252620250901.parquet",
    "PAR": "backend/data/processed/Scuole/SCUANAGRAFEPAR20252620250901.parquet",
    "AUT_STAT": "backend/data/processed/Scuole/SCUANAAUTSTAT20252620250901.parquet",
    "AUT_PAR": "backend/data/processed/Scuole/SCUANAAUTPAR20252620250901.parquet",
}

mim_records = []
now = datetime.now(timezone.utc).isoformat()

for key in ["STAT", "PAR", "AUT_STAT", "AUT_PAR"]:
    csv_path = csv_files[key]
    pq_path = parquet_fallback.get(key)

    if os.path.exists(csv_path):
        mim = pd.read_csv(csv_path, sep=",", encoding="utf-8", dtype=str, on_bad_lines="skip")
        src_label = f"mim_{key.lower()}_202627"
        print(f"  Loaded CSV {key}: {len(mim):,} rows")
    elif pq_path and os.path.exists(pq_path):
        mim = pd.read_parquet(pq_path)
        src_label = f"mim_{key.lower()}_202526"
        print(f"  Loaded Parquet fallback {key}: {len(mim):,} rows")
    else:
        print(f"  SKIP {key}: no file found")
        continue

    # Determine statale/paritaria
    is_statale = "STAT" in key and "PAR" not in key

    # Filter to only schools NOT already in SIC
    only_mim = mim[~mim["CODICESCUOLA"].isin(sic_codes)]

    for _, r in only_mim.iterrows():
        mim_type = str(r.get("DESCRIZIONETIPOLOGIAGRADOISTRUZIONESCUOLA", ""))
        mapped = MIM_TYPE_MAP.get(mim_type, ("Sconosciuto", "Sconosciuto", None))
        tipo_str, livello, tripartita = mapped

        prov = str(r.get("PROVINCIA", "")).upper()
        nome = str(r.get("DENOMINAZIONESCUOLA", "")).upper()
        is_special = any(kw in nome for kw in [
            "CARCERE", "RECLUSIONE", "CIRCONDARIALE", "OSPEDALE",
            "PENITENZIARIO", "SEZ CARC", "CASA LAVORO",
        ])

        mim_records.append({
            "CODICESCUOLA": r.get("CODICESCUOLA", ""),
            "DENOMINAZIONESCUOLA": r.get("DENOMINAZIONESCUOLA", ""),
            "CODICEISTITUTO": r.get("CODICEISTITUTORIFERIMENTO", ""),
            "DENOMINAZIONEISTITUTO": r.get("DENOMINAZIONEISTITUTORIFERIMENTO", ""),
            "EMAIL": r.get("INDIRIZZOEMAILSCUOLA", ""),
            "TELEFONO": "",
            "INDIRIZZOSCUOLA": r.get("INDIRIZZOSCUOLA", ""),
            "DESCRIZIONECOMUNE": r.get("DESCRIZIONECOMUNE", ""),
            "PROVINCIA_NOME": prov,
            "CAPSCUOLA": r.get("CAPSCUOLA", ""),
            "LATITUDINE": np.nan,
            "LONGITUDINE": np.nan,
            "SCUOLA_STATALE": "1" if is_statale else "0",
            "SCUOLA_PARITARIA": "0" if is_statale else "1",
            "TIPO_ISTRUZIONE_COD": "",
            "TIPO_ISTRUZIONE": tipo_str,
            "LIVELLO": livello,
            "TRIPARTITA": tripartita,
            "IS_CARCERARIA_OSPEDALIERA": is_special,
            "_source": src_label,
            "_extracted_at": now,
        })

    # Update sic_codes so later sources don't re-add duplicates
    sic_codes.update(set(only_mim["CODICESCUOLA"]))

df_mim = pd.DataFrame(mim_records)
print(f"\n  MIM-only schools to add: {len(df_mim):,}")
if not df_mim.empty:
    print(f"  Carcerarie/ospedaliere: {df_mim['IS_CARCERARIA_OSPEDALIERA'].sum()}")
    print(f"  Unmapped: {(df_mim['TIPO_ISTRUZIONE'] == 'Sconosciuto').sum()}")
    print(f"\n  By source:")
    print(df_mim["_source"].value_counts().to_string())


# ============================================================================
# STEP 3: Combine, de-duplicate, add REGIONE
# ============================================================================

print("\n" + "=" * 70)
print("STEP 3: Combine and add REGIONE")
print("=" * 70)

df_all = pd.concat([df_sic, df_mim], ignore_index=True)
df_all = df_all.drop_duplicates(subset=["CODICESCUOLA"], keep="first")
df_all["REGIONE"] = df_all["PROVINCIA_NOME"].str.upper().map(PROV_TO_REGION).fillna("")

unmapped_prov = df_all[df_all["REGIONE"] == ""]["PROVINCIA_NOME"].unique()
if len(unmapped_prov) > 0:
    print(f"  WARNING: {len(unmapped_prov)} unmapped provinces: {unmapped_prov[:10]}")

print(f"\n  FINAL DATASET: {len(df_all):,} schools")
print(f"  Zero duplicates: {df_all.duplicated(subset=['CODICESCUOLA']).sum() == 0}")
print(f"  Unmapped REGIONE: {(df_all['REGIONE'] == '').sum()}")

print("\n  By LIVELLO:")
print(df_all["LIVELLO"].value_counts().to_string())

print("\n  By REGIONE:")
print(df_all["REGIONE"].value_counts().to_string())

print("\n  By _source:")
print(df_all["_source"].value_counts().to_string())


# ============================================================================
# STEP 4: Save locally + upload to HF
# ============================================================================

print("\n" + "=" * 70)
print("STEP 4: Save and upload")
print("=" * 70)

parquet_path = "backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet"
df_all.to_parquet(parquet_path, index=False)
print(f"  Saved to {parquet_path}")

from huggingface_hub import HfApi
HF_TOKEN = os.environ.get('HF_TOKEN')
api = HfApi(token=HF_TOKEN)
api.upload_file(
    path_or_fileobj=parquet_path,
    path_in_repo="data/scuola_in_chiaro/SIC_ANAGRAFE_COMPLETA.parquet",
    repo_id="diatribe00/italian-schools-opendata",
    repo_type="dataset",
)
print("  Uploaded to HF!")
print(f"\n  DONE — {len(df_all):,} schools in final dataset")
