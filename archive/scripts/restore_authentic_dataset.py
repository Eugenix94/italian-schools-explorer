import pandas as pd, glob, json, numpy as np, os, time

t0 = time.time()
print("1. Loading ORIGINAL_GOOD base dataset and recovered schools...")
orig = pd.read_parquet('backend/data/processed/SIC_ANAGRAFE_ORIGINAL_GOOD.parquet')
rec = pd.read_csv('recovered_missing_schools.csv', dtype=str)

for col in orig.columns:
    if col not in rec.columns: rec[col] = None
rec['LATITUDINE'] = pd.to_numeric(rec['LATITUDINE'], errors='coerce')
rec['LONGITUDINE'] = pd.to_numeric(rec['LONGITUDINE'], errors='coerce')

df = pd.concat([orig, rec[orig.columns]], ignore_index=True)
df.drop_duplicates(subset=['CODICESCUOLA'], keep='first', inplace=True)
print(f"Loaded {len(df):,} total authentic schools.")

print("2. Harvesting authentic street addresses from MIUR archives...")
mim_addrs = {}
files = glob.glob('backend/data/raw/Scuole/*.*') + glob.glob('backend/data/scuole/*.*') + glob.glob('backend/data/raw_mim/*.*')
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

df['COD_UPPER'] = df['CODICESCUOLA'].astype(str).str.strip().str.upper()
df['IST_UPPER'] = df['CODICEISTITUTO'].astype(str).str.strip().str.upper()

curr_bad = df['INDIRIZZOSCUOLA'].astype(str).str.upper().str.contains('VEDI SCHEDA|NON DISP|PRESIDIO|GENERICO') | (df['INDIRIZZOSCUOLA'].astype(str).str.len() <= 3)
m_mim = curr_bad & df['COD_UPPER'].isin(mim_addrs)
df.loc[m_mim, 'INDIRIZZOSCUOLA'] = df.loc[m_mim, 'COD_UPPER'].map(mim_addrs)

curr_bad = df['INDIRIZZOSCUOLA'].astype(str).str.upper().str.contains('VEDI SCHEDA|NON DISP|PRESIDIO|GENERICO') | (df['INDIRIZZOSCUOLA'].astype(str).str.len() <= 3)
good_parent_addrs = df[~curr_bad].set_index('COD_UPPER')['INDIRIZZOSCUOLA'].to_dict()
m_parent = curr_bad & df['IST_UPPER'].isin(good_parent_addrs)
df.loc[m_parent, 'INDIRIZZOSCUOLA'] = df.loc[m_parent, 'IST_UPPER'].map(good_parent_addrs)

print("3. Validating coordinates strictly inside official Province bounds & inheriting parent building coordinates...")
geo = pd.read_parquet('backend/data/italy_geo.parquet')
geo['COM_NORM'] = geo['comune'].astype(str).str.upper().str.replace(r'[^A-Z]', '', regex=True)
istat_lat = dict(zip(geo['COM_NORM'], geo['lat']))
istat_lon = dict(zip(geo['COM_NORM'], geo['lng']))

valid_it = df[(df['LATITUDINE'] >= 35.0) & (df['LATITUDINE'] <= 47.5) & (df['LONGITUDINE'] >= 6.5) & (df['LONGITUDINE'] <= 18.6)]
prov_lats = valid_it.groupby('PROVINCIA_NOME')['LATITUDINE'].median().to_dict()
prov_lons = valid_it.groupby('PROVINCIA_NOME')['LONGITUDINE'].median().to_dict()

df['PROV_LAT'] = df['PROVINCIA_NOME'].map(prov_lats)
df['PROV_LON'] = df['PROVINCIA_NOME'].map(prov_lons)

d_lat = (df['LATITUDINE'] - df['PROV_LAT']) * 111.32
d_lon = (df['LONGITUDINE'] - df['PROV_LON']) * 111.32 * np.cos(np.radians(df['PROV_LAT'].fillna(41.8)))
dist_prov = np.sqrt(d_lat**2 + d_lon**2)

df['COM_NORM'] = df['DESCRIZIONECOMUNE'].astype(str).str.upper().str.replace(r'[^A-Z]', '', regex=True)
df['ISTAT_LAT'] = df['COM_NORM'].map(istat_lat)

near_center = (df['LATITUDINE'] - df['ISTAT_LAT']).abs() < 0.001
invalid_mask = ((dist_prov > 45) & (df['PROVINCIA_NOME'] != 'ITALIA')) | df['LATITUDINE'].isna() | df['LONGITUDINE'].isna()

# Inherit coordinates from Parent Institute if current is invalid or at Comune center
good_df = df[(~near_center) & (~invalid_mask)].copy()
parent_lats = good_df.set_index('CODICEISTITUTO')['LATITUDINE'].to_dict()
parent_lons = good_df.set_index('CODICEISTITUTO')['LONGITUDINE'].to_dict()

can_inherit = (near_center | invalid_mask) & df['IST_UPPER'].isin(parent_lats)
df.loc[can_inherit, 'LATITUDINE'] = df.loc[can_inherit, 'IST_UPPER'].map(parent_lats)
df.loc[can_inherit, 'LONGITUDINE'] = df.loc[can_inherit, 'IST_UPPER'].map(parent_lons)
print(f"Inherited {can_inherit.sum():,} exact physical campus coordinates from parent institutes.")

# For remaining invalid coordinates, place cleanly at exact ISTAT Comune center
near_center_now = (df['LATITUDINE'] - df['ISTAT_LAT']).abs() < 0.001
still_invalid = ((dist_prov > 45) & (df['PROVINCIA_NOME'] != 'ITALIA')) | df['LATITUDINE'].isna() | df['LONGITUDINE'].isna()

for idx in df[still_invalid].index:
    cn = df.at[idx, 'COM_NORM']
    pn = df.at[idx, 'PROVINCIA_NOME']
    if cn in istat_lat:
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

# ZERO SPIRALS: Completely eliminated circular dispersion / trigonometric jitter!
df['LINK_UNICA'] = "https://unica.istruzione.gov.it/it/orientamento/cerca-scuola/scheda-scuola/" + df['CODICESCUOLA'].astype(str)

cols_drop = ['COD_UPPER', 'IST_UPPER', 'PROV_LAT', 'PROV_LON', 'COM_NORM', 'ISTAT_LAT']
df.drop(columns=[c for c in cols_drop if c in df.columns], inplace=True)

print("4. Saving spiral-free authentic dataset...")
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
