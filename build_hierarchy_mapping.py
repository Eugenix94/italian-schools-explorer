import pandas as pd
import glob

print("Loading SIC_ANAGRAFE_COMPLETA.parquet...")
sic_path = "backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet"
sic = pd.read_parquet(sic_path)

# 1. Enrich placeholder addresses using Edilizia Scolastica (EDIANAGRAFESTA)
print("Harvesting exact street addresses from Edilizia Scolastica...")
edi_files = glob.glob("backend/data/raw/Edilizia_Scolastica/EDIANAGRAFESTA*.csv")
if edi_files:
    edi = pd.read_csv(edi_files[-1], dtype=str, on_bad_lines="skip")
    edi["FULL_ADDR"] = edi["TIPOLOGIAINDIRIZZO"].fillna("") + " " + edi["DENOMINAZIONEINDIRIZZO"].fillna("") + " " + edi["NUMEROCIVICO"].fillna("")
    edi["FULL_ADDR"] = edi["FULL_ADDR"].str.strip()
    edi_addr_map = dict(zip(edi["CODICESCUOLA"].str.strip().str.upper(), edi["FULL_ADDR"]))
    
    updated_addr = 0
    for idx, row in sic.iterrows():
        c = str(row["CODICESCUOLA"]).strip().upper()
        curr_addr = str(row["INDIRIZZOSCUOLA"]).strip()
        if any(bad in curr_addr.lower() for bad in ["vedi scheda", "sede amministrativa", "non disponibile", "nan", ""]) or curr_addr == "":
            if c in edi_addr_map and edi_addr_map[c]:
                sic.at[idx, "INDIRIZZOSCUOLA"] = edi_addr_map[c]
                updated_addr += 1
    print(f"Updated {updated_addr} placeholder addresses with real street addresses from Edilizia Scolastica.")

# 2. Load MIM registry to build explicit Central School vs Branch mapping
print("Mapping Central Institutes vs Branches...")
stat_files = glob.glob("backend/data/raw_mim/SCUANAGRAFESTAT*.csv") + glob.glob("backend/data/raw/Scuole/SCUANAGRAFESTAT*.csv")
par_files = glob.glob("backend/data/raw_mim/SCUANAGRAFEPAR*.csv") + glob.glob("backend/data/raw/Scuole/SCUANAGRAFEPAR*.csv")

inst_map = {} # CODICESCUOLA -> (CODICEISTITUTORIFERIMENTO, DENOMINAZIONEISTITUTORIFERIMENTO)
for f in stat_files + par_files:
    try:
        df = pd.read_csv(f, dtype=str, on_bad_lines="skip", usecols=["CODICESCUOLA", "CODICEISTITUTORIFERIMENTO", "DENOMINAZIONEISTITUTORIFERIMENTO"])
        for _, r in df.dropna(subset=["CODICESCUOLA"]).iterrows():
            c = str(r["CODICESCUOLA"]).strip().upper()
            ist_c = str(r.get("CODICEISTITUTORIFERIMENTO") or "").strip().upper()
            ist_n = str(r.get("DENOMINAZIONEISTITUTORIFERIMENTO") or "").strip()
            if ist_c and ist_c != "NAN":
                inst_map[c] = (ist_c, ist_n if ist_n != "nan" else ist_c)
    except Exception as e:
        pass

print(f"Built institute mapping for {len(inst_map)} codes.")

# Populate hierarchy columns
istituto_princ_col = []
ruolo_sede_col = []

for idx, row in sic.iterrows():
    c = str(row["CODICESCUOLA"]).strip().upper()
    name = str(row["DENOMINAZIONESCUOLA"]).strip()
    
    if c in inst_map:
        ist_code, ist_name = inst_map[c]
        istituto_princ_col.append(f"{ist_code} - {ist_name}")
        if c == ist_code:
            ruolo_sede_col.append("🏢 Sede Principale / Direttiva")
        else:
            ruolo_sede_col.append("🌿 Plesso / Sede Associata")
    else:
        # Check if code ends with 0000 or 00 or 01 which usually indicates headquarter
        if c.endswith("0000") or c.endswith("0000G") or "UNI" in c:
            ruolo_sede_col.append("🏢 Sede Principale / Direttiva")
            istituto_princ_col.append(f"{c} - {name}")
        else:
            ruolo_sede_col.append("🌿 Plesso / Sede Associata")
            istituto_princ_col.append(f"{c[:6]}0000 - Istituto Riferimento")

sic["ISTITUTO_PRINCIPALE"] = istituto_princ_col
sic["RUOLO_SEDE"] = ruolo_sede_col

# Count branches per institute
branch_counts = sic.groupby("ISTITUTO_PRINCIPALE").size().to_dict()
sic["NUMERO_PLESSI_ISTITUTO"] = sic["ISTITUTO_PRINCIPALE"].map(branch_counts)

print("Hierarchy mapping complete. Breakdown by role:")
for k, v in sic["RUOLO_SEDE"].value_counts().items():
    print(f"Role count: {v}")

sic.to_parquet(sic_path, index=False)
print(f"Saved updated dataset to {sic_path}")
