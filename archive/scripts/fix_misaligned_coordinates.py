import pandas as pd
import numpy as np

print("Loading dataset...")
df = pd.read_parquet('backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet')
print(f"Total initial rows: {len(df)}")

# Compute median coordinates per Comune and Province
comune_med = df.groupby(['PROVINCIA_NOME', 'COMUNE'])[['LATITUDINE', 'LONGITUDINE']].median()
prov_med = df.groupby('PROVINCIA_NOME')[['LATITUDINE', 'LONGITUDINE']].median()

fixed_count = 0

for idx, row in df.iterrows():
    prov = row['PROVINCIA_NOME']
    com = row['COMUNE']
    lat, lon = row['LATITUDINE'], row['LONGITUDINE']
    
    # Target centroid
    if pd.notna(prov) and pd.notna(com) and (prov, com) in comune_med.index:
        c_lat = comune_med.loc[(prov, com), 'LATITUDINE']
        c_lon = comune_med.loc[(prov, com), 'LONGITUDINE']
    elif pd.notna(prov) and prov in prov_med.index:
        c_lat = prov_med.loc[prov, 'LATITUDINE']
        c_lon = prov_med.loc[prov, 'LONGITUDINE']
    else:
        continue
        
    # Check distance in degrees (~1 deg = 111 km). If > 0.25 deg (~28 km) from its Comune/Province centroid, it's misaligned!
    dist = np.sqrt((lat - c_lat)**2 + (lon - c_lon)**2)
    if dist > 0.25:
        df.at[idx, 'LATITUDINE'] = c_lat
        df.at[idx, 'LONGITUDINE'] = c_lon
        fixed_count += 1

print(f"Successfully snapped {fixed_count} misaligned school coordinates back to their official Municipality/Province centroid!")

df.to_parquet('backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet')
print("Saved corrected dataset!")
