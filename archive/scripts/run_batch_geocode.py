import os, glob, json, math, re, unicodedata, time
import pandas as pd
import numpy as np
import urllib.request, urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed
from huggingface_hub import HfApi

print("="*70)
print("STARTING BATCH ARCGIS GEOCODING FOR ALL UNMAPPED/DISLOCATED SCHOOLS")
print("="*70)

dataset_path = "backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet"
cache_path = "backend/data/scuola_in_chiaro/geocode_cache.json"

df = pd.read_parquet(dataset_path)
print(f"Loaded dataset: {len(df)} records.")

geo = pd.read_parquet("backend/data/italy_geo.parquet")
def norm(s):
    s = str(s).upper().replace("'", "").replace("`", "")
    s = ''.join(c for c in unicodedata.normalize('NFD', s) if unicodedata.category(c) != 'Mn')
    return re.sub(r'[^A-Z0-9]', '', s)

geo_norm = {norm(r['comune']): (r['lat'], r['lng']) for _, r in geo.iterrows()}

sic_coords = {}
for f in glob.glob("backend/data/sic_raw/*.json"):
    try:
        with open(f, encoding="utf-8") as file:
            d = json.load(file)
            if isinstance(d, dict):
                for k, v in d.items():
                    if v.get("latitudine") and v.get("longitudine"):
                        sic_coords[k.strip().upper()] = (float(v["latitudine"]), float(v["longitudine"]))
            elif isinstance(d, list):
                for v in d:
                    if v.get("codiceDebole") and v.get("latitudine") and v.get("longitudine"):
                        sic_coords[str(v["codiceDebole"]).strip().upper()] = (float(v["latitudine"]), float(v["longitudine"]))
    except Exception:
        pass

cache = {}
if os.path.exists(cache_path):
    with open(cache_path, encoding="utf-8") as f:
        cache = json.load(f)
print(f"Initial cache size: {len(cache)}")

queries = []
for idx, r in df.iterrows():
    code = str(r["CODICESCUOLA"]).strip().upper()
    addr = str(r.get("INDIRIZZOSCUOLA", "")).strip()
    comune = str(r.get("DESCRIZIONECOMUNE", "")).strip()
    prov = str(r.get("PROVINCIA_NOME", "")).strip()
    cap = str(r.get("CAPSCUOLA", "")).strip()
    
    if not addr or addr.lower() in ["nd", "n/d", "sconosciuto", "nan", ""]: continue
    q_key = f"{addr}, {cap} {comune}, {prov}, Italy"
    if q_key in cache: continue
    
    is_bad = False
    if code not in sic_coords:
        is_bad = True
    else:
        c_norm = norm(comune)
        if c_norm in geo_norm:
            ilat, ilon = geo_norm[c_norm]
            lat, lon = r["LATITUDINE"], r["LONGITUDINE"]
            dist = (((lat - ilat)*111)**2 + ((lon - ilon)*111*math.cos(math.radians(ilat)))**2)**0.5
            if dist > 8.0: is_bad = True
            
    if is_bad:
        queries.append(q_key)

unique_queries = sorted(list(set(queries)))
print(f"Unique new addresses to geocode: {len(unique_queries)}")

def geocode_one(q):
    url = "https://geocode.arcgis.com/arcgis/rest/services/World/GeocodeServer/findAddressCandidates"
    params = {"SingleLine": q, "f": "json", "maxLocations": 1, "countryCode": "ITA"}
    full_url = url + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(full_url, headers={"User-Agent": "ItalianSchoolsExplorer/2.0"})
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode())
            cands = data.get("candidates", [])
            if cands and cands[0].get("score", 0) >= 75:
                loc = cands[0]["location"]
                return q, [loc["y"], loc["x"]]
    except Exception:
        pass
    return q, None

count = 0
start_time = time.time()
with ThreadPoolExecutor(max_workers=12) as executor:
    futures = {executor.submit(geocode_one, q): q for q in unique_queries}
    for future in as_completed(futures):
        q, res = future.result()
        cache[q] = res
        count += 1
        if count % 250 == 0 or count == len(unique_queries):
            with open(cache_path, "w", encoding="utf-8") as f:
                json.dump(cache, f, ensure_ascii=False)
            elapsed = time.time() - start_time
            rate = count / elapsed if elapsed > 0 else 0
            print(f"[{count}/{len(unique_queries)}] Geocoded at {rate:.1f} req/s. Cache saved.")

# Now apply all updated cache entries to df
print("\nApplying updated geocodes to dataset...")
cache_applied = 0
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
        cache_applied += 1

print(f"Total verified address geocodes applied: {cache_applied}")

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
print("Updated dataset saved locally.")

api = HfApi(token=os.environ.get('HF_TOKEN'))
print("Uploading updated dataset to Space...")
api.upload_file(
    path_or_fileobj=dataset_path,
    path_in_repo="data/scuola_in_chiaro/SIC_ANAGRAFE_COMPLETA.parquet",
    repo_id="diatribe00/italian-schools-explorer",
    repo_type="space"
)
print("Uploading updated dataset to OpenData repo...")
api.upload_file(
    path_or_fileobj=dataset_path,
    path_in_repo="data/scuola_in_chiaro/SIC_ANAGRAFE_COMPLETA.parquet",
    repo_id="diatribe00/italian-schools-opendata",
    repo_type="dataset"
)
api.restart_space(repo_id="diatribe00/italian-schools-explorer")
print("ALL DONE! Geocoding finished and Space restarted.")
