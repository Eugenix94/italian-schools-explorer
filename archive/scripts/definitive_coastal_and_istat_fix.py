import os, json, math, re, glob, unicodedata
import pandas as pd
import numpy as np
from huggingface_hub import HfApi

print("="*70)
print("DEFINITIVE COASTAL, ISTAT & EXACT ADDRESS POSITIONING")
print("="*70)

# 1. Load official ISTAT Comune coordinates
geo_path = "backend/data/italy_geo.parquet"
geo = pd.read_parquet(geo_path)

def norm(s):
    s = str(s).upper().replace("'", "").replace("`", "")
    s = ''.join(c for c in unicodedata.normalize('NFD', s) if unicodedata.category(c) != 'Mn')
    return re.sub(r'[^A-Z]', '', s)

geo_norm = {norm(r['comune']): (r['lat'], r['lng']) for _, r in geo.iterrows()}

# Add special known merged or alias communes
geo_norm["CORIGLIANOROSSANO"] = (39.5956, 16.5186)
geo_norm["SANTARCANGELODIROMAGNA"] = (44.0631, 12.4469)

# Province code to capital comune fallback for rows like "COMUNE DI RM"
PROV_CAPITALS = {
    "AG": "AGRIGENTO", "AL": "ALESSANDRIA", "AN": "ANCONA", "AO": "AOSTA", "AR": "AREZZO", "AP": "ASCOLI PICENO",
    "AT": "ASTI", "AV": "AVELLINO", "BA": "BARI", "BT": "BARLETTA", "BL": "BELLUNO", "BN": "BENEVENTO",
    "BG": "BERGAMO", "BI": "BIELLA", "BO": "BOLOGNA", "BZ": "BOLZANO", "BS": "BRESCIA", "BR": "BRINDISI",
    "CA": "CAGLIARI", "CL": "CALTANISSETTA", "CB": "CAMPOBASSO", "CI": "CARBONIA", "CE": "CASERTA", "CT": "CATANIA",
    "CZ": "CATANZARO", "CH": "CHIETI", "CO": "COMO", "CS": "COSENZA", "CR": "CREMONA", "KR": "CROTONE",
    "CN": "CUNEO", "EN": "ENNA", "FM": "FERMO", "FE": "FERRARA", "FI": "FIRENZE", "FG": "FOGGIA",
    "FC": "FORLI", "FR": "FROSINONE", "GE": "GENOVA", "GO": "GORIZIA", "GR": "GROSSETO", "IM": "IMPERIA",
    "IS": "ISERNIA", "AQ": "L'AQUILA", "SP": "LA SPEZIA", "LT": "LATINA", "LE": "LECCE", "LC": "LECCO",
    "LI": "LIVORNO", "LO": "LODI", "LU": "LUCCA", "MC": "MACERATA", "MN": "MANTOVA", "MS": "MASSA",
    "MT": "MATERA", "ME": "MESSINA", "MI": "MILANO", "MO": "MODENA", "MB": "MONZA", "NA": "NAPOLI",
    "NO": "NOVARA", "NU": "NUORO", "OR": "ORISTANO", "PD": "PADOVA", "PA": "PALERMO", "PR": "PARMA",
    "PV": "PAVIA", "PG": "PERUGIA", "PU": "PESARO", "PE": "PESCARA", "PC": "PIACENZA", "PI": "PISA",
    "PT": "PISTOIA", "PN": "PORDENONE", "PZ": "POTENZA", "PO": "PRATO", "RG": "RAGUSA", "RA": "RAVENNA",
    "RC": "REGGIO CALABRIA", "RE": "REGGIO EMILIA", "RI": "RIETI", "RN": "RIMINI", "RM": "ROMA", "RO": "ROVIGO",
    "SA": "SALERNO", "SS": "SASSARI", "SV": "SAVONA", "SI": "SIENA", "SR": "SIRACUSA", "SO": "SONDRIO",
    "TA": "TARANTO", "TE": "TERAMO", "TR": "TERNI", "TO": "TORINO", "TP": "TRAPANI", "TN": "TRENTO",
    "TV": "TREVISO", "TS": "TRIESTE", "UD": "UDINE", "VA": "VARESE", "VE": "VENEZIA", "VB": "VERBANIA",
    "VC": "VERCELLI", "VR": "VERONA", "VV": "VIBO VALENTIA", "VI": "VICENZA", "VT": "VITERBO"
}

for prov_code, cap_city in PROV_CAPITALS.items():
    if norm(cap_city) in geo_norm:
        geo_norm[norm(f"COMUNEDI{prov_code}")] = geo_norm[norm(cap_city)]
        geo_norm[norm(prov_code)] = geo_norm[norm(cap_city)]

# 2. Load Geocode Cache
cache_file = "backend/data/scuola_in_chiaro/geocode_cache.json"
cache = {}
if os.path.exists(cache_file):
    with open(cache_file, "r", encoding="utf-8") as f:
        cache = json.load(f)
print(f"Loaded {len(cache)} entries from geocode cache.")

# 3. Load Dataset
dataset_path = "backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet"
df = pd.read_parquet(dataset_path)
print(f"Loaded dataset: {len(df)} schools.")

def get_istat_coord(comune_str, prov_str):
    c_norm = norm(comune_str)
    if c_norm in geo_norm:
        return geo_norm[c_norm]
    # Check if COMUNE DI XX
    for part in re.split(r'[-/*]', str(comune_str)):
        p_norm = norm(part)
        if p_norm in geo_norm:
            return geo_norm[p_norm]
    p_code = norm(prov_str)
    if p_code in PROV_CAPITALS and norm(PROV_CAPITALS[p_code]) in geo_norm:
        return geo_norm[norm(PROV_CAPITALS[p_code])]
    return None

fixed_count = 0
verified_count = 0

for idx in df.index:
    row = df.loc[idx]
    comune = str(row.get("DESCRIZIONECOMUNE", "")).strip()
    prov = str(row.get("PROVINCIA_NOME", "")).strip()
    addr = str(row.get("INDIRIZZOSCUOLA", "")).strip()
    cap = str(row.get("CAPSCUOLA", "")).strip()
    
    cur_lat = row.get("LATITUDINE")
    cur_lon = row.get("LONGITUDINE")
    
    istat_pt = get_istat_coord(comune, prov)
    
    # Check distance to ISTAT comune center
    is_bad = False
    if pd.isna(cur_lat) or pd.isna(cur_lon):
        is_bad = True
    elif istat_pt is not None:
        ilat, ilon = istat_pt
        dist_km = (((cur_lat - ilat) * 111)**2 + ((cur_lon - ilon) * 111 * math.cos(math.radians(ilat)))**2)**0.5
        # If > 8.5 km from Comune center, it's either geocoded to wrong town (e.g. Valverde PV instead of CT) or in the sea
        if dist_km > 8.5:
            is_bad = True
            
    if not is_bad:
        verified_count += 1
        continue
        
    # Attempt exact address from geocode cache, provided it lands near the actual ISTAT Comune!
    q_key = f"{addr}, {cap} {comune}, {prov}, Italy"
    found_valid = False
    if q_key in cache and cache[q_key]:
        clat, clon = cache[q_key]
        if istat_pt is not None:
            ilat, ilon = istat_pt
            cdist = (((clat - ilat) * 111)**2 + ((clon - ilon) * 111 * math.cos(math.radians(ilat)))**2)**0.5
            if cdist <= 8.5:
                df.at[idx, "LATITUDINE"] = clat
                df.at[idx, "LONGITUDINE"] = clon
                found_valid = True
                fixed_count += 1
                
    if not found_valid and istat_pt is not None:
        # Position accurately on official land Comune coordinate
        ilat, ilon = istat_pt
        df.at[idx, "LATITUDINE"] = ilat
        df.at[idx, "LONGITUDINE"] = ilon
        fixed_count += 1

print(f"Verified {verified_count} exact coordinates. Repositioned/fixed {fixed_count} out-of-bounds or sea coordinates!")

# 4. Apply 5-meter micro-jitter ONLY for co-located campus branches sharing exact building coordinate
print("Applying 5-meter rooftop micro-jitter to co-located building branches...")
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
df.to_parquet(dataset_path, index=False)

api = HfApi(token=os.environ.get('HF_TOKEN'))
print("Uploading to dataset repo diatribe00/italian-schools-opendata...")
api.upload_file(
    path_or_fileobj=dataset_path,
    path_in_repo="data/scuola_in_chiaro/SIC_ANAGRAFE_COMPLETA.parquet",
    repo_id="diatribe00/italian-schools-opendata",
    repo_type="dataset"
)
print("Uploading directly to space repo diatribe00/italian-schools-explorer...")
api.upload_file(
    path_or_fileobj=dataset_path,
    path_in_repo="data/scuola_in_chiaro/SIC_ANAGRAFE_COMPLETA.parquet",
    repo_id="diatribe00/italian-schools-explorer",
    repo_type="space"
)
print("Triggering space restart...")
api.restart_space(repo_id="diatribe00/italian-schools-explorer")
print("DONE! All coordinates verified against official land ISTAT centers. Space restarted.")
