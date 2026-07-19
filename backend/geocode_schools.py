import pandas as pd
import urllib.request
import urllib.parse
import json
import time
import os

CACHE_FILE = "backend/data/processed/geocode_cache.json"

def load_cache():
    if os.path.exists(CACHE_FILE):
        try:
            with open(CACHE_FILE, 'r') as f:
                return json.load(f)
        except:
            pass
    return {}

def save_cache(cache):
    with open(CACHE_FILE, 'w') as f:
        json.dump(cache, f)

def geocode_address(address, cache):
    if address in cache:
        return cache[address]
        
    try:
        url = 'https://photon.komoot.io/api/?q=' + urllib.parse.quote(address) + '&limit=1'
        req = urllib.request.Request(url, headers={'User-Agent': 'ItalianSchoolsMapper/1.0'})
        response = urllib.request.urlopen(req, timeout=10).read()
        data = json.loads(response)
        if data['features']:
            lon, lat = data['features'][0]['geometry']['coordinates']
            cache[address] = (lat, lon)
            return lat, lon
    except Exception as e:
        pass
    
    cache[address] = (None, None)
    return None, None

def main():
    print("Loading dataset...")
    df = pd.read_parquet("backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet")
    cache = load_cache()
    
    missing_mask = df['LATITUDINE'].isna()
    missing_idx = df[missing_mask].index
    total_missing = len(missing_idx)
    
    print(f"Found {total_missing} schools missing coordinates.")
    
    found = 0
    save_counter = 0
    
    for i, idx in enumerate(missing_idx):
        row = df.loc[idx]
        addr = str(row['INDIRIZZOSCUOLA']).replace('nan', '')
        city = str(row['DESCRIZIONECOMUNE']).replace('nan', '')
        prov = str(row['PROVINCIA_NOME']).replace('nan', '')
        
        query = f"{addr}, {city}, {prov}, Italy"
        
        lat, lon = geocode_address(query, cache)
        
        if lat and lon:
            df.at[idx, 'LATITUDINE'] = lat
            df.at[idx, 'LONGITUDINE'] = lon
            found += 1
            
        save_counter += 1
        if save_counter >= 20:
            save_cache(cache)
            df.to_parquet("backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet", index=False)
            save_counter = 0
            
        if (i + 1) % 50 == 0 or (i + 1) == total_missing:
            print(f"Progress: {i+1}/{total_missing} processed. Found coords for {found} missing.")
            
        # Rate limit
        time.sleep(0.3)
        
    save_cache(cache)
    df.to_parquet("backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet", index=False)
    print(f"Geocoding complete. Fixed {found}/{total_missing} missing coordinates.")

if __name__ == "__main__":
    main()
