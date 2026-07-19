import os, glob, json, math, re, unicodedata
import pandas as pd
import numpy as np
from huggingface_hub import HfApi

print("="*70)
print("RESTORING EXACT SIC/UNICA COORDINATES (NO TOWN-CENTER GATHERING)")
print("="*70)

dataset_path = "backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet"
df = pd.read_parquet(dataset_path)
print(f"Loaded dataset: {len(df)} records.")

# 1. Ensure UNICA portal links
df["LINK_UNICA"] = "https://unica.istruzione.gov.it/cercalatuascuola/istituti/" + df["CODICESCUOLA"].astype(str).str.strip() + "/scuola"

# 2. Load exact raw Scuola in Chiaro / UNICA coordinates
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
print(f"Loaded {len(sic_coords)} coordinates from raw SIC/UNICA JSON files.")

# Load verified rooftop geocode cache
cache = {}
if os.path.exists("backend/data/scuola_in_chiaro/geocode_cache.json"):
    with open("backend/data/scuola_in_chiaro/geocode_cache.json", encoding="utf-8") as f:
        cache = json.load(f)

# Load dry-land ISTAT Comune anchors
geo = pd.read_parquet("backend/data/italy_geo.parquet")
def norm(s):
    s = str(s).upper().replace("'", "").replace("`", "")
    s = ''.join(c for c in unicodedata.normalize('NFD', s) if unicodedata.category(c) != 'Mn')
    return re.sub(r'[^A-Z0-9]', '', s)

geo_norm = {norm(r['comune']): (r['lat'], r['lng']) for _, r in geo.iterrows()}
geo_norm["CORIGLIANOROSSANO"] = (39.5956, 16.5186)
geo_norm["SANTARCANGELODIROMAGNA"] = (44.0631, 12.4469)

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

def get_istat_coord(comune_str, prov_str):
    c_norm = norm(comune_str)
    if c_norm in geo_norm: return geo_norm[c_norm]
    for part in re.split(r'[-/*]', str(comune_str)):
        p_norm = norm(part)
        if p_norm in geo_norm: return geo_norm[p_norm]
    p_code = norm(prov_str)
    if p_code in PROV_CAPITALS and norm(PROV_CAPITALS[p_code]) in geo_norm:
        return geo_norm[norm(PROV_CAPITALS[p_code])]
    return None

cache_used = 0
sic_used = 0
snapped = 0

for idx in df.index:
    row = df.loc[idx]
    code = str(row["CODICESCUOLA"]).strip().upper()
    comune = str(row.get("DESCRIZIONECOMUNE", "")).strip()
    prov = str(row.get("PROVINCIA_NOME", "")).strip()
    addr = str(row.get("INDIRIZZOSCUOLA", "")).strip()
    cap = str(row.get("CAPSCUOLA", "")).strip()
    
    istat_pt = get_istat_coord(comune, prov)
    q_key = f"{addr}, {cap} {comune}, {prov}, Italy"
    
    assigned = False
    
    # 1. Try verified rooftop geocode cache first
    if q_key in cache and cache[q_key]:
        clat, clon = cache[q_key]
        if istat_pt:
            ilat, ilon = istat_pt
            dist = (((clat - ilat)*111)**2 + ((clon - ilon)*111*math.cos(math.radians(ilat)))**2)**0.5
            if dist <= 18:
                df.at[idx, "LATITUDINE"] = clat
                df.at[idx, "LONGITUDINE"] = clon
                cache_used += 1
                assigned = True
        else:
            df.at[idx, "LATITUDINE"] = clat
            df.at[idx, "LONGITUDINE"] = clon
            cache_used += 1
            assigned = True
            
    # 2. Try raw Scuola in Chiaro / UNICA coordinates (do NOT snap suburbs!)
    if not assigned and code in sic_coords:
        slat, slon = sic_coords[code]
        if slat != 0 and slon != 0 and not pd.isna(slat):
            if istat_pt:
                ilat, ilon = istat_pt
                dist = (((slat - ilat)*111)**2 + ((slon - ilon)*111*math.cos(math.radians(ilat)))**2)**0.5
                # Only reject if > 18 km (huge typo or wrong municipality)
                if dist <= 18:
                    df.at[idx, "LATITUDINE"] = slat
                    df.at[idx, "LONGITUDINE"] = slon
                    sic_used += 1
                    assigned = True
            else:
                df.at[idx, "LATITUDINE"] = slat
                df.at[idx, "LONGITUDINE"] = slon
                sic_used += 1
                assigned = True
                
    # 3. If missing or > 18 km out of Comune, snap to Comune dry-land anchor
    if not assigned:
        if istat_pt:
            df.at[idx, "LATITUDINE"] = istat_pt[0]
            df.at[idx, "LONGITUDINE"] = istat_pt[1]
            snapped += 1
        elif code in sic_coords:
            df.at[idx, "LATITUDINE"] = sic_coords[code][0]
            df.at[idx, "LONGITUDINE"] = sic_coords[code][1]
            sic_used += 1

print(f"Used verified rooftop geocodes: {cache_used}")
print(f"Used exact raw SIC/UNICA street coordinates: {sic_used}")
print(f"Snapped missing/invalid (>18km typo) coordinates to Comune anchor: {snapped}")

# Apply 5-meter rooftop separation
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
            r = 0.000045 * ((k // 6) + 1)
            df.at[idx, "LATITUDINE"] = round(lat + r * math.sin(angle), 6)
            df.at[idx, "LONGITUDINE"] = round(lon + (r * math.cos(angle)) / math.cos(math.radians(lat)), 6)
            jittered += 1

df.drop(columns=["lat_round", "lon_round"], inplace=True, errors="ignore")
print(f"Applied 5-meter rooftop separation to {jittered} co-located schools.")

df.to_parquet(dataset_path, index=False)
print("Saved clean dataset locally.")

api = HfApi(token=os.environ.get('HF_TOKEN'))
print("Uploading clean dataset to space repo diatribe00/italian-schools-explorer...")
api.upload_file(
    path_or_fileobj=dataset_path,
    path_in_repo="data/scuola_in_chiaro/SIC_ANAGRAFE_COMPLETA.parquet",
    repo_id="diatribe00/italian-schools-explorer",
    repo_type="space"
)
print("Uploading clean dataset to opendata repo diatribe00/italian-schools-opendata...")
api.upload_file(
    path_or_fileobj=dataset_path,
    path_in_repo="data/scuola_in_chiaro/SIC_ANAGRAFE_COMPLETA.parquet",
    repo_id="diatribe00/italian-schools-opendata",
    repo_type="dataset"
)
print("Restarting space...")
api.restart_space(repo_id="diatribe00/italian-schools-explorer")
print("DONE! Exact coordinates restored.")
