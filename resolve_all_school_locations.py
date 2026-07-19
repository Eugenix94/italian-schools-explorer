"""
Fix mislocated schools v3 — Province-aware coordinate resolution
================================================================
Root causes fixed:
1. 7 duplicate Comune names resolved via ISTAT province code
2. Parent inheritance restricted to same-Comune only
3. Geocode cache validated against school's Comune
4. Outliers >15km snapped to correct Comune centroid
"""
import pandas as pd
import json
import numpy as np
import os
import math
import time
import re

t0 = time.time()

# ─── Load data ────────────────────────────────────────────────────────────────
print("1. Loading datasets...")
df = pd.read_parquet('space/SIC_ANAGRAFE_COMPLETA.parquet')
print(f"   {len(df):,} schools loaded.")

geo = pd.read_parquet('backend/data/italy_geo.parquet')
geo['istat_str'] = geo['istat'].astype(str).str.zfill(6)
geo['prov_code'] = geo['istat_str'].str[:3]
import unicodedata

def clean_comune(s):
    if not isinstance(s, str) or pd.isna(s): return ''
    if '*' in s: s = s.split('*')[0]
    if '/' in s and 'EMILIA' not in s.upper() and 'CALABRIA' not in s.upper(): s = s.split('/')[0]
    s = ''.join(c for c in unicodedata.normalize('NFD', str(s).upper()) if unicodedata.category(c) != 'Mn')
    s = re.sub(r'[^A-Z]', '', s)
    mergers = {
        'ALLUVIONIPIOVERA': 'PIOVERA', 'BARBERINOTAVARNELLE': 'TAVARNELLEVALDIPESA',
        'BORGOVALBELLUNA': 'MEL', 'BORGOVENETO': 'SALETTO', 'CORIGLIANOROSSANO': 'ROSSANO',
        'VALLEFOGLIA': 'SANTANGELOINLIZZOLA', 'SANTARCANGELODIROMAGNA': 'SANTARCANGELO',
        'SOLBIATECONCAGNO': 'SOLBIATE', 'RIVADIPO': 'BERRA', 'ALTAVALTIDONE': 'CAMINATA',
        'LUECUCCAROMONFERRATO': 'LU', 'CENTROVALLEINTELVI': 'SANFEDELEINTELVI',
        'ALTAVALLEINTELVI': 'LANZOINTELVI', 'CASALIDELMANCO': 'TRENTACAPILLI',
        'NOVELLA': 'BREZ', 'BORGOCARBONARA': 'CARBONARADIPO', 'PIEVEDIBONAFERRAO': 'PIEVEDICORIANO',
        'BORGOMANTOVANO': 'REVERE', 'SERMIDE E FELONICA': 'SERMIDE', 'SERMIDEEFELONICA': 'SERMIDE',
        'BORGOMEZZAVALLE': 'VIGANELLA', 'LUSERNAVANGIA': 'LUSERNASANGIOVANNI',
        'VILLE DI FIEMME': 'CARANO', 'VILLEDIFIEMME': 'CARANO', 'SENNANCOMASCO': 'SENNACCOMASCO',
        'PREDAIA': 'TAIO', 'CONTA': 'FLAVON', 'TERREDERENO': 'SANTAGOSTINO',
        'BARBARANOMOSSANO': 'BARBARANOVICENTINO', 'BARDELLOCONMALGESSOEBREGANO': 'BARDELLO',
        'BORGODANAUNIA': 'FONDO', 'CADREZZATECONOSMATE': 'CADREZZATE', 'CALLIANOMONFERRATO': 'CALLIANO',
        'CAMPOSPINOSOALBAREDO': 'CAMPOSPINOSO', 'CASTELGERUNDO': 'CAMAIRAGO',
        'CELLIOCONBREIA': 'CELLIO', 'COLCERESA': 'MASONVICENTINO', 'COLLIVERDI': 'CANEVERA',
        'FIUMICELLOVILLAVICENTINA': 'FIUMICELLO', 'FUBINEMONFERRATO': 'FUBINE', 'GATTICOVERUNO': 'GATTICO',
        'GODIASCOSALICETERME': 'GODIASCO', 'BARLETTAANDRIATRANI': 'BARLETTA',
        'BRENZONE': 'BRENZONESULGARDA', 'CAPACCIO': 'CAPACCIOPAESTUM', 'CASTELLINALDO': 'CASTELLINALDODALBA',
        'CASTROCAROTERMEETERRADELS': 'CASTROCAROTERMEETERRADELSOLE', 'COSTERMANO': 'COSTERMANOSULGARDA',
        'JONADI': 'IONADI', 'LATERINAPERGINEVALDARNO': 'LATERINA', 'LUSIANACONCO': 'LUSIANA',
        'MASSACARRARA': 'MASSA', 'MISILISCEMI': 'TRAPANI', 'MONGUELFO': 'MONGUELFOTEDISO',
        'MONTEBELLOJONICO': 'MONTEBELLOIONICO', 'MONZAEDELLABRIANZA': 'MONZA',
        'MURISENGOMONFERRATO': 'MURISENGO', 'NEGRARDIVALPOLICELLA': 'NEGRAR',
        'PIADENADRIZZONA': 'PIADENA', 'PIEVEDELGRAPPA': 'CRESPANOVENETO',
        'PRESICCEACQUARICA': 'PRESICCE', 'PRIMIEROSANMARTINODICASTRO': 'FIERADIPRIMIERO',
        'QUAREGNACERRETO': 'QUAREGNA', 'RIO': 'RIOMARINA', 'RIVADELPO': 'BERRA',
        'SANGIORGIOBIGARELLO': 'SANGIORGIODIMANTOVA', 'SANGIOVANNIDIFASSASENJA': 'POZZADIFASSA',
        'SANGIOVANNIDIFASSASENJAN': 'POZZADIFASSA', 'SANTACATERINADESTE': 'CARCERI',
        'SANTANDREAAPOSTOLODELLOION': 'SANTANDREAAPOSTOLODELLOIONIO', 'SANTOSTINODILIVENZA': 'SANTOSTINO',
        'SANVALENTINOINABRUZZOCITER': 'SANVALENTINOINABRUZZOCITERIORE', 'SASSOCORVAROAUDITORE': 'SASSOCORVARO',
        'SEDEUNIVERSITARIA': 'ROMA', 'SETTEVILLE': 'QUERO', 'SORBOLOMEZZANI': 'SORBOLO',
        'SUDSARDEGNA': 'CARBONIA', 'TERREDADIGE': 'ZAMBANA', 'TREMOSINE': 'TREMOSINESULGARDA',
        'TREPPOLIGOSULLO': 'TREPPOCARNICO', 'TRESIGNANA': 'TRESIGALLO', 'TRIPIABAKAINON': 'TRIPI',
        'TRODENA': 'TRODENANELPARCONATURALE', 'UGGIATECONRONAGO': 'UGGIATETREVANO',
        'VALBRENTA': 'CISMONDELGRAPPA', 'VALCHIUSA': 'MEUGLIANO', 'VALDICHY': 'ALICESUPERIORE',
        'VALDILANA': 'TRIVERO', 'VALVARRONE': 'INTROZZO', 'VERMEZZOCONZELO': 'VERMEZZO'
    }
    return mergers.get(s, s)

geo['COM_NORM'] = geo['comune'].apply(clean_comune)

# Build province code -> province name mapping from school data
df['COM_NORM'] = df['DESCRIZIONECOMUNE'].apply(clean_comune)
prov_code_to_name = {}
for prov in df['PROVINCIA_NOME'].dropna().unique():
    comuni = df[df['PROVINCIA_NOME'] == prov]['COM_NORM'].unique()
    for c in comuni:
        match = geo[(geo['COM_NORM'] == c)]
        if len(match) == 1:  # unambiguous match
            pc = match.iloc[0]['prov_code']
            prov_code_to_name[pc] = prov.upper().strip()
            break

# Build province name -> province code mapping (reverse)
prov_name_to_codes = {}
for pc, pn in prov_code_to_name.items():
    prov_name_to_codes.setdefault(pn, []).append(pc)

# Additional manual mappings for abbreviated province names
_PROV_ALIASES = {
    'AO': 'AOSTA', 'LE': 'LECCE', 'SO': 'SONDRIO', 'SS': 'SASSARI',
    'REGGIO DI CALABRIA': 'REGGIO CALABRIA', 'REGGIO NELL\'EMILIA': 'REGGIO EMILIA',
    'BOLZANO/BOZEN': 'BOLZANO', 'FORLI\'-CESENA': 'FORLI-CESENA',
    'PESARO E URBINO': 'PESARO', 'MONZA E DELLA BRIANZA': 'MONZA',
    'MASSA-CARRARA': 'MASSA', 'BARLETTA-ANDRIA-TRANI': 'BARLETTA',
    'VERBANO-CUSIO-OSSOLA': 'VERBANIA', 'L\'AQUILA': 'AQUILA',
}

# Identify duplicate Comune names
dup_names = geo.groupby('COM_NORM').filter(lambda x: len(x) > 1)['COM_NORM'].unique()
print(f"   {len(dup_names)} duplicate Comune names found: {list(dup_names)}")

# Build centroid lookup: keyed by (COM_NORM, prov_code)
centroid_by_com_prov = {}
for _, r in geo.iterrows():
    centroid_by_com_prov[(r['COM_NORM'], r['prov_code'])] = (r['lat'], r['lng'])

# Also build simple COM_NORM -> centroid for non-duplicate names
centroid_by_com = {}
for com_norm in geo['COM_NORM'].unique():
    rows = geo[geo['COM_NORM'] == com_norm]
    if len(rows) == 1:
        centroid_by_com[com_norm] = (rows.iloc[0]['lat'], rows.iloc[0]['lng'])

def get_centroid(com_norm, prov_name):
    """Get the correct Comune centroid, handling duplicates via province."""
    if com_norm in centroid_by_com:
        return centroid_by_com[com_norm]
    
    # Duplicate name — need province to disambiguate
    prov_upper = str(prov_name).upper().strip()
    prov_upper = _PROV_ALIASES.get(prov_upper, prov_upper)
    
    # Try all province codes for this province name
    codes = prov_name_to_codes.get(prov_upper, [])
    for pc in codes:
        key = (com_norm, pc)
        if key in centroid_by_com_prov:
            return centroid_by_com_prov[key]
    
    # Fuzzy fallback: try matching province name contains
    for pc, pn in prov_code_to_name.items():
        if prov_upper in pn or pn in prov_upper:
            key = (com_norm, pc)
            if key in centroid_by_com_prov:
                return centroid_by_com_prov[key]
    
    return None

# Map centroids per school
df['_centroid'] = df.apply(lambda r: get_centroid(r['COM_NORM'], r.get('PROVINCIA_NOME', '')), axis=1)
df['ISTAT_LAT'] = df['_centroid'].apply(lambda c: c[0] if c else np.nan)
df['ISTAT_LON'] = df['_centroid'].apply(lambda c: c[1] if c else np.nan)

unresolved = df['ISTAT_LAT'].isna().sum()
print(f"   Centroid lookup: {len(df) - unresolved:,} resolved, {unresolved:,} unresolved")

# ─── Step 2: Restore raw Unica coordinates ───────────────────────────────────
print("2. Restoring raw Unica coordinates...")
with open('backend/data/sic_raw/all_schools_sic.json', encoding='utf-8') as f:
    sic_data = json.load(f)

sic_coords = {}
for item in sic_data:
    c = str(item.get('codiceDebole') or '').strip().upper()
    lat = item.get('latitudine')
    lon = item.get('longitudine')
    if c and lat is not None and lon is not None:
        sic_coords[c] = (float(lat), float(lon))

df['COD_UPPER'] = df['CODICESCUOLA'].astype(str).str.strip().str.upper()
restored = 0
for idx, row in df.iterrows():
    code = row['COD_UPPER']
    if code in sic_coords:
        lat, lon = sic_coords[code]
        # Validate: the Unica coordinate must be within 15km of the school's Comune centroid
        istat_lat_val = row['ISTAT_LAT']
        istat_lon_val = row['ISTAT_LON']
        if pd.notna(istat_lat_val) and pd.notna(istat_lon_val):
            d_lat = (lat - istat_lat_val) * 111.32
            d_lon = (lon - istat_lon_val) * 111.32 * math.cos(math.radians(istat_lat_val))
            dist = math.sqrt(d_lat**2 + d_lon**2)
            if dist <= 15.0:
                df.at[idx, 'LATITUDINE'] = lat
                df.at[idx, 'LONGITUDINE'] = lon
                restored += 1
            # If >15km, the Unica coordinate is wrong for this Comune → skip
        else:
            # No centroid to validate against, accept Unica coords
            df.at[idx, 'LATITUDINE'] = lat
            df.at[idx, 'LONGITUDINE'] = lon
            restored += 1
print(f"   Restored {restored:,} validated coordinates from Unica JSON.")

# ─── Step 3: Apply geocode cache ─────────────────────────────────────────────
print("3. Applying geocode cache...")
with open('backend/data/scuola_in_chiaro/geocode_cache.json', encoding='utf-8') as f:
    cache = json.load(f)
cache_upper = {k.upper().strip(): v for k, v in cache.items() if v}

def _dist_km(lat1, lon1, lat2, lon2):
    if any(x is None or (isinstance(x, float) and np.isnan(x)) for x in [lat1, lon1, lat2, lon2]):
        return 999.0
    d_lat = (lat1 - lat2) * 111.32
    d_lon = (lon1 - lon2) * 111.32 * math.cos(math.radians(lat2))
    return math.sqrt(d_lat**2 + d_lon**2)

cache_applied = 0
for idx, row in df.iterrows():
    addr = str(row.get("INDIRIZZOSCUOLA", "")).strip()
    cap = str(row.get("CAPSCUOLA", "")).strip()
    comune = str(row.get("DESCRIZIONECOMUNE", "")).strip()
    prov = str(row.get("PROVINCIA_NOME", "")).strip()
    
    q_keys = [
        "{}, {} {}, {}, Italy".format(addr, cap, comune, prov).upper(),
        "{}, {}, {}, Italy".format(addr, comune, prov).upper(),
        "{}, {}, Italy".format(addr, comune).upper()
    ]
    for q_key in q_keys:
        if q_key in cache_upper:
            coord = cache_upper[q_key]
            if coord and len(coord) == 2:
                clat, clon = coord[0], coord[1]
                if clat is not None and clon is not None:
                    istat_lat_val = row['ISTAT_LAT']
                    istat_lon_val = row['ISTAT_LON']
                    if _dist_km(clat, clon, istat_lat_val, istat_lon_val) <= 15.0:
                        df.at[idx, "LATITUDINE"] = clat
                        df.at[idx, "LONGITUDINE"] = clon
                        cache_applied += 1
                    break
print(f"   Applied {cache_applied:,} validated geocode cache matches.")

# ─── Step 4: Parent inheritance ONLY for missing or distant schools ────────
print("4. Parent institute inheritance (same Comune only)...")
d_lat = (df['LATITUDINE'] - df['ISTAT_LAT']) * 111.32
d_lon = (df['LONGITUDINE'] - df['ISTAT_LON']) * 111.32 * np.cos(np.radians(df['ISTAT_LAT'].fillna(41.8)))
df['dist_km'] = np.sqrt(d_lat**2 + d_lon**2)

precise = df[df['dist_km'] <= 3.0].copy()
parent_key = precise.groupby(['CODICEISTITUTO', 'COM_NORM']).first()[['LATITUDINE', 'LONGITUDINE']].to_dict('index')

inherit_mask = df['LATITUDINE'].isna() | (df['dist_km'] > 15.0)
inherited = 0
for idx in df[inherit_mask].index:
    key = (df.at[idx, 'CODICEISTITUTO'], df.at[idx, 'COM_NORM'])
    if key in parent_key:
        df.at[idx, 'LATITUDINE'] = parent_key[key]['LATITUDINE']
        df.at[idx, 'LONGITUDINE'] = parent_key[key]['LONGITUDINE']
        inherited += 1
print(f"   Inherited {inherited:,} coordinates from same-Comune parent branches.")

# ─── Step 5: Street-level matching within same Comune ────────────────────────
print("5. Street-level address matching (same Comune only)...")
d_lat = (df['LATITUDINE'] - df['ISTAT_LAT']) * 111.32
d_lon = (df['LONGITUDINE'] - df['ISTAT_LON']) * 111.32 * np.cos(np.radians(df['ISTAT_LAT'].fillna(41.8)))
df['dist_km'] = np.sqrt(d_lat**2 + d_lon**2)
inherit_mask = df['LATITUDINE'].isna() | (df['dist_km'] > 15.0)

df['ADDR_STR'] = df['INDIRIZZOSCUOLA'].astype(str).str.upper()
df['ADDR_KEY'] = df['ADDR_STR'].str.replace(r'[^A-Z0-9]', '', regex=True) + "_" + df['COM_NORM']

precise = df[df['dist_km'] <= 3.0]
addr_coords = dict(zip(precise['ADDR_KEY'], zip(precise['LATITUDINE'], precise['LONGITUDINE'])))

addr_matched = 0
for idx in df[inherit_mask].index:
    key = df.at[idx, 'ADDR_KEY']
    if key in addr_coords:
        lat, lon = addr_coords[key]
        df.at[idx, 'LATITUDINE'] = lat
        df.at[idx, 'LONGITUDINE'] = lon
        addr_matched += 1
print(f"   Matched {addr_matched:,} by exact address in same Comune.")

# ─── Step 6: Snap remaining bad coordinates ──────────────────────────────────
print("6. Snapping remaining outlier schools to Comune centroid...")
d_lat = (df['LATITUDINE'] - df['ISTAT_LAT']) * 111.32
d_lon = (df['LONGITUDINE'] - df['ISTAT_LON']) * 111.32 * np.cos(np.radians(df['ISTAT_LAT'].fillna(41.8)))
df['dist_km'] = np.sqrt(d_lat**2 + d_lon**2)

# Large Comuni that can legitimately have schools >15km away
LARGE_COMUNI = {'ROMA', 'GROSSETO', 'RAVENNA', 'FIUMICINO', 'CORTONA', 'PERUGIA',
                'FERRARA', 'CERIGNOLA', 'GINOSA', 'BERNALDA', 'LIPARI', 'FAVIGNANA',
                'PANTELLERIA', 'LAMPEDUSA E LINOSA', 'LIVORNO', 'CROTONE',
                'CATANIA', 'LECCE', 'ANDRIA', 'CASTELVETRANO', 'NOTO',
                'PORTO TOLLE', 'ROCCAASTRADA', 'MARSALA', 'MONREALE',
                'SAN TEODORO', 'ARZACHENA', 'ROCCAASTRADA', 'TAORMINA',
                'SOGLIANO AL RUBICONE', 'LISCIANO NICCONE', 'PESARO',
                'GROTTOLE', 'POLICORO', 'ALBANO LAZIALE', 'PISA',
                'SARCONI', 'NEMOLI', 'MERCATO SARACENO', 'ROCCAASTRADA'}

is_bad = (
    (df['dist_km'] > 15.0) |
    df['LATITUDINE'].isna() |
    df['LONGITUDINE'].isna()
)
# For non-large Comuni, also snap if >12km
is_bad_medium = (
    (df['dist_km'] > 12.0) &
    (~df['DESCRIZIONECOMUNE'].isin(LARGE_COMUNI))
)
is_bad = is_bad | is_bad_medium

corrected = 0
for idx in df[is_bad].index:
    istat_lat = df.at[idx, 'ISTAT_LAT']
    istat_lon = df.at[idx, 'ISTAT_LON']
    if pd.notna(istat_lat) and pd.notna(istat_lon):
        df.at[idx, 'LATITUDINE'] = istat_lat
        df.at[idx, 'LONGITUDINE'] = istat_lon
        corrected += 1
print(f"   Corrected {corrected:,} outlier/missing schools.")

# ─── Step 7: Micro-jitter for co-located schools ────────────────────────────
print("7. Applying micro-jitter for co-located schools...")
df["lat_r"] = df["LATITUDINE"].round(6)
df["lon_r"] = df["LONGITUDINE"].round(6)
grouped = df.groupby(["lat_r", "lon_r"])

jittered = 0
for (lat, lon), group in grouped:
    n = len(group)
    if n > 1:
        idxs = group.index.values
        for k, idx in enumerate(idxs):
            if k == 0:
                continue
            angle = 2 * math.pi * k / n
            ring = (k - 1) // 8 + 1
            # Tight campus-scaled cluster (~10m per ring, capped at max 35 meters / ~0.00032 degrees)
            r = min(0.00008 * ring, 0.00032)
            df.at[idx, "LATITUDINE"] = round(lat + r * math.sin(angle), 6)
            df.at[idx, "LONGITUDINE"] = round(lon + (r * math.cos(angle)) / max(math.cos(math.radians(lat)), 0.5), 6)
            jittered += 1
print(f"   Jittered {jittered:,} co-located schools within campus block radius (max ~35m).")

# ─── Step 8: Final validation ────────────────────────────────────────────────
print("8. Final validation...")
d_lat = (df['LATITUDINE'] - df['ISTAT_LAT']) * 111.32
d_lon = (df['LONGITUDINE'] - df['ISTAT_LON']) * 111.32 * np.cos(np.radians(df['ISTAT_LAT'].fillna(41.8)))
df['dist_km'] = np.sqrt(d_lat**2 + d_lon**2)

print(f"   Schools > 15km from Comune: {(df['dist_km'] > 15.0).sum()}")
print(f"   Schools > 10km from Comune: {(df['dist_km'] > 10.0).sum()}")
print(f"   Schools >  5km from Comune: {(df['dist_km'] > 5.0).sum()}")
print(f"   Max distance: {df['dist_km'].max():.2f} km")

# Check the previously-problematic duplicate Comuni
for code in ['BGAA85502V', 'COAA81901D']:
    row = df[df['CODICESCUOLA'] == code]
    if not row.empty:
        r = row.iloc[0]
        print(f"   CHECK {code}: {r['DESCRIZIONECOMUNE']} ({r['PROVINCIA_NOME']}) -> lat={r['LATITUDINE']:.4f} lon={r['LONGITUDINE']:.4f} dist={r['dist_km']:.1f}km")

# ─── Step 9: Save ────────────────────────────────────────────────────────────
cols_to_drop = ['COD_UPPER', 'COM_NORM', 'ISTAT_LAT', 'ISTAT_LON',
                'dist_km', 'ADDR_STR', 'ADDR_KEY', 'lat_r', 'lon_r', '_centroid']
df.drop(columns=[c for c in cols_to_drop if c in df.columns], inplace=True)

paths = [
    'space/SIC_ANAGRAFE_COMPLETA.parquet',
    'space/data/scuola_in_chiaro/SIC_ANAGRAFE_COMPLETA.parquet',
    'backend/data/scuola_in_chiaro/SIC_ANAGRAFE_COMPLETA.parquet',
    'backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet',
    'data/scuola_in_chiaro/SIC_ANAGRAFE_COMPLETA.parquet',
]
for p in paths:
    os.makedirs(os.path.dirname(p), exist_ok=True)
    df.to_parquet(p, index=False)
    print(f"   -> Saved {p}")

print(f"\nDone in {time.time()-t0:.1f}s.")
