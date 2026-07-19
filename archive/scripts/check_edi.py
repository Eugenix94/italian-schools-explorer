import pandas as pd
import glob

# Load SIC dataset
df = pd.read_parquet("backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet")
sic_codes = set(df["CODICESCUOLA"])

# Load EDIANAGRAFESTA202120222320230731
files = sorted(glob.glob("backend/data/processed/EDIANAGRAFESTA2021*.parquet"))
if not files:
    print("No EDIANAGRAFESTA files found")
else:
    edi = pd.read_parquet(files[-1])
    edi_codes = set(edi["CODICESCUOLA"])
    
    missing = edi_codes - sic_codes
    print(f"Schools in EDIANAGRAFESTA missing from SIC: {len(missing)}")
    if missing:
        missing_df = edi[edi["CODICESCUOLA"].isin(missing)].drop_duplicates(subset=["CODICESCUOLA"])
        print("Sample missing codes:")
        print(missing_df["CODICESCUOLA"].head(20).tolist())
        print(f"Total EDI schools: {len(edi_codes)}")

