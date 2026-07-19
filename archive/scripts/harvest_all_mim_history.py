import urllib.request, pandas as pd, io, json

with open('backend/data/discovered_links.json', 'r') as f:
    data = json.load(f)

scu_urls = [d['url'] for d in data if d.get('dataset_id', '').startswith(('SCU', 'EDI'))]
print('Total SCU/EDI URLs to scan:', len(scu_urls))

df_master = pd.read_parquet('backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet')
master_codes = set(df_master['CODICESCUOLA'])
print('Current Master codes count:', len(master_codes))

new_records = {}

for u in set(scu_urls):
    try:
        name = u.split('/')[-1]
        req = urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req) as resp:
            content = resp.read().decode('utf-8', errors='replace')
            df_csv = pd.read_csv(io.StringIO(content), sep=None, engine='python', dtype=str)
            
            code_col = [c for c in df_csv.columns if 'CODIC' in c.upper() and ('SCUOL' in c.upper() or 'ISTITUT' in c.upper() or 'EDIFICI' in c.upper() or 'PLESS' in c.upper())]
            if not code_col: continue
            cc = code_col[0]
            
            denom_col = [c for c in df_csv.columns if 'DENOMINAZION' in c.upper()]
            dc = denom_col[0] if denom_col else None
            
            com_col = [c for c in df_csv.columns if 'COMUN' in c.upper()]
            cmc = com_col[0] if com_col else None
            
            prov_col = [c for c in df_csv.columns if 'PROVINC' in c.upper()]
            pvc = prov_col[0] if prov_col else None
            
            for _, r in df_csv.iterrows():
                code = str(r[cc]).strip().upper()
                if len(code) == 10 and code not in master_codes and code not in new_records:
                    denom = str(r[dc]).strip() if dc and pd.notna(r[dc]) else f"Scuola {code}"
                    com = str(r[cmc]).strip() if cmc and pd.notna(r[cmc]) else "Non Specificato"
                    prov = str(r[pvc]).strip() if pvc and pd.notna(r[pvc]) else "EE"
                    new_records[code] = {
                        'CODICESCUOLA': code,
                        'DENOMINAZIONESCUOLA': denom,
                        'CODICEISTITUTO': code[:8],
                        'DENOMINAZIONEISTITUTO': denom,
                        'DESCRIZIONECOMUNE': com,
                        'PROVINCIA_NOME': prov,
                        'SCUOLA_STATALE': 1 if 'STAT' in name else 0,
                        'SCUOLA_PARITARIA': 1 if 'PAR' in name else 0,
                        'TIPO_ISTRUZIONE': 'Altro Grado / Storica',
                        'LIVELLO': 'Altro',
                        'INDIRIZZOSCUOLA': f"Comune di {com}"
                    }
        print(f'Scanned {name}: found {len(new_records)} new unique missing schools so far')
    except Exception as e:
        pass

print('Total missing schools discovered across all history:', len(new_records))
if new_records:
    df_new = pd.DataFrame(list(new_records.values()))
    print(df_new.head(20).to_string())
