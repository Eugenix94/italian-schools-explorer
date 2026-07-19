import pandas as pd, numpy as np

df = pd.read_parquet('space/SIC_ANAGRAFE_COMPLETA.parquet')
real_df = df[~df['CODICESCUOLA'].astype(str).str.startswith(('NID', 'ALT'))].copy()
print('Total real schools:', len(real_df))

valid_it = real_df[(real_df['LATITUDINE'] >= 35.0) & (real_df['LATITUDINE'] <= 47.5) & (real_df['LONGITUDINE'] >= 6.5) & (real_df['LONGITUDINE'] <= 18.6)]
prov_med = valid_it.groupby('PROVINCIA_NOME')[['LATITUDINE', 'LONGITUDINE']].median()

real_df = real_df.merge(prov_med, on='PROVINCIA_NOME', suffixes=('', '_prov'))
lat_diff = (real_df['LATITUDINE'] - real_df['LATITUDINE_prov']) * 111.32
lon_diff = (real_df['LONGITUDINE'] - real_df['LONGITUDINE_prov']) * 111.32 * np.cos(np.radians(real_df['LATITUDINE_prov'].fillna(41.8)))
real_df['dist_prov_km'] = np.sqrt(lat_diff**2 + lon_diff**2)

print('Real schools > 50km outside their Province center:', (real_df['dist_prov_km'] > 50).sum())
print('Real schools > 30km outside their Province center:', (real_df['dist_prov_km'] > 30).sum())

far = real_df[real_df['dist_prov_km'] > 45].sort_values('dist_prov_km', ascending=False)
for idx, r in far.head(30).iterrows():
    name = r.get('DENOMINAZIONESCUOLA', r.get('SCUOLA_NOME', ''))
    print(f"{r['CODICESCUOLA']} {name} | Comune: {r['DESCRIZIONECOMUNE']} ({r['PROVINCIA_NOME']}) | Addr: {r['INDIRIZZOSCUOLA']} | Dist: {r['dist_prov_km']:.1f}km | Lat/Lon: {r['LATITUDINE']:.4f}, {r['LONGITUDINE']:.4f}")
