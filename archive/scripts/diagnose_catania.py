import pandas as pd, json, glob

df = pd.read_parquet('space/SIC_ANAGRAFE_COMPLETA.parquet')
catania = df[df['DESCRIZIONECOMUNE'].str.upper() == 'CATANIA']
print(f"Total schools in Catania: {len(catania)}")

coords_counts = catania.groupby(['LATITUDINE', 'LONGITUDINE']).size()
print("Top coordinate groups in Catania:")
for (lat, lon), c in coords_counts.sort_values(ascending=False).head(10).items():
    print(f"  ({round(lat,5)}, {round(lon,5)}): {c} schools")

# Let us see what coordinates are around Catania city center ~37.50, 15.08
center_schools = catania[(catania['LATITUDINE'] > 37.49) & (catania['LATITUDINE'] < 37.51) & (catania['LONGITUDINE'] > 15.07) & (catania['LONGITUDINE'] < 15.09)]
print(f"\nTotal schools near Catania city center ~37.50, 15.08: {len(center_schools)}")

print("\nSample schools near Catania city center:")
for idx, r in center_schools.head(20).iterrows():
    print(f"{r['CODICESCUOLA']} | {r['DENOMINAZIONESCUOLA']} | Indirizzo: '{r.get('INDIRIZZOSCUOLA', '')}' | CAP: '{r.get('CAPSCUOLA', '')}' | ({round(r['LATITUDINE'],5)}, {round(r['LONGITUDINE'],5)})")
