"""Deep audit of SIC data: completeness, duplicates, type mapping, and missing schools."""
import pandas as pd, json
from collections import Counter

print("="*70)
print("AUDIT REPORT: SIC ANAGRAFE COMPLETA")
print("="*70)

# Load current parquet
df = pd.read_parquet("backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet")
print(f"\n1. TOTAL ROWS: {len(df):,}")

# Check duplicates
dupes = df.duplicated(subset=["CODICESCUOLA"]).sum()
print(f"2. DUPLICATE CODICESCUOLA: {dupes}")
if dupes > 0:
    print(f"   Unique schools: {df['CODICESCUOLA'].nunique():,}")

# Check nulls
print(f"\n3. NULL ANALYSIS:")
for col in df.columns:
    n = df[col].isna().sum()
    if n > 0:
        print(f"   {col}: {n:,} nulls ({n/len(df)*100:.1f}%)")

# Type distribution
print(f"\n4. TIPO_ISTRUZIONE distribution:")
for tipo, count in df["TIPO_ISTRUZIONE"].value_counts().items():
    print(f"   {tipo}: {count:,}")

# Code distribution
print(f"\n5. TIPO_ISTRUZIONE_COD distribution:")
for cod, count in df["TIPO_ISTRUZIONE_COD"].value_counts().items():
    print(f"   {cod}: {count:,}")

# Geo coverage
with_geo = df.dropna(subset=["LATITUDINE", "LONGITUDINE"])
print(f"\n6. GEO COVERAGE: {len(with_geo):,} / {len(df):,} ({len(with_geo)/len(df)*100:.1f}%)")

# Province coverage
provs = df["PROVINCIA_NOME"].dropna().str.upper().unique()
print(f"\n7. PROVINCES COVERED: {len(provs)}")
print(f"   Expected: ~107")

# Compare against raw JSON
print("\n8. RAW JSON vs PARQUET:")
with open("backend/data/sic_raw/all_schools_sic.json", encoding="utf-8") as f:
    raw = json.load(f)
print(f"   Raw JSON records: {len(raw):,}")
print(f"   Parquet records:  {len(df):,}")
raw_codes = set(r.get("codiceDebole") for r in raw)
parquet_codes = set(df["CODICESCUOLA"])
only_json = raw_codes - parquet_codes
only_parquet = parquet_codes - raw_codes
print(f"   In JSON only: {len(only_json)}")
print(f"   In Parquet only: {len(only_parquet)}")

# Compare against MIM registry
print("\n9. COMPARE WITH MIM REGISTRY:")
for suffix in ["STAT", "PAR"]:
    try:
        import glob
        files = sorted(glob.glob(f"backend/data/processed/SCUANAGRAFE{suffix}2025*.parquet"))
        if files:
            mim = pd.read_parquet(files[-1])
            mim_codes = set(mim["CODICESCUOLA"])
            only_mim = mim_codes - parquet_codes
            only_sic = parquet_codes - mim_codes
            overlap = mim_codes & parquet_codes
            print(f"   MIM {suffix}: {len(mim):,} schools")
            print(f"     Overlap with SIC: {len(overlap):,}")
            print(f"     In MIM only (missing from SIC): {len(only_mim):,}")
            print(f"     In SIC only (not in MIM): {len(only_sic):,}")
            if only_mim:
                # Show types of missing schools
                missing = mim[mim["CODICESCUOLA"].isin(only_mim)]
                if "DESCRIZIONETIPOLOGIAGRADOISTRUZIONESCUOLA" in missing.columns:
                    print(f"     Missing types: {missing['DESCRIZIONETIPOLOGIAGRADOISTRUZIONESCUOLA'].value_counts().to_dict()}")
                if "PROVINCIA" in missing.columns:
                    print(f"     Missing provinces (top 10): {missing['PROVINCIA'].value_counts().head(10).to_dict()}")
    except Exception as e:
        print(f"   Error loading {suffix}: {e}")

# Schools per province to check coverage gaps
print("\n10. SCHOOLS PER PROVINCE (sorted):")
prov_counts = df["PROVINCIA_NOME"].str.upper().value_counts()
for prov, count in prov_counts.items():
    print(f"   {prov}: {count}")
