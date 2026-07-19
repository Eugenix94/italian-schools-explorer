import pandas as pd, glob, re

categories = {}
for f in sorted(glob.glob("backend/data/processed/*.parquet")):
    name = f.split("\\")[-1]
    # Extract prefix before date numbers
    prefix = re.sub(r'\d{8,}.*', '', name).rstrip("_").rstrip("0")
    if prefix not in categories:
        df = pd.read_parquet(f)
        categories[prefix] = {
            "file": name,
            "cols": list(df.columns),
            "rows": len(df),
            "sample": df.head(2).to_dict()
        }

for prefix in sorted(categories.keys()):
    info = categories[prefix]
    print(f"\n{'='*60}")
    print(f"CATEGORY: {prefix}")
    print(f"  File: {info['file']}")
    print(f"  Rows: {info['rows']:,}")
    print(f"  Columns ({len(info['cols'])}): {info['cols']}")
