"""
Extract ALL datasets from MUR USTAT Open Data portal (CKAN API).
Downloads every CSV resource from all 69 datasets and saves as parquet.
"""
import os, json, urllib.request, csv, io
import pandas as pd
from huggingface_hub import HfApi

CKAN_BASE = "https://dati-ustat.mur.gov.it"
API_LIST = f"{CKAN_BASE}/api/3/action/package_list"
API_SHOW = f"{CKAN_BASE}/api/3/action/package_show?id="
OUT_DIR = "backend/data/mur"
HF_TOKEN = os.environ.get('HF_TOKEN')
REPO_ID = "diatribe00/italian-schools-opendata"

os.makedirs(OUT_DIR, exist_ok=True)

def fetch_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))

def download_csv(url):
    """Download a CSV and return as DataFrame."""
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        raw = r.read()
    # Try common encodings
    for enc in ["utf-8", "latin-1", "cp1252"]:
        try:
            text = raw.decode(enc)
            # Try semicolon separator first (common in Italian CSVs)
            try:
                df = pd.read_csv(io.StringIO(text), sep=";")
                if len(df.columns) > 1:
                    return df
            except:
                pass
            # Try comma
            df = pd.read_csv(io.StringIO(text), sep=",")
            return df
        except:
            continue
    return pd.DataFrame()

# Step 1: Get all dataset IDs
print("Fetching dataset list...")
result = fetch_json(API_LIST)
dataset_ids = result["result"]
print(f"Found {len(dataset_ids)} datasets")

# Step 2: For each dataset, get all CSV resources and download
api = HfApi(token=HF_TOKEN)
total_files = 0
failed = []

for i, ds_id in enumerate(dataset_ids):
    print(f"\n[{i+1}/{len(dataset_ids)}] Processing: {ds_id}")
    try:
        meta = fetch_json(f"{API_SHOW}{ds_id}")
        resources = meta["result"]["resources"]
        csv_resources = [r for r in resources if r.get("format", "").upper() == "CSV"]
        
        if not csv_resources:
            print(f"  No CSV resources found, skipping.")
            continue
        
        for j, res in enumerate(csv_resources):
            res_name = res.get("name", f"resource_{j}")
            res_url = res["url"]
            # Clean filename
            safe_name = res_name.replace("/", "_").replace("\\", "_").replace(" ", "_")
            safe_name = safe_name[:80]  # Truncate long names
            
            parquet_name = f"{ds_id}__{safe_name}.parquet"
            local_path = os.path.join(OUT_DIR, parquet_name)
            
            print(f"  Downloading: {res_name}")
            try:
                df = download_csv(res_url)
                if df.empty:
                    print(f"    WARN: Empty DataFrame")
                    continue
                
                df.to_parquet(local_path, index=False)
                print(f"    Saved: {parquet_name} ({len(df)} rows, {len(df.columns)} cols)")
                
                # Upload to HF
                hf_path = f"data/mur/{parquet_name}"
                api.upload_file(
                    path_or_fileobj=local_path,
                    path_in_repo=hf_path,
                    repo_id=REPO_ID,
                    repo_type="dataset",
                )
                print(f"    Uploaded to HF: {hf_path}")
                total_files += 1
                
            except Exception as e:
                print(f"    ERROR downloading resource: {e}")
                failed.append(f"{ds_id}/{res_name}: {e}")
                
    except Exception as e:
        print(f"  ERROR fetching metadata: {e}")
        failed.append(f"{ds_id}: {e}")

print(f"\n{'='*60}")
print(f"DONE! Total files processed: {total_files}")
if failed:
    print(f"Failed ({len(failed)}):")
    for f in failed:
        print(f"  - {f}")
