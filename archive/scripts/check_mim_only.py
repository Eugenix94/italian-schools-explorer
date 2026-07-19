import pandas as pd, glob

files = sorted(glob.glob("backend/data/scuole/SCUANAGRAFESTAT2025*.parquet"))
mim = pd.read_parquet(files[-1])
sic = pd.read_parquet("backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet")

only_mim = mim[~mim["CODICESCUOLA"].isin(sic["CODICESCUOLA"])]
print("MIM-ONLY schools by type:")
print(only_mim["DESCRIZIONETIPOLOGIAGRADOISTRUZIONESCUOLA"].value_counts())

# These are parent institutions - check if their children exist in SIC
print("\nChecking parent-child relationship:")
parent_codes = only_mim["CODICESCUOLA"].head(20).tolist()
for pc in parent_codes:
    children = sic[sic["CODICEISTITUTO"] == pc]
    name = only_mim[only_mim["CODICESCUOLA"]==pc]["DENOMINAZIONESCUOLA"].iloc[0]
    tipo = only_mim[only_mim["CODICESCUOLA"]==pc]["DESCRIZIONETIPOLOGIAGRADOISTRUZIONESCUOLA"].iloc[0]
    print(f"  {pc} ({tipo}) = {name}: {len(children)} children in SIC")

# Count how many of the 7610 are actually parent institutions
comprensivi = only_mim[only_mim["DESCRIZIONETIPOLOGIAGRADOISTRUZIONESCUOLA"].isin([
    "ISTITUTO COMPRENSIVO", "ISTITUTO SUPERIORE", "CENTRO TERRITORIALE"
])]
print(f"\nParent-type institutions: {len(comprensivi)} / {len(only_mim)}")
print(f"Actual individual schools missing: {len(only_mim) - len(comprensivi)}")
