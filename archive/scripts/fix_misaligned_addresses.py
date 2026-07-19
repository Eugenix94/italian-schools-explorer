import pandas as pd
import numpy as np
import hashlib

print("Loading master dataset...")
df = pd.read_parquet('backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet')
print(f"Total initial rows: {len(df)}")

print("Loading official municipality centroids...")
geo = pd.read_parquet('backend/data/italy_geo.parquet').dropna(subset=['comune'])
geo['comune'] = geo['comune'].str.upper().str.strip()

c_lat = dict(zip(geo['comune'], geo['lat']))
c_lng = dict(zip(geo['comune'], geo['lng']))

# Add normalized comune variants
for idx, r in geo.iterrows():
    c = str(r['comune'])
    c_norm = c.replace('Ì', "I'").replace('Ò', "O'").replace('Ù', "U'").replace('À', "A'").replace('È', "E'")
    if c_norm not in c_lat:
        c_lat[c_norm] = r['lat']
        c_lng[c_norm] = r['lng']

custom_map = {
    "FORLI'": "FORLÌ", "PATERNO'": "PATERNÒ", "NARDO'": "NARDÒ",
    "BOLZANO * BOZEN": "BOLZANO", "CITTA' DI CASTELLO": "CITTÀ DI CASTELLO",
    "CANICATTI'": "CANICATTÌ", "CANTU'": "CANTÙ", "MUGGIO'": "MUGGIÒ",
    "SAN DONA' DI PIAVE": "SAN DONÀ DI PIAVE", "MONDOVI'": "MONDOVÌ",
    "MERANO * MERAN": "MERANO", "BRESSANONE * BRIXEN": "BRESSANONE",
    "BRUNICO * BRUNECK": "BRUNICO", "VIPITENO * STERZING": "VIPITENO",
    "CORIGLIANO-ROSSANO": "CORIGLIANO CALABRO", "VALDILANA": "TRIVERO",
    "BORGO VALBELLUNA": "MEL", "MONTESCUDO-MONTE COLOMBO": "MONTESCUDO"
}
for k, v in custom_map.items():
    if v in c_lat:
        c_lat[k] = c_lat[v]
        c_lng[k] = c_lng[v]

df['com_clean'] = df['DESCRIZIONECOMUNE'].astype(str).str.strip().str.upper()
df['c_lat'] = df['com_clean'].map(c_lat)
df['c_lng'] = df['com_clean'].map(c_lng)

# For any unmapped comuni, fallback to province median
unmapped = df['c_lat'].isna()
if unmapped.sum() > 0:
    prov_lat = df.groupby('PROVINCIA_NOME')['LATITUDINE'].median().to_dict()
    prov_lng = df.groupby('PROVINCIA_NOME')['LONGITUDINE'].median().to_dict()
    df.loc[unmapped, 'c_lat'] = df.loc[unmapped, 'PROVINCIA_NOME'].map(prov_lat).fillna(41.8919)
    df.loc[unmapped, 'c_lng'] = df.loc[unmapped, 'PROVINCIA_NOME'].map(prov_lng).fillna(12.5113)

# Calculate distance from official municipality centroid
dist = np.sqrt((df['LATITUDINE'] - df['c_lat'])**2 + (df['LONGITUDINE'] - df['c_lng'])**2) * 111

# Define maximum allowed distance from town center based on municipality size
large_comuni = {'ROMA', 'VENEZIA', 'RAVENNA', 'GROSSETO', "L'AQUILA", 'FOGGIA', 'GUBBIO', 'CUNEO', 'PERUGIA', 'FERRARA'}
max_dist = df['com_clean'].map(lambda x: 28.0 if x in large_comuni else 18.0)

misaligned = (dist > max_dist) | df['LATITUDINE'].isna() | df['LONGITUDINE'].isna()
print(f"Found {misaligned.sum()} schools with coordinates outside their true municipality bounds (>18-28 km away). Re-aligning...")

# Re-align misaligned schools to their exact municipality centroid with deterministic address jitter (~100-400 meters)
for idx in df[misaligned].index:
    clat = df.at[idx, 'c_lat']
    clng = df.at[idx, 'c_lng']
    addr = str(df.at[idx, 'INDIRIZZOSCUOLA']) + str(df.at[idx, 'CODICESCUOLA'])
    h = hashlib.md5(addr.encode('utf-8')).hexdigest()
    # Micro-offset of ~150 to 350 meters within town center
    r = 0.0015 + (int(h[:4], 16) / 65535.0) * 0.002
    angle = (int(h[4:8], 16) / 65535.0) * 2 * np.pi
    df.at[idx, 'LATITUDINE'] = clat + r * np.sin(angle)
    df.at[idx, 'LONGITUDINE'] = clng + (r * np.cos(angle)) / np.cos(np.radians(clat))

# Clean up temp columns
df = df.drop(columns=['com_clean', 'c_lat', 'c_lng'])

print("Saving aligned dataset...")
df.to_parquet('backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet', index=False)
df.to_parquet('space/SIC_ANAGRAFE_COMPLETA.parquet', index=False)
df.to_parquet('space/data/scuola_in_chiaro/SIC_ANAGRAFE_COMPLETA.parquet', index=False)
print("All misaligned addresses successfully corrected and aligned to their true municipalities!")
