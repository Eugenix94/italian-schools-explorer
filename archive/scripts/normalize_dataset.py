"""
Normalize LIVELLO, TIPO_ISTRUZIONE, PROVINCIA_NOME, REGIONE, and geographical coordinates
in SIC_ANAGRAFE_COMPLETA.parquet.

Resolves:
- 2-letter province codes -> full names
- Province-region alignment (e.g. Rimini strictly Emilia-Romagna)
- Homonymous municipality coordinate swaps (Castro BG, San Teodoro ME, Peglio CO, Samone TO)
- Municipal typos (LTTD02500E Nola -> Lenola)
"""
import pandas as pd
import numpy as np

SRC = "backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet"

LIVELLO_MAP = {
    "Infanzia": "Infanzia",
    "Primaria": "Primaria",
    "Secondaria I Grado": "Secondaria I Grado",
    "Secondaria II Grado": "Secondaria II Grado",
    "Istituto Comprensivo": "Istituto Comprensivo",
    "Post-secondaria / Altro": "Post-secondaria / Altro",
    "Istituto Principale / Direttiva": "Istituto Principale / Direttiva",
    "Scuola dell'Infanzia": "Infanzia",
    "Scuola Primaria": "Primaria",
    "Scuola Secondaria di I Grado": "Secondaria I Grado",
    "Scuola Secondaria di II Grado": "Secondaria II Grado",
    "Educazione degli Adulti": "Post-secondaria / Altro",
}

TIPO_MAP = {
    "ISTITUTO COMPRENSIVO": "Istituto Comprensivo",
    "SCUOLA INFANZIA": "Scuola dell'Infanzia", "SCUOLA INFANZIA NON STATALE": "Scuola dell'Infanzia",
    "SCUOLA PRIMARIA": "Scuola Primaria", "SCUOLA PRIMARIA NON STATALE": "Scuola Primaria",
    "SCUOLA PRIMO GRADO": "Scuola Sec. di I Grado", "SCUOLA SEC. PRIMO GRADO NON STATALE": "Scuola Sec. di I Grado",
    "SCUOLA SEC. SECONDO GRADO NON STATALE": "Scuola Sec. di II Grado (Altro)",
    "ISTITUTO SUPERIORE": "Istituto di Istruzione Superiore",
    "CENTRO TERRITORIALE": "CPIA (Centro Istruzione Adulti)",
    "ISTITUTO TECNICO COMMERCIALE": "Istituto Tecnico Economico",
    "IST TEC COMMERCIALE E PER GEOMETRI": "Istituto Tecnico Economico",
    "IST TECNICO ECONOMICO E TECNOLOGICO": "Istituto Tecnico Economico",
    "ISTITUTO TECNICO PER ATTIVITA' SOCIALI (GIA' ITF)": "Istituto Tecnico",
    "ISTITUTO TECNICO PER GEOMETRI": "Istituto Tecnico (Geometri)",
    "ISTITUTO TECNICO INDUSTRIALE": "Istituto Tecnico Tecnologico",
    "ISTITUTO MAGISTRALE": "Liceo delle Scienze Umane",
    "IST PROF PER I SERVIZI COMMERCIALI": "Ist. Professionale Servizi Commerciali",
    "IST PROF INDUSTRIA E ARTIGIANATO": "Ist. Professionale Industria e Artigianato",
    "IST PROF ALBERGHIERO": "Ist. Professionale Servizi Enogastronomici",
}

PROV_CODE_TO_NAME = {
    "AG": "AGRIGENTO", "AL": "ALESSANDRIA", "AN": "ANCONA", "AO": "AOSTA",
    "AP": "ASCOLI PICENO", "AQ": "L'AQUILA", "AR": "AREZZO", "AT": "ASTI",
    "AV": "AVELLINO", "BA": "BARI", "BG": "BERGAMO", "BI": "BIELLA",
    "BL": "BELLUNO", "BN": "BENEVENTO", "BO": "BOLOGNA", "BR": "BRINDISI",
    "BS": "BRESCIA", "BT": "BARLETTA-ANDRIA-TRANI", "BZ": "BOLZANO", "CA": "CAGLIARI",
    "CB": "CAMPOBASSO", "CE": "CASERTA", "CH": "CHIETI", "CL": "CALTANISSETTA",
    "CN": "CUNEO", "CO": "COMO", "CR": "CREMONA", "CS": "COSENZA",
    "CT": "CATANIA", "CZ": "CATANZARO", "EN": "ENNA", "FC": "FORLI'-CESENA",
    "FE": "FERRARA", "FG": "FOGGIA", "FI": "FIRENZE", "FM": "FERMO",
    "FR": "FROSINONE", "GE": "GENOVA", "GO": "GORIZIA", "GR": "GROSSETO",
    "IM": "IMPERIA", "IS": "ISERNIA", "KR": "CROTONE", "LC": "LECCO",
    "LE": "LECCE", "LI": "LIVORNO", "LO": "LODI", "LT": "LATINA",
    "LU": "LUCCA", "MB": "MONZA E DELLA BRIANZA", "MC": "MACERATA",
    "ME": "MESSINA", "MI": "MILANO", "MN": "MANTOVA", "MO": "MODENA",
    "MS": "MASSA-CARRARA", "MT": "MATERA", "NA": "NAPOLI", "NO": "NOVARA",
    "NU": "NUORO", "OR": "ORISTANO", "PA": "PALERMO", "PC": "PIACENZA",
    "PD": "PADOVA", "PE": "PESCARA", "PG": "PERUGIA", "PI": "PISA",
    "PN": "PORDENONE", "PO": "PRATO", "PR": "PARMA", "PT": "PISTOIA",
    "PU": "PESARO E URBINO", "PV": "PAVIA", "PZ": "POTENZA", "RA": "RAVENNA",
    "RC": "REGGIO CALABRIA", "RE": "REGGIO EMILIA", "RG": "RAGUSA",
    "RI": "RIETI", "RM": "ROMA", "RN": "RIMINI", "RO": "ROVIGO",
    "SA": "SALERNO", "SI": "SIENA", "SO": "SONDRIO", "SP": "LA SPEZIA",
    "SR": "SIRACUSA", "SS": "SASSARI", "SU": "SUD SARDEGNA", "SV": "SAVONA",
    "TA": "TARANTO", "TE": "TERAMO", "TN": "TRENTO", "TO": "TORINO",
    "TP": "TRAPANI", "TR": "TERNI", "TS": "TRIESTE", "TV": "TREVISO",
    "UD": "UDINE", "VA": "VARESE", "VB": "VERBANO-CUSIO-OSSOLA",
    "VC": "VERCELLI", "VE": "VENEZIA", "VI": "VICENZA", "VR": "VERONA",
    "VT": "VITERBO", "VV": "VIBO VALENTIA", "CI": "SUD SARDEGNA", "VS": "SUD SARDEGNA",
    "OG": "NUORO", "OT": "SASSARI", "IT": "NAZIONALE",
}

PROV_NAME_NORMALIZE = {
    "REGGIO DI CALABRIA": "REGGIO CALABRIA", "REGGIO NELL'EMILIA": "REGGIO EMILIA",
    "BOLZANO/BOZEN": "BOLZANO", "MEDIO CAMPIDANO": "SUD SARDEGNA",
    "OGLIASTRA": "NUORO", "OLBIA-TEMPIO": "SASSARI", "CARBONIA-IGLESIAS": "SUD SARDEGNA",
    "SULCIS IGLESIENTE": "SUD SARDEGNA", "GALLURA NORD-EST SARDEGNA": "SASSARI",
}

# Strict Canonical Province -> Region map
PROV_TO_REGION = {
    "CH": "Abruzzo", "AQ": "Abruzzo", "PE": "Abruzzo", "TE": "Abruzzo",
    "MT": "Basilicata", "PZ": "Basilicata",
    "CZ": "Calabria", "CS": "Calabria", "KR": "Calabria", "RC": "Calabria", "VV": "Calabria",
    "AV": "Campania", "BN": "Campania", "CE": "Campania", "NA": "Campania", "SA": "Campania",
    "BO": "Emilia-Romagna", "FE": "Emilia-Romagna", "FC": "Emilia-Romagna", "MO": "Emilia-Romagna",
    "PR": "Emilia-Romagna", "PC": "Emilia-Romagna", "RA": "Emilia-Romagna", "RE": "Emilia-Romagna", "RN": "Emilia-Romagna",
    "GO": "Friuli-Venezia Giulia", "PN": "Friuli-Venezia Giulia", "TS": "Friuli-Venezia Giulia", "UD": "Friuli-Venezia Giulia",
    "FR": "Lazio", "LT": "Lazio", "RI": "Lazio", "RM": "Lazio", "VT": "Lazio",
    "GE": "Liguria", "IM": "Liguria", "SP": "Liguria", "SV": "Liguria",
    "BG": "Lombardia", "BS": "Lombardia", "CO": "Lombardia", "CR": "Lombardia", "LC": "Lombardia",
    "LO": "Lombardia", "MN": "Lombardia", "MI": "Lombardia", "MB": "Lombardia", "PV": "Lombardia",
    "SO": "Lombardia", "VA": "Lombardia",
    "AN": "Marche", "AP": "Marche", "FM": "Marche", "MC": "Marche", "PU": "Marche",
    "CB": "Molise", "IS": "Molise",
    "AL": "Piemonte", "AT": "Piemonte", "BI": "Piemonte", "CN": "Piemonte",
    "NO": "Piemonte", "TO": "Piemonte", "VB": "Piemonte", "VC": "Piemonte",
    "BA": "Puglia", "BT": "Puglia", "BR": "Puglia", "FG": "Puglia", "LE": "Puglia", "TA": "Puglia",
    "CA": "Sardegna", "NU": "Sardegna", "OR": "Sardegna", "SS": "Sardegna", "SU": "Sardegna",
    "AG": "Sicilia", "CL": "Sicilia", "CT": "Sicilia", "EN": "Sicilia", "ME": "Sicilia",
    "PA": "Sicilia", "RG": "Sicilia", "SR": "Sicilia", "TP": "Sicilia",
    "AR": "Toscana", "FI": "Toscana", "GR": "Toscana", "LI": "Toscana", "LU": "Toscana",
    "MS": "Toscana", "PI": "Toscana", "PT": "Toscana", "PO": "Toscana", "SI": "Toscana",
    "BZ": "Trentino-Alto Adige", "TN": "Trentino-Alto Adige",
    "PG": "Umbria", "TR": "Umbria",
    "AO": "Valle d'Aosta",
    "BL": "Veneto", "PD": "Veneto", "RO": "Veneto", "TV": "Veneto", "VE": "Veneto", "VI": "Veneto", "VR": "Veneto",
    "IT": "Nazionale / Post-Secondaria",
}

# Reverse map from full province name to canonical region
PROV_NAME_TO_REGION = {PROV_CODE_TO_NAME[k]: v for k, v in PROV_TO_REGION.items() if k in PROV_CODE_TO_NAME}

# Coordinate overrides for homonymous towns / municipal typos
GEO_OVERRIDES = {
    ("BERGAMO", "CASTRO"): (45.8037, 10.0655),
    ("MESSINA", "SAN TEODORO"): (37.8481, 14.6997),
    ("COMO", "PEGLIO"): (46.1583, 9.2958),
    ("TORINO", "SAMONE"): (45.4514, 7.8458),
    ("LATINA", "LENOLA"): (41.4086, 13.4619),
}


def main():
    print(f"Loading {SRC}...")
    df = pd.read_parquet(SRC)
    print(f"  Rows loaded: {len(df)}")

    # 1. Normalize LIVELLO & TIPO_ISTRUZIONE
    df["LIVELLO"] = df["LIVELLO"].map(LIVELLO_MAP).fillna(df["LIVELLO"])
    df["TIPO_ISTRUZIONE"] = df["TIPO_ISTRUZIONE"].map(TIPO_MAP).fillna(df["TIPO_ISTRUZIONE"])

    # 2. Specific school municipal correction (LTTD0250 typo Nola -> Lenola)
    mask_lenola = df["CODICESCUOLA"].str.startswith("LTTD0250", na=False)
    if mask_lenola.any():
        df.loc[mask_lenola, "DESCRIZIONECOMUNE"] = "LENOLA"
        df.loc[mask_lenola, "PROVINCIA_NOME"] = "LATINA"
        df.loc[mask_lenola, "LATITUDINE"] = 41.4086
        df.loc[mask_lenola, "LONGITUDINE"] = 13.4619
        print(f"Corrected {mask_lenola.sum()} LTTD0250 records commune from NOLA to LENOLA")

    # 3. Normalize PROVINCIA_NOME
    prov_upper = df["PROVINCIA_NOME"].str.strip().str.upper()
    prov_mapped = prov_upper.map(PROV_CODE_TO_NAME)
    prov_final = prov_mapped.fillna(prov_upper).map(PROV_NAME_NORMALIZE).fillna(prov_mapped.fillna(prov_upper))
    df["PROVINCIA_NOME"] = prov_final

    # 4. Strictly Align REGIONE from canonical PROVINCIA_NOME
    df["REGIONE"] = df["PROVINCIA_NOME"].map(PROV_NAME_TO_REGION).fillna(df["REGIONE"])

    # 5. Apply geographic overrides for homonymous towns
    df["LATITUDINE"] = pd.to_numeric(df["LATITUDINE"], errors="coerce")
    df["LONGITUDINE"] = pd.to_numeric(df["LONGITUDINE"], errors="coerce")
    
    for (prov, com), (lat, lon) in GEO_OVERRIDES.items():
        mask = (df["PROVINCIA_NOME"] == prov) & (df["DESCRIZIONECOMUNE"] == com)
        if mask.any():
            df.loc[mask, "LATITUDINE"] = lat
            df.loc[mask, "LONGITUDINE"] = lon
            print(f"Overrode {mask.sum()} schools in {com} ({prov}) to ({lat}, {lon})")

    # 6. Check outliers (>0.8 deg from province centroid)
    p_cen = df.groupby("PROVINCIA_NOME")[["LATITUDINE", "LONGITUDINE"]].median().reset_index()
    check_df = df.merge(p_cen, on="PROVINCIA_NOME", suffixes=("", "_med"))
    dist = np.sqrt((check_df["LATITUDINE"] - check_df["LATITUDINE_med"])**2 + (check_df["LONGITUDINE"] - check_df["LONGITUDINE_med"])**2)
    outliers = check_df[(dist > 0.8) & (~check_df["PROVINCIA_NOME"].isin(["SALERNO", "FOGGIA", "TORINO", "CUNEO", "BRESCIA", "BOLZANO", "UDINE", "MESSINA", "PALERMO", "AGRIGENTO", "TRAPANI", "SASSARI", "NUORO", "SUD SARDEGNA", "CAGLIARI", 'ORISTANO', 'REGGIO CALABRIA', 'GENOVA', 'PERUGIA', 'VERONA', 'ROMA']))]
    print(f"\nRemaining outliers (>0.8 deg in normal provinces): {len(outliers)}")
    if len(outliers) > 0:
        print(outliers[["CODICESCUOLA", "PROVINCIA_NOME", "DESCRIZIONECOMUNE", "LATITUDINE", "LONGITUDINE"]].head(10).to_string())

    # Save
    df.to_parquet(SRC, index=False)
    print(f"\nSaved {len(df)} cleaned rows to {SRC}")

    import shutil, os
    for dest in [
        "backend/data/scuola_in_chiaro/SIC_ANAGRAFE_COMPLETA.parquet",
        "data/scuola_in_chiaro/SIC_ANAGRAFE_COMPLETA.parquet",
    ]:
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        shutil.copy(SRC, dest)
        print(f"Copied to {dest}")


if __name__ == "__main__":
    main()
