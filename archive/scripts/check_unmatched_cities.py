import pandas as pd, unicodedata, re

def norm(s):
    s = str(s).upper().replace("'", "").replace("`", "")
    s = ''.join(c for c in unicodedata.normalize('NFD', s) if unicodedata.category(c) != 'Mn')
    return re.sub(r'[^A-Z]', '', s)

geo = pd.read_parquet('backend/data/italy_geo.parquet')
df = pd.read_parquet('backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet')

geo_norm = {norm(r['comune']): (r['lat'], r['lng']) for _, r in geo.iterrows()}

unmatched_cities = df[~df['DESCRIZIONECOMUNE'].apply(norm).isin(geo_norm)]['DESCRIZIONECOMUNE'].value_counts()
print(unmatched_cities.head(30))
