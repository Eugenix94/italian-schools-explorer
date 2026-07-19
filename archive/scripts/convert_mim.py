import pandas as pd
import glob
import os

for f in glob.glob('backend/data/raw/Scuole/*.csv'):
    print(f'Processing {f}')
    df = pd.read_csv(f, dtype=str)
    out = f.replace('raw', 'processed').replace('.csv', '.parquet')
    out = out.replace('\\Scuole', '')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    df.to_parquet(out, index=False)
    print(f'Saved to {out}')
