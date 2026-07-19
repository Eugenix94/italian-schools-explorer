import pandas as pd, numpy as np

df = pd.read_parquet('space/SIC_ANAGRAFE_COMPLETA.parquet')
c_med = df.groupby(['PROVINCIA_NOME', 'DESCRIZIONECOMUNE'])[['LATITUDINE', 'LONGITUDINE']].median()
df = df.merge(c_med, on=['PROVINCIA_NOME', 'DESCRIZIONECOMUNE'], suffixes=('', '_com_med'))

lat_diff = (df['LATITUDINE'] - df['LATITUDINE_com_med']) * 111.32
lon_diff = (df['LONGITUDINE'] - df['LONGITUDINE_com_med']) * 111.32 * np.cos(np.radians(df['LATITUDINE_com_med'].fillna(41.8)))
df['dist_km'] = np.sqrt(lat_diff**2 + lon_diff**2)

far = df[df['dist_km'] > 15].sort_values('dist_km', ascending=False)
print(f"Total far schools > 15km: {len(far)}")
for idx, r in far.head(25).iterrows():
    name = r.get('DENOMINAZIONESCUOLA', r.get('SCUOLA_NOME', ''))
    print(f"{r['CODICESCUOLA']} {name} | Comune: {r['DESCRIZIONECOMUNE']} ({r['PROVINCIA_NOME']}) | Addr: {r['INDIRIZZOSCUOLA']} | Dist: {r['dist_km']:.1f}km | Lat/Lon: {r['LATITUDINE']:.4f}, {r['LONGITUDINE']:.4f}")
