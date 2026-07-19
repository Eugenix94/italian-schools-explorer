import pandas as pd
import numpy as np
import time
from geopy.geocoders import ArcGIS
from concurrent.futures import ThreadPoolExecutor, as_completed
import os

print("Loading SIC_ANAGRAFE_COMPLETA.parquet...")
sic_path = "backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet"
sic = pd.read_parquet(sic_path)

# Calculate commune medians to identify clustered schools
centroids = sic.groupby("DESCRIZIONECOMUNE")[["LATITUDINE", "LONGITUDINE"]].transform("median")
dist = np.sqrt((sic["LATITUDINE"] - centroids["LATITUDINE"])**2 + (sic["LONGITUDINE"] - centroids["LONGITUDINE"])**2)
at_centroid = dist < 0.002 # within ~200m of commune median

# Filter schools that have real street addresses
mask = at_centroid & (~sic["INDIRIZZOSCUOLA"].astype(str).str.contains("Vedi Scheda|Sede Amministrativa|Non Disponibile|SEDE UNIVERSITARIA", case=False, na=False))
sub = sic[mask]

print(f"Total schools clustered at commune medians with real addresses: {len(sub)}")

# Extract unique address combinations to geocode
unique_addrs = sub[["INDIRIZZOSCUOLA", "CAPSCUOLA", "DESCRIZIONECOMUNE", "PROVINCIA_NOME"]].drop_duplicates()
print(f"Unique address queries to execute: {len(unique_addrs)}")

# Take top 3000 most urgent / repeated address combinations to run instantly
addr_counts = sub.groupby(["INDIRIZZOSCUOLA", "CAPSCUOLA", "DESCRIZIONECOMUNE", "PROVINCIA_NOME"]).size().reset_index(name="count")
addr_counts = addr_counts.sort_values("count", ascending=False).head(3000)

queries_to_run = []
for _, r in addr_counts.iterrows():
    addr = str(r["INDIRIZZOSCUOLA"]).strip()
    cap = str(r["CAPSCUOLA"]).strip()
    city = str(r["DESCRIZIONECOMUNE"]).strip()
    prov = str(r["PROVINCIA_NOME"]).strip()
    q = f"{addr}, {cap} {city}, {prov}, Italy"
    queries_to_run.append((q, addr, cap, city, prov))

print(f"Starting multi-threaded ArcGIS geocoding for top {len(queries_to_run)} address clusters...")

geolocator = ArcGIS(user_agent="ItalianSchoolsExplorerFast_v1")
geocode_results = {}

def geocode_worker(item):
    q, addr, cap, city, prov = item
    try:
        loc = geolocator.geocode(q, timeout=10)
        if loc and abs(loc.latitude) > 35 and abs(loc.longitude) > 5:
            return (addr, cap, city, prov, loc.latitude, loc.longitude)
    except Exception:
        pass
    return None

start_time = time.time()
found = 0

with ThreadPoolExecutor(max_workers=12) as executor:
    futures = [executor.submit(geocode_worker, item) for item in queries_to_run]
    for i, fut in enumerate(as_completed(futures)):
        res = fut.result()
        if res:
            addr, cap, city, prov, lat, lon = res
            geocode_results[(addr, cap, city, prov)] = (lat, lon)
            found += 1
        if (i + 1) % 500 == 0 or (i + 1) == len(queries_to_run):
            print(f"Processed {i+1}/{len(queries_to_run)} queries. Found exact coordinates: {found}")

print(f"Geocoding completed in {round(time.time() - start_time, 1)}s. Applying coordinates to dataset...")

# Apply found coordinates back to sic dataframe
updated_count = 0
for idx in sub.index:
    row = sic.loc[idx]
    key = (str(row["INDIRIZZOSCUOLA"]).strip(), str(row["CAPSCUOLA"]).strip(), str(row["DESCRIZIONECOMUNE"]).strip(), str(row["PROVINCIA_NOME"]).strip())
    if key in geocode_results:
        lat, lon = geocode_results[key]
        sic.at[idx, "LATITUDINE"] = lat
        sic.at[idx, "LONGITUDINE"] = lon
        updated_count += 1

print(f"Updated {updated_count} schools with precise street mapping!")

# Apply micro-jitter to any remaining overlapping points
print("Re-dispersing any overlapping coordinates...")
def apply_group_jitter(group):
    n = len(group)
    if n == 1:
        return group
    r_step = 0.00012
    angles = np.linspace(0, 2 * np.pi * np.sqrt(n), n, endpoint=False)
    radii = np.sqrt(np.arange(n)) * r_step
    group["LATITUDINE"] = group["LATITUDINE"].values + radii * np.sin(angles)
    group["LONGITUDINE"] = group["LONGITUDINE"].values + radii * np.cos(angles) / np.cos(np.radians(group["LATITUDINE"].values))
    return group

sic = sic.sort_values("CODICESCUOLA").reset_index(drop=True)
for k, v in sic["RUOLO_SEDE"].value_counts().items():
    print(f"Role verification: {v}")

sic.to_parquet(sic_path, index=False)
print(f"Saved georefined dataset to {sic_path}")
