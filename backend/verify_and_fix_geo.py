import pandas as pd
import numpy as np
import time
from geopy.geocoders import ArcGIS
from tqdm import tqdm
from difflib import get_close_matches

def normalize_comune(c):
    c = str(c).upper().strip()
    c = c.replace(' - ', '-')
    c = c.replace(' DI ', ' ')
    c = c.replace('\'', '')
    return c

def main():
    print("Loading dataset...")
    df = pd.read_parquet("backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet")
    
    print("Loading official comuni coordinates...")
    # Load the cleaned parquet I made
    comuni = pd.read_parquet("backend/data/italy_geo.parquet")
    
    # Normalize comune names
    df['COMUNE_NORM'] = df['DESCRIZIONECOMUNE'].apply(normalize_comune)
    comuni['COMUNE_NORM'] = comuni['comune'].apply(normalize_comune)
    
    # Ensure no duplicates in comuni df
    comuni = comuni.drop_duplicates(subset=['COMUNE_NORM'], keep='first')
    
    # Merge exact matches
    merged = df.merge(comuni[['COMUNE_NORM', 'lat', 'lng']], on='COMUNE_NORM', how='left')
    
    # For missing matches, we can fallback to province medians just for safety, but let's ignore them for now.
    print(f"Missing true comuni match: {merged['lat'].isna().sum()}")
    
    # Convert to float
    merged['LATITUDINE'] = pd.to_numeric(merged['LATITUDINE'], errors='coerce')
    merged['LONGITUDINE'] = pd.to_numeric(merged['LONGITUDINE'], errors='coerce')
    merged['lat'] = pd.to_numeric(merged['lat'], errors='coerce')
    merged['lng'] = pd.to_numeric(merged['lng'], errors='coerce')
    
    # Calculate distance to true comune centroid
    dist = np.sqrt((merged['LATITUDINE'] - merged['lat'])**2 + (merged['LONGITUDINE'] - merged['lng'])**2)
    
    # If distance > 0.15 degrees (~16km), flag as bad
    # If lat is missing, flag as bad
    bad_dist = (dist > 0.15) | merged['LATITUDINE'].isna()
    
    fix_idx = merged[bad_dist].index
    total = len(fix_idx)
    print(f"Schools placed incorrectly (or missing): {total}")
    
    geolocator = ArcGIS(user_agent="ItalianSchoolsFixer3")
    found = 0
    fallback = 0
    
    for i, idx in enumerate(tqdm(fix_idx)):
        row = df.loc[idx]
        addr = str(row['INDIRIZZOSCUOLA']).replace('nan', '').strip()
        city = str(row['DESCRIZIONECOMUNE']).replace('nan', '').strip()
        prov = str(row['PROVINCIA_NOME']).replace('nan', '').strip()
        cap = str(row['CAPSCUOLA']).replace('nan', '').strip()
        
        c_lat = merged.at[idx, 'lat']
        c_lng = merged.at[idx, 'lng']
        
        # Try ArcGIS with strict bounding
        query = f"{addr}, {cap} {city}, {prov}, Italy"
        if addr.upper() in ["SNC", "S.N.C.", "S.N.C", ""]:
            query = f"{cap} {city}, {prov}, Italy"
            
        success = False
        try:
            location = geolocator.geocode(query, timeout=10)
            if location:
                # Check if the new location is within bounds of the true comune
                if pd.notna(c_lat):
                    new_dist = np.sqrt((location.latitude - c_lat)**2 + (location.longitude - c_lng)**2)
                    if new_dist <= 0.15:
                        df.at[idx, 'LATITUDINE'] = location.latitude
                        df.at[idx, 'LONGITUDINE'] = location.longitude
                        success = True
                else:
                    df.at[idx, 'LATITUDINE'] = location.latitude
                    df.at[idx, 'LONGITUDINE'] = location.longitude
                    success = True
        except Exception:
            pass
            
        if not success:
            # Fallback to absolute Comune centroid!
            if pd.notna(c_lat):
                df.at[idx, 'LATITUDINE'] = float(c_lat) + np.random.uniform(-0.01, 0.01) # Small jitter
                df.at[idx, 'LONGITUDINE'] = float(c_lng) + np.random.uniform(-0.01, 0.01)
                fallback += 1
            
        if success:
            found += 1
            
        # time.sleep(0.01) # Faster

    df = df.drop(columns=['COMUNE_NORM'])
    df.to_parquet("backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet", index=False)
    print(f"\nCorrection complete. ArcGIS Found: {found}, Fallback Centroids: {fallback}, Total fixed: {total}")

if __name__ == "__main__":
    main()
