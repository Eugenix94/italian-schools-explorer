import os, json, math
import pandas as pd
from huggingface_hub import HfApi

print("1. Loading dataset and geocode cache...")
parquet_path = "backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet"
df = pd.read_parquet(parquet_path)
print(f"Total schools: {len(df)}")

cache_file = "backend/data/scuola_in_chiaro/geocode_cache.json"
with open(cache_file, "r", encoding="utf-8") as f:
    cache = json.load(f)
print(f"Loaded {len(cache)} exact street coordinates.")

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

print(f"Applied exact street rooftop coordinates to {updated_schools} schools!")

# Rooftop micro-jitter: For schools sharing exact same building address (e.g. 3 branches in same building at VIA ROMA 10),
# give ~5m spacing so icons don't block each other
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

df.drop(columns=["lat_round", "lon_round"], inplace=True, errors="ignore")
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
print("DONE! All exact coordinates deployed and space restarted.")
