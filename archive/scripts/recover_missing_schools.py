import pandas as pd
import glob

sic = pd.read_parquet('backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet')
sic_codes = set(sic['CODICESCUOLA'].dropna().unique())

# Get all active missing codes from 2024/25 student datasets
missing_codes = set()
for f in glob.glob('backend/data/studenti/*202425*.parquet'):
    try:
        df = pd.read_parquet(f)
        if 'CODICESCUOLA' in df.columns:
            missing_codes.update(set(df['CODICESCUOLA'].dropna().unique()) - sic_codes)
    except Exception:
        pass

print(f"Total active missing school codes in 2024/25 student datasets: {len(missing_codes)}")

# Now let's try to find their names and locations across ALL parquet files
recovered = {}

for f in glob.glob('backend/data/**/*.parquet', recursive=True):
    if 'processed' in f or 'SIC_ANAGRAFE_COMPLETA' in f:
        continue
    try:
        df = pd.read_parquet(f)
        if 'CODICESCUOLA' in df.columns:
            sub = df[df['CODICESCUOLA'].isin(missing_codes)]
            if not sub.empty:
                for _, row in sub.iterrows():
                    code = row['CODICESCUOLA']
                    if code not in recovered:
                        recovered[code] = {}
                    for col in df.columns:
                        val = row[col]
                        if pd.notna(val) and str(val).strip() != '':
                            col_up = col.upper()
                            if any(k in col_up for k in ['DENOM', 'NOME', 'COMUNE', 'PROV', 'DESC', 'INDIRIZZO', 'REGIONE', 'TIPO']):
                                if col_up not in recovered[code]:
                                    recovered[code][col_up] = val
    except Exception:
        pass

print(f"Recovered details for {len(recovered)} out of {len(missing_codes)} missing schools.")

# Convert to DataFrame and show a sample
rec_df = pd.DataFrame.from_dict(recovered, orient='index')
print(rec_df.head(10))
rec_df.to_csv('recovered_missing_schools.csv')
