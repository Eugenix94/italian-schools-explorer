import pandas as pd, json, glob, os, math, numpy as np

print("1. Loading master dataset...")
df = pd.read_parquet('space/SIC_ANAGRAFE_COMPLETA.parquet')
print(f"Total rows: {len(df):,}")

print("2. Harvesting authentic addresses from all raw/processed sources...")
addr_map = {}

# A. From sic_raw JSONs
for f in glob.glob('backend/data/sic_raw/*.json'):
    try:
        with open(f, encoding='utf-8') as fp:
            d = json.load(fp)
            if isinstance(d, dict):
                for k, v in d.items():
                    a = str(v.get('indirizzo') or v.get('INDIRIZZOSCUOLA') or '').strip()
                    if a and len(a) > 4 and not any(w in a.upper() for w in ['VEDI SCHEDA', 'NON DISP', 'PRESIDIO', 'SEDE AMM', 'DA DEFIN']):
                        addr_map[k.strip().upper()] = a
            elif isinstance(d, list):
                for v in d:
                    c = str(v.get('codiceDebole') or v.get('CODICESCUOLA') or '').strip().upper()
                    a = str(v.get('indirizzo') or v.get('INDIRIZZOSCUOLA') or '').strip()
                    if c and a and len(a) > 4 and not any(w in a.upper() for w in ['VEDI SCHEDA', 'NON DISP', 'PRESIDIO', 'SEDE AMM', 'DA DEFIN']):
                        addr_map[c] = a
    except Exception: pass

# B. From MIM raw CSVs
for f in glob.glob('backend/data/raw_mim/*.csv'):
    try:
        sub = pd.read_csv(f, sep=',', dtype=str, on_bad_lines='skip', usecols=lambda c: c in ['CODICESCUOLA', 'CODICEISTITUTORIFERIMENTO', 'INDIRIZZOSCUOLA', 'INDIRIZZO'])
        code_col = 'CODICESCUOLA' if 'CODICESCUOLA' in sub.columns else ('CODICEISTITUTORIFERIMENTO' if 'CODICEISTITUTORIFERIMENTO' in sub.columns else None)
        addr_col = 'INDIRIZZOSCUOLA' if 'INDIRIZZOSCUOLA' in sub.columns else ('INDIRIZZO' if 'INDIRIZZO' in sub.columns else None)
        if code_col and addr_col:
            for _, r in sub[[code_col, addr_col]].dropna().iterrows():
                c = str(r[code_col]).strip().upper()
                a = str(r[addr_col]).strip()
                if c and a and len(a) > 4 and not any(w in a.upper() for w in ['VEDI SCHEDA', 'NON DISP', 'PRESIDIO', 'SEDE AMM', 'DA DEFIN']):
                    if c not in addr_map: addr_map[c] = a
    except Exception: pass

print(f"Total harvested street addresses: {len(addr_map):,}")

print("3. Building parent institute -> real address mapping from child plexes...")
# If an institute (like CT1A0410) does not have an address directly, borrow the real address of its child plexes!
good_df = df[~df['INDIRIZZOSCUOLA'].str.upper().str.contains('VEDI SCHEDA|NON DISP|PRESIDIO|SEDE AMM|DA DEFIN', regex=True, na=False)]
ist_to_child_addr = good_df.groupby('CODICEISTITUTO')['INDIRIZZOSCUOLA'].first().to_dict()
print(f"Parent institute mappings: {len(ist_to_child_addr):,}")

print("4. Applying real addresses to synthetic/bad records...")
fixed_addrs = 0
for idx, r in df.iterrows():
    c = str(r['CODICESCUOLA']).strip().upper()
    ist = str(r['CODICEISTITUTO']).strip().upper()
    curr_a = str(r.get('INDIRIZZOSCUOLA', '')).strip()
    is_synth = any(w in curr_a.upper() for w in ['VEDI SCHEDA', 'NON DISP', 'PRESIDIO', 'SEDE AMM', 'DA DEFIN', 'COMUNE DI']) or r['_source'] == 'MIM_AUTONOMIE_SYNTH'
    if is_synth:
        if c in addr_map:
            df.at[idx, 'INDIRIZZOSCUOLA'] = addr_map[c]
            fixed_addrs += 1
        elif ist in ist_to_child_addr and ist_to_child_addr[ist]:
            df.at[idx, 'INDIRIZZOSCUOLA'] = ist_to_child_addr[ist]
            fixed_addrs += 1
        elif ist in addr_map:
            df.at[idx, 'INDIRIZZOSCUOLA'] = addr_map[ist]
            fixed_addrs += 1

print(f"Replaced {fixed_addrs:,} synthetic/bad address records with real street addresses!")

print("5. Re-applying exact coordinates from sic_raw and geocode_cache...")
sic_coords = {}
for f in glob.glob('backend/data/sic_raw/*.json'):
    try:
        with open(f, encoding='utf-8') as fp:
            d = json.load(fp)
            if isinstance(d, dict):
                for k, v in d.items():
                    if v.get('latitudine') and v.get('longitudine'):
                        sic_coords[k.strip().upper()] = (float(v['latitudine']), float(v['longitudine']))
            elif isinstance(d, list):
                for v in d:
                    if v.get('codiceDebole') and v.get('latitudine') and v.get('longitudine'):
                        sic_coords[str(v['codiceDebole']).strip().upper()] = (float(v['latitudine']), float(v['longitudine']))
    except Exception: pass

cache = {}
if os.path.exists('backend/data/scuola_in_chiaro/geocode_cache.json'):
    with open('backend/data/scuola_in_chiaro/geocode_cache.json', encoding='utf-8') as fp:
        cache = json.load(fp)

exact_coords = 0
for idx, r in df.iterrows():
    c = str(r['CODICESCUOLA']).strip().upper()
    if c in sic_coords:
        df.at[idx, 'LATITUDINE'] = sic_coords[c][0]
        df.at[idx, 'LONGITUDINE'] = sic_coords[c][1]
        exact_coords += 1
        continue
    addr = str(r.get('INDIRIZZOSCUOLA', '')).strip()
    comune = str(r.get('DESCRIZIONECOMUNE', '')).strip()
    prov = str(r.get('PROVINCIA_NOME', '')).strip()
    cap = str(r.get('CAPSCUOLA', '')).strip()
    q1 = f"{addr}, {cap} {comune}, {prov}, Italy"
    q2 = f"{addr}, {comune}, {prov}, Italy"
    if q1 in cache and cache[q1]:
        df.at[idx, 'LATITUDINE'] = cache[q1][0]
        df.at[idx, 'LONGITUDINE'] = cache[q1][1]
        exact_coords += 1
    elif q2 in cache and cache[q2]:
        df.at[idx, 'LATITUDINE'] = cache[q2][0]
        df.at[idx, 'LONGITUDINE'] = cache[q2][1]
        exact_coords += 1

print(f"Applied exact street coordinates to {exact_coords:,} schools.")

print("6. Fast vectorized radial dispersion for overlapping points...")
df["_coord_key"] = df["LATITUDINE"].round(6).astype(str) + "_" + df["LONGITUDINE"].round(6).astype(str)
n_group = df.groupby("_coord_key")["CODICESCUOLA"].transform("count")
i_group = df.groupby("_coord_key").cumcount()

mask = n_group > 1
angles = 2 * np.pi * i_group[mask] / n_group[mask]
radius_m = 5.0
d_lat = (radius_m / 111320.0) * np.cos(angles)
cos_lat = np.cos(np.radians(df.loc[mask, "LATITUDINE"]))
cos_lat[cos_lat < 0.1] = 0.1
d_lon = (radius_m / (111320.0 * cos_lat)) * np.sin(angles)

df.loc[mask, "LATITUDINE"] += d_lat
df.loc[mask, "LONGITUDINE"] += d_lon
df.drop(columns=["_coord_key"], inplace=True)

print("7. Saving updated parquet dataset...")
df.to_parquet('space/SIC_ANAGRAFE_COMPLETA.parquet', index=False)
print("Complete!")
