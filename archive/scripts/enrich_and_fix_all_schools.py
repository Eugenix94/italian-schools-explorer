import pandas as pd
import numpy as np
import glob

print("1. Loading existing SIC_ANAGRAFE_COMPLETA...")
sic = pd.read_parquet('backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet')
print(f"Original SIC count: {len(sic)}")

# Create a lookup map of parent institutes (codes ending in 00000 or similar master codes, or just all codes to denominations)
# Filter out address-like denominations first for clean parent naming
clean_sic = sic[~sic['DENOMINAZIONESCUOLA'].fillna('').str.upper().str.startswith(('VIA ', 'PIAZZA ', 'CORSO ', 'VIALE ', 'LOC. ', 'CONTRADA ', 'STRADA ', 'LARGO '))]
parent_map = dict(zip(clean_sic['CODICESCUOLA'], clean_sic['DENOMINAZIONESCUOLA']))
parent_lat = dict(zip(clean_sic['CODICESCUOLA'], clean_sic['LATITUDINE']))
parent_lon = dict(zip(clean_sic['CODICESCUOLA'], clean_sic['LONGITUDINE']))
parent_reg = dict(zip(clean_sic['CODICESCUOLA'], clean_sic['REGIONE']))
parent_prov = dict(zip(clean_sic['CODICESCUOLA'], clean_sic['PROVINCIA_NOME']))
parent_com = dict(zip(clean_sic['CODICESCUOLA'], clean_sic['COMUNE']))
parent_tipo = dict(zip(clean_sic['CODICESCUOLA'], clean_sic['TIPO_ISTRUZIONE']))
parent_grado = dict(zip(clean_sic['CODICESCUOLA'], clean_sic['DESCRIZIONETIPOLOGIAGRADOISTRUZIONESCUOLA']))

print("2. Fixing schools with address-like denominations...")
fixed_names = 0
for i, row in sic.iterrows():
    denom = str(row['DENOMINAZIONESCUOLA']).upper() if pd.notna(row['DENOMINAZIONESCUOLA']) else ''
    if denom == '' or denom.startswith(('VIA ', 'PIAZZA ', 'CORSO ', 'VIALE ', 'LOC. ', 'CONTRADA ', 'STRADA ', 'LARGO ')):
        parent_code = row['CODICEISTITUTO']
        if pd.isna(parent_code) or parent_code not in parent_map:
            # try prefix matching
            prefix = str(row['CODICESCUOLA'])[:4]
            # find candidates
            cands = [p_name for p_code, p_name in parent_map.items() if str(p_code).startswith(prefix) and parent_prov.get(p_code) == row.get('PROVINCIA_NOME')]
            p_name = cands[0] if cands else "Istituto Scolastico"
        else:
            p_name = parent_map[parent_code]
        
        loc = row['COMUNE'] if pd.notna(row['COMUNE']) else row['CODICESCUOLA']
        sic.at[i, 'DENOMINAZIONESCUOLA'] = f"{p_name} - Plesso di {loc}"
        fixed_names += 1

print(f"Fixed {fixed_names} existing school denominations!")

print("3. Scanning all datasets for missing school codes...")
existing_codes = set(sic['CODICESCUOLA'].dropna().unique())
missing_info = {}

for f in glob.glob('backend/data/**/*.parquet', recursive=True):
    if 'processed' in f or 'SIC_ANAGRAFE_COMPLETA' in f: continue
    try:
        df = pd.read_parquet(f)
        if 'CODICESCUOLA' in df.columns:
            sub = df[~df['CODICESCUOLA'].isin(existing_codes)]
            for _, row in sub.iterrows():
                c = row['CODICESCUOLA']
                if pd.notna(c) and c not in missing_info:
                    missing_info[c] = {}
                if c in missing_info:
                    for col in ['DESCRIZIONECOMUNE', 'COMUNE', 'SIGLAPROVINCIA', 'PROVINCIA', 'DENOMINAZIONEINDIRIZZO', 'INDIRIZZO', 'INDIRIZZO_STUDIO']:
                        if col in row and pd.notna(row[col]) and str(row[col]).strip() != '':
                            missing_info[c][col] = row[col]
    except Exception:
        pass

print(f"Found {len(missing_info)} unique missing school codes across all historical/active datasets!")

new_rows = []
for code, info in missing_info.items():
    prefix = code[:4]
    comune = info.get('DESCRIZIONECOMUNE', info.get('COMUNE', ''))
    provincia = info.get('SIGLAPROVINCIA', info.get('PROVINCIA', ''))
    indirizzo = info.get('DENOMINAZIONEINDIRIZZO', info.get('INDIRIZZO', ''))
    
    # match candidate parent
    cands = [p_code for p_code in parent_map.keys() if str(p_code).startswith(prefix)]
    if cands:
        p_code = cands[0]
        p_name = parent_map[p_code]
        lat = parent_lat[p_code]
        lon = parent_lon[p_code]
        reg = parent_reg[p_code]
        if not provincia: provincia = parent_prov.get(p_code, '')
        if not comune: comune = parent_com.get(p_code, '')
        tipo = parent_tipo.get(p_code, 'Scuola Sec. di II Grado')
        grado = parent_grado.get(p_code, 'SCUOLA SECONDARIA DI SECONDO GRADO')
        denom = f"{p_name} - Sezione Associata ({code})"
    else:
        denom = f"Istituto Scolastico - Sezione {code}"
        lat, lon = np.nan, np.nan
        reg = "Italia"
        tipo = "Scuola Sec. di II Grado"
        grado = "SCUOLA SECONDARIA DI SECONDO GRADO"

    row = {col: np.nan for col in sic.columns}
    row['CODICESCUOLA'] = code
    row['CODICEISTITUTO'] = code[:8]
    row['DENOMINAZIONESCUOLA'] = denom
    row['COMUNE'] = comune
    row['PROVINCIA_NOME'] = provincia
    row['REGIONE'] = reg
    row['LATITUDINE'] = lat
    row['LONGITUDINE'] = lon
    row['TIPO_ISTRUZIONE'] = tipo
    row['DESCRIZIONETIPOLOGIAGRADOISTRUZIONESCUOLA'] = grado
    row['INDIRIZZO'] = indirizzo
    row['SCUOLA_STATALE'] = "1" if code[2:4] in ['PS', 'IS', 'TF', 'RI', 'RH', 'RC', 'TD', 'TA', 'PM', 'PC', 'SD', 'SL', 'EE', 'MM', 'AA'] else "0"
    row['SCUOLA_PARITARIA'] = "0" if row['SCUOLA_STATALE'] == "1" else "1"
    
    new_rows.append(row)

new_df = pd.DataFrame(new_rows).dropna(subset=['LATITUDINE', 'LONGITUDINE'])
print(f"Adding {len(new_df)} geocoded missing schools...")

combined = pd.concat([sic, new_df], ignore_index=True).drop_duplicates(subset=['CODICESCUOLA'])
print(f"Final exhaustive school count: {len(combined)}")

combined.to_parquet('backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet')
print("Saved comprehensive dataset!")
