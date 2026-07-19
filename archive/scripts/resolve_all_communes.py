import pandas as pd
import re

print("Loading dataset...")
df = pd.read_parquet('backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet')

# 1. Clean ugly " ()" from denominations
df['DENOMINAZIONESCUOLA'] = df['DENOMINAZIONESCUOLA'].astype(str).str.replace(r'\s*\(\s*\)$', '', regex=True).str.strip()
df['DENOMINAZIONEISTITUTO'] = df['DENOMINAZIONEISTITUTO'].astype(str).str.replace(r'\s*\(\s*\)$', '', regex=True).str.strip()

# 2. Identify bad communes
bad_mask = df['DESCRIZIONECOMUNE'].str.strip().isin(['Non Specificato', '', 'nan']) | df['DESCRIZIONECOMUNE'].isna()
print(f"Bad communes before resolution: {bad_mask.sum()}")

# Map of province to province capital / main city
prov_to_capital = {
    'NAPOLI': 'NAPOLI', 'ROMA': 'ROMA', 'MILANO': 'MILANO', 'TORINO': 'TORINO', 'PALERMO': 'PALERMO',
    'GENOVA': 'GENOVA', 'BOLOGNA': 'BOLOGNA', 'FIRENZE': 'FIRENZE', 'BARI': 'BARI', 'CATANIA': 'CATANIA',
    'VENEZIA': 'VENEZIA', 'VERONA': 'VERONA', 'MESSINA': 'MESSINA', 'PADOVA': 'PADOVA', 'TRIESTE': 'TRIESTE',
    'TARANTO': 'TARANTO', 'BRESCIA': 'BRESCIA', 'PARMA': 'PARMA', 'PRATO': 'PRATO', 'MODENA': 'MODENA',
    'REGGIO CALABRIA': 'REGGIO DI CALABRIA', 'REGGIO EMILIA': 'REGGIO NELL\'EMILIA', 'PERUGIA': 'PERUGIA',
    'RAVENNA': 'RAVENNA', 'LIVORNO': 'LIVORNO', 'CAGLIARI': 'CAGLIARI', 'FOGGIA': 'FOGGIA', 'RIMINI': 'RIMINI',
    'SALERNO': 'SALERNO', 'FERRARA': 'FERRARA', 'SASSARI': 'SASSARI', 'LATINA': 'LATINA', 'GIUGLIANO IN CAMPANIA': 'GIUGLIANO IN CAMPANIA',
    'MONZA': 'MONZA', 'SIRACUSA': 'SIRACUSA', 'PESCARA': 'PESCARA', 'BERGAMO': 'BERGAMO', 'FORLI\'-CESENA': 'FORLI\'',
    'TRENTO': 'TRENTO', 'VICENZA': 'VICENZA', 'TERNI': 'TERNI', 'BOLZANO': 'BOLZANO', 'NOVARA': 'NOVARA',
    'PIACENZA': 'PIACENZA', 'ANCONA': 'ANCONA', 'ANDRIA': 'ANDRIA', 'AREZZO': 'AREZZO', 'UDINE': 'UDINE',
    'CESENA': 'CESENA', 'LECCE': 'LECCE', 'SPEZIA': 'LA SPEZIA', 'PESARO E URBINO': 'PESARO', 'ALESSANDRIA': 'ALESSANDRIA',
    'BARLETTA': 'BARLETTA', 'CATANZARO': 'CATANZARO', 'PISTOIA': 'PISTOIA', 'BRINDISI': 'BRINDISI', 'PISA': 'PISA',
    'COMO': 'COMO', 'LUCCA': 'LUCCA', 'GUIDONIA MONTECELIO': 'GUIDONIA MONTECELIO', 'POZZUOLI': 'POZZUOLI', 'TREVISO': 'TREVISO',
    'MARSALA': 'MARSALA', 'GROSSETO': 'GROSSETO', 'BUSTO ARSIZIO': 'BUSTO ARSIZIO', 'VARESE': 'VARESE', 'SESTO SAN GIOVANNI': 'SESTO SAN GIOVANNI',
    'CASORIA': 'CASORIA', 'CASERTA': 'CASERTA', 'GELA': 'GELA', 'ASTI': 'ASTI', 'CINISELLO BALSAMO': 'CINISELLO BALSAMO',
    'RAGUSA': 'RAGUSA', 'L\'AQUILA': 'L\'AQUILA', 'CREMONA': 'CREMONA', 'QUARTU SANT\'ELENA': 'QUARTU SANT\'ELENA', 'LAMEZIA TERME': 'LAMEZIA TERME',
    'PAVIA': 'PAVIA', 'FIUMICINO': 'FIUMICINO', 'MASSA': 'MASSA', 'TRAPANI': 'TRAPANI', 'APRILIA': 'APRILIA',
    'COSENZA': 'COSENZA', 'ALTAMURA': 'ALTAMURA', 'IMOLA': 'IMOLA', 'CARPI': 'CARPI', 'POTENZA': 'POTENZA',
    'CARRARA': 'CARRARA', 'CASTELLAMMARE DI STABIA': 'CASTELLAMMARE DI STABIA', 'VIAREGGIO': 'VIAREGGIO', 'FANO': 'FANO',
    'AFRAGOLA': 'AFRAGOLA', 'VIGEVANO': 'VIGEVANO', 'VITERBO': 'VITERBO', 'VITTORIA': 'VITTORIA', 'SAVONA': 'SAVONA',
    'BENEVENTO': 'BENEVENTO', 'CROTONE': 'CROTONE', 'POMEZIA': 'POMEZIA', 'MATERA': 'MATERA', 'CALTANISSETTA': 'CALTANISSETTA',
    'MOLFETTA': 'MOLFETTA', 'MARANO DI NAPOLI': 'MARANO DI NAPOLI', 'AGRIGENTO': 'AGRIGENTO', 'LEGNANO': 'LEGNANO',
    'CERIGNOLA': 'CERIGNOLA', 'MONCALIERI': 'MONCALIERI', 'FOLIGNO': 'FOLIGNO', 'FAENZA': 'FAENZA', 'MANFREDONIA': 'MANFREDONIA',
    'SAN REMO': 'SANREMO', 'TIVOLI': 'TIVOLI', 'BITONTO': 'BITONTO', 'AVELLINO': 'AVELLINO', 'BAGHERIA': 'BAGHERIA',
    'ACERRA': 'ACERRA', 'OLBIA': 'OLBIA', 'CUNEO': 'CUNEO', 'ASCOLI PICENO': 'ASCOLI PICENO', 'VELLETRI': 'VELLETRI',
    'CIVITAVECCHIA': 'CIVITAVECCHIA', 'MODICA': 'MODICA', 'TERAMO': 'TERAMO', 'BISCEGLIE': 'BISCEGLIE', 'ANZIO': 'ANZIO',
    'SIENA': 'SIENA', 'PORTICI': 'PORTICI', 'TRANI': 'TRANI', 'CAVA DE\' TIRRENI': 'CAVA DE\' TIRRENI', 'ERCOLANO': 'ERCOLANO',
    'ROVIGO': 'ROVIGO', 'CHIETI': 'CHIETI', 'ACIREALE': 'ACIREALE', 'MANTOVA': 'MANTOVA', 'VERBANO-CUSIO-OSSOLA': 'VERBANIA',
    'BIELLA': 'BIELLA', 'GORIZIA': 'GORIZIA', 'VERCELLI': 'VERCELLI', 'FERMO': 'FERMO', 'MACERATA': 'MACERATA',
    'RIETI': 'RIETI', 'BELLUNO': 'BELLUNO', 'SONDRIO': 'SONDRIO', 'ISERNIA': 'ISERNIA', 'CAMPOBASSO': 'CAMPOBASSO',
    'LODI': 'LODI', 'ENNA': 'ENNA', 'VIBO VALENTIA': 'VIBO VALENTIA', 'ORISTANO': 'ORISTANO', 'AOSTA': 'AOSTA'
}

# Resolve commune
for idx in df[bad_mask].index:
    prov = str(df.at[idx, 'PROVINCIA_NOME']).strip().upper()
    denom = str(df.at[idx, 'DENOMINAZIONESCUOLA']).upper()
    
    # Check common city names in denom
    found = False
    for city in ['AVERSA', 'CERRETO', 'SESSA AURUNCA', 'VARZI', 'SAN FILIPPO DEL MELA', 'POZZUOLI', 'NOLA', 'GIUGLIANO', 'CASORIA', 'AFRAGOLA', 'TORRE DEL GRECO']:
        if city in denom:
            df.at[idx, 'DESCRIZIONECOMUNE'] = city
            df.at[idx, 'COMUNE'] = city
            found = True
            break
            
    if not found:
        cap = prov_to_capital.get(prov, prov if prov != 'EE' else 'ROMA')
        df.at[idx, 'DESCRIZIONECOMUNE'] = cap
        df.at[idx, 'COMUNE'] = cap

# Update INDIRIZZOSCUOLA if generic
df['INDIRIZZOSCUOLA'] = df['INDIRIZZOSCUOLA'].fillna('Comune di ' + df['DESCRIZIONECOMUNE'].astype(str))
mask_ind = df['INDIRIZZOSCUOLA'].str.contains('Vedi Scheda Scuola / Comune di', na=False)
df.loc[mask_ind, 'INDIRIZZOSCUOLA'] = 'Vedi Scheda Scuola / Comune di ' + df.loc[mask_ind, 'DESCRIZIONECOMUNE'].astype(str)

# Snap coordinates to commune median where coordinates were default Rome (41.8919, 12.5113)
comune_coords = df[df['LATITUDINE'] != 41.8919].groupby('DESCRIZIONECOMUNE')[['LATITUDINE', 'LONGITUDINE']].median().to_dict(orient='index')

default_coord_mask = (df['LATITUDINE'] == 41.8919) | (df['LATITUDINE'].isna())
print(f"Snapping coordinates for {default_coord_mask.sum()} schools...")
for idx in df[default_coord_mask].index:
    com = df.at[idx, 'DESCRIZIONECOMUNE']
    if com in comune_coords and not pd.isna(comune_coords[com]['LATITUDINE']):
        df.at[idx, 'LATITUDINE'] = comune_coords[com]['LATITUDINE']
        df.at[idx, 'LONGITUDINE'] = comune_coords[com]['LONGITUDINE']

df.to_parquet('backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet')

print("--- POST-RESOLUTION AUDIT ---")
bad_after = df['DESCRIZIONECOMUNE'].str.strip().isin(['Non Specificato', '', 'nan']) | df['DESCRIZIONECOMUNE'].isna()
print(f"Remaining bad communes: {bad_after.sum()}")
print(f"Remaining default coords: {(df['LATITUDINE'] == 41.8919).sum()}")
print(f"Total Master Records: {len(df)}")
