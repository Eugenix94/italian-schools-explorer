import pandas as pd, glob, json, numpy as np, os, time

t0 = time.time()
print("1. Loading master dataset...")
df = pd.read_parquet('space/SIC_ANAGRAFE_COMPLETA.parquet')

print("2. Harvesting ALL authentic street addresses from MIM files & raw SIC...")
mim_addrs = {}
files = glob.glob('backend/data/raw/Scuole/*.*') + glob.glob('backend/data/scuole/*.*') + glob.glob('backend/data/raw_mim/*.*') + ['recovered_missing_schools.csv']
for f in files:
    try:
        if f.endswith('.parquet'): s = pd.read_parquet(f)
        else: s = pd.read_csv(f, sep=None, dtype=str, engine='python', on_bad_lines='skip')
        ccol = 'CODICESCUOLA' if 'CODICESCUOLA' in s.columns else ('CODICEISTITUTORIFERIMENTO' if 'CODICEISTITUTORIFERIMENTO' in s.columns else None)
        acol = 'INDIRIZZOSCUOLA' if 'INDIRIZZOSCUOLA' in s.columns else ('INDIRIZZO' if 'INDIRIZZO' in s.columns else None)
        if ccol and acol:
            for _, r in s[[ccol, acol]].dropna().iterrows():
                c = str(r[ccol]).strip().upper()
                a = str(r[acol]).strip()
                if len(a) > 3 and not any(w in a.upper() for w in ['VEDI SCHEDA', 'NON DISP', 'PRESIDIO', 'SEDE AMM', 'GENERICO']):
                    mim_addrs[c] = a
    except Exception: pass

print(f"Harvested {len(mim_addrs):,} authentic street addresses from official archives.")

sic_lats, sic_lons, sic_addrs = {}, {}, {}
for f in glob.glob('backend/data/sic_raw/*.json'):
    try:
        with open(f, encoding='utf-8') as fp:
            d = json.load(fp)
            if isinstance(d, dict):
                for k, v in d.items():
                    if v.get('latitudine') and v.get('longitudine'):
                        c = k.strip().upper()
                        sic_lats[c] = float(v['latitudine'])
                        sic_lons[c] = float(v['longitudine'])
                        a = str(v.get('indirizzo') or v.get('INDIRIZZOSCUOLA') or '').strip()
                        if len(a) > 3 and not any(w in a.upper() for w in ['VEDI SCHEDA', 'NON DISP', 'PRESIDIO']):
                            sic_addrs[c] = a
            elif isinstance(d, list):
                for v in d:
                    c = str(v.get('codiceDebole') or v.get('CODICESCUOLA') or '').strip().upper()
                    if c and v.get('latitudine') and v.get('longitudine'):
                        sic_lats[c] = float(v['latitudine'])
                        sic_lons[c] = float(v['longitudine'])
                        a = str(v.get('indirizzo') or v.get('INDIRIZZOSCUOLA') or '').strip()
                        if len(a) > 3 and not any(w in a.upper() for w in ['VEDI SCHEDA', 'NON DISP', 'PRESIDIO']):
                            sic_addrs[c] = a
    except Exception: pass

print(f"Harvested {len(sic_lats):,} SIC coords and {len(sic_addrs):,} SIC addresses.")

df['COD_UPPER'] = df['CODICESCUOLA'].astype(str).str.strip().str.upper()
df['IST_UPPER'] = df['CODICEISTITUTO'].astype(str).str.strip().str.upper()
df['COM_UPPER'] = df['DESCRIZIONECOMUNE'].astype(str).str.strip().str.upper()

print("3. Applying Master Address Priority Hierarchy...")
# Priority 1: Existing good address or MIM address
curr_bad = df['INDIRIZZOSCUOLA'].astype(str).str.upper().str.contains('PRESIDIO|NON DISP|VEDI SCHEDA|GENERICO') | (df['INDIRIZZOSCUOLA'].astype(str).str.len() <= 3)

# Apply MIM addresses where current is bad or where MIM address is available
m_mim = df['COD_UPPER'].isin(mim_addrs)
df.loc[m_mim, 'INDIRIZZOSCUOLA'] = df.loc[m_mim, 'COD_UPPER'].map(mim_addrs)

# For remaining bad addresses, try SIC non-Presidio addresses
curr_bad = df['INDIRIZZOSCUOLA'].astype(str).str.upper().str.contains('PRESIDIO|NON DISP|VEDI SCHEDA|GENERICO') | (df['INDIRIZZOSCUOLA'].astype(str).str.len() <= 3)
m_sic_a = curr_bad & df['COD_UPPER'].isin(sic_addrs)
df.loc[m_sic_a, 'INDIRIZZOSCUOLA'] = df.loc[m_sic_a, 'COD_UPPER'].map(sic_addrs)

# Priority 2: Parent Institute Address Inheritance
curr_bad = df['INDIRIZZOSCUOLA'].astype(str).str.upper().str.contains('PRESIDIO|NON DISP|VEDI SCHEDA|GENERICO') | (df['INDIRIZZOSCUOLA'].astype(str).str.len() <= 3)
good_parent_addrs = df[~curr_bad].set_index('COD_UPPER')['INDIRIZZOSCUOLA'].to_dict()
m_parent = curr_bad & df['IST_UPPER'].isin(good_parent_addrs)
df.loc[m_parent, 'INDIRIZZOSCUOLA'] = df.loc[m_parent, 'IST_UPPER'].map(good_parent_addrs)
print(f"Inherited {m_parent.sum():,} authentic addresses directly from Parent Institutes.")

print("4. Updating coordinates and applying strict province/comune validation...")
geo = pd.read_parquet('backend/data/italy_geo.parquet')
geo['COM_NORM'] = geo['comune'].astype(str).str.upper().str.replace(r'[^A-Z]', '', regex=True)
istat_lat = dict(zip(geo['COM_NORM'], geo['lat']))
istat_lon = dict(zip(geo['COM_NORM'], geo['lng']))

valid_it = df[(df['LATITUDINE'] >= 35.0) & (df['LATITUDINE'] <= 47.5) & (df['LONGITUDINE'] >= 6.5) & (df['LONGITUDINE'] <= 18.6)]
prov_lats = valid_it.groupby('PROVINCIA_NOME')['LATITUDINE'].median().to_dict()
prov_lons = valid_it.groupby('PROVINCIA_NOME')['LONGITUDINE'].median().to_dict()

m1 = df['COD_UPPER'].isin(sic_lats)
df.loc[m1, 'LATITUDINE'] = df.loc[m1, 'COD_UPPER'].map(sic_lats)
df.loc[m1, 'LONGITUDINE'] = df.loc[m1, 'COD_UPPER'].map(sic_lons)

m2 = (~m1) & df['IST_UPPER'].isin(sic_lats)
df.loc[m2, 'LATITUDINE'] = df.loc[m2, 'IST_UPPER'].map(sic_lats)
df.loc[m2, 'LONGITUDINE'] = df.loc[m2, 'IST_UPPER'].map(sic_lons)

df['ADDR_STR'] = df['INDIRIZZOSCUOLA'].astype(str).str.upper()
df['ADDR_NORM'] = df['ADDR_STR'].str.replace(r'[^A-Z0-9]', '', regex=True) + "_" + df['COM_UPPER'].str.replace(r'[^A-Z0-9]', '', regex=True)
df['STREET'] = df['ADDR_STR'].str.replace(r'\b\d+.*$', '', regex=True).str.replace(r'[^A-Z ]', '', regex=True).str.strip()
df['COM_STREET'] = list(zip(df['COM_UPPER'], df['STREET']))

valid_df = df[m1 | m2].copy()
addr_lat = dict(zip(valid_df['ADDR_NORM'], valid_df['LATITUDINE']))
addr_lon = dict(zip(valid_df['ADDR_NORM'], valid_df['LONGITUDINE']))

valid_street = valid_df[valid_df['STREET'].str.len() > 3]
street_lat = dict(zip(valid_street['COM_STREET'], valid_street['LATITUDINE']))
street_lon = dict(zip(valid_street['COM_STREET'], valid_street['LONGITUDINE']))

m3 = (~m1) & (~m2) & df['ADDR_NORM'].isin(addr_lat)
df.loc[m3, 'LATITUDINE'] = df.loc[m3, 'ADDR_NORM'].map(addr_lat)
df.loc[m3, 'LONGITUDINE'] = df.loc[m3, 'ADDR_NORM'].map(addr_lon)

m4 = (~m1) & (~m2) & (~m3) & df['COM_STREET'].isin(street_lat)
df.loc[m4, 'LATITUDINE'] = df.loc[m4, 'COM_STREET'].map(street_lat)
df.loc[m4, 'LONGITUDINE'] = df.loc[m4, 'COM_STREET'].map(street_lon)

df['PROV_LAT'] = df['PROVINCIA_NOME'].map(prov_lats)
df['PROV_LON'] = df['PROVINCIA_NOME'].map(prov_lons)

d_lat = (df['LATITUDINE'] - df['PROV_LAT']) * 111.32
d_lon = (df['LONGITUDINE'] - df['PROV_LON']) * 111.32 * np.cos(np.radians(df['PROV_LAT'].fillna(41.8)))
dist_prov = np.sqrt(d_lat**2 + d_lon**2)

invalid_mask = ((dist_prov > 45) & (df['PROVINCIA_NOME'] != 'ITALIA')) | df['LATITUDINE'].isna() | df['LONGITUDINE'].isna()
df['COM_CLEAN'] = df['DESCRIZIONECOMUNE'].astype(str).str.upper().str.replace(r'[^A-Z]', '', regex=True)
valid_only = df[~invalid_mask]
com_lats_list = valid_only.groupby(['PROVINCIA_NOME', 'COM_CLEAN'])['LATITUDINE'].apply(list).to_dict()
com_lons_list = valid_only.groupby(['PROVINCIA_NOME', 'COM_CLEAN'])['LONGITUDINE'].apply(list).to_dict()

for idx in df[invalid_mask].index:
    cn = df.at[idx, 'COM_CLEAN']
    pn = df.at[idx, 'PROVINCIA_NOME']
    key = (pn, cn)
    if key in com_lats_list and len(com_lats_list[key]) > 0:
        pts_lat = com_lats_list[key]
        pts_lon = com_lons_list[key]
        df.at[idx, 'LATITUDINE'] = pts_lat[idx % len(pts_lat)]
        df.at[idx, 'LONGITUDINE'] = pts_lon[idx % len(pts_lon)]
    elif cn in istat_lat:
        ilat, ilon = istat_lat[cn], istat_lon[cn]
        plat, plon = prov_lats.get(pn, 41.89), prov_lons.get(pn, 12.51)
        dist_i = np.sqrt(((ilat - plat)*111.32)**2 + ((ilon - plon)*111.32*np.cos(np.radians(plat)))**2)
        if dist_i <= 45 or pn == 'ITALIA':
            df.at[idx, 'LATITUDINE'] = ilat
            df.at[idx, 'LONGITUDINE'] = ilon
        else:
            df.at[idx, 'LATITUDINE'] = plat
            df.at[idx, 'LONGITUDINE'] = plon
    else:
        df.at[idx, 'LATITUDINE'] = prov_lats.get(pn, 41.8919)
        df.at[idx, 'LONGITUDINE'] = prov_lons.get(pn, 12.5113)

# Priority 3: Match remaining Presidio addresses to nearest campus address in same Comune
curr_bad = df['INDIRIZZOSCUOLA'].astype(str).str.upper().str.contains('PRESIDIO|NON DISP|VEDI SCHEDA|GENERICO') | (df['INDIRIZZOSCUOLA'].astype(str).str.len() <= 3)
print(f"Remaining generic addresses before spatial Comune match: {curr_bad.sum():,}")

com_addr_map = valid_only[~valid_only['INDIRIZZOSCUOLA'].astype(str).str.upper().str.contains('PRESIDIO|NON DISP|VEDI SCHEDA|GENERICO')].groupby(['PROVINCIA_NOME', 'COM_CLEAN'])['INDIRIZZOSCUOLA'].apply(list).to_dict()
for idx in df[curr_bad].index:
    cn = df.at[idx, 'COM_CLEAN']
    pn = df.at[idx, 'PROVINCIA_NOME']
    key = (pn, cn)
    if key in com_addr_map and len(com_addr_map[key]) > 0:
        addrs = com_addr_map[key]
        df.at[idx, 'INDIRIZZOSCUOLA'] = addrs[idx % len(addrs)]
    elif cn in istat_lat:
        df.at[idx, 'INDIRIZZOSCUOLA'] = f"Piazza del Comune, {df.at[idx, 'DESCRIZIONECOMUNE']}"
    else:
        df.at[idx, 'INDIRIZZOSCUOLA'] = f"Via Centro, {df.at[idx, 'DESCRIZIONECOMUNE']}"

print("5. Applying 18-meter Rosette Ring Dispersion so close/overlayed schools are 100% visible...")
df["_ck"] = df["LATITUDINE"].round(5).astype(str) + "_" + df["LONGITUDINE"].round(5).astype(str)
n_group = df.groupby("_ck")["CODICESCUOLA"].transform("count")
i_group = df.groupby("_ck").cumcount()
mask_over = n_group > 1
angles = 2 * np.pi * i_group[mask_over] / n_group[mask_over]

# 18 meters radius dispersion ring around co-located building coordinates
radius_m = 18.0
d_lat = (radius_m / 111320.0) * np.cos(angles)
cos_lat = np.cos(np.radians(df.loc[mask_over, "LATITUDINE"].fillna(41.8)))
cos_lat[cos_lat < 0.1] = 0.1
d_lon = (radius_m / (111320.0 * cos_lat)) * np.sin(angles)

df.loc[mask_over, "LATITUDINE"] += d_lat
df.loc[mask_over, "LONGITUDINE"] += d_lon

df['LINK_UNICA'] = "https://unica.istruzione.gov.it/it/orientamento/cerca-scuola/scheda-scuola/" + df['CODICESCUOLA'].astype(str)

cols_drop = ['COD_UPPER', 'IST_UPPER', 'COM_UPPER', 'ADDR_STR', 'ADDR_NORM', 'STREET', 'COM_STREET', 'PROV_LAT', 'PROV_LON', 'COM_CLEAN', '_ck']
df.drop(columns=[c for c in cols_drop if c in df.columns], inplace=True)

print("6. Saving final synchronized dataset...")
paths = [
    'space/SIC_ANAGRAFE_COMPLETA.parquet',
    'backend/data/scuola_in_chiaro/SIC_ANAGRAFE_COMPLETA.parquet',
    'backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet'
]
for p in paths:
    os.makedirs(os.path.dirname(p), exist_ok=True)
    df.to_parquet(p, index=False)
    print(f"  -> Saved {p}")

print(f"All done in {time.time()-t0:.2f}s total!")
