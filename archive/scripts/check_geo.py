import pandas as pd
import numpy as np

df = pd.read_parquet('backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet')
geo = pd.read_parquet('backend/data/italy_geo.parquet').dropna(subset=['comune'])
geo['comune'] = geo['comune'].str.upper()

geo_lat = dict(zip(geo['comune'], geo['lat']))
geo_lng = dict(zip(geo['comune'], geo['lng']))

for idx, r in geo.iterrows():
    c = str(r['comune'])
    c_norm = c.replace('Ì', "I'").replace('Ò', "O'").replace('Ù', "U'").replace('À', "A'").replace('È', "E'")
    if c_norm not in geo_lat:
        geo_lat[c_norm] = r['lat']
        geo_lng[c_norm] = r['lng']

# Custom mappings for common unmatched names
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
    "LANA * LANA": "LANA",
    "SILANDRO * SCHLANDERS": "SILANDRO"
}

for k, v in custom_map.items():
    if v in geo_lat:
        geo_lat[k] = geo_lat[v]
        geo_lng[k] = geo_lng[v]

df['c_lat'] = df['DESCRIZIONECOMUNE'].astype(str).str.upper().map(geo_lat)
df['c_lng'] = df['DESCRIZIONECOMUNE'].astype(str).str.upper().map(geo_lng)

dist = np.sqrt((df['LATITUDINE'] - df['c_lat'])**2 + (df['LONGITUDINE'] - df['c_lng'])**2) * 111 # km

unmatched = df[df['c_lat'].isna()]
print("Top unmatched:", unmatched['DESCRIZIONECOMUNE'].value_counts().head(30))
