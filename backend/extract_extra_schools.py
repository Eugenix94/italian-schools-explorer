import pandas as pd
import glob
from datetime import datetime

print("Loading SIC_ANAGRAFE_COMPLETA...")
sic_df = pd.read_parquet("backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet")
existing_codes = set(sic_df["CODICESCUOLA"].dropna().unique())

print(f"Existing schools in SIC: {len(existing_codes)}")

raw_files = glob.glob("backend/data/raw/Scuole/*.parquet")
new_records = []

for f in raw_files:
    print(f"Processing {f}...")
    df = pd.read_parquet(f)
    
    is_paritaria = "PAR" in f.upper()
    is_statale = "STAT" in f.upper()
    
    for _, row in df.iterrows():
        codice = str(row.get("CODICESCUOLA", "")).strip()
        if not codice or codice in existing_codes:
            continue
            
        # Map columns
        record = {
            "CODICESCUOLA": codice,
            "DENOMINAZIONESCUOLA": str(row.get("DENOMINAZIONESCUOLA", "")),
            "CODICEISTITUTO": str(row.get("CODICEISTITUTORIFERIMENTO", "")),
            "DENOMINAZIONEISTITUTO": str(row.get("DENOMINAZIONEISTITUTORIFERIMENTO", "")),
            "EMAIL": str(row.get("INDIRIZZOEMAILSCUOLA", "")),
            "TELEFONO": "",
            "INDIRIZZOSCUOLA": str(row.get("INDIRIZZOSCUOLA", "")),
            "DESCRIZIONECOMUNE": str(row.get("DESCRIZIONECOMUNE", "")),
            "PROVINCIA_NOME": str(row.get("PROVINCIA", "")),
            "CAPSCUOLA": str(row.get("CAPSCUOLA", "")),
            "LATITUDINE": None,
            "LONGITUDINE": None,
            "SCUOLA_STATALE": "SÌ" if is_statale else "NO",
            "SCUOLA_PARITARIA": "SÌ" if is_paritaria else "NO",
            "TIPO_ISTRUZIONE_COD": "",
            "TIPO_ISTRUZIONE": str(row.get("DESCRIZIONETIPOLOGIAGRADOISTRUZIONESCUOLA", "Altro")),
            "_source": "opendata_mim",
            "_extracted_at": datetime.utcnow().isoformat(),
        }
        new_records.append(record)
        existing_codes.add(codice) # prevent duplicates across the raw files

if new_records:
    print(f"Found {len(new_records)} missing schools!")
    new_df = pd.DataFrame(new_records)
    combined_df = pd.concat([sic_df, new_df], ignore_index=True)
    combined_df.to_parquet("backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet", index=False)
    print("Saved updated SIC_ANAGRAFE_COMPLETA.parquet")
else:
    print("No missing schools found.")
