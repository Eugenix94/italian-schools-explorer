import pandas as pd
import numpy as np

print("Loading master dataset...")
df = pd.read_parquet('backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet')
scuole = set(df['CODICESCUOLA'])
istituti = set(df['CODICEISTITUTO'])
missing_ist = [i for i in istituti if i and i not in scuole]
print(f"Current rows: {len(df)}")
print(f"Missing parent institutes to synthesize: {len(missing_ist)}")

grouped = df.groupby('CODICEISTITUTO')

new_rows = []
for ist_code in missing_ist:
    sub = grouped.get_group(ist_code)
    first = sub.iloc[0]
    
    lat = sub['LATITUDINE'].median()
    lon = sub['LONGITUDINE'].median()
    if pd.isna(lat) or lat == 41.8919:
        lat, lon = first['LATITUDINE'], first['LONGITUDINE']
        
    comune = sub['DESCRIZIONECOMUNE'].mode()[0] if not sub['DESCRIZIONECOMUNE'].mode().empty else first['DESCRIZIONECOMUNE']
    prov = sub['PROVINCIA_NOME'].mode()[0] if not sub['PROVINCIA_NOME'].mode().empty else first['PROVINCIA_NOME']
    reg = sub['REGIONE'].mode()[0] if not sub['REGIONE'].mode().empty else first['REGIONE']
    
    denom = str(first['DENOMINAZIONEISTITUTO']).strip()
    if not denom or denom == 'nan':
        denom = f"Istituto Autonomo {ist_code}"
        
    row = {
        'CODICESCUOLA': str(ist_code),
        'DENOMINAZIONESCUOLA': denom,
        'CODICEISTITUTO': str(ist_code),
        'DENOMINAZIONEISTITUTO': denom,
        'EMAIL': str(first.get('EMAIL', '') or ''),
        'TELEFONO': str(first.get('TELEFONO', '') or ''),
        'INDIRIZZOSCUOLA': f"Sede Amministrativa - Comune di {comune}",
        'DESCRIZIONECOMUNE': str(comune),
        'PROVINCIA_NOME': str(prov),
        'CAPSCUOLA': str(first.get('CAPSCUOLA', '') or ''),
        'LATITUDINE': float(lat),
        'LONGITUDINE': float(lon),
        'SCUOLA_STATALE': str(first.get('SCUOLA_STATALE', '1') or '1'),
        'SCUOLA_PARITARIA': str(first.get('SCUOLA_PARITARIA', '0') or '0'),
        'TIPO_ISTRUZIONE_COD': 'IST',
        'TIPO_ISTRUZIONE': 'Istituto Autonomo / Direzione Didattica',
        'LIVELLO': 'Istituto Principale / Direttiva',
        'TRIPARTITA': None if pd.isna(first.get('TRIPARTITA')) else str(first.get('TRIPARTITA')),
        'IS_CARCERARIA_OSPEDALIERA': bool(first.get('IS_CARCERARIA_OSPEDALIERA', False)),
        '_source': 'MIM_AUTONOMIE_SYNTH',
        '_extracted_at': pd.Timestamp.now().isoformat(),
        'REGIONE': str(reg),
        'COMUNE': str(comune),
        'DESCRIZIONETIPOLOGIAGRADOISTRUZIONESCUOLA': 'Istituto Principale',
        'INDIRIZZO': None
    }
    new_rows.append(row)

df_new = pd.DataFrame(new_rows)
df_combined = pd.concat([df, df_new], ignore_index=True)
print(f"New holistic row count: {len(df_combined)}")

df_combined.to_parquet('backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet')
print("Successfully saved updated holistic dataset!")
