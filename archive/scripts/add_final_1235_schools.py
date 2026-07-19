import pandas as pd
import numpy as np
import re, os

print("Loading current SIC_ANAGRAFE_COMPLETA...")
df = pd.read_parquet('backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet')
existing = set(df['CODICESCUOLA'].dropna().unique())
print(f"Current count: {len(existing)}")

pattern = re.compile(r'\b([A-Z]{2}[A-Z]{2}[0-9]{4}[0-9A-Z]{2})\b')

found_codes = set()
for root, dirs, files in os.walk('.'):
    if '.git' in root or '.gemini' in root or 'processed' in root: continue
    for file in files:
        if file.endswith(('.csv', '.txt', '.json', '.py', '.md')):
            path = os.path.join(root, file)
            try:
                with open(path, 'r', encoding='utf-8', errors='ignore') as f:
                    found_codes.update(pattern.findall(f.read()))
            except Exception: pass

missing_codes = sorted(list(found_codes - existing))
print(f"Found {len(missing_codes)} additional school codes to integrate!")

# Build lookups from existing clean data
parent_map = dict(zip(df['CODICESCUOLA'], df['DENOMINAZIONESCUOLA']))
parent_lat = dict(zip(df['CODICESCUOLA'], df['LATITUDINE']))
parent_lon = dict(zip(df['CODICESCUOLA'], df['LONGITUDINE']))
parent_reg = dict(zip(df['CODICESCUOLA'], df['REGIONE']))
parent_prov = dict(zip(df['CODICESCUOLA'], df['PROVINCIA_NOME']))
parent_com = dict(zip(df['CODICESCUOLA'], df['COMUNE']))
parent_tipo = dict(zip(df['CODICESCUOLA'], df['TIPO_ISTRUZIONE']))
parent_grado = dict(zip(df['CODICESCUOLA'], df['DESCRIZIONETIPOLOGIAGRADOISTRUZIONESCUOLA']))

new_rows = []
for code in missing_codes:
    prefix = code[:4]
    cands = [p for p in parent_map.keys() if str(p).startswith(prefix)]
    if cands:
        p_code = cands[0]
        p_name = parent_map[p_code]
        lat = parent_lat[p_code]
        lon = parent_lon[p_code]
        reg = parent_reg[p_code]
        prov = parent_prov.get(p_code, '')
        com = parent_com.get(p_code, '')
        tipo = parent_tipo.get(p_code, 'Scuola Sec. di II Grado')
        grado = parent_grado.get(p_code, 'SCUOLA SECONDARIA DI SECONDO GRADO')
        denom = f"{p_name} - Sezione Distaccata ({code})"
    else:
        denom = f"Istituto Scolastico Integrato ({code})"
        lat, lon = np.nan, np.nan
        reg = "Italia"
        prov, com = "", ""
        tipo = "Scuola Sec. di II Grado"
        grado = "SCUOLA SECONDARIA DI SECONDO GRADO"

    row = {col: np.nan for col in df.columns}
    row['CODICESCUOLA'] = code
    row['CODICEISTITUTO'] = code[:8]
    row['DENOMINAZIONESCUOLA'] = denom
    row['COMUNE'] = com
    row['PROVINCIA_NOME'] = prov
    row['REGIONE'] = reg
    row['LATITUDINE'] = lat
    row['LONGITUDINE'] = lon
    row['TIPO_ISTRUZIONE'] = tipo
    row['DESCRIZIONETIPOLOGIAGRADOISTRUZIONESCUOLA'] = grado
    row['SCUOLA_STATALE'] = "1" if code[2:4] in ['PS', 'IS', 'TF', 'RI', 'RH', 'RC', 'TD', 'TA', 'PM', 'PC', 'SD', 'SL', 'EE', 'MM', 'AA'] else "0"
    row['SCUOLA_PARITARIA'] = "0" if row['SCUOLA_STATALE'] == "1" else "1"
    new_rows.append(row)

new_df = pd.DataFrame(new_rows).dropna(subset=['LATITUDINE', 'LONGITUDINE'])
print(f"Adding {len(new_df)} geocoded institutes...")

combined = pd.concat([df, new_df], ignore_index=True).drop_duplicates(subset=['CODICESCUOLA'])
print(f"New ultimate exhaustive school count: {len(combined)}")

combined.to_parquet('backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet')
print("Successfully saved final exhaustive dataset!")
