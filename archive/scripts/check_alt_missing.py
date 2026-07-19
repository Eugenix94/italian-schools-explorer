import urllib.request, pandas as pd, io, json

with open('backend/data/discovered_links.json', 'r') as f:
    data = json.load(f)
alt_urls = [d['url'] for d in data if str(d.get('dataset_id', '')).startswith('ALT')]

df_master = pd.read_parquet('backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet')
master_codes = set(df_master['CODICESCUOLA'])
print('Master codes count:', len(master_codes))

alt_codes = set()
for u in alt_urls:
    try:
        name = u.split('/')[-1]
        req = urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req) as resp:
            content = resp.read().decode('utf-8', errors='replace')
            df_csv = pd.read_csv(io.StringIO(content), usecols=[0], sep=None, engine='python', dtype=str)
            col = df_csv.columns[0]
            alt_codes.update(df_csv[col].dropna().str.strip().str.upper().tolist())
            print(f'Processed {name}: unique codes so far = {len(alt_codes)}')
    except Exception as e:
        print('Error on', u, e)

missing_from_master = alt_codes - master_codes
print('Total ALT school codes:', len(alt_codes))
print('Missing from our master dataset:', len(missing_from_master))
if missing_from_master:
    print('Sample missing codes:', list(missing_from_master)[:30])
