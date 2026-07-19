import os
import pandas as pd
from huggingface_hub import HfApi

print('Loading datasets...')
df = pd.read_parquet('backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet')
geo = pd.read_parquet('backend/data/italy_geo.parquet')

# Drop duplicate comunes from geo
geo['comune'] = geo['comune'].str.upper()
geo = geo.drop_duplicates(subset=['comune'])

# Create a mapping dict
comune_to_lat = dict(zip(geo['comune'], geo['lat']))
comune_to_lng = dict(zip(geo['comune'], geo['lng']))

# Fill missing coordinates
missing_lat_mask = df['LATITUDINE'].isna()
missing_lng_mask = df['LONGITUDINE'].isna()

print(f"Missing LAT before: {missing_lat_mask.sum()}")

# Apply mapping
df.loc[missing_lat_mask, 'LATITUDINE'] = df.loc[missing_lat_mask, 'DESCRIZIONECOMUNE'].map(comune_to_lat)
df.loc[missing_lng_mask, 'LONGITUDINE'] = df.loc[missing_lng_mask, 'DESCRIZIONECOMUNE'].map(comune_to_lng)

print(f"Missing LAT after: {df['LATITUDINE'].isna().sum()}")

# Save
parquet_path = 'backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet'
df.to_parquet(parquet_path, index=False)

print('Uploading to Hugging Face...')
api = HfApi(token=os.environ.get('HF_TOKEN'))
api.upload_file(
    path_or_fileobj=parquet_path,
    path_in_repo='data/scuola_in_chiaro/SIC_ANAGRAFE_COMPLETA.parquet',
    repo_id='diatribe00/italian-schools-opendata',
    repo_type='dataset'
)
print('Dataset uploaded successfully to Hugging Face!')

print('Restarting space...')
api.restart_space('diatribe00/italian-schools-explorer')
print('Space restarted successfully!')
