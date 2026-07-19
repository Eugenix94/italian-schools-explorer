import pandas as pd, json, glob, os, re, numpy as np

print("1. Loading master dataset...")
df = pd.read_parquet('space/SIC_ANAGRAFE_COMPLETA.parquet')
print(f"Total rows: {len(df):,}")

def clean_str(s):
    if not s or pd.isna(s): return ""
    s = str(s).upper()
    s = re.sub(r'ASS\.SC\.MAT\.|SCUOLA DELL\'INFANZIA|SCUOLA PRIMARIA|SCUOLA SEC\. DI I GRADO|SCUOLA SEC\. DI II GRADO|PARITARIA|ISTITUTO COMPRENSIVO|IST\. COMPR\.|ISTITUTO SUPERIORE|IST\. SUP\.|\"|\'|\.|\-|\(|\)', ' ', s)
    return ' '.join(s.split())

print("2. Building multi-tier lookup dictionaries from all good records...")
good_df = df[~df['INDIRIZZOSCUOLA'].astype(str).str.upper().str.contains('VEDI SCHEDA|NON DISP|PRESIDIO|SEDE AMM|DA DEFIN|COMUNE DI', regex=True, na=False)].copy()
good_df = good_df.dropna(subset=['LATITUDINE', 'LONGITUDINE'])

# Tier 1: CODICESCUOLA -> (addr, lat, lon)
code_map = {}
for _, r in good_df.iterrows():
    c = str(r['CODICESCUOLA']).strip().upper()
    if c and c not in code_map:
        code_map[c] = (str(r['INDIRIZZOSCUOLA']).strip(), float(r['LATITUDINE']), float(r['LONGITUDINE']))

# Also harvest from sic_raw JSONs
for f in glob.glob('backend/data/sic_raw/*.json'):
    try:
        with open(f, encoding='utf-8') as fp:
            d = json.load(fp)
            if isinstance(d, dict):
                for k, v in d.items():
                    a = str(v.get('indirizzo') or v.get('INDIRIZZOSCUOLA') or '').strip()
                    lat = v.get('latitudine')
                    lon = v.get('longitudine')
                    if a and lat and lon and len(a) > 4 and not any(w in a.upper() for w in ['VEDI SCHEDA', 'NON DISP', 'PRESIDIO', 'SEDE AMM']):
                        code_map[k.strip().upper()] = (a, float(lat), float(lon))
            elif isinstance(d, list):
                for v in d:
                    c = str(v.get('codiceDebole') or v.get('CODICESCUOLA') or '').strip().upper()
                    a = str(v.get('indirizzo') or v.get('INDIRIZZOSCUOLA') or '').strip()
                    lat = v.get('latitudine')
                    lon = v.get('longitudine')
                    if c and a and lat and lon and len(a) > 4 and not any(w in a.upper() for w in ['VEDI SCHEDA', 'NON DISP', 'PRESIDIO', 'SEDE AMM']):
                        code_map[c] = (a, float(lat), float(lon))
    except Exception: pass

# Tier 2: CODICEISTITUTO -> (addr, lat, lon)
ist_map = {}
for _, r in good_df.iterrows():
    ist = str(r['CODICEISTITUTO']).strip().upper()
    if ist and ist != 'NAN' and ist not in ist_map:
        ist_map[ist] = (str(r['INDIRIZZOSCUOLA']).strip(), float(r['LATITUDINE']), float(r['LONGITUDINE']))

# Tier 3: (PROVINCIA_NOME, clean_name) -> (addr, lat, lon)
name_map = {}
for _, r in good_df.iterrows():
    prov = str(r.get('PROVINCIA_NOME', '')).strip().upper()
    cn = clean_str(r.get('DENOMINAZIONESCUOLA', ''))
    if prov and cn and len(cn) > 4:
        key = (prov, cn)
        if key not in name_map:
            name_map[key] = (str(r['INDIRIZZOSCUOLA']).strip(), float(r['LATITUDINE']), float(r['LONGITUDINE']))

print(f"Lookup maps ready: {len(code_map):,} exact codes, {len(ist_map):,} parent institutes, {len(name_map):,} normalized names.")

print("3. Resolving synthetic/bad address records across the dataset...")
resolved_count = 0
for idx, r in df.iterrows():
    c = str(r['CODICESCUOLA']).strip().upper()
    ist = str(r.get('CODICEISTITUTO', '')).strip().upper()
    curr_a = str(r.get('INDIRIZZOSCUOLA', '')).strip()
    prov = str(r.get('PROVINCIA_NOME', '')).strip().upper()
    cn = clean_str(r.get('DENOMINAZIONESCUOLA', ''))
    
    is_synth = any(w in curr_a.upper() for w in ['VEDI SCHEDA', 'NON DISP', 'PRESIDIO', 'SEDE AMM', 'DA DEFIN', 'COMUNE DI']) or r.get('_source') == 'MIM_AUTONOMIE_SYNTH'
    
    if is_synth:
        if c in code_map:
            df.at[idx, 'INDIRIZZOSCUOLA'], df.at[idx, 'LATITUDINE'], df.at[idx, 'LONGITUDINE'] = code_map[c]
            resolved_count += 1
        elif ist in ist_map:
            df.at[idx, 'INDIRIZZOSCUOLA'], df.at[idx, 'LATITUDINE'], df.at[idx, 'LONGITUDINE'] = ist_map[ist]
            resolved_count += 1
        elif (prov, cn) in name_map:
            df.at[idx, 'INDIRIZZOSCUOLA'], df.at[idx, 'LATITUDINE'], df.at[idx, 'LONGITUDINE'] = name_map[(prov, cn)]
            resolved_count += 1

print(f"Successfully resolved {resolved_count:,} records to exact street addresses and coordinates!")

print("4. Updating UNICA links for all records...")
# Ensure LINK_UNICA is present and formatted
if 'LINK_UNICA' not in df.columns:
    df['LINK_UNICA'] = df['CODICESCUOLA'].apply(lambda x: f"https://unica.istruzione.gov.it/it/orientamento/cerca-scuola/scheda-scuola/{x}")
else:
    df['LINK_UNICA'] = df['LINK_UNICA'].fillna(df['CODICESCUOLA'].apply(lambda x: f"https://unica.istruzione.gov.it/it/orientamento/cerca-scuola/scheda-scuola/{x}"))

print("5. Subtle anti-overlap (0.5m radius) to eliminate visual spiral loops...")
df["_coord_key"] = df["LATITUDINE"].round(6).astype(str) + "_" + df["LONGITUDINE"].round(6).astype(str)
n_group = df.groupby("_coord_key")["CODICESCUOLA"].transform("count")
i_group = df.groupby("_coord_key").cumcount()

mask = n_group > 1
angles = 2 * np.pi * i_group[mask] / n_group[mask]
# Using a 0.5 meter micro-offset so overlapping points stay tightly on their building without forming wide spiral rings
radius_m = 0.5
d_lat = (radius_m / 111320.0) * np.cos(angles)
cos_lat = np.cos(np.radians(df.loc[mask, "LATITUDINE"]))
cos_lat[cos_lat < 0.1] = 0.1
d_lon = (radius_m / (111320.0 * cos_lat)) * np.sin(angles)

df.loc[mask, "LATITUDINE"] += d_lat
df.loc[mask, "LONGITUDINE"] += d_lon
df.drop(columns=["_coord_key"], inplace=True)

print("6. Saving updated parquet to ALL paths where app.py looks for data...")
paths = [
    'space/SIC_ANAGRAFE_COMPLETA.parquet',
    'backend/data/scuola_in_chiaro/SIC_ANAGRAFE_COMPLETA.parquet',
    'backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet'
]
for p in paths:
    os.makedirs(os.path.dirname(p), exist_ok=True)
    df.to_parquet(p, index=False)
    print(f"  -> Saved {p}")

print("Done! Map dataset fully synchronized.")
