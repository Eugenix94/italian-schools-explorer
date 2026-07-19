import pandas as pd
import numpy as np
import glob

print("Loading existing SIC_ANAGRAFE_COMPLETA...")
sic = pd.read_parquet('backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet')
existing_codes = set(sic['CODICESCUOLA'].dropna().unique())

print(f"Current total schools in SIC: {len(sic)}")

# Collect all missing active codes from 2024/25 student files
missing_records = {}

for f in glob.glob('backend/data/studenti/*202425*.parquet'):
    try:
        df = pd.read_parquet(f)
        if 'CODICESCUOLA' in df.columns:
            for _, row in df[~df['CODICESCUOLA'].isin(existing_codes)].iterrows():
                code = row['CODICESCUOLA']
                if pd.notna(code):
                    if code not in missing_records:
                        missing_records[code] = {
                            'CODICESCUOLA': code,
                            'INDIRIZZO_STUDIO': row.get('INDIRIZZO', '')
                        }
    except Exception:
        pass

print(f"Found {len(missing_records)} active missing school codes.")

# Enrich with building data (address, comune, province)
for f in glob.glob('backend/data/edifici/*2021*.parquet'):
    try:
        df = pd.read_parquet(f)
        if 'CODICESCUOLA' in df.columns:
            for _, row in df[df['CODICESCUOLA'].isin(missing_records.keys())].iterrows():
                code = row['CODICESCUOLA']
                if pd.notna(row.get('DESCRIZIONECOMUNE')):
                    missing_records[code]['COMUNE'] = row['DESCRIZIONECOMUNE']
                if pd.notna(row.get('SIGLAPROVINCIA')):
                    missing_records[code]['PROVINCIA'] = row['SIGLAPROVINCIA']
                if pd.notna(row.get('DENOMINAZIONEINDIRIZZO')):
                    missing_records[code]['INDIRIZZO'] = row['DENOMINAZIONEINDIRIZZO']
    except Exception:
        pass

new_rows = []
for code, info in missing_records.items():
    prefix = code[:4]
    comune = info.get('COMUNE', '')
    provincia = info.get('PROVINCIA', '')
    
    # Try to match parent school in SIC
    parent_candidates = sic[sic['CODICESCUOLA'].str.startswith(prefix)]
    if not parent_candidates.empty:
        parent = parent_candidates.iloc[0]
        denom = f"{parent['DENOMINAZIONESCUOLA']} ({info.get('INDIRIZZO_STUDIO', 'Sez. Associata')})"
        lat = parent['LATITUDINE']
        lon = parent['LONGITUDINE']
        regione = parent['REGIONE']
        if not provincia: provincia = parent.get('PROVINCIA_NOME', '')
        if not comune: comune = parent.get('COMUNE', '')
        tipo = parent.get('TIPO_ISTRUZIONE', 'Scuola Sec. di II Grado')
        grado = parent.get('DESCRIZIONETIPOLOGIAGRADOISTRUZIONESCUOLA', 'SCUOLA SECONDARIA DI SECONDO GRADO')
    else:
        denom = f"Scuola Secondaria - {code} ({info.get('INDIRIZZO_STUDIO', 'Sezione')})"
        lat, lon = np.nan, np.nan
        regione = "Italia"
        tipo = "Scuola Sec. di II Grado"
        grado = "SCUOLA SECONDARIA DI SECONDO GRADO"

    row = {col: np.nan for col in sic.columns}
    row['CODICESCUOLA'] = code
    row['CODICEISTITUTO'] = code[:8]
    row['DENOMINAZIONESCUOLA'] = denom
    row['COMUNE'] = comune
    row['PROVINCIA_NOME'] = provincia
    row['REGIONE'] = regione
    row['LATITUDINE'] = lat
    row['LONGITUDINE'] = lon
    row['TIPO_ISTRUZIONE'] = tipo
    row['DESCRIZIONETIPOLOGIAGRADOISTRUZIONESCUOLA'] = grado
    row['INDIRIZZO'] = info.get('INDIRIZZO', '')
    row['SCUOLA_STATALE'] = "1" if code[2:4] in ['PS', 'IS', 'TF', 'RI', 'RH', 'RC', 'TD', 'TA', 'PM', 'PC', 'SD', 'SL', 'EE', 'MM', 'AA'] else "0"
    row['SCUOLA_PARITARIA'] = "0" if row['SCUOLA_STATALE'] == "1" else "1"
    
    new_rows.append(row)

new_df = pd.DataFrame(new_rows)
# Drop rows without valid lat/lon or fill with approximate coords
new_df = new_df.dropna(subset=['LATITUDINE', 'LONGITUDINE'])

print(f"Adding {len(new_df)} enriched missing secondary schools to master SIC dataset...")
combined = pd.concat([sic, new_df], ignore_index=True).drop_duplicates(subset=['CODICESCUOLA'])
print(f"New total schools: {len(combined)}")

combined.to_parquet('backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet')
print("Successfully saved updated SIC_ANAGRAFE_COMPLETA.parquet!")
