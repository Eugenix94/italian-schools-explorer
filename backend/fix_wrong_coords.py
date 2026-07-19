import pandas as pd
import urllib.request
import urllib.parse
import json
import time
import numpy as np

def geocode_address(address):
    try:
        url = 'https://photon.komoot.io/api/?q=' + urllib.parse.quote(address) + '&limit=1'
        req = urllib.request.Request(url, headers={'User-Agent': 'ItalianSchoolsMapper/1.0'})
        response = urllib.request.urlopen(req, timeout=10).read()
        data = json.loads(response)
        if data['features']:
            lon, lat = data['features'][0]['geometry']['coordinates']
            return lat, lon
    except Exception as e:
        pass
    return None, None

def main():
    print("Loading dataset...")
    df = pd.read_parquet("backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet")
    
    # 1. Flag totally invalid coordinates (outside Italy box)
    bad_box = ((df.LATITUDINE < 35) | (df.LATITUDINE > 48) | (df.LONGITUDINE < 5) | (df.LONGITUDINE > 20))
    df.loc[bad_box & df.LATITUDINE.notna(), ['LATITUDINE', 'LONGITUDINE']] = np.nan
    
    # 2. Flag schools too far from their Comune median (distance > 0.2 degrees ~ 20km)
    centroids = df.groupby(['PROVINCIA_NOME', 'DESCRIZIONECOMUNE'])[['LATITUDINE', 'LONGITUDINE']].median().reset_index()
    df_merged = df.merge(centroids, on=['PROVINCIA_NOME', 'DESCRIZIONECOMUNE'], suffixes=('', '_c'))
    
    dist = np.sqrt((df_merged.LATITUDINE - df_merged.LATITUDINE_c)**2 + (df_merged.LONGITUDINE - df_merged.LONGITUDINE_c)**2)
    bad_dist = dist > 0.2
    
    # Find the original indices to set to NaN
    bad_dist_indices = df_merged[bad_dist].index
    
    # We need to map the merged dataframe indices back to the original if they changed,
    # but merge preserves order if not sorting, but safe way is to match by CODICESCUOLA
    bad_codes = df_merged.loc[bad_dist, 'CODICESCUOLA'].values
    
    df.loc[df.CODICESCUOLA.isin(bad_codes), ['LATITUDINE', 'LONGITUDINE']] = np.nan
    
    # Now geocode anything that is NaN
    missing_mask = df['LATITUDINE'].isna()
    missing_idx = df[missing_mask].index
    total_missing = len(missing_idx)
    
    print(f"Found {total_missing} schools with missing or completely wrong coordinates to fix.")
    
    found = 0
    for i, idx in enumerate(missing_idx):
        row = df.loc[idx]
        addr = str(row['INDIRIZZOSCUOLA']).replace('nan', '')
        city = str(row['DESCRIZIONECOMUNE']).replace('nan', '')
        prov = str(row['PROVINCIA_NOME']).replace('nan', '')
        
        query = f"{addr}, {city}, {prov}, Italy"
        lat, lon = geocode_address(query)
        
        if lat and lon:
            df.at[idx, 'LATITUDINE'] = lat
            df.at[idx, 'LONGITUDINE'] = lon
            found += 1
            
        if (i + 1) % 10 == 0 or (i + 1) == total_missing:
            print(f"Progress: {i+1}/{total_missing} processed. Found coords for {found}.")
            
        time.sleep(0.5)
        
    print(f"Geocoding complete. Fixed {found}/{total_missing} coordinates.")
    print("Saving dataset...")
    df.to_parquet("backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet", index=False)
    print("Done!")

if __name__ == "__main__":
    main()
