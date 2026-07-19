import pandas as pd
import numpy as np

print("Loading dataset...")
df = pd.read_parquet('backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet')
print(f"Total initial rows: {len(df)}")

# 1. Standardize REGIONE casing
reg_map = {
    'ABRUZZO': 'Abruzzo',
    'BASILICATA': 'Basilicata',
    'CALABRIA': 'Calabria',
    'CAMPANIA': 'Campania',
    'EMILIA-ROMAGNA': 'Emilia-Romagna',
    'FRIULI-VENEZIA GIULIA': 'Friuli-Venezia Giulia',
    'LAZIO': 'Lazio',
    'LIGURIA': 'Liguria',
    'LOMBARDIA': 'Lombardia',
    'MARCHE': 'Marche',
    'MOLISE': 'Molise',
    'PIEMONTE': 'Piemonte',
    'PUGLIA': 'Puglia',
    'SARDEGNA': 'Sardegna',
    'SICILIA': 'Sicilia',
    'TOSCANA': 'Toscana',
    'TRENTINO-ALTO ADIGE': 'Trentino-Alto Adige',
    'UMBRIA': 'Umbria',
    "VALLE D'AOSTA": "Valle d'Aosta",
    'VENETO': 'Veneto',
    'ITALIA': 'Italia'
}
df['REGIONE'] = df['REGIONE'].astype(str).str.strip().map(lambda x: reg_map.get(x.upper(), x.title() if x != 'nan' else 'Sconosciuta'))

# Fix universities with REGIONE == 'Italia' if possible based on Comune
# But let's keep them as 'Italia (Post-Secondaria)' or map them if comune is known
df.loc[df['REGIONE'] == 'Italia', 'REGIONE'] = 'Nazionale / Post-Secondaria'

# Standardize PROVINCIA_NOME to UPPERCASE
df['PROVINCIA_NOME'] = df['PROVINCIA_NOME'].astype(str).str.strip().str.upper()
df.loc[df['PROVINCIA_NOME'] == 'NAN', 'PROVINCIA_NOME'] = 'IT'

# Standardize DESCRIZIONECOMUNE and COMUNE
df['DESCRIZIONECOMUNE'] = df['DESCRIZIONECOMUNE'].astype(str).str.strip().str.upper()
df.loc[df['DESCRIZIONECOMUNE'] == 'NAN', 'DESCRIZIONECOMUNE'] = 'SCONOSCIUTO'
df['COMUNE'] = df['DESCRIZIONECOMUNE']

print("Standardized regions:", sorted(df['REGIONE'].unique()))

# 2. Fix Coordinates using official Municipality centroids
print("Loading italy_geo.parquet...")
geo = pd.read_parquet('backend/data/italy_geo.parquet').dropna(subset=['comune'])
geo['comune'] = geo['comune'].str.upper().str.strip()

geo_lat = dict(zip(geo['comune'], geo['lat']))
geo_lng = dict(zip(geo['comune'], geo['lng']))

# Add normalized versions
for idx, r in geo.iterrows():
    c = str(r['comune'])
    c_norm = c.replace('Ì', "I'").replace('Ò', "O'").replace('Ù', "U'").replace('À', "A'").replace('È', "E'")
    if c_norm not in geo_lat:
        geo_lat[c_norm] = r['lat']
        geo_lng[c_norm] = r['lng']

# Extensive custom map for merged or varied comuni
custom_map = {
    "FORLI'": "FORLÌ",
    "PATERNO'": "PATERNÒ",
    "NARDO'": "NARDÒ",
    "BOLZANO * BOZEN": "BOLZANO",
    "CITTA' DI CASTELLO": "CITTÀ DI CASTELLO",
    "CANICATTI'": "CANICATTÌ",
    "CANTU'": "CANTÙ",
    "MUGGIO'": "MUGGIÒ",
    "SAN DONA' DI PIAVE": "SAN DONÀ DI PIAVE",
    "MONDOVI'": "MONDOVÌ",
    "MERANO * MERAN": "MERANO",
    "CIRO' MARINA": "CIRÒ MARINA",
    "CEFALU'": "CEFALÙ",
    "BRESSANONE * BRIXEN": "BRESSANONE",
    "BRUNICO * BRUNECK": "BRUNICO",
    "VIPITENO * STERZING": "VIPITENO",
    "LAIVES * LEIFERS": "LAIVES",
    "APPIANO SULLA STRADA DEL VINO * EPPAN AN DER": "APPIANO SULLA STRADA DEL VINO",
    "APPIANO SULLA STRADA DEL VINO * EPPAN AN DER WEINS": "APPIANO SULLA STRADA DEL VINO",
    "LANA * LANA": "LANA",
    "SILANDRO * SCHLANDERS": "SILANDRO",
    "CORIGLIANO-ROSSANO": "CORIGLIANO CALABRO", # Center of Corigliano-Rossano
    "VALDILANA": "TRIVERO", # Center of Valdilana
    "BORGO VALBELLUNA": "MEL", # Center of Borgo Valbelluna
    "MONTESCUDO-MONTE COLOMBO": "MONTESCUDO",
    "SASSOCORVARO AUDITORE": "SASSOCORVARO",
    "PIEVE DEL GRAPPA": "CRESPANO DEL GRAPPA",
    "SORBOLO MEZZANI": "SORBOLO",
    "CASTELFRANCO PIANDISCO": "CASTELFRANCO DI SOPRA",
    "LATERINA PERGINE VALDARNO": "LATERINA",
    "BARBERINO TAVARNELLE": "BARBERINO VAL D'ELSA",
    "GATTICO-VERUNO": "GATTICO",
    "BORGO VENETO": "SALETTO",
    "BELLARIA-IGEA-MARINA": "BELLARIA IGEA MARINA",
    "MONTECATINI TERME": "MONTECATINI-TERME",
    "MASSA-CARRARA": "MASSA",
    "BARLETTA-ANDRIA-TRANI": "BARLETTA",
    "DUINO AURISINA": "DUINO-AURISINA",
    "SAN DORLIGO DELLA VALLE DOLINA": "SAN DORLIGO DELLA VALLE",
    "SAN DORLIGO DELLA VALLE   DOLINA": "SAN DORLIGO DELLA VALLE",
    "GIARDINI NAXOS": "GIARDINI-NAXOS",
    "MISILISCEMI": "TRAPANI",
    "MALLES VENOSTA * MALS": "MALLES VENOSTA",
    "SANTO STINO DI LIVENZA": "SAN STINO DI LIVENZA",
    "CHATILLON": "CHÂTILLON",
    "NEGRAR DI VALPOLICELLA": "NEGRAR",
    "SARENTINO * SARNTAL": "SARENTINO",
    "SAN GIORGIO BIGARELLO": "SAN GIORGIO DI MANTOVA",
    "SEDE UNIVERSITARIA": "ROMA" # National default center for virtual university admin rows
}

for k, v in custom_map.items():
    if v in geo_lat:
        geo_lat[k] = geo_lat[v]
        geo_lng[k] = geo_lng[v]

df['c_lat'] = df['DESCRIZIONECOMUNE'].map(geo_lat)
df['c_lng'] = df['DESCRIZIONECOMUNE'].map(geo_lng)

# Check remaining unmatched
unmatched_mask = df['c_lat'].isna()
if unmatched_mask.sum() > 0:
    print(f"Fallback mapping for {unmatched_mask.sum()} remaining unmatched rows using Province median...")
    prov_lat = df.groupby('PROVINCIA_NOME')['LATITUDINE'].median().to_dict()
    prov_lng = df.groupby('PROVINCIA_NOME')['LONGITUDINE'].median().to_dict()
    df.loc[unmatched_mask, 'c_lat'] = df.loc[unmatched_mask, 'PROVINCIA_NOME'].map(prov_lat).fillna(41.8919)
    df.loc[unmatched_mask, 'c_lng'] = df.loc[unmatched_mask, 'PROVINCIA_NOME'].map(prov_lng).fillna(12.5113)

# Now check current coordinates against c_lat / c_lng
df['LATITUDINE'] = pd.to_numeric(df['LATITUDINE'], errors='coerce')
df['LONGITUDINE'] = pd.to_numeric(df['LONGITUDINE'], errors='coerce')

# Flag invalid or out of box
bad_box = (df['LATITUDINE'].isna() | (df['LATITUDINE'] < 35) | (df['LATITUDINE'] > 48) | 
           df['LONGITUDINE'].isna() | (df['LONGITUDINE'] < 5) | (df['LONGITUDINE'] > 20))

# Distance check (~1 deg = 111 km). If > 15 km (0.135 deg) from official Comune centroid, snap it back!
dist = np.sqrt((df['LATITUDINE'] - df['c_lat'])**2 + (df['LONGITUDINE'] - df['c_lng'])**2) * 111
bad_dist = dist > 15

to_fix = bad_box | bad_dist
print(f"Snapping {to_fix.sum()} schools (missing or out of area >15km) to their official Municipality centroid...")

df.loc[to_fix, 'LATITUDINE'] = df.loc[to_fix, 'c_lat']
df.loc[to_fix, 'LONGITUDINE'] = df.loc[to_fix, 'c_lng']

# Clean up temporary columns
df = df.drop(columns=['c_lat', 'c_lng'])

print("Final coordinates check:")
print("Lat min/max:", df['LATITUDINE'].min(), df['LATITUDINE'].max())
print("Lon min/max:", df['LONGITUDINE'].min(), df['LONGITUDINE'].max())
print("Null coords:", df['LATITUDINE'].isna().sum())

# Save back to parquet
output_path = 'backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet'
df.to_parquet(output_path, index=False)
print(f"Successfully saved corrected dataset with {len(df)} rows to {output_path}!")
