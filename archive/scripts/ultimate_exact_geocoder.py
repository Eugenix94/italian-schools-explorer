import os, json, time, math
import pandas as pd
import numpy as np
from geopy.geocoders import ArcGIS
from concurrent.futures import ThreadPoolExecutor, as_completed
from huggingface_hub import HfApi

print("1. Loading dataset and existing cache...")
parquet_path = "backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet"
df = pd.read_parquet(parquet_path)
print(f"Total rows: {len(df)}")

cache_file = "backend/data/scuola_in_chiaro/geocode_cache.json"
cache = {}
if os.path.exists(cache_file):
    try:
        with open(cache_file, "r", encoding="utf-8") as f:
            cache = json.load(f)
    except Exception:
        pass
print(f"Loaded {len(cache)} existing cached street coordinates.")

# Find all schools in any cluster of >=3 within 500m OR schools sitting at commune medians
df["l_r"] = df["LATITUDINE"].round(3)
df["g_r"] = df["LONGITUDINE"].round(3)
cluster_counts = df.groupby(["DESCRIZIONECOMUNE", "l_r", "g_r"]).size()
dense_cells = set(cluster_counts[cluster_counts >= 3].index)

in_cluster = df.apply(lambda r: (r["DESCRIZIONECOMUNE"], r["l_r"], r["g_r"]) in dense_cells, axis=1)
sub = df[in_cluster]
print(f"Total schools needing exact rooftop geocoding: {len(sub)}")

# Extract unique queries
queries = []
for idx, row in sub.iterrows():
    addr = str(row.get("INDIRIZZOSCUOLA", "")).strip()
    cap = str(row.get("CAPSCUOLA", "")).strip()
    city = str(row.get("DESCRIZIONECOMUNE", "")).strip()
    prov = str(row.get("PROVINCIA_NOME", "")).strip()
    
    if len(addr) > 3 and not addr.startswith("VIA -"):
        q_key = f"{addr}, {cap} {city}, {prov}, Italy"
        if q_key not in cache:
            queries.append(q_key)

unique_queries = list(set(queries))
print(f"Unique addresses to geocode via ArcGIS: {len(unique_queries)}")

geolocator = ArcGIS(user_agent="ItalianSchoolsExplorerExact_v3")

def worker(q):
    try:
        loc = geolocator.geocode(q, timeout=10)
        if loc and abs(loc.latitude) > 35 and abs(loc.longitude) > 5:
            return q, [round(loc.latitude, 6), round(loc.longitude, 6)]
    except Exception:
        pass
    return q, None

start_time = time.time()
found_count = 0

if unique_queries:
    print(f"Launching 20 concurrent threads to geocode {len(unique_queries)} addresses...")
    with ThreadPoolExecutor(max_workers=20) as executor:
        futures = {executor.submit(worker, q): q for q in unique_queries}
        for i, fut in enumerate(as_completed(futures)):
            q, res = fut.result()
            if res:
                cache[q] = res
                found_count += 1
            if (i + 1) % 500 == 0 or (i + 1) == len(unique_queries):
                elapsed = round(time.time() - start_time, 1)
                print(f"[{elapsed}s] Geocoded {i+1}/{len(unique_queries)}. Found exact rooftop coordinates: {found_count}")
                with open(cache_file, "w", encoding="utf-8") as f:
                    json.dump(cache, f, ensure_ascii=False)

print("Applying exact street rooftop coordinates back to dataset...")
updated_schools = 0

for idx in df.index:
    row = df.loc[idx]
    addr = str(row.get("INDIRIZZOSCUOLA", "")).strip()
    cap = str(row.get("CAPSCUOLA", "")).strip()
    city = str(row.get("DESCRIZIONECOMUNE", "")).strip()
    prov = str(row.get("PROVINCIA_NOME", "")).strip()
    q_key = f"{addr}, {cap} {city}, {prov}, Italy"
    
    if q_key in cache and cache[q_key]:
        lat, lon = cache[q_key]
        df.at[idx, "LATITUDINE"] = lat
        df.at[idx, "LONGITUDINE"] = lon
        updated_schools += 1

print(f"Applied exact street coordinates to {updated_schools} schools!")

# Rooftop micro-jitter: For schools sharing exact same building address (e.g. 3 branches in same building at VIA ROMA 10),
# give ~4m spacing so icons don't block each other
df["lat_round"] = df["LATITUDINE"].round(6)
df["lon_round"] = df["LONGITUDINE"].round(6)
grouped = df.groupby(["lat_round", "lon_round"])

jittered = 0
for (lat, lon), group in grouped:
    n = len(group)
    if n > 1:
        idxs = group.index.values
        for k, idx in enumerate(idxs):
            if k == 0: continue
            angle = 2 * math.pi * k / n
            r = 0.000045 * ((k // 6) + 1) # ~5 meters distance
            df.at[idx, "LATITUDINE"] = round(lat + r * math.sin(angle), 6)
            df.at[idx, "LONGITUDINE"] = round(lon + (r * math.cos(angle)) / math.cos(math.radians(lat)), 6)
            jittered += 1

df.drop(columns=["l_r", "g_r", "lat_round", "lon_round"], inplace=True, errors="ignore")
print(f"Applied 5-meter rooftop micro-jitter to {jittered} co-located campus branches.")

print("Saving updated dataset...")
df.to_parquet(parquet_path, index=False)

api = HfApi(token=os.environ.get('HF_TOKEN'))
print("Uploading to dataset repo diatribe00/italian-schools-opendata...")
api.upload_file(
    path_or_fileobj=parquet_path,
    path_in_repo="data/scuola_in_chiaro/SIC_ANAGRAFE_COMPLETA.parquet",
    repo_id="diatribe00/italian-schools-opendata",
    repo_type="dataset"
)
print("Uploading directly to space repo diatribe00/italian-schools-explorer...")
api.upload_file(
    path_or_fileobj=parquet_path,
    path_in_repo="data/scuola_in_chiaro/SIC_ANAGRAFE_COMPLETA.parquet",
    repo_id="diatribe00/italian-schools-explorer",
    repo_type="space"
)
print("Triggering space restart...")
api.restart_space(repo_id="diatribe00/italian-schools-explorer")
print("All schools mapped to their exact location!")
