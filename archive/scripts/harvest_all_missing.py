import os, glob, re, pandas as pd

print("Loading master dataset...")
df_sic = pd.read_parquet('backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet')
existing_codes = set(df_sic['CODICESCUOLA'].astype(str).str.strip().str.upper())
print(f"Master dataset count: {len(existing_codes)}")

code_re = re.compile(r'^[A-Z]{2}[A-Z0-9]{6}[0-9A-Z]{2}$')

found_rows = {}

files = (
    glob.glob('backend/data/studenti/*.parquet') +
    glob.glob('backend/data/edilizia/*.parquet') +
    glob.glob('backend/data/scuola_in_chiaro/*.parquet')
)

for p in files:
    if 'SIC_ANAGRAFE_COMPLETA' in p: continue
    try:
        df = pd.read_parquet(p)
        for col in df.columns:
            if any(k in col.upper() for k in ['CODIC', 'SCUOL', 'ISTITUT', 'PLESS']):
                for idx, val in df[col].dropna().items():
                    c = str(val).strip().upper()
                    if len(c) == 10 and code_re.match(c) and c not in existing_codes and c not in found_rows:
                        # Try to get metadata from this row
                        row = df.loc[idx]
                        comune = str(row.get('DESCRIZIONECOMUNE', row.get('COMUNE', 'Non Specificato'))).strip()
                        if comune == 'nan' or not comune: comune = 'Non Specificato'
                        prov = str(row.get('PROVINCIA_NOME', row.get('PROVINCIA', 'EE'))).strip()
                        if prov == 'nan' or not prov: prov = 'EE'
                        denom = str(row.get('DENOMINAZIONESCUOLA', row.get('DENOMINAZIONEISTITUTO', f'Scuola {c}'))).strip()
                        if denom == 'nan' or not denom: denom = f'Scuola {c}'
                        tipo = str(row.get('TIPO_ISTRUZIONE', row.get('DESCRIZIONETIPOLOGIAGRADOISTRUZIONESCUOLA', 'Scuola Secondaria di II Grado'))).strip()
                        if tipo == 'nan' or not tipo: tipo = 'Scuola Secondaria di II Grado'

                        found_rows[c] = {
                            'CODICESCUOLA': c,
                            'DENOMINAZIONESCUOLA': denom,
                            'CODICEISTITUTO': c,
                            'DENOMINAZIONEISTITUTO': denom,
                            'DESCRIZIONECOMUNE': comune,
                            'COMUNE': comune,
                            'PROVINCIA_NOME': prov,
                            'REGIONE': 'Altra',
                            'INDIRIZZOSCUOLA': f'Comune di {comune}',
                            'TIPO_ISTRUZIONE': tipo,
                            'SCUOLA_STATALE': '1',
                            'SCUOLA_PARITARIA': '0',
                            'LATITUDINE': 41.8919,
                            'LONGITUDINE': 12.5113
                        }
    except Exception as e:
        pass

print(f"Total newly harvested missing codes from all internal data files: {len(found_rows)}")

if found_rows:
    df_new = pd.DataFrame(list(found_rows.values()))
    
    # Map coordinates from known municipalities
    comune_coords = df_sic.groupby('DESCRIZIONECOMUNE')[['LATITUDINE', 'LONGITUDINE']].median().to_dict(orient='index')
    for idx, r in df_new.iterrows():
        com = r['DESCRIZIONECOMUNE']
        if com in comune_coords and not pd.isna(comune_coords[com]['LATITUDINE']):
            df_new.at[idx, 'LATITUDINE'] = comune_coords[com]['LATITUDINE']
            df_new.at[idx, 'LONGITUDINE'] = comune_coords[com]['LONGITUDINE']

    df_sic = pd.concat([df_sic, df_new], ignore_index=True)

    # Patch fields
    prov_to_reg = {'BOLZANO': 'Trentino-Alto Adige', 'TRENTO': 'Trentino-Alto Adige', 'AOSTA': "Valle d'Aosta"}
    reg_map = df_sic.groupby('PROVINCIA_NOME')['REGIONE'].agg(lambda x: x.mode()[0] if not x.mode().empty else 'Altra').to_dict()
    reg_map.update(prov_to_reg)
    df_sic['REGIONE'] = df_sic['PROVINCIA_NOME'].map(reg_map).fillna('Altra')

    def map_livello(t):
        t_up = str(t).upper()
        if 'INFANZIA' in t_up: return "Scuola dell'Infanzia"
        if 'PRIMARIA' in t_up: return 'Scuola Primaria'
        if 'I GRADO' in t_up: return 'Scuola Secondaria di I Grado'
        if 'COMPRENSIVO' in t_up: return 'Istituto Comprensivo'
        if 'CPIA' in t_up or 'ADULTI' in t_up or 'TERRITORIALE' in t_up: return 'Educazione degli Adulti'
        return 'Scuola Secondaria di II Grado'

    df_sic['LIVELLO'] = df_sic['TIPO_ISTRUZIONE'].apply(map_livello)

    df_sic.to_parquet('backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet')
    print(f"Updated Master Catalog Count: {len(df_sic)}")
else:
    print("No additional school codes found across internal datasets.")
