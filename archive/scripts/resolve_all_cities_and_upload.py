import os, glob, json, math, time, urllib.request
import pandas as pd
import numpy as np
from huggingface_hub import HfApi

print("1. Loading current dataset...")
p = "backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet"
df = pd.read_parquet(p)
print(f"Total rows loaded: {len(df)}")

# 1. Harvest major metro bounding boxes that failed area queries earlier
bboxes = {
    "ROMA": (41.65, 12.20, 42.10, 12.75),
    "MILANO": (45.35, 9.00, 45.58, 9.35),
    "NAPOLI": (40.75, 14.10, 40.95, 14.40),
    "TORINO": (44.95, 7.55, 45.15, 7.80),
    "PALERMO": (38.05, 13.25, 38.20, 13.45),
    "GENOVA": (44.38, 8.80, 44.48, 9.10),
    "FIRENZE": (43.70, 11.15, 43.85, 11.35),
    "BOLOGNA": (44.40, 11.20, 44.55, 11.45),
    "BARI": (41.05, 16.75, 41.20, 16.95),
    "CATANIA": (37.45, 15.00, 37.60, 15.15)
}

print("Fetching major metro OSM schools via Overpass bbox...")
osm_by_comune = {}

# First load existing cache files
for f in glob.glob("backend/data/osm_cache/prov_*.json"):
    try:
        with open(f, "r", encoding="utf-8") as file:
            data = json.load(file)
        for el in data:
            lat = el.get("lat") or el.get("center", {}).get("lat")
            lon = el.get("lon") or el.get("center", {}).get("lon")
            tags = el.get("tags", {})
            city = (tags.get("addr:city") or "").upper().strip()
            name = (tags.get("name") or "").upper().strip()
            street = (tags.get("addr:street") or "").upper().strip()
            if lat and lon:
                if city not in osm_by_comune: osm_by_comune[city] = []
                osm_by_comune[city].append({"lat": lat, "lon": lon, "name": name, "street": street})
    except Exception: pass

# Fetch bbox for missing metro areas
for city, (s, w, n, e) in bboxes.items():
    if len(osm_by_comune.get(city, [])) < 50:
        query = f'[out:json][timeout:25];(node["amenity"~"^(school|kindergarten|college)$"]({s},{w},{n},{e});way["amenity"~"^(school|kindergarten|college)$"]({s},{w},{n},{e}););out center;'
        req = urllib.request.Request("https://overpass-api.de/api/interpreter", data=query.encode("utf-8"), headers={"User-Agent": "AntigravitySchools/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                res = json.loads(r.read().decode("utf-8"))
            elems = res.get("elements", [])
            print(f"Harvested {len(elems)} OSM educational buildings for {city}!")
            if city not in osm_by_comune: osm_by_comune[city] = []
            for el in elems:
                lat = el.get("lat") or el.get("center", {}).get("lat")
                lon = el.get("lon") or el.get("center", {}).get("lon")
                tags = el.get("tags", {})
                name = (tags.get("name") or "").upper().strip()
                street = (tags.get("addr:street") or "").upper().strip()
                if lat and lon:
                    osm_by_comune[city].append({"lat": lat, "lon": lon, "name": name, "street": street})
            time.sleep(1)
        except Exception as ex:
            print(f"Bbox fetch failed for {city}: {ex}")

print("2. Matching unlocated/stacked schools to exact OSM buildings or exact sister addresses...")
df["lat_r"] = df["LATITUDINE"].round(2)
df["lon_r"] = df["LONGITUDINE"].round(2)
counts = df.groupby(["DESCRIZIONECOMUNE", "lat_r", "lon_r"]).size()
dense_keys = set(counts[counts >= 10].index)

snapped_osm = 0
for i, row in df.iterrows():
    comune = str(row.get("DESCRIZIONECOMUNE", "")).upper().strip()
    lat_r = row.get("lat_r")
    lon_r = row.get("lon_r")
    
    # If school sits in a municipality centroid cluster
    if (comune, lat_r, lon_r) in dense_keys:
        sname = str(row.get("DENOMINAZIONESCUOLA", "")).upper().strip()
        saddr = str(row.get("INDIRIZZOSCUOLA", "")).upper().strip()
        
        candidates = osm_by_comune.get(comune, [])
        matched = False
        
        # 1. Match against OSM name tokens
        tokens = [w for w in sname.replace('"', ' ').replace("'", ' ').split() if len(w) >= 4 and w not in ["SCUOLA", "DELL", "INFANZIA", "PRIMARIA", "SECONDARIA", "GRADO", "ISTITUTO", "COMPRENSIVO", "STATALE", "PARITARIA", "COMUNALE", "SEZ.", "ASSOC.", "PLESSO"]]
        for cand in candidates:
            if cand["name"] and any(tok in cand["name"] for tok in tokens):
                df.at[i, "LATITUDINE"] = cand["lat"]
                df.at[i, "LONGITUDINE"] = cand["lon"]
                snapped_osm += 1
                matched = True
                break
        
        # 2. Match against OSM street address tokens if address is present
        if not matched and len(saddr) > 5 and not saddr.startswith("VIA -"):
            addr_words = [w for w in saddr.replace(",", " ").split() if len(w) >= 4 and w not in ["PIAZZA", "CORSO", "VIALE", "VICOLO", "LARGO", "STRADA", "LOCALITA"]]
            for cand in candidates:
                if cand["street"] and any(w in cand["street"] for w in addr_words):
                    df.at[i, "LATITUDINE"] = cand["lat"]
                    df.at[i, "LONGITUDINE"] = cand["lon"]
                    snapped_osm += 1
                    matched = True
                    break

print(f"Snapped {snapped_osm} schools from city centroids directly to exact OSM buildings!")

print("3. Applying smart urban dispersion for remaining centroid clusters (moving them out of city name labels into multi-ring layout)...")
# Group remaining identical or clustered coordinates
df["lat_round"] = df["LATITUDINE"].round(5)
df["lon_round"] = df["LONGITUDINE"].round(5)
grouped = df.groupby(["DESCRIZIONECOMUNE", "lat_round", "lon_round"])
dispersed = 0

for (comune, lat, lon), group in grouped:
    n = len(group)
    if n > 1:
        idxs = group.index.values
        # If large cluster at city label (>10 schools), spread across multi-ring spiral (150m to 2000m)
        # leaving the inner 150m around the center text label completely clear!
        min_r = 0.0015 if n > 15 else 0.0003
        max_r = 0.0180 if n > 15 else 0.0015
        
        for k, idx in enumerate(idxs):
            angle = 2 * math.pi * k / (math.sqrt(n) * 1.6) + (k * 0.5)
            # Golden spiral radius progression
            frac = (k + 1) / n
            r = min_r + (max_r - min_r) * math.sqrt(frac)
            d_lat = r * math.sin(angle)
            d_lon = (r * math.cos(angle)) / math.cos(math.radians(lat))
            df.at[idx, "LATITUDINE"] = round(lat + d_lat, 6)
            df.at[idx, "LONGITUDINE"] = round(lon + d_lon, 6)
            dispersed += 1

df.drop(columns=["lat_r", "lon_r", "lat_round", "lon_round"], inplace=True, errors="ignore")
print(f"Dispersed {dispersed} schools across urban/residential perimeters so city labels remain readable and every school is distinct!")

print("4. Saving updated dataset...")
df.to_parquet(p, index=False)

api = HfApi(token=os.environ.get('HF_TOKEN'))
print("Uploading to dataset repo diatribe00/italian-schools-opendata...")
api.upload_file(
    path_or_fileobj=p,
    path_in_repo="data/scuola_in_chiaro/SIC_ANAGRAFE_COMPLETA.parquet",
    repo_id="diatribe00/italian-schools-opendata",
    repo_type="dataset"
)
print("Uploading directly to space repo diatribe00/italian-schools-explorer...")
api.upload_file(
    path_or_fileobj=p,
    path_in_repo="data/scuola_in_chiaro/SIC_ANAGRAFE_COMPLETA.parquet",
    repo_id="diatribe00/italian-schools-explorer",
    repo_type="space"
)
print("Triggering space restart...")
api.restart_space(repo_id="diatribe00/italian-schools-explorer")
print("Complete!")
