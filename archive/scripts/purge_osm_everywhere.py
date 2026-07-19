import os, glob
import pandas as pd
from huggingface_hub import HfApi

print("="*70)
print("PURGING ALL OSM DATA FROM DATASETS AND REPOSITORIES")
print("="*70)

dataset_path = "backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet"
df = pd.read_parquet(dataset_path)
print(f"Loaded dataset: {len(df)} records.")

# Purge all fake OSM rows
osm_mask = (
    df["CODICESCUOLA"].astype(str).str.startswith("OSM_") |
    (df["LIVELLO"] == "Struttura Educativa OSM") |
    (df["_source"] == "OSM")
)

n_osm = osm_mask.sum()
print(f"Found {n_osm} fake OSM school rows to purge.")

df_clean = df[~osm_mask].copy()
print(f"Remaining official Italian schools: {len(df_clean)} records.")

df_clean.to_parquet(dataset_path, index=False)
print("Saved clean dataset locally.")

# Delete local OSM files
for p in ["backend/data/processed/OSM_SCHOOLS_PURE.parquet", "data/osm/OSM_SCHOOLS_PURE.parquet"]:
    if os.path.exists(p):
        os.remove(p)
        print(f"Removed local file {p}")

api = HfApi(token=os.environ.get('HF_TOKEN'))

print("Uploading clean parquet to space repo diatribe00/italian-schools-explorer...")
api.upload_file(
    path_or_fileobj=dataset_path,
    path_in_repo="data/scuola_in_chiaro/SIC_ANAGRAFE_COMPLETA.parquet",
    repo_id="diatribe00/italian-schools-explorer",
    repo_type="space"
)

print("Uploading clean parquet to dataset repo diatribe00/italian-schools-opendata...")
api.upload_file(
    path_or_fileobj=dataset_path,
    path_in_repo="data/scuola_in_chiaro/SIC_ANAGRAFE_COMPLETA.parquet",
    repo_id="diatribe00/italian-schools-opendata",
    repo_type="dataset"
)

print("Deleting OSM parquet from space repo diatribe00/italian-schools-explorer...")
try:
    api.delete_file(
        path_in_repo="data/osm/OSM_SCHOOLS_PURE.parquet",
        repo_id="diatribe00/italian-schools-explorer",
        repo_type="space"
    )
    print("Deleted data/osm/OSM_SCHOOLS_PURE.parquet from space.")
except Exception as e:
    print(f"Could not delete from space (or already gone): {e}")

print("Deleting OSM parquet from dataset repo diatribe00/italian-schools-opendata...")
try:
    api.delete_file(
        path_in_repo="data/osm/OSM_SCHOOLS_PURE.parquet",
        repo_id="diatribe00/italian-schools-opendata",
        repo_type="dataset"
    )
    print("Deleted data/osm/OSM_SCHOOLS_PURE.parquet from dataset.")
except Exception as e:
    print(f"Could not delete from dataset (or already gone): {e}")

print("Restarting space repo diatribe00/italian-schools-explorer...")
api.restart_space(repo_id="diatribe00/italian-schools-explorer")
print("DONE! OSM completely purged.")
