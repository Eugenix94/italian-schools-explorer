import pandas as pd, unicodedata, re

def norm(s):
    s = str(s).upper().replace("'", "").replace("`", "")
    s = ''.join(c for c in unicodedata.normalize('NFD', s) if unicodedata.category(c) != 'Mn')
    return re.sub(r'[^A-Z]', '', s)

geo = pd.read_parquet('backend/data/italy_geo.parquet')
df = pd.read_parquet('backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet')

geo_norm = {norm(r['comune']): (r['lat'], r['lng']) for _, r in geo.iterrows()}

matched = 0
for _, r in df.iterrows():
    c = norm(r['DESCRIZIONECOMUNE'])
    if c in geo_norm:
        matched += 1
    else:
        for part in re.split(r'[-/*]', str(r['DESCRIZIONECOMUNE'])):
            if norm(part) in geo_norm:
                matched += 1
                break
print(f"Matched {matched} out of {len(df)} schools to official ISTAT comune centers!")
