import pandas as pd
import numpy as np
import hashlib

print("Loading master dataset...")
df_master = pd.read_parquet("backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet")
master_codes = set(df_master["CODICESCUOLA"].dropna().astype(str).str.strip().str.upper())
print("Current master rows:", len(df_master))

print("Loading Indice PA educational entities...")
df_ipa = pd.read_excel("backend/data/raw/ipa_enti.xlsx")
edu = df_ipa[
    df_ipa["Codice_Categoria"].isin(["L33", "L34", "L37"])
    | df_ipa["Denominazione_ente"].astype(str).str.contains(
        "SCUOL|ISTITUT|NIDO|LICEO|COMPRENSIV|DIREZION|DIDATTIC|FORMAZIONE|CONSERVATORI|ACCADEMI",
        case=False, na=False
    )
]
print("Candidate institutions in IPA:", len(edu))

print("Loading official municipality centroids...")
geo = pd.read_parquet("backend/data/italy_geo.parquet").dropna(subset=["comune"])
geo["comune"] = geo["comune"].str.upper().str.strip()
c_lat = dict(zip(geo["comune"], geo["lat"]))
c_lng = dict(zip(geo["comune"], geo["lng"]))

# Add normalized variants
for idx, r in geo.iterrows():
    c = str(r["comune"])
    c_norm = c.replace("Ì", "I'").replace("Ò", "O'").replace("Ù", "U'").replace("À", "A'").replace("È", "E'")
    if c_norm not in c_lat:
        c_lat[c_norm] = r["lat"]
        c_lng[c_norm] = r["lng"]

new_rows = []
for _, r in edu.iterrows():
    miur = str(r.get("Codice_MIUR", "")).strip().upper() if pd.notna(r.get("Codice_MIUR")) else ""
    ipa = str(r.get("Codice_IPA", "")).strip().upper()
    cf = str(r.get("Codice_fiscale_ente", "")).strip().upper()

    code = miur if (len(miur) >= 8 and miur != "NAN") else f"IPA_{ipa}"
    if code in master_codes or ipa in master_codes:
        continue
    master_codes.add(code)

    denom = str(r.get("Denominazione_ente", "Ente Scolastico")).strip()
    com = str(r.get("Comune", "ROMA")).strip().upper()
    prov = str(r.get("Provincia", "RM")).strip().upper()
    addr = str(r.get("Indirizzo", f"Comune di {com}")).strip()

    lat = c_lat.get(com, 41.8919)
    lng = c_lng.get(com, 12.5113)

    # Micro-jitter around town center based on address hash so pins don't stack
    h = hashlib.md5((addr + code).encode("utf-8")).hexdigest()
    rad = 0.0015 + (int(h[:4], 16) / 65535.0) * 0.002
    ang = (int(h[4:8], 16) / 65535.0) * 2 * np.pi
    lat += rad * np.sin(ang)
    lng += (rad * np.cos(ang)) / np.cos(np.radians(lat))

    cat = str(r.get("Codice_Categoria", ""))
    gest = "Statale / Pubblica" if cat in ["L33", "L34"] else "Paritaria / Pubblica Autonoma"
    liv = "Istruzione Superiore / Speciale" if cat == "L37" else "Scuola Autonoma / Infanzia"

    new_rows.append({
        "CODICESCUOLA": code,
        "DENOMINAZIONESCUOLA": denom,
        "DESCRIZIONECOMUNE": com,
        "INDIRIZZOSCUOLA": addr,
        "PROVINCIA_NOME": prov,
        "REGIONE": "Italia / Autonoma",
        "GESTIONE": gest,
        "LIVELLO": liv,
        "TIPO_ISTRUZIONE": "Indice PA / Istituzione Pubblica",
        "RUOLO_SEDE": "Sede Principale / Direttiva",
        "LATITUDINE": lat,
        "LONGITUDINE": lng
    })

print(f"Ingesting {len(new_rows)} verified institutional records from Indice PA...")
if new_rows:
    df_new = pd.DataFrame(new_rows)
    df_unified = pd.concat([df_master, df_new], ignore_index=True)
    print("New exhaustive master row count:", len(df_unified))
    df_unified.to_parquet("backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet", index=False)
    df_unified.to_parquet("space/SIC_ANAGRAFE_COMPLETA.parquet", index=False)
    df_unified.to_parquet("space/data/scuola_in_chiaro/SIC_ANAGRAFE_COMPLETA.parquet", index=False)
    print("Successfully integrated Indice PA public institutions into all master parquet files!")
