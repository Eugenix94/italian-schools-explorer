import pandas as pd
import numpy as np
import time
import os
from geopy.geocoders import ArcGIS
from tqdm import tqdm

def main():
    print("Loading dataset...")
    df = pd.read_parquet("backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet")
    
    # 1. Identify missing
    missing_mask = df['LATITUDINE'].isna()
    
    # 2. Identify severely misplaced (outside Italy or > 15km from comune median)
    bad_box = ((df.LATITUDINE < 35) | (df.LATITUDINE > 48) | (df.LONGITUDINE < 5) | (df.LONGITUDINE > 20))
    
    # Comune medians
    c_centroids = df.groupby(['PROVINCIA_NOME', 'DESCRIZIONECOMUNE'])[['LATITUDINE', 'LONGITUDINE']].median().reset_index()
    df_merged = df.merge(c_centroids, on=['PROVINCIA_NOME', 'DESCRIZIONECOMUNE'], suffixes=('', '_c'), how='left')
    
    dist = np.sqrt((df_merged.LATITUDINE - df_merged.LATITUDINE_c)**2 + (df_merged.LONGITUDINE - df_merged.LONGITUDINE_c)**2)
    bad_dist = dist > 0.15 # ~15km
    
    # We want to geocode: missing OR bad_box OR bad_dist
    # Need to map back to original df index via CODICESCUOLA
    bad_codes = df_merged.loc[bad_box | bad_dist, 'CODICESCUOLA'].values
    
    fix_mask = missing_mask | df.CODICESCUOLA.isin(bad_codes)
    fix_idx = df[fix_mask].index
    
    total = len(fix_idx)
    print(f"Schools to re-geocode via ArcGIS: {total}")
    
    geolocator = ArcGIS(user_agent="ItalianSchoolsMapper")
    found = 0
    
    for i, idx in enumerate(tqdm(fix_idx)):
        row = df.loc[idx]
        addr = str(row['INDIRIZZOSCUOLA']).replace('nan', '').strip()
        city = str(row['DESCRIZIONECOMUNE']).replace('nan', '').strip()
        prov = str(row['PROVINCIA_NOME']).replace('nan', '').strip()
        cap = str(row['CAPSCUOLA']).replace('nan', '').strip()
        
        # Build query (ArcGIS is very smart)
        query = f"{addr}, {cap} {city}, {prov}, Italy"
        if addr.upper() in ["SNC", "S.N.C.", "S.N.C", ""]:
            query = f"{cap} {city}, {prov}, Italy"
            
        try:
            location = geolocator.geocode(query, timeout=10)
            if location:
                df.at[idx, 'LATITUDINE'] = location.latitude
                df.at[idx, 'LONGITUDINE'] = location.longitude
                found += 1
        except Exception as e:
            pass
            
        time.sleep(0.1) # ArcGIS handles concurrency well, but let's be safe
        
        if (i+1) % 100 == 0 or (i+1) == total:
            tmp_path = "backend/data/processed/SIC_ANAGRAFE_COMPLETA.tmp.parquet"
            final_path = "backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet"
            df.to_parquet(tmp_path, index=False)
            os.replace(tmp_path, final_path)
            print(f"Saved progress. {i+1}/{total} processed. Found: {found}")

    tmp_path = "backend/data/processed/SIC_ANAGRAFE_COMPLETA.tmp.parquet"
    final_path = "backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet"
    df.to_parquet(tmp_path, index=False)
    os.replace(tmp_path, final_path)
    print(f"ArcGIS geocoding complete. Fixed {found}/{total}.")

if __name__ == "__main__":
    main()
