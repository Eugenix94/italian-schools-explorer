import pandas as pd, json, glob, math, os, unicodedata, re, time
import urllib.request, urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed

def norm(s):
    s = str(s).upper().replace("'", "").replace("`", "")
    s = ''.join(c for c in unicodedata.normalize('NFD', s) if unicodedata.category(c) != 'Mn')
    return re.sub(r'[^A-Z0-9]', '', s)

df = pd.read_parquet('space/SIC_ANAGRAFE_COMPLETA.parquet')

sic_coords = {}
for f in glob.glob('backend/data/sic_raw/*.json'):
    try:
        with open(f, encoding='utf-8') as file:
            d = json.load(file)
            if isinstance(d, dict):
                for k, v in d.items():
                    if v.get('latitudine') and v.get('longitudine'):
                        sic_coords[k.strip().upper()] = (float(v['latitudine']), float(v['longitudine']))
            elif isinstance(d, list):
                for v in d:
                    if v.get('codiceDebole') and v.get('latitudine') and v.get('longitudine'):
                        sic_coords[str(v['codiceDebole']).strip().upper()] = (float(v['latitudine']), float(v['longitudine']))
    except Exception: pass

cache_file = 'backend/data/scuola_in_chiaro/geocode_cache.json'
cache = {}
if os.path.exists(cache_file):
    with open(cache_file, encoding='utf-8') as f:
        cache = json.load(f)

queries = {}
for idx, r in df.iterrows():
    code = str(r['CODICESCUOLA']).strip().upper()
    if code in sic_coords: continue
    addr = str(r.get('INDIRIZZOSCUOLA', '')).strip()
    comune = str(r.get('DESCRIZIONECOMUNE', '')).strip()
    prov = str(r.get('PROVINCIA_NOME', '')).strip()
    cap = str(r.get('CAPSCUOLA', '')).strip()
    q1 = f"{addr}, {cap} {comune}, {prov}, Italy"
    q2 = f"{addr}, {comune}, {prov}, Italy"
    if q1 in cache and cache[q1]: continue
    if q2 in cache and cache[q2]: continue
    if not addr or addr.lower() in ['nd', 'n/d', 'sconosciuto', 'nan', '']: continue
    queries[q1] = (addr, cap, comune, prov)

unique_qs = list(queries.keys())
print(f"Starting fast multi-provider geocoding for {len(unique_qs):,} remaining addresses...")

def geocode_one(q):
    addr, cap, comune, prov = queries[q]
    # 1. Try ArcGIS
    try:
        url = "https://geocode.arcgis.com/arcgis/rest/services/World/GeocodeServer/findAddressCandidates?f=json&singleLine=" + urllib.parse.quote(q)
        req = urllib.request.Request(url, headers={'User-Agent': 'ItalianSchoolsExplorer/2.0'})
        with urllib.request.urlopen(req, timeout=4) as resp:
            data = json.loads(resp.read().decode())
            if data.get('candidates'):
                c = data['candidates'][0]
                if c.get('score', 0) >= 70:
                    return q, (round(c['location']['y'], 6), round(c['location']['x'], 6))
    except Exception: pass

    # 2. Try ArcGIS without CAP
    try:
        q_nocap = f"{addr}, {comune}, {prov}, Italy"
        url = "https://geocode.arcgis.com/arcgis/rest/services/World/GeocodeServer/findAddressCandidates?f=json&singleLine=" + urllib.parse.quote(q_nocap)
        req = urllib.request.Request(url, headers={'User-Agent': 'ItalianSchoolsExplorer/2.0'})
        with urllib.request.urlopen(req, timeout=4) as resp:
            data = json.loads(resp.read().decode())
            if data.get('candidates'):
                c = data['candidates'][0]
                if c.get('score', 0) >= 70:
                    return q, (round(c['location']['y'], 6), round(c['location']['x'], 6))
    except Exception: pass

    # 3. Try Photon
    try:
        url = f"https://photon.komoot.io/api/?q={urllib.parse.quote(f'{addr} {comune}')}&limit=1"
        req = urllib.request.Request(url, headers={'User-Agent': 'ItalianSchoolsExplorer/2.0'})
        with urllib.request.urlopen(req, timeout=4) as resp:
            data = json.loads(resp.read().decode())
            if data.get('features'):
                coords = data['features'][0]['geometry']['coordinates']
                return q, (round(coords[1], 6), round(coords[0], 6))
    except Exception: pass

    return q, None

t0 = time.time()
completed = 0
found = 0
with ThreadPoolExecutor(max_workers=16) as executor:
    futures = {executor.submit(geocode_one, q): q for q in unique_qs}
    for future in as_completed(futures):
        q, res = future.result()
        completed += 1
        if res:
            cache[q] = res
            found += 1
        if completed % 500 == 0 or completed == len(unique_qs):
            print(f"Progress: {completed:,}/{len(unique_qs):,} ({completed/len(unique_qs)*100:.1f}%) | Found: {found:,} | Elapsed: {time.time()-t0:.1f}s")

with open(cache_file, 'w', encoding='utf-8') as f:
    json.dump(cache, f, indent=2)
print("Saved updated cache!")
