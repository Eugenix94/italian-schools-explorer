import os
import pandas as pd
import glob
from huggingface_hub import HfApi

print("Loading SIC dataset...")
sic_path = "backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet"
df_sic = pd.read_parquet(sic_path)

print("Loading old registry datasets to extract detailed types...")
stat_files = glob.glob("backend/data/processed/SCUANAGRAFESTAT*.parquet")
par_files = glob.glob("backend/data/processed/SCUANAGRAFEPAR*.parquet")

df_old = pd.concat([pd.read_parquet(f) for f in stat_files + par_files], ignore_index=True)

# Keep only mapping of code to detailed type
df_type = df_old[["CODICESCUOLA", "DESCRIZIONETIPOLOGIAGRADOISTRUZIONESCUOLA"]].drop_duplicates()
df_type.columns = ["CODICESCUOLA", "TIPO_DETTAGLIATO"]

print("Merging...")
df_sic = df_sic.merge(df_type, on="CODICESCUOLA", how="left")

# Heuristic fallback for missing or unmapped
def refine_type(row):
    # Only refine if it's a Secondary School (SS)
    if row["TIPO_ISTRUZIONE"] == "Scuola Sec. di II Grado":
        dett = str(row["TIPO_DETTAGLIATO"]).upper()
        nome = str(row["DENOMINAZIONESCUOLA"]).upper()
        
        # If the official detailed type is available and useful, use it
        if dett != "NAN" and dett != "NONE":
            # Group them nicely to reveal tripartite system
            if "LICEO" in dett: return "Liceo"
            if "TECNICO" in dett: return "Istituto Tecnico"
            if "PROFESSIONALE" in dett: return "Istituto Professionale"
            if "MAGISTRALE" in dett: return "Liceo (Magistrale)"
            if "ARTE" in dett or "ARTISTICO" in dett: return "Liceo (Artistico)"
            
        # Fallback to name heuristic
        if "LICEO" in nome: return "Liceo"
        if "TECNICO" in nome or "I.T." in nome or "ITIS" in nome: return "Istituto Tecnico"
        if "PROFESSIONALE" in nome or "I.P." in nome or "IPSIA" in nome: return "Istituto Professionale"
        
        return "Scuola Sec. di II Grado (Altro)"
    
    # For everything else, keep the Unica base type
    return row["TIPO_ISTRUZIONE"]

print("Applying tripartite logic...")
df_sic["TIPO_ISTRUZIONE"] = df_sic.apply(refine_type, axis=1)

# Drop the temporary column
df_sic = df_sic.drop(columns=["TIPO_DETTAGLIATO"])

print("Saving patched dataset...")
df_sic.to_parquet(sic_path, index=False)

print("Uploading to Hugging Face...")
api = HfApi(token=os.environ.get('HF_TOKEN'))
api.upload_file(
    path_or_fileobj=sic_path,
    path_in_repo="data/scuola_in_chiaro/SIC_ANAGRAFE_COMPLETA.parquet",
    repo_id="diatribe00/italian-schools-opendata",
    repo_type="dataset"
)
print("Done! Space will automatically update on next load.")
