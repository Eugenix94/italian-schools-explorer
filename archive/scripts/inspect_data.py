import pandas as pd
import glob
import json
from pathlib import Path

files = glob.glob('backend/data/processed/*.parquet')
print(f"Found {len(files)} parquet files.")

dataset_summary = {}

for f in files:
    name = Path(f).stem
    df = pd.read_parquet(f)
    dataset_summary[name] = {
        "columns": list(df.columns),
        "rows": len(df)
    }

with open("data_summary.json", "w") as out:
    json.dump(dataset_summary, out, indent=2)

print("Saved to data_summary.json")
