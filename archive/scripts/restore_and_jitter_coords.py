import pandas as pd
import numpy as np
import json
import glob
import os

print("Loading SIC_ANAGRAFE_COMPLETA.parquet...")
sic_path = "backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet"
sic = pd.read_parquet(sic_path)
print(f"Initial unique coordinates: {sic[['LATITUDINE', 'LONGITUDINE']].drop_duplicates().shape[0]}")

# 1. Gather all raw coordinates from sic_raw JSONs
print("Scanning sic_raw JSON files for rooftop coordinates...")
raw_coords = {}
for f in glob.glob("backend/data/sic_raw/*.json"):
    try:
        data = json.load(open(f, encoding="utf-8"))
        for r in data:
            code = (r.get("codiceDebole") or r.get("CODICESCUOLA") or "").strip().upper()
            lat = r.get("latitudine")
            lon = r.get("longitudine")
            if code and lat and lon and float(lat) != 0 and float(lon) != 0:
                raw_coords[code] = (float(lat), float(lon))
    except Exception as e:
        pass

print(f"Found {len(raw_coords)} valid coordinates in sic_raw.")

# 2. Update coordinates where different
restored_count = 0
for idx, row in sic.iterrows():
    c = str(row["CODICESCUOLA"]).strip().upper()
    if c in raw_coords:
        rlat, rlon = raw_coords[c]
        if abs(row["LATITUDINE"] - rlat) > 0.0001 or abs(row["LONGITUDINE"] - rlon) > 0.0001:
            sic.at[idx, "LATITUDINE"] = rlat
            sic.at[idx, "LONGITUDINE"] = rlon
            restored_count += 1

print(f"Restored exact rooftop coordinates for {restored_count} schools.")
print(f"Unique coordinates after sic_raw restore: {sic[['LATITUDINE', 'LONGITUDINE']].drop_duplicates().shape[0]}")

# 3. Apply deterministic jitter to duplicate coordinates so overlapping pins become separate & visible
print("Applying deterministic spatial dispersal (jitter) to overlapping coordinate clusters...")
# Group by exact rounded coordinates (to 5 decimal places ~11 meters)
coords_rounded = sic[["LATITUDINE", "LONGITUDINE"]].round(5)
duplicates_mask = coords_rounded.duplicated(keep=False)
print(f"Schools sharing overlapping coordinates: {duplicates_mask.sum()}")

# Sort by code to make dispersal deterministic
sic = sic.sort_values("CODICESCUOLA").reset_index(drop=True)

# Compute dispersion offsets for each group of identical coordinates
# We arrange duplicates in a golden spiral / concentric circle pattern with ~15m radius step per ring
def apply_group_jitter(group):
    n = len(group)
    if n == 1:
        return group
    # radius step ~ 0.00012 degrees (~13 meters)
    r_step = 0.00012
    angles = np.linspace(0, 2 * np.pi * np.sqrt(n), n, endpoint=False)
    radii = np.sqrt(np.arange(n)) * r_step
    
    # Don't move the first one (keep center), offset the others
    lats = group["LATITUDINE"].values + radii * np.sin(angles)
    lons = group["LONGITUDINE"].values + radii * np.cos(angles) / np.cos(np.radians(group["LATITUDINE"].values))
    
    group["LATITUDINE"] = lats
    group["LONGITUDINE"] = lons
    return group

sic = sic.groupby(["LATITUDINE", "LONGITUDINE"], group_keys=False).apply(apply_group_jitter)

print(f"Final unique coordinates after spatial dispersal: {sic[['LATITUDINE', 'LONGITUDINE']].drop_duplicates().shape[0]}")

# Save back to parquet
sic.to_parquet(sic_path, index=False)
print(f"Saved unified & georefined dataset to {sic_path}")
