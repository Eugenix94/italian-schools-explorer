import pandas as pd
import numpy as np
import os

print("Loading SIC_ANAGRAFE_COMPLETA.parquet...")
sic_path = "backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet"
sic = pd.read_parquet(sic_path)
print(f"Loaded {len(sic)} schools.")

# 1. EDIANAGRAFESTA
print("Loading EDIANAGRAFESTA...")
ana_path = "backend/data/raw/Edilizia_Scolastica/EDIANAGRAFESTA202120242520250806.csv"
if os.path.exists(ana_path):
    ana = pd.read_csv(ana_path, dtype=str, on_bad_lines='skip', low_memory=False)
    ana_sub = ana.groupby("CODICESCUOLA").first().reset_index()
    ana_sub = ana_sub[["CODICESCUOLA", "CODICEEDIFICIO"]].drop_duplicates()
    sic = sic.merge(ana_sub, on="CODICESCUOLA", how="left")
else:
    print("EDIANAGRAFESTA not found.")

# 2. EDIUNITASTRUTSTA (Sismica & Statico)
print("Loading EDIUNITASTRUTSTA...")
strut_path = "backend/data/raw/Edilizia_Scolastica/EDIUNITASTRUTSTA20242520250806.csv"
if os.path.exists(strut_path):
    strut = pd.read_csv(strut_path, dtype=str, on_bad_lines='skip', low_memory=False)
    strut_sub = strut.groupby("CODICESCUOLA").agg({
        "CERTIFICATOCOLLAUDOSTATICO": lambda x: "SI" if "SI" in x.values else ("NO" if "NO" in x.values else x.iloc[0]),
        "ADEGUAMENTOSISMICO": lambda x: "SI" if "SI" in x.values else ("NO" if "NO" in x.values else x.iloc[0]),
        "MIGLIORAMENTOSISMICO": lambda x: "SI" if "SI" in x.values else ("NO" if "NO" in x.values else x.iloc[0])
    }).reset_index()
    strut_sub.rename(columns={
        "CERTIFICATOCOLLAUDOSTATICO": "EDILIZIA_COLLAUDO_STATICO",
        "ADEGUAMENTOSISMICO": "EDILIZIA_ADEGUAMENTO_SISMICO",
        "MIGLIORAMENTOSISMICO": "EDILIZIA_MIGLIORAMENTO_SISMICO"
    }, inplace=True)
    sic = sic.merge(strut_sub, on="CODICESCUOLA", how="left")

# 3. EDISUPBARARCSTA (Barriere Architettoniche)
print("Loading EDISUPBARARCSTA...")
bar_path = "backend/data/raw/Edilizia_Scolastica/EDISUPBARARCSTA202120242520250806.csv"
if os.path.exists(bar_path):
    bar = pd.read_csv(bar_path, dtype=str, on_bad_lines='skip', low_memory=False)
    bar_sub = bar.groupby("CODICESCUOLA").agg({
        "ACCORGIMENTISUPERAMENTOBARRIEREARCHITETTONICHE": lambda x: "SI" if "SI" in x.values else ("NO" if "NO" in x.values else x.iloc[0]),
        "ASCENSORETRASPORTODISABILI": lambda x: "SI" if "SI" in x.values else ("NO" if "NO" in x.values else x.iloc[0])
    }).reset_index()
    bar_sub.rename(columns={
        "ACCORGIMENTISUPERAMENTOBARRIEREARCHITETTONICHE": "EDILIZIA_BARRIERE_ARCHITETTONICHE",
        "ASCENSORETRASPORTODISABILI": "EDILIZIA_ASCENSORE_DISABILI"
    }, inplace=True)
    sic = sic.merge(bar_sub, on="CODICESCUOLA", how="left")

# 4. EDITIPORISCSTA (Riscaldamento / Solare Termico)
print("Loading EDITIPORISCSTA...")
risc_path = "backend/data/raw/Edilizia_Scolastica/EDITIPORISCSTA202120242520250806.csv"
if os.path.exists(risc_path):
    risc = pd.read_csv(risc_path, dtype=str, on_bad_lines='skip', low_memory=False)
    risc_sub = risc.groupby("CODICESCUOLA").agg({
        "IMPIANTORISCALDAMENTO": lambda x: "SI" if "SI" in x.values else ("NO" if "NO" in x.values else x.iloc[0]),
        "IMPIANTOSOLARETERMICO": lambda x: "SI" if "SI" in x.values else ("NO" if "NO" in x.values else x.iloc[0])
    }).reset_index()
    risc_sub.rename(columns={
        "IMPIANTORISCALDAMENTO": "EDILIZIA_RISCALDAMENTO",
        "IMPIANTOSOLARETERMICO": "EDILIZIA_SOLARE_TERMICO"
    }, inplace=True)
    sic = sic.merge(risc_sub, on="CODICESCUOLA", how="left")

print("Enrichment complete. Sample counts:")
for col in ["CODICEEDIFICIO", "EDILIZIA_COLLAUDO_STATICO", "EDILIZIA_BARRIERE_ARCHITETTONICHE", "EDILIZIA_RISCALDAMENTO"]:
    if col in sic.columns:
        print(f"  {col} non-null count: {sic[col].notna().sum()}")

# Save back
sic.to_parquet(sic_path, index=False)
print(f"Successfully saved updated parquet to {sic_path}")
