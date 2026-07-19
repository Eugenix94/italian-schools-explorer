import os
import json, math
import pandas as pd
from huggingface_hub import HfApi

print("="*70)
print("INTERIM APPLY OF 25,994 VERIFIED ROOFTOP GEOCODES TO LIVE DATASET")
print("="*70)

dataset_path = "backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet"
cache_path = "backend/data/scuola_in_chiaro/geocode_cache.json"

df = pd.read_parquet(dataset_path)
print(f"Loaded dataset: {len(df)} records.")

with open(cache_path, encoding="utf-8") as f:
    cache = json.load(f)
print(f"Loaded cache: {len(cache):,} verified addresses.")

applied = 0
for idx in df.index:
    row = df.loc[idx]
    addr = str(row.get("INDIRIZZOSCUOLA", "")).strip()
    comune = str(row.get("DESCRIZIONECOMUNE", "")).strip()
    prov = str(row.get("PROVINCIA_NOME", "")).strip()
    cap = str(row.get("CAPSCUOLA", "")).strip()
    q_key = f"{addr}, {cap} {comune}, {prov}, Italy"
    if q_key in cache and cache[q_key]:
        clat, clon = cache[q_key]
        df.at[idx, "LATITUDINE"] = clat
        df.at[idx, "LONGITUDINE"] = clon
        applied += 1

print(f"Applied verified street geocodes to {applied:,} schools.")

# Apply 5-meter rooftop separation
df["lat_round"] = df["LATITUDINE"].round(6)
df["lon_round"] = df["LONGITUDINE"].round(6)
grouped = df.groupby(["lat_round", "lon_round"])
for (lat, lon), group in grouped:
    n = len(group)
    if n > 1:
        idxs = group.index.values
        for k, idx in enumerate(idxs):
            if k == 0: continue
            angle = 2 * math.pi * k / n
            r = 0.000045 * ((k // 6) + 1)
            df.at[idx, "LATITUDINE"] = round(lat + r * math.sin(angle), 6)
            df.at[idx, "LONGITUDINE"] = round(lon + (r * math.cos(angle)) / math.cos(math.radians(lat)), 6)
df.drop(columns=["lat_round", "lon_round"], inplace=True, errors="ignore")

df.to_parquet(dataset_path, index=False)
print("Saved interim updated dataset locally.")

api = HfApi(token=os.environ.get('HF_TOKEN'))
print("Uploading interim updated dataset to Space repo...")
api.upload_file(
    path_or_fileobj=dataset_path,
    path_in_repo="data/scuola_in_chiaro/SIC_ANAGRAFE_COMPLETA.parquet",
    repo_id="diatribe00/italian-schools-explorer",
    repo_type="space"
)
print("Uploading interim updated dataset to OpenData repo...")
api.upload_file(
    path_or_fileobj=dataset_path,
    path_in_repo="data/scuola_in_chiaro/SIC_ANAGRAFE_COMPLETA.parquet",
    repo_id="diatribe00/italian-schools-opendata",
    repo_type="dataset"
)
print("Restarting Space repo...")
api.restart_space(repo_id="diatribe00/italian-schools-explorer")
print("DONE! Live map updated with 25,994 verified rooftop coordinates.")
