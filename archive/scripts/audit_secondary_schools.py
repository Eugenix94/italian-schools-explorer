import pandas as pd
import glob
import os

sic_df = pd.read_parquet('backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet')
sic_codes = set(sic_df['CODICESCUOLA'].dropna().unique())

print(f"Master SIC Dataset has {len(sic_codes)} unique school codes.")

missing_codes = set()
missing_from_files = {}

# Search through all parquet files in the data directory
all_files = glob.glob('backend/data/**/*.parquet', recursive=True)

for f in all_files:
    if 'processed' in f or 'SIC_ANAGRAFE_COMPLETA' in f:
        continue
    try:
        df = pd.read_parquet(f)
        if 'CODICESCUOLA' in df.columns:
            codes = set(df['CODICESCUOLA'].dropna().unique())
            missing = codes - sic_codes
            if missing:
                missing_codes.update(missing)
                missing_from_files[f] = missing
    except Exception as e:
        pass

print(f"\nFound {len(missing_codes)} school codes in other datasets that are missing from SIC!")

if missing_codes:
    print("\nBreakdown by file:")
    for f, codes in missing_from_files.items():
        print(f"  {f}: {len(codes)} missing codes")
    
    # Save missing codes to a file for further inspection
    with open('missing_codes_audit.txt', 'w') as out:
        for c in sorted(list(missing_codes)):
            out.write(f"{c}\n")
    print("Saved missing codes to missing_codes_audit.txt")
