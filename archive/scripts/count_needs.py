import pandas as pd, math, unicodedata, re
df = pd.read_parquet('backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet')
geo = pd.read_parquet('backend/data/italy_geo.parquet')

def norm(s):
    s = str(s).upper().replace("'", "").replace("`", "")
    s = ''.join(c for c in unicodedata.normalize('NFD', s) if unicodedata.category(c) != 'Mn')
    return re.sub(r'[^A-Z]', '', s)

geo_norm = {norm(r['comune']): (r['lat'], r['lng']) for _, r in geo.iterrows()}

need_geocode = set()
for idx, r in df.iterrows():
    c = norm(r['DESCRIZIONECOMUNE'])
    addr = str(r['INDIRIZZOSCUOLA']).strip()
    prov = str(r['PROVINCIA_NOME']).strip()
    if c in geo_norm and not pd.isna(r['LATITUDINE']):
        ilat, ilon = geo_norm[c]
        dist_km = (((r['LATITUDINE'] - ilat) * 111)**2 + ((r['LONGITUDINE'] - ilon) * 111 * math.cos(math.radians(ilat)))**2)**0.5
        if dist_km > 2.5 and len(addr) > 2 and 'SNC' not in addr.upper():
            need_geocode.add(f"{addr}, {r['DESCRIZIONECOMUNE']}, {prov}, Italy")

print('Unique addresses >2.5 km from Comune center:', len(need_geocode))
