import pandas as pd
import numpy as np
import io, urllib.request

print("1. Loading existing parquet dataset...")
df_sic = pd.read_parquet('backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet')
existing_codes = set(df_sic['CODICESCUOLA'].astype(str).str.strip().str.upper())
print(f"Existing rows: {len(df_sic)}")

urls = [
    'https://dati.istruzione.it/opendata/opendata/catalogo/elements1/SCUANAGRAFESTAT20252620250901.csv',
    'https://dati.istruzione.it/opendata/opendata/catalogo/elements1/SCUANAGRAFESTAT20242520250831.csv',
    'https://dati.istruzione.it/opendata/opendata/catalogo/elements1/SCUANAGRAFEPAR20252620250901.csv',
    'https://dati.istruzione.it/opendata/opendata/catalogo/elements1/SCUANAGRAFEPAR20242520250831.csv'
]

new_rows = []

for u in urls:
    fname = u.split('/')[-1]
    is_statale = '1' if 'STAT' in fname.upper() else '0'
    print(f"Scanning {fname}...")
    try:
        req = urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req) as resp:
            content = resp.read().decode('utf-8', errors='replace')
            df_csv = pd.read_csv(io.StringIO(content), sep=None, engine='python', dtype=str)
            
            # Identify key columns
            code_col = [c for c in df_csv.columns if 'CODIC' in c.upper() and 'SCUOL' in c.upper()][0]
            denom_col = [c for c in df_csv.columns if 'DENOM' in c.upper() and ('SCUOL' in c.upper() or 'IST' in c.upper())][0]
            comune_col = [c for c in df_csv.columns if 'COMUN' in c.upper()][0] if any('COMUN' in c.upper() for c in df_csv.columns) else None
            prov_col = [c for c in df_csv.columns if 'PROV' in c.upper()][0] if any('PROV' in c.upper() for c in df_csv.columns) else None
            reg_col = [c for c in df_csv.columns if 'REG' in c.upper()][0] if any('REG' in c.upper() for c in df_csv.columns) else None
            ind_col = [c for c in df_csv.columns if 'INDIR' in c.upper()][0] if any('INDIR' in c.upper() for c in df_csv.columns) else None
            tipo_col = [c for c in df_csv.columns if 'TIPO' in c.upper() or 'GRAD' in c.upper()][0] if any('TIPO' in c.upper() or 'GRAD' in c.upper() for c in df_csv.columns) else None
            ist_col = [c for c in df_csv.columns if 'ISTITUT' in c.upper() and 'CODIC' in c.upper()][0] if any('ISTITUT' in c.upper() and 'CODIC' in c.upper() for c in df_csv.columns) else code_col

            for idx, row in df_csv.iterrows():
                code = str(row[code_col]).strip().upper()
                if code and code != 'NAN' and code not in existing_codes:
                    existing_codes.add(code)
                    comune_val = str(row[comune_col]).strip() if comune_col and pd.notna(row[comune_col]) else "Non Specificato"
                    prov_val = str(row[prov_col]).strip() if prov_col and pd.notna(row[prov_col]) else "EE"
                    reg_val = str(row[reg_col]).strip() if reg_col and pd.notna(row[reg_col]) else "Altra"
                    denom_val = str(row[denom_col]).strip() if pd.notna(row[denom_col]) else f"Scuola {code}"
                    ind_val = str(row[ind_col]).strip() if ind_col and pd.notna(row[ind_col]) else f"Comune di {comune_val}"
                    tipo_val = str(row[tipo_col]).strip() if tipo_col and pd.notna(row[tipo_col]) else "Scuola Secondaria di II Grado"
                    ist_val = str(row[ist_col]).strip().upper() if pd.notna(row[ist_col]) else code

                    # Assign centroid lat/lon if matching commune in existing dataset
                    match_com = df_sic[df_sic['DESCRIZIONECOMUNE'].astype(str).str.upper() == comune_val.upper()]
                    if not match_com.empty:
                        lat = match_com['LATITUDINE'].median()
                        lon = match_com['LONGITUDINE'].median()
                    else:
                        lat = 41.8919
                        lon = 12.5113

                    new_rows.append({
                        'CODICESCUOLA': code,
                        'DENOMINAZIONESCUOLA': denom_val,
                        'CODICEISTITUTO': ist_val,
                        'DENOMINAZIONEISTITUTO': denom_val,
                        'DESCRIZIONECOMUNE': comune_val,
                        'COMUNE': comune_val,
                        'PROVINCIA_NOME': prov_val,
                        'REGIONE': reg_val,
                        'INDIRIZZOSCUOLA': ind_val,
                        'TIPO_ISTRUZIONE': tipo_val,
                        'SCUOLA_STATALE': is_statale,
                        'SCUOLA_PARITARIA': '0' if is_statale == '1' else '1',
                        'LATITUDINE': float(lat),
                        'LONGITUDINE': float(lon)
                    })
    except Exception as e:
        print(f"Error scanning {fname}: {e}")

print(f"Added {len(new_rows)} missing schools from official CSVs.")

if new_rows:
    df_new = pd.DataFrame(new_rows)
    df_sic = pd.concat([df_sic, df_new], ignore_index=True)

print("2. Fixing all NaNs and missing metadata across the dataset...")
df_sic['DESCRIZIONECOMUNE'] = df_sic['DESCRIZIONECOMUNE'].fillna(df_sic['COMUNE']).fillna('Non Specificato')
df_sic['COMUNE'] = df_sic['COMUNE'].fillna(df_sic['DESCRIZIONECOMUNE']).fillna('Non Specificato')

prov_to_reg = {'BOLZANO': 'Trentino-Alto Adige', 'TRENTO': 'Trentino-Alto Adige', 'AOSTA': "Valle d'Aosta"}
df_sic['REGIONE'] = df_sic['REGIONE'].fillna(df_sic['PROVINCIA_NOME'].map(prov_to_reg)).fillna('Altra')

df_sic['INDIRIZZOSCUOLA'] = df_sic['INDIRIZZOSCUOLA'].fillna('Vedi Scheda Scuola / Comune di ' + df_sic['DESCRIZIONECOMUNE'].astype(str))

def map_livello(t):
    t_up = str(t).upper()
    if 'INFANZIA' in t_up: return "Scuola dell'Infanzia"
    if 'PRIMARIA' in t_up: return 'Scuola Primaria'
    if 'I GRADO' in t_up: return 'Scuola Secondaria di I Grado'
    if 'COMPRENSIVO' in t_up: return 'Istituto Comprensivo'
    if 'CPIA' in t_up or 'ADULTI' in t_up or 'TERRITORIALE' in t_up: return 'Educazione degli Adulti'
    return 'Scuola Secondaria di II Grado'

df_sic['LIVELLO'] = df_sic['LIVELLO'].fillna(df_sic['TIPO_ISTRUZIONE'].apply(map_livello))

# Ensure coordinates are numeric
df_sic['LATITUDINE'] = pd.to_numeric(df_sic['LATITUDINE'], errors='coerce').fillna(41.8919)
df_sic['LONGITUDINE'] = pd.to_numeric(df_sic['LONGITUDINE'], errors='coerce').fillna(12.5113)

df_sic.to_parquet('backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet')

print("--- FINAL MASTER CATALOG AUDIT ---")
print(f"Total Master Records: {len(df_sic)}")
for c in ['CODICESCUOLA', 'DENOMINAZIONESCUOLA', 'LIVELLO', 'TIPO_ISTRUZIONE', 'INDIRIZZOSCUOLA', 'DESCRIZIONECOMUNE', 'COMUNE', 'PROVINCIA_NOME', 'REGIONE']:
    print(f"  {c:25s}: {df_sic[c].isna().sum()} NaNs")
