import pandas as pd, numpy as np, math, unicodedata, re
df = pd.read_parquet('backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet')
geo = pd.read_parquet('backend/data/italy_geo.parquet')

def norm(s):
    s = str(s).upper().replace("'", "").replace("`", "")
    s = ''.join(c for c in unicodedata.normalize('NFD', s) if unicodedata.category(c) != 'Mn')
    return re.sub(r'[^A-Z]', '', s)

geo_norm = {norm(r['comune']): (r['lat'], r['lng']) for _, r in geo.iterrows()}

outliers = []
for idx, r in df.iterrows():
    c = norm(r['DESCRIZIONECOMUNE'])
    if c in geo_norm and not pd.isna(r['LATITUDINE']):
        ilat, ilon = geo_norm[c]
        dist_km = (((r['LATITUDINE'] - ilat) * 111)**2 + ((r['LONGITUDINE'] - ilon) * 111 * math.cos(math.radians(ilat)))**2)**0.5
        if dist_km > 3.0:
            outliers.append((r['CODICESCUOLA'], r['DESCRIZIONECOMUNE'], r['INDIRIZZOSCUOLA'], round(dist_km,1)))

print('Schools >3.0 km from Comune center:', len(outliers))
for o in outliers[:15]:
    print(o)
