import os
import json
import pandas as pd
from huggingface_hub import HfApi
from datetime import datetime

# Detailed mapping of Unica 2-letter codes to Tripartite system
SCHOOL_TYPES = {
    "AA": "Scuola dell'Infanzia",
    "EE": "Scuola Primaria",
    "MM": "Scuola Sec. di I Grado",
    # Licei
    "PC": "Liceo", # Classico
    "PS": "Liceo", # Scientifico
    "PM": "Liceo (Magistrale)", # Scienze Umane / Linguistico
    "PL": "Liceo (Linguistico)", 
    "SD": "Liceo (Artistico)", # Arte
    "SL": "Liceo (Artistico)",
    # Istituti Tecnici
    "TD": "Istituto Tecnico", # Economico
    "TF": "Istituto Tecnico", # Tecnologico
    "TL": "Istituto Tecnico", # Geometri
    "TA": "Istituto Tecnico", # Agrario
    "TN": "Istituto Tecnico", # Nautico
    "TH": "Istituto Tecnico", 
    "TB": "Istituto Tecnico",
    "TE": "Istituto Tecnico",
    # Istituti Professionali
    "RI": "Istituto Professionale", # Industria/Artigianato
    "RC": "Istituto Professionale", # Servizi / Alberghiero
    "RA": "Istituto Professionale", # Agrario
    "RH": "Istituto Professionale", 
    "RF": "Istituto Professionale",
    "RV": "Istituto Professionale",
    "RS": "Istituto Professionale",
    "RE": "Istituto Professionale",
    "RM": "Istituto Professionale",
    "IP": "Istituto Professionale",
    # CFP
    "CF": "Formazione Professionale (CFP)",
    # Generics
    "SS": "Scuola Sec. di II Grado (Altro)"
}

print("Loading raw JSON data...")
with open('backend/data/sic_raw/all_schools_sic.json', encoding='utf-8') as f:
    all_schools = json.load(f)

records = []
for s in all_schools:
    tipo_cod = s.get("tipoDiIstruzione", "")
    tipo_str = SCHOOL_TYPES.get(tipo_cod, "Altro")
    
    records.append({
        "CODICESCUOLA": s.get("codiceDebole", ""),
        "DENOMINAZIONESCUOLA": s.get("denominazione", ""),
        "CODICEISTITUTO": s.get("codiceDeboleIstituto", ""),
        "DENOMINAZIONEISTITUTO": s.get("denominazioneIstituto", ""),
        "EMAIL": s.get("email", ""),
        "TELEFONO": s.get("telefono", ""),
        "INDIRIZZOSCUOLA": s.get("indirizzo", ""),
        "DESCRIZIONECOMUNE": s.get("comune", ""),
        "PROVINCIA_NOME": s.get("provincia", ""),
        "CAPSCUOLA": s.get("cap", ""),
        "LATITUDINE": pd.to_numeric(s.get("latitudine"), errors="coerce"),
        "LONGITUDINE": pd.to_numeric(s.get("longitudine"), errors="coerce"),
        "SCUOLA_STATALE": s.get("scuolaStatale", ""),
        "SCUOLA_PARITARIA": s.get("scuolaParitaria", ""),
        "TIPO_ISTRUZIONE_COD": tipo_cod,
        "TIPO_ISTRUZIONE": tipo_str,
        "_source": "unica_sic_api",
        "_extracted_at": datetime.utcnow().isoformat(),
    })

df = pd.DataFrame(records)
df = df.drop_duplicates(subset=["CODICESCUOLA"], keep="first")

print(df["TIPO_ISTRUZIONE"].value_counts())

parquet_path = "backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet"
df.to_parquet(parquet_path, index=False)

print("Uploading fixed dataset to Hugging Face...")
api = HfApi(token=os.environ.get('HF_TOKEN'))
api.upload_file(
    path_or_fileobj=parquet_path,
    path_in_repo="data/scuola_in_chiaro/SIC_ANAGRAFE_COMPLETA.parquet",
    repo_id="diatribe00/italian-schools-opendata",
    repo_type="dataset"
)
print("Fix successfully deployed!")
